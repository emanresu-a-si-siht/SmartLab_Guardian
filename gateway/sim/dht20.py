import asyncio
try:
    from asyncio import sleep_ms
except ImportError:
    async def sleep_ms(ms):
        await asyncio.sleep(ms / 1000)
def crc8(data):
    value = 255
    for b in data:
        value ^= b
        for _ in range(8):
            value = ((value << 1) ^ (0x31 if value & 128 else 0)) & 255
    return value

async def measure(bus):
    try:
        bus.writeto(0x38, b"\xac\x33\x00")
        await sleep_ms(85)
        b = bus.readfrom(0x38, 7)
        if b[0] & 128 or (b[0] & 0x18) != 0x18 or crc8(b[:6]) != b[6]:
            return None, None
        rh = ((b[1]<<12) | (b[2]<<4) | (b[3]>>4)) * 100 / 1048576
        temp = (((b[3]&15)<<16) | (b[4]<<8) | b[5]) * 200 / 1048576 - 50
        if -40 <= temp <= 85:
            return round(temp, 2), round(rh, 2)
    except OSError:
        pass
    return None, None

async def calibrate_dht(bus):
    # Power-up recovery sequence for an uninitialised DHT20 (datasheet, §7.4).
    try:
        await sleep_ms(120)
        if bus.readfrom(0x38, 1)[0] & 0x18 == 0x18:
            return
        for reg in (0x1b, 0x1c, 0x1e):
            bus.writeto(0x38, bytes((reg,0,0)))
            await sleep_ms(6)
            b = bus.readfrom(0x38, 3)
            bus.writeto(0x38, bytes((reg | 0xb0, b[1], b[2])))
            await sleep_ms(12)
    except OSError:
        pass

