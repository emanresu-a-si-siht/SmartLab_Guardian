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
