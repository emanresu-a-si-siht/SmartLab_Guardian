#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>

struct LcdRows {
    char top[17];
    char bottom[17];
};

inline void lcdPad(char (&row)[17]) {
    const size_t n = strlen(row);
    for (size_t i = n; i < 16; ++i)
        row[i] = ' ';
    row[16] = '\0';
}

inline LcdRows formatLcd(const char *mode, bool online, bool maintenance,
                         bool alarm, bool acknowledged, int16_t temperature,
                         int16_t humidity, unsigned brightness, bool light,
                         bool fan, bool vent, uint64_t ms) {
    LcdRows rows{};
    snprintf(rows.top, sizeof rows.top, "%s", mode);
    if (maintenance) {
        snprintf(rows.bottom, sizeof rows.bottom, "OTA / MAINT");
    } else if (alarm) {
        snprintf(rows.top, sizeof rows.top, "%s ALARM", mode);
        snprintf(rows.bottom, sizeof rows.bottom, "%s",
                 !online ? "SENSOR OFFLINE" :
                 acknowledged ? "ACK - WAIT PIR" : "INTRUDER ALERT!");
    } else if (!online) {
        if (strcmp(mode, "MANUAL") == 0) {
            snprintf(rows.top, sizeof rows.top, "MANUAL OFFLINE");
            snprintf(rows.bottom, sizeof rows.bottom, "LED:%u F:%u V:%u",
                     unsigned(light), unsigned(fan), unsigned(vent));
        } else {
            snprintf(rows.bottom, sizeof rows.bottom, "SENSOR OFFLINE");
        }
    } else if (strcmp(mode, "SECURITY") == 0) {
        snprintf(rows.bottom, sizeof rows.bottom, "ROOM SECURE");
    } else if (strcmp(mode, "AUTO") == 0 && (ms / 3000u) % 2u == 0u) {
        if (temperature == -32768 || humidity == -32768) {
            snprintf(rows.top, sizeof rows.top, "AUTO T:--");
            snprintf(rows.bottom, sizeof rows.bottom, "H:-- L:%u%%", brightness);
        } else {
            snprintf(rows.top, sizeof rows.top, "AUTO T:%.1fC", temperature / 100.0);
            snprintf(rows.bottom, sizeof rows.bottom, "H:%.0f%% L:%u%%",
                     humidity / 100.0, brightness);
        }
    } else {
        if (strcmp(mode, "AUTO") == 0)
            snprintf(rows.top, sizeof rows.top, "AUTO OUTPUTS");
        snprintf(rows.bottom, sizeof rows.bottom, "LED:%u F:%u V:%u",
                 unsigned(light), unsigned(fan), unsigned(vent));
    }
    lcdPad(rows.top);
    lcdPad(rows.bottom);
    return rows;
}
