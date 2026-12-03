#pragma once
#include <stdint.h>

inline void automaticOutputs(int16_t temperature, unsigned brightness, bool recentMotion, bool &fan,
                             bool &light, bool &vent) {
    if (temperature <= 2800)
        fan = false;
    else if (temperature >= 3000)
        fan = true;
    vent = fan;
    if (!recentMotion || brightness >= 40)
        light = false;
    else if (brightness <= 30)
        light = true;
}

// MANUAL commands are independent of sensor freshness. Maintenance always wins.
inline void applyOutputPolicy(bool manual, bool automatic, bool fresh, bool maintenance,
                              int16_t temperature, unsigned brightness, bool recentMotion,
                              bool &fan, bool &light, bool &vent) {
    if (maintenance || (!manual && (!fresh || !automatic)))
        fan = light = vent = false;
    else if (!manual && automatic)
        automaticOutputs(temperature, brightness, recentMotion, fan, light, vent);
}

// Packed 0xRRGGBB colors, as accepted by Adafruit_NeoPixel.
struct IndicatorColors {
    uint32_t room, onboard;
};

inline IndicatorColors indicatorColors(bool security, bool light, bool alarm,
                                       bool acknowledged, bool maintenance, uint64_t ms, bool fresh = true) {
    if (maintenance)
        return {0, 0};
    IndicatorColors colors = {light && !security ? 0x202020u : 0u, 0u};
    if (!alarm) {
        // A distinct link-fault indicator, never a fabricated intrusion.
        if (security && !fresh && (ms / 500u) % 2u == 0u)
            colors.onboard = 0x000060u;
        return colors;
    }

    // Shared clock phase: 500 ms on, 500 ms off, without blocking the loop.
    const bool visible = acknowledged || (ms / 500u) % 2u == 0u;
    if (visible) {
        colors.onboard = acknowledged ? 0x602000u : 0x600000u;
        if (security)
            colors.room = acknowledged ? 0x301000u : 0x300000u;
    }
    return colors;
}
