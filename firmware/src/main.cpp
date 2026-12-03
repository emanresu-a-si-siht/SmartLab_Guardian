#include <Arduino.h>
#include <ArduinoJson.h>
#include <WiFi.h>
#include <Wire.h>
#include <Preferences.h>
#include <Adafruit_NeoPixel.h>
#include <esp_wifi.h>
#include <esp_now.h>
#include <esp_http_server.h>
#include <esp_ota_ops.h>
#include <esp_timer.h>
#include <esp_task_wdt.h>
#include <mbedtls/md.h>
#include <mbedtls/sha256.h>
#include "page.h"
#include "control_rules.h"
#include "room_lcd.h"
#if !SENSOR
#define DISABLE_LED_FEEDBACK
#include <IRremote.hpp>
#include "ir_keys.h"
#endif
#include <algorithm>

#ifdef OTA_RELEASE
#define VERSION "1.2.4"
#elif SENSOR
#define VERSION "1.0.0"
#else
#define VERSION "1.0.5"
#endif
const char *role = SENSOR ? "sensor" : "controller";
static const char imageTag[] = "SLG-FW1|"
#if SENSOR
                               "sensor|"
#else
                               "controller|"
#endif
    VERSION "|END";
struct __attribute__((packed)) Frame {
    char tag[2];
    uint32_t boot, seq;
    int16_t temp, humidity;
    uint8_t light, motion;
};
struct __attribute__((packed)) Ack {
    char tag[2];
    uint32_t boot, seq;
};
static_assert(sizeof(Frame) == 16 && sizeof(Ack) == 10, "wire layout");
constexpr int16_t missing = -32768;
Frame sample = {{'S', '1'}, 0, 0, missing, missing, 0, 0};
DynamicJsonDocument cfg(4096);
uint8_t peer[6], lmk[16];
SemaphoreHandle_t lockState;
QueueHandle_t inbox;
struct Lock {
    Lock() { xSemaphoreTake(lockState, portMAX_DELAY); }
    ~Lock() { xSemaphoreGive(lockState); }
};
int64_t nowMs() { return esp_timer_get_time() / 1000; }
int64_t last = -1, lastMotion = -1, lastWifi = -15000, nextSample = 0, retryAt = 0;
int attempts = 0, rawLight = 0, period = 2000;
uint32_t sent = 0, acked = 0, retries = 0, received = 0, duplicates = 0, retired[4]{};
unsigned retireAt = 0, retiredCount = 0;
String mode = "AUTO";
bool motion = false, fan = false, light = false, vent = false, alarmLatched = false, acknowledged = false,
     maintenance = false, ready = false;
// Room lighting uses the external four-pixel Tiny RGB, not the onboard LED.
constexpr int defaultRoomPixelPin = 18;  // Yolo UNO D9 (D9-D10 Grove port)
Adafruit_NeoPixel roomPixel(4, defaultRoomPixelPin, NEO_GRB + NEO_KHZ800);
Adafruit_NeoPixel pixel(1, 45, NEO_GRB + NEO_KHZ800);
RoomLcd lcd;
bool online() { return last >= 0 && nowMs() - last < 10000; }
void off() { fan = light = vent = false; }
void tick() {
    const bool fresh = online();
    if (maintenance || !fresh) {
        motion = false;
        lastMotion = -1;
    }
    applyOutputPolicy(mode == "MANUAL", mode == "AUTO", fresh, maintenance,
                      sample.temp, sample.light,
                      lastMotion >= 0 && nowMs() - lastMotion < 12000, fan, light, vent);
    digitalWrite(cfg["fanPin"].as<int>(), fan);
    // Alarm is a visual override only; lightOn remains the room-light command.
    const auto colors = indicatorColors(mode == "SECURITY", light, alarmLatched,
                                        acknowledged, maintenance, nowMs(), fresh);
    if (roomPixel.getPixelColor(0) != colors.room) {
        roomPixel.fill(colors.room);
        roomPixel.show();
    }
    int us = cfg[vent ? "servoOpenUs" : "servoClosedUs"];
    ledcWrite(0, uint32_t(us) * 16383 / 20000);
    if (pixel.getPixelColor(0) != colors.onboard) {
        pixel.setPixelColor(0, colors.onboard);
        pixel.show();
    }
}
void receiveRadio(const uint8_t *mac, const uint8_t *data, int size) {
    if (!memcmp(mac, peer, 6) && size == int(SENSOR ? sizeof(Ack) : sizeof(Frame)))
        xQueueSend(inbox, data, 0);
}
void handleFrame(Frame f) {
    if (memcmp(f.tag, "S1", 2) || f.light > 100 || f.motion > 1)
        return;
    if (!(f.temp == missing && f.humidity == missing) &&
        (f.temp < -4000 || f.temp > 8500 || f.humidity < 0 || f.humidity > 10000))
        return;
    for (unsigned i = 0; i < retiredCount; ++i)
        if (retired[i] == f.boot)
            return;
    bool duplicate = false;
    if (last >= 0 && sample.boot == f.boot) {
        uint32_t delta = f.seq - sample.seq;
        if (delta >= 0x80000000u)
            return;
        duplicate = delta == 0;
    } else if (last >= 0) {
        retired[retireAt++ % 4] = sample.boot;
        if (retiredCount < 4)
            ++retiredCount;
        motion = false;
        lastMotion = -1;
    }
    if (duplicate)
        ++duplicates;
    else {
        if (mode == "SECURITY" && f.motion && !motion) {
            alarmLatched = true;
            acknowledged = false;
        }
        motion = f.motion;
        if (motion)
            lastMotion = nowMs();
        else if (acknowledged)
            alarmLatched = acknowledged = false;
        sample = f;
        last = nowMs();
        ++received;
        tick();
    }
    Ack ack = {{'A', '1'}, f.boot, f.seq};
    esp_now_send(peer, (uint8_t *)&ack, sizeof ack);
}
void writeDht(int a, int b, int c) {
    Wire.beginTransmission(0x38);
    Wire.write(a);
    Wire.write(b);
    Wire.write(c);
    Wire.endTransmission();
}
void initSensor() {
    Wire.begin(cfg["sda"].as<int>(), cfg["scl"].as<int>(), 100000);
    delay(120);
    if (Wire.requestFrom(0x38, 1) == 1 && (Wire.read() & 0x18) != 0x18) {
        for (int r : {0x1b, 0x1c, 0x1e}) {
            writeDht(r, 0, 0);
            delay(6);
            if (Wire.requestFrom(0x38, 3) != 3)
                break;
            Wire.read();
            int b = Wire.read(), c = Wire.read();
            writeDht(r | 0xb0, b, c);
            delay(12);
        }
    }
    analogReadResolution(12);
    analogSetPinAttenuation(cfg["lightAdc"].as<int>(), ADC_11db);
    pinMode(cfg["pir"].as<int>(), INPUT);
    sample.boot = esp_random();
}
void sampleSensor() {
    sample.temp = sample.humidity = missing;
    writeDht(0xac, 0x33, 0);
    delay(85);
    if (Wire.requestFrom(0x38, 7) == 7) {
        uint8_t b[7], crc = 255;
        for (int i = 0; i < 7; ++i) {
            b[i] = Wire.read();
            if (i == 6)
                break;
            crc ^= b[i];
            for (int j = 0; j < 8; ++j)
                crc = (crc << 1) ^ ((crc & 128) ? 0x31 : 0);
        }
        float t = (((b[3] & 15) << 16) | (b[4] << 8) | b[5]) * 200.0f / 1048576 - 50;
        if ((b[0] & 0x98) == 0x18 && crc == b[6] && t >= -40 && t <= 85) {
            sample.temp = lroundf(t * 100);
            sample.humidity = lroundf(((b[1] << 12) | (b[2] << 4) | (b[3] >> 4)) * 10000.0f / 1048576);
        }
    }
    rawLight = uint32_t(analogRead(cfg["lightAdc"].as<int>())) * 65535 / 4095;
    int dark = cfg["lightDark"], bright = cfg["lightBright"];
    sample.light = constrain(lround(100.0 * (rawLight - dark) / (bright - dark)), 0, 100);
    sample.motion = digitalRead(cfg["pir"].as<int>());
    ++sample.seq;
    ++sent;
    last = nowMs();
}
void state(JsonObject s) {
    s["role"] = role;
    s["firmwareVersion"] = VERSION;
    s["bootPartition"] = esp_ota_get_running_partition()->label;
    bool fresh = SENSOR ? last >= 0 : online();
    if (fresh && sample.temp != missing) {
        s["temperature"] = sample.temp / 100.0;
        s["humidity"] = sample.humidity / 100.0;
    } else {
        s["temperature"] = nullptr;
        s["humidity"] = nullptr;
    }
    if (fresh) {
        s["lightPercent"] = sample.light;
        s["motion"] = bool(SENSOR ? sample.motion : motion);
    } else {
        s["lightPercent"] = nullptr;
        s["motion"] = nullptr;
    }
    if (SENSOR || last >= 0) {
        s["bootId"] = sample.boot;
        s["seq"] = sample.seq;
    } else {
        s["bootId"] = nullptr;
        s["seq"] = nullptr;
    }
    if (SENSOR) {
        s["samplePeriodMs"] = period;
        s["sent"] = sent;
        s["acked"] = acked;
        s["retries"] = retries;
        s["lightRaw16"] = rawLight;
    } else {
        s["mode"] = mode;
        s["lightOn"] = light;
        s["fanOn"] = fan;
        s["ventOpen"] = vent;
        s["alarmActive"] = alarmLatched;
        s["alarmAcknowledged"] = acknowledged;
        s["sensorOnline"] = fresh;
        s["manualOfflineSupported"] = true;
        s["maintenance"] = maintenance;
        s["received"] = received;
        s["duplicates"] = duplicates;
        if (last < 0)
            s["sensorAgeMs"] = nullptr;
        else
            s["sensorAgeMs"] = nowMs() - last;
    }
}
const char *command(String m, JsonVariantConst v) {
    if (m == "getState")
        return nullptr;
    if (SENSOR) {
        if (m == "setSamplePeriod" && v.is<int>() && !v.is<bool>() && v.as<int>() >= 2000 &&
            v.as<int>() <= 5000) {
            period = v.as<int>();
            if (last >= 0)
                nextSample = last + period;
            return nullptr;
        }
    } else {
        tick();
        if (maintenance)
            return "maintenance";
        if (m == "setMode" && v.is<const char *>()) {
            String next = v.as<String>();
            if (next != "AUTO" && next != "MANUAL" && next != "SECURITY")
                return "unsupported_method_or_params";
            if (next != mode) {
                mode = next;
                off();
                if (mode == "SECURITY" && online() && motion) {
                    alarmLatched = true;
                    acknowledged = false;
                }
            }
        } else if (m == "ackAlarm" && v.is<bool>() && v.as<bool>()) {
            if (alarmLatched) {
                acknowledged = true;
                if (!motion && online())
                    alarmLatched = acknowledged = false;
            }
        } else if ((m == "setFan" || m == "setLight" || m == "setVent") && v.is<bool>()) {
            if (mode != "MANUAL")
                return "requires_MANUAL";
            (m == "setFan" ? fan : m == "setVent" ? vent : light) = v.as<bool>();
        } else
            return "unsupported_method_or_params";
        tick();
        return nullptr;
    }
    return "unsupported_method_or_params";
}
String header(httpd_req_t *r, const char *k) {
    char b[160];
    return httpd_req_get_hdr_value_str(r, k, b, sizeof b) == ESP_OK ? String(b) : String();
}
esp_err_t errorReply(httpd_req_t *r, const char *code, const char *why) {
    httpd_resp_set_status(r, code);
    httpd_resp_set_type(r, "application/json");
    String body = String("{\"ok\":false,\"error\":\"") + why + "\"}";
    return httpd_resp_sendstr(r, body.c_str());
}
bool auth(httpd_req_t *r) {
    return header(r, "Authorization") == String("Bearer ") + cfg["lanKey"].as<const char *>();
}
esp_err_t web(httpd_req_t *r) {
    if (!strcmp(r->uri, "/")) {
        httpd_resp_set_type(r, "text/html; charset=utf-8");
        return httpd_resp_sendstr(r, page);
    }
    if (!auth(r))
        return errorReply(r, "401 Unauthorized", "authorization_required");
    DynamicJsonDocument output(2048), input(3072);
    String body;
    if (r->method == HTTP_POST) {
        if (!r->content_len || r->content_len > 2048)
            return errorReply(r, "400 Bad Request", "invalid_body");
        char block[256];
        while (body.length() < r->content_len) {
            int n = httpd_req_recv(r, block, std::min(sizeof block, r->content_len - body.length()));
            if (n <= 0)
                return ESP_FAIL;
            body.concat(block, n);
        }
        if (deserializeJson(input, body) || !input["method"].is<const char *>())
            return errorReply(r, "400 Bad Request", "invalid_rpc");
    }
    {
        Lock l;
        if (!SENSOR)
            tick();
        if (r->method == HTTP_POST) {
            auto err = command(input["method"].as<String>(), input["params"]);
            if (err)
                return errorReply(r, "409 Conflict", err);
            output["ok"] = true;
            state(output.createNestedObject("state"));
        } else
            state(output.to<JsonObject>());
    }
    body = "";
    serializeJson(output, body);
    httpd_resp_set_type(r, "application/json");
    return httpd_resp_sendstr(r, body.c_str());
}
String hex32(uint8_t *d) {
    char b[65];
    for (int i = 0; i < 32; ++i)
        snprintf(b + 2 * i, 3, "%02x", d[i]);
    return String(b);
}
long versionCode(String s) {
    int a, b, c, n = 0;
    if (sscanf(s.c_str(), "%3d.%3d.%3d%n", &a, &b, &c, &n) != 3 || n != int(s.length()) || a < 0 || b < 0 ||
        c < 0)
        return -1;
    return (a * 1000L + b) * 1000L + c;
}
volatile bool rebootPending = false;
esp_err_t ota(httpd_req_t *r) {
    if (!auth(r))
        return errorReply(r, "401 Unauthorized", "authorization_required");
    String v = header(r, "X-Version"), sha = header(r, "X-SHA256"), key = cfg["otaKey"].as<String>();
    const esp_partition_t *slot = esp_ota_get_next_update_partition(nullptr);
    if (!slot || r->content_len < 256 || r->content_len > slot->size ||
        versionCode(v) <= versionCode(VERSION) || sha.length() != 64)
        return errorReply(r, "400 Bad Request", "invalid_manifest");
    String manifest =
        String("SmartLab-PlatformIO-Control|") + v + "|" + String((unsigned)r->content_len) + "|" + sha;
    uint8_t digest[32];
    auto md = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
    if (!md ||
        mbedtls_md_hmac(md, (const uint8_t *)key.c_str(), key.length(), (const uint8_t *)manifest.c_str(),
                        manifest.length(), digest) ||
        hex32(digest) != header(r, "X-Manifest"))
        return errorReply(r, "400 Bad Request", "manifest_signature");
    {
        Lock l;
        if (maintenance)
            return errorReply(r, "409 Conflict", "maintenance");
        maintenance = true;
        tick();
    }
    esp_ota_handle_t h;
    bool started = esp_ota_begin(slot, r->content_len, &h) == ESP_OK;
    mbedtls_sha256_context hash;
    mbedtls_sha256_init(&hash);
    bool ok = started && !mbedtls_sha256_starts_ret(&hash, 0);
    String tag = String("SLG-FW1|controller|") + v + "|END";
    size_t matched = 0;
    bool found = false;
    uint8_t block[1024];
    for (size_t pos = 0; ok && pos < r->content_len;) {
        int n = httpd_req_recv(r, (char *)block, std::min(sizeof block, r->content_len - pos));
        if (n <= 0) {
            ok = false;
            break;
        }
        for (int i = 0; i < n; ++i) {
            if ((pos + i == 0 && block[i] != 0xe9) || (pos + i == 12 && block[i] != 9) ||
                (pos + i == 13 && block[i] != 0))
                ok = false;
            if (!found) {
                if (block[i] == (uint8_t)tag.c_str()[matched]) {
                    if (++matched == tag.length() + 1)
                        found = true;
                } else
                    matched = block[i] == 'S' ? 1 : 0;
            }
        }
        ok = ok && !mbedtls_sha256_update_ret(&hash, block, n) && esp_ota_write(h, block, n) == ESP_OK;
        pos += n;
    }
    ok = ok && found && !mbedtls_sha256_finish_ret(&hash, digest) && sha == hex32(digest);
    mbedtls_sha256_free(&hash);
    if (ok)
        ok = esp_ota_end(h) == ESP_OK && esp_ota_set_boot_partition(slot) == ESP_OK;
    else if (started)
        esp_ota_abort(h);
    if (!ok) {
        Lock l;
        maintenance = false;
        tick();
        return errorReply(r, "400 Bad Request", "invalid_image");
    }
    httpd_resp_set_status(r, "202 Accepted");
    auto sentStatus = httpd_resp_sendstr(r, "{}");
    rebootPending = true;
    return sentStatus;
}
bool valid(DynamicJsonDocument &d) {
    if (!SENSOR) {
        const int pin = d["roomPixelPin"] | defaultRoomPixelPin;
        // Use only exposed general-purpose output GPIOs; never share an actuator pin.
        if (!((pin >= 1 && pin <= 21) || (pin >= 38 && pin <= 42) || (pin >= 47 && pin <= 48)) ||
            pin == d["fanPin"].as<int>() || pin == d["servoPin"].as<int>() ||
            pin == d["alarmPixel"].as<int>())
            return false;
    }
    unsigned bytes[6];
    const char *mac = d["peerMac"] | "", *radio = d["radioKeyHex"] | "";
    return String(d["role"] | "") == role && strlen(d["ssid"] | "") > 0 && strlen(d["lanKey"] | "") >= 20 &&
           strlen(d["otaKey"] | "") >= 32 &&
           sscanf(mac, "%2x:%2x:%2x:%2x:%2x:%2x", &bytes[0], &bytes[1], &bytes[2], &bytes[3], &bytes[4],
                  &bytes[5]) == 6 &&
           strlen(radio) == 32 && strspn(radio, "0123456789abcdefABCDEF") == 32 &&
           d["lightDark"].as<int>() != d["lightBright"].as<int>();
}
#if !SENSOR
// Physical USB learning only. IR is not an authenticated channel.
IrKey irKeys[irKeyCount]{};
bool irReady = false;
int irLearning = -1;
int64_t irLearnUntil = 0;
int64_t irLastFrame = -1000;
IrKey irLastKey{};

void initIr() {
    if (!(cfg["irEnabled"] | true))
        return;
    const int pin = cfg["irPin"] | 6; // D3 on the intended Yolo UNO pinout
    if (!((pin >= 1 && pin <= 18) || pin == 21 ||
          (pin >= 38 && pin <= 42) || pin == 47 || pin == 48) ||
        pin == (cfg["roomPixelPin"] | defaultRoomPixelPin) ||
        pin == cfg["fanPin"].as<int>() || pin == cfg["servoPin"].as<int>() ||
        pin == cfg["alarmPixel"].as<int>() ||
        ((cfg["lcdEnabled"] | true) &&
         (pin == (cfg["lcdSda"] | 11) || pin == (cfg["lcdScl"] | 12)))) {
        Serial.println("IR pin invalid; controller continues without IR");
        return;
    }
    Preferences nvs;
    if (nvs.begin("slg-ir", true)) {
        if (nvs.getBytesLength("keys-v1") == sizeof irKeys)
            nvs.getBytes("keys-v1", irKeys, sizeof irKeys);
        nvs.end();
    }
    IrReceiver.begin(uint8_t(pin), false);
    irReady = true;
    Serial.printf("IR ready GPIO%d; SLG IR LIST / SLG IR LEARN 1..7\n", pin);
}
bool saveIrKeys(const IrKey (&keys)[irKeyCount]) {
    Preferences nvs;
    if (!nvs.begin("slg-ir", false))
        return false;
    bool ok = nvs.putBytes("keys-v1", keys, sizeof keys) == sizeof keys;
    nvs.end();
    return ok;
}
void irUsb(const String &line) {
    if (!irReady || !ready) {
        Serial.println("IR ERROR not_ready");
        return;
    }
    if (line == "SLG IR LIST") {
        for (unsigned i = 0; i < irKeyCount; ++i) {
            const auto &key = irKeys[i];
            if (key.used == 1)
                Serial.printf("IR %u %s protocol=%u address=0x%04X command=0x%04X\n",
                              i + 1, irActionName(i), unsigned(key.protocol),
                              unsigned(key.address), unsigned(key.command));
            else
                Serial.printf("IR %u %s unassigned\n", i + 1, irActionName(i));
        }
    } else if (line == "SLG IR CANCEL") {
        irLearning = -1;
        Serial.println("IR learning cancelled");
    } else if (line == "SLG IR CLEAR") {
        IrKey empty[irKeyCount]{};
        if (saveIrKeys(empty)) {
            memcpy(irKeys, empty, sizeof irKeys);
            irLearning = -1;
            Serial.println("IR mappings cleared");
        } else
            Serial.println("IR ERROR storage");
    } else if (line.startsWith("SLG IR LEARN ") && line.length() == 14 &&
               line[13] >= '1' && line[13] <= '7') {
        irLearning = line[13] - '1';
        irLearnUntil = nowMs() + 15000;
        Serial.printf("IR LEARN %d %s: press one remote key within 15s\n",
                      irLearning + 1, irActionName(irLearning));
    } else
        Serial.println("IR ERROR use LIST, LEARN 1..7, CANCEL or CLEAR");
}
void serviceIr() {
    if (!irReady)
        return;
    const int64_t ms = nowMs();
    if (irLearning >= 0 && ms >= irLearnUntil) {
        irLearning = -1;
        Serial.println("IR learning timeout");
    }
    if (!IrReceiver.decode())
        return;
    const auto &data = IrReceiver.decodedIRData;
    const IrKey key{uint16_t(data.protocol), data.address, data.command, 1};
    const uint8_t flags = data.flags;
    IrReceiver.resume();
    if (key.protocol == UNKNOWN ||
        (flags & (IRDATA_FLAGS_WAS_OVERFLOW | IRDATA_FLAGS_PARITY_FAILED)))
        return;
    // Suppress repeated toggles while holding a button, including repeated full frames.
    const bool duplicate = sameIrKey(irLastKey, key) && ms - irLastFrame < 250;
    irLastFrame = ms;
    irLastKey = key;
    if (duplicate || (flags & (IRDATA_FLAGS_IS_REPEAT | IRDATA_FLAGS_IS_AUTO_REPEAT)))
        return;
    Serial.printf("IR RX protocol=%u address=0x%04X command=0x%04X\n",
                  unsigned(key.protocol), unsigned(key.address), unsigned(key.command));
    if (irLearning >= 0) {
        const int prior = findIrKey(irKeys, key);
        if (prior >= 0 && prior != irLearning) {
            Serial.printf("IR ERROR already assigned to %s; press another key\n", irActionName(prior));
            return;
        }
        IrKey staged[irKeyCount];
        memcpy(staged, irKeys, sizeof staged);
        staged[irLearning] = key;
        if (saveIrKeys(staged)) {
            memcpy(irKeys, staged, sizeof irKeys);
            Serial.printf("IR SAVED %d %s\n", irLearning + 1, irActionName(irLearning));
        } else
            Serial.println("IR ERROR storage");
        irLearning = -1;
        return; // Learning never executes a command.
    }
    const int index = findIrKey(irKeys, key);
    if (index < 0) {
        Serial.println("IR unmapped key");
        return;
    }
    const char *err = nullptr;
    {
        Lock lock;
        tick();
        StaticJsonDocument<128> params;
        const char *method = nullptr;
        switch (IrAction(index)) {
            case IrAction::Auto: method = "setMode"; params.set("AUTO"); break;
            case IrAction::Manual: method = "setMode"; params.set("MANUAL"); break;
            case IrAction::Security: method = "setMode"; params.set("SECURITY"); break;
            case IrAction::Light: method = "setLight"; params.set(!light); break;
            case IrAction::Fan: method = "setFan"; params.set(!fan); break;
            case IrAction::Vent: method = "setVent"; params.set(!vent); break;
            case IrAction::Ack: method = "ackAlarm"; params.set(true); break;
            default: return;
        }
        err = command(method, params.as<JsonVariantConst>());
    }
    Serial.printf("IR %s %s\n", irActionName(index), err ? err : "OK");
}
#endif

void usb() {
    static String line;
    while (Serial.available()) {
        char c = Serial.read();
        if (c == '\r')
            continue;
        if (c != '\n') {
            if (line.length() < 3072)
                line += c;
            continue;
        }
#if !SENSOR
        if (line.startsWith("SLG IR "))
            irUsb(line);
#endif
        if (line == "SLG INFO")
            Serial.printf("SLG INFO %s %s %s\n", role, VERSION, WiFi.macAddress().c_str());
        if (line.startsWith("SLG CONFIG ")) {
            DynamicJsonDocument staged(4096);
            String json = line.substring(11);
            Preferences nvs;
            bool ok = !deserializeJson(staged, json) && valid(staged) && nvs.begin("smartlab", false) &&
                      nvs.putString("board", json) == json.length();
            nvs.end();
            Serial.println(ok ? "SLG CONFIG OK" : "SLG CONFIG ERROR");
            if (ok)
                rebootPending = true;
        }
        line = "";
    }
}
void join() {
    int channel = cfg["channel"] | 6;
    esp_wifi_set_channel(channel, WIFI_SECOND_CHAN_NONE);
    WiFi.begin(cfg["ssid"].as<const char *>(), cfg["wifiPassword"].as<const char *>(), channel);
    lastWifi = nowMs();
}
void initLcd() {
    if (!(cfg["lcdEnabled"] | true))
        return;
    const int sda = cfg["lcdSda"] | 11, scl = cfg["lcdScl"] | 12;
    const int address = cfg["lcdAddress"] | 0;
    auto usable = [](int pin) {
        return ((pin >= 1 && pin <= 19) || (pin == 21) ||
                (pin >= 38 && pin <= 42) || pin == 47 || pin == 48) &&
               pin != (cfg["roomPixelPin"] | defaultRoomPixelPin) &&
               pin != cfg["fanPin"].as<int>() && pin != cfg["servoPin"].as<int>() &&
               pin != cfg["alarmPixel"].as<int>() && pin != 19;
    };
    if (!usable(sda) || !usable(scl) || sda == scl ||
        !(address == 0 || (address >= 0x20 && address <= 0x27) ||
          (address >= 0x38 && address <= 0x3f))) {
        Serial.println("LCD config invalid; controller continues without LCD");
        return;
    }
    lcd.begin(sda, scl, uint8_t(address), nowMs());
}
void setup() {
    Serial.begin(115200);
    WiFi.persistent(false);
    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    WiFi.setAutoReconnect(false);
    Serial.printf("%s STA %s\n", imageTag, WiFi.macAddress().c_str());
    Preferences nvs;
    if (!nvs.begin("smartlab", true))
        return;
    String json = nvs.getString("board", "");
    nvs.end();
    if (deserializeJson(cfg, json) || !valid(cfg))
        return;
    const char *m = cfg["peerMac"], *k = cfg["radioKeyHex"];
    for (int i = 0; i < 6; i++)
        peer[i] = strtoul(String(m + 3 * i).substring(0, 2).c_str(), nullptr, 16);
    for (int i = 0; i < 16; i++)
        lmk[i] = strtoul(String(k + 2 * i).substring(0, 2).c_str(), nullptr, 16);
    lockState = xSemaphoreCreateMutex();
    inbox = xQueueCreate(24, SENSOR ? sizeof(Ack) : sizeof(Frame));
    if (!lockState || !inbox)
        return;
    if (SENSOR)
        initSensor();
    else {
        // Old NVS configurations omit roomPixelPin; use D9 automatically.
        roomPixel.setPin(cfg["roomPixelPin"] | defaultRoomPixelPin);
        roomPixel.begin();
        roomPixel.clear();
        roomPixel.show();
        pinMode(cfg["fanPin"].as<int>(), OUTPUT);
        ledcSetup(0, 50, 14);
        ledcAttachPin(cfg["servoPin"].as<int>(), 0);
        pixel.setPin(cfg["alarmPixel"].as<int>());
        pixel.begin();
        pixel.clear();
        pixel.show();
        tick();
        initLcd();
#if !SENSOR
        initIr();
#endif
    }
    esp_wifi_set_channel(cfg["channel"] | 6, WIFI_SECOND_CHAN_NONE);
    esp_now_peer_info_t p{};
    p.ifidx = WIFI_IF_STA;
    p.encrypt = true;
    memcpy(p.peer_addr, peer, 6);
    memcpy(p.lmk, lmk, 16);
    if (esp_now_init() != ESP_OK || esp_now_register_recv_cb(receiveRadio) != ESP_OK ||
        esp_now_add_peer(&p) != ESP_OK)
        return;
    join();
    ready = true;
    esp_task_wdt_init(20, true);
    esp_task_wdt_add(nullptr);
    esp_ota_mark_app_valid_cancel_rollback();
}
void loop() {
    usb();
    if (rebootPending) {
        delay(500);
        ESP.restart();
    }
    if (!ready) {
        delay(20);
        return;
    }
    esp_task_wdt_reset();
#if !SENSOR
    serviceIr();
#endif
    LcdRows displayRows{};
    {
        Lock l;
        if (SENSOR) {
            Ack a;
            while (xQueueReceive(inbox, &a, 0))
                if (attempts && !memcmp(a.tag, "A1", 2) && sample.boot == a.boot && sample.seq == a.seq) {
                    ++acked;
                    attempts = 0;
                }
            if (nowMs() >= nextSample) {
                nextSample = nowMs() + period;
                sampleSensor();
                attempts = 1;
                retryAt = nowMs() + 220;
                esp_now_send(peer, (uint8_t *)&sample, sizeof sample);
                StaticJsonDocument<1024> log;
                state(log.to<JsonObject>());
                serializeJson(log, Serial);
                Serial.println();
            } else if (attempts && nowMs() >= retryAt) {
                if (attempts < 3) {
                    ++attempts;
                    ++retries;
                    retryAt = nowMs() + 220;
                    esp_now_send(peer, (uint8_t *)&sample, sizeof sample);
                } else
                    attempts = 0;
            }
        } else {
            Frame f;
            for (int i = 0; i < 24 && xQueueReceive(inbox, &f, 0); ++i)
                handleFrame(f);
            tick();
            displayRows = formatLcd(mode.c_str(), online(), maintenance, alarmLatched,
                                    acknowledged, sample.temp, sample.humidity, sample.light,
                                    light, fan, vent, nowMs());
        }
    }
    if (!SENSOR)
        lcd.service(displayRows, nowMs());
    static httpd_handle_t server = nullptr;
    static bool connected = false;
    bool up = WiFi.status() == WL_CONNECTED;
    if (up && !connected)
        Serial.println(WiFi.localIP());
    connected = up;
    if (up && !server) {
        httpd_config_t c = HTTPD_DEFAULT_CONFIG();
        c.stack_size = 10240;
        c.lru_purge_enable = true;
        if (httpd_start(&server, &c) == ESP_OK) {
            const httpd_uri_t routes[] = {{"/", HTTP_GET, web, nullptr},
                                          {"/api/state", HTTP_GET, web, nullptr},
                                          {"/api/rpc", HTTP_POST, web, nullptr},
                                          {"/api/ota", HTTP_POST, ota, nullptr}};
            for (int i = 0; i < (SENSOR ? 3 : 4); ++i)
                httpd_register_uri_handler(server, &routes[i]);
        }
    }
    if (!up && nowMs() - lastWifi >= 15000)
        join();
    vTaskDelay(pdMS_TO_TICKS(10));
}
