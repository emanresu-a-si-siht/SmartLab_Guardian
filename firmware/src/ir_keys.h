#pragma once
#include <stdint.h>

enum class IrAction : uint8_t { Auto, Manual, Security, Light, Fan, Vent, Ack, Count };
constexpr unsigned irKeyCount = unsigned(IrAction::Count);
struct IrKey {
    uint16_t protocol, address, command, used;
};
static_assert(sizeof(IrKey) == 8, "IR key storage layout");
inline bool sameIrKey(const IrKey &a, const IrKey &b) {
    return a.used == 1 && b.used == 1 && a.protocol == b.protocol &&
           a.address == b.address && a.command == b.command;
}
inline int findIrKey(const IrKey (&keys)[irKeyCount], const IrKey &key) {
    for (unsigned i = 0; i < irKeyCount; ++i)
        if (sameIrKey(keys[i], key)) return int(i);
    return -1;
}
inline const char *irActionName(unsigned i) {
    switch (IrAction(i)) {
        case IrAction::Auto: return "AUTO";
        case IrAction::Manual: return "MANUAL";
        case IrAction::Security: return "SECURITY";
        case IrAction::Light: return "LIGHT";
        case IrAction::Fan: return "FAN";
        case IrAction::Vent: return "VENT";
        case IrAction::Ack: return "ACK";
        default: return "UNKNOWN";
    }
}
