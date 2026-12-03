"""Board-independent state machine, shared by both test rigs and the real controller."""
import struct
try:
    from time import ticks_diff
except ImportError:
    def ticks_diff(now, past):
        return now - past

SAMPLE = "<2sIIhhBB"
ACK = "<2sII"
MISSING = -32768
TIMEOUT = 10000
HOLD = 12000

def pack_sample(boot, seq, temp, rh, light, motion):
    temp_raw = MISSING if temp is None else round(temp * 100)
    rh_raw = MISSING if rh is None else round(rh * 100)
    return struct.pack(SAMPLE, b"S1", boot, seq, temp_raw, rh_raw, light, int(motion))

def unpack_sample(raw):
    if len(raw) != struct.calcsize(SAMPLE):
        raise ValueError("length")
    magic, boot, seq, temp, rh, light, motion = struct.unpack(SAMPLE, raw)
    if magic != b"S1" or light > 100 or motion > 1:
        raise ValueError("frame")
    if not ((temp == rh == MISSING) or (-4000 <= temp <= 8500 and 0 <= rh <= 10000)):
        raise ValueError("measurement")
    return boot, seq, None if temp == MISSING else temp / 100, None if rh == MISSING else rh / 100, light, bool(motion)

def ack_for(boot, seq):
    return struct.pack(ACK, b"A1", boot, seq)

class Controller:
    def __init__(self):
        self.mode = "AUTO"
        self.boot = self.seq = self.last = self.last_motion = None
        self.temp = self.rh = self.light_pct = None
        self.motion = self.light = self.fan = self.vent = False
        self.alarm = self.acknowledged = self.service = False
        self.retired = []
        self.duplicates = self.accepted = 0

    def _off(self):
        self.light = self.fan = self.vent = False

    def receive(self, raw, now):
        boot, seq, temp, rh, light, motion = unpack_sample(raw)
        if boot in self.retired:
            return None
        if boot == self.boot:
            delta = (seq - self.seq) & 0xffffffff
            if delta == 0:
                self.duplicates += 1
                return ack_for(boot, seq)
            if delta >= 0x80000000:
                return None
        elif self.boot is not None:
            self.retired = (self.retired + [self.boot])[-4:]
            self.motion = False
            self.last_motion = None
        if self.mode == "SECURITY" and motion and not self.motion:
            self.alarm, self.acknowledged = True, False
        self.boot, self.seq, self.temp, self.rh = boot, seq, temp, rh
        self.last, self.light_pct, self.motion = now, light, motion
        self.accepted += 1
        if motion:
            self.last_motion = now
        elif self.alarm and self.acknowledged:
            self.alarm = self.acknowledged = False
        self.tick(now)
        return ack_for(boot, seq)

    def online(self, now):
        return self.last is not None and ticks_diff(now, self.last) < TIMEOUT

    def tick(self, now):
        fresh = self.online(now)
        if self.service or not fresh:
            self.last_motion = None
            self.motion = False
        if self.service or (self.mode != "MANUAL" and not fresh):
            self._off()
        elif self.mode == "AUTO":
            if self.temp is None or self.temp <= 28:
                self.fan = False
            elif self.temp >= 30:
                self.fan = True
            self.vent = self.fan
            recent = self.last_motion is not None and ticks_diff(now, self.last_motion) < HOLD
            if not recent or self.light_pct >= 40:
                self.light = False
            elif self.light_pct <= 30:
                self.light = True
        elif self.mode == "SECURITY":
            self._off()

    def command(self, method, value, now):
        self.tick(now)
        if self.service:
            raise ValueError("maintenance")
        if method == "getState":
            return self.state(now)
        if method == "setMode" and value in ("AUTO", "MANUAL", "SECURITY"):
            if value != self.mode:
                self.mode = value
                self._off()
                if value == "SECURITY" and self.online(now) and self.motion:
                    self.alarm, self.acknowledged = True, False
        elif method in ("setLight", "setFan", "setVent") and type(value) is bool:
            if self.mode != "MANUAL":
                raise ValueError("requires_MANUAL")
            if method == "setLight":
                self.light = value
            elif method == "setFan":
                self.fan = value
            else:
                self.vent = value
        elif method == "ackAlarm" and value is True:
            if self.alarm:
                self.acknowledged = True
                if not self.motion and self.online(now):
                    self.alarm = self.acknowledged = False
        else:
            raise ValueError("unsupported_method_or_params")
        self.tick(now)
        return self.state(now)

    def state(self, now):
        self.tick(now)
        fresh = self.online(now)
        return dict(mode=self.mode, lightOn=self.light, fanOn=self.fan, ventOpen=self.vent,
                    alarmActive=self.alarm, alarmAcknowledged=self.acknowledged,
                    sensorOnline=fresh, manualOfflineSupported=True, sensorAgeMs=None if self.last is None else ticks_diff(now, self.last),
                    temperature=self.temp if fresh else None, humidity=self.rh if fresh else None,
                    lightPercent=self.light_pct if fresh else None, motion=self.motion if fresh else None,
                    bootId=self.boot, seq=self.seq, received=self.accepted, duplicates=self.duplicates,
                    maintenance=self.service)
