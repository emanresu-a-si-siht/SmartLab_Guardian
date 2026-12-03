#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <initializer_list>
#include "lcd_rows.h"

// HD44780 1602 with standard PCF8574 backpack:
// P0 RS, P1 RW (always 0), P2 EN, P3 backlight, P4..P7 data.
// Only this optional display owns Wire on the controller.
class RoomLcd {
    static constexpr uint8_t backlight = 0x08, enable = 0x04, rs = 0x01;
    uint8_t address_ = 0, configuredAddress_ = 0;
    bool enabled_ = false, present_ = false;
    uint64_t next_ = 0;
    LcdRows previous_{};

    bool probe(uint8_t address) {
        Wire.beginTransmission(address);
        return Wire.endTransmission() == 0;
    }

    bool pulse(uint8_t nibble) {
        Wire.beginTransmission(address_);
        Wire.write(nibble);
        Wire.write(uint8_t(nibble | enable));
        Wire.write(nibble);
        return Wire.endTransmission() == 0;
    }

    void appendByte(uint8_t value, bool data) {
        const uint8_t flags = backlight | (data ? rs : 0);
        const uint8_t hi = (value & 0xf0) | flags;
        const uint8_t lo = ((value << 4) & 0xf0) | flags;
        for (uint8_t n : {hi, lo}) {
            Wire.write(n);
            Wire.write(uint8_t(n | enable));
            Wire.write(n);
        }
    }

    bool command(uint8_t value) {
        Wire.beginTransmission(address_);
        appendByte(value, false);
        return Wire.endTransmission() == 0;
    }

    bool initDisplay() {
        // Boot/reconnect only. A 50 ms power-on settle is scheduled in begin().
        if (!pulse(0x30 | backlight)) return false;
        delay(5);
        if (!pulse(0x30 | backlight)) return false;
        delayMicroseconds(150);
        if (!pulse(0x30 | backlight) || !pulse(0x20 | backlight)) return false;
        if (!command(0x28) || !command(0x08) || !command(0x01)) return false;
        delay(2);
        return command(0x06) && command(0x0c);
    }

    bool writeRow(uint8_t row, const char *text) {
        // 17 LCD bytes * 6 expander bytes = 102 bytes, fits ESP32 Wire buffer (128).
        Wire.beginTransmission(address_);
        appendByte(row ? 0xc0 : 0x80, false);
        for (unsigned i = 0; i < 16; ++i)
            appendByte(uint8_t(text[i]), true);
        return Wire.endTransmission() == 0;
    }

    void lost(uint64_t ms) {
        if (present_)
            Serial.println("LCD offline; retry in 5s");
        present_ = false;
        next_ = ms + 5000;
    }

public:
    void begin(int sda, int scl, uint8_t address, uint64_t ms) {
        configuredAddress_ = address;
        enabled_ = Wire.begin(sda, scl, 100000);
        Wire.setTimeOut(20);
        next_ = ms + 50;
        if (!enabled_)
            Serial.println("LCD I2C init failed; controller continues");
    }

    void service(const LcdRows &rows, uint64_t ms) {
        if (!enabled_ || ms < next_)
            return;
        if (!present_) {
            address_ = 0;
            const uint8_t candidates[] = {0x21, 0x27, 0x3f};
            if (configuredAddress_) {
                if (probe(configuredAddress_)) address_ = configuredAddress_;
            } else {
                for (uint8_t a : candidates)
                    if (probe(a)) { address_ = a; break; }
            }
            if (!address_ || !initDisplay()) {
                lost(ms);
                return;
            }
            present_ = true;
            previous_ = {};
            Serial.printf("LCD online at 0x%02X\n", unsigned(address_));
        }
        next_ = ms + 250;
        // Write at most one changed row each service; never clear in steady state.
        // A failed transaction is retried after 5 s, outside the state mutex.
        if (memcmp(rows.top, previous_.top, 16)) {
            if (!writeRow(0, rows.top)) { lost(ms); return; }
            memcpy(previous_.top, rows.top, 17);
        } else if (memcmp(rows.bottom, previous_.bottom, 16)) {
            if (!writeRow(1, rows.bottom)) { lost(ms); return; }
            memcpy(previous_.bottom, rows.bottom, 17);
        } else if (!probe(address_)) {
            lost(ms);
        }
    }
};
