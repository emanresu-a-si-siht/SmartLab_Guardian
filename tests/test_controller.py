import asyncio
import hashlib
import hmac
import json
import struct
import unittest
from pathlib import Path
from gateway.sim.logic import Controller,pack_sample,unpack_sample,ack_for
from gateway.sim.ota import sign,validate,write_app
from gateway.sim.dht20 import measure,crc8

ROOT=Path(__file__).resolve().parents[1]
def frame(seq=1,t=25,rh=60,light=50,motion=False,boot=21):
    return pack_sample(boot,seq,t,rh,light,motion)

class LogicTests(unittest.TestCase):
    def setUp(self):
        self.c=Controller()
    def test_safe_boot(self):
        st=self.c.state(0)
        self.assertFalse(st["sensorOnline"] or st["fanOn"] or st["lightOn"] or st["ventOpen"])
    def test_hysteresis(self):
        actual=[]
        for i,t in enumerate([28,29,30,29,28,29]):
            self.c.receive(frame(i,t),i*100)
            actual.append((self.c.fan,self.c.vent))
        self.assertEqual(actual,[(bool(x),bool(x)) for x in [0,0,1,1,0,0]])
    def test_light_hold_and_thresholds(self):
        for seq,(now,light,motion,on) in enumerate([(0,20,False,False),(1000,20,True,True),(4500,35,False,True),
                (9000,40,False,False),(10000,25,False,True),(13000,25,False,False)]):
            self.c.receive(frame(seq,light=light,motion=motion),now)
            self.assertEqual(self.c.light,on)
    def test_timeout_at_exact_boundary_and_recovery(self):
        self.c.receive(frame(1,31),400)
        self.assertTrue(self.c.state(10399)["fanOn"])
        self.assertIsNone(self.c.state(10400)["temperature"])
        self.assertFalse(self.c.fan or self.c.vent)
        self.c.receive(frame(2,31),10401)
        self.assertTrue(self.c.online(10401) and self.c.fan)
    def test_invalid_dht_preserves_light(self):
        self.c.receive(frame(t=None,rh=None,light=10,motion=True),500)
        self.assertTrue(self.c.light and self.c.online(500))
        self.assertFalse(self.c.fan);self.assertIsNone(self.c.temp)
    def test_manual_validates_type_and_mode(self):
        self.c.receive(frame(),0)
        with self.assertRaises(ValueError):self.c.command("setFan",True,0)
        self.c.command("setMode","MANUAL",0)
        with self.assertRaises(ValueError):self.c.command("setFan",1,0)
        self.assertTrue(self.c.command("setFan",True,0)["fanOn"])
        self.assertFalse(self.c.state(10000)["sensorOnline"])
        self.assertTrue(self.c.state(10000)["fanOn"])
        self.assertFalse(self.c.command("setFan",False,10000)["fanOn"])

    def test_manual_offline_cold_start_and_recovery(self):
        self.c.command("setMode","MANUAL",0)
        for method, key in (("setFan","fanOn"),("setLight","lightOn"),("setVent","ventOpen")):
            st=self.c.command(method,True,1)
            self.assertTrue(st[key] and st["manualOfflineSupported"])
            self.assertFalse(st["sensorOnline"])
            self.assertIsNone(st["temperature"])
        self.c.receive(frame(1,25),2)
        self.assertTrue(self.c.fan and self.c.light and self.c.vent)
        self.c.command("setMode","AUTO",10002)
        self.assertFalse(self.c.fan or self.c.light or self.c.vent)
        with self.assertRaisesRegex(ValueError,"requires_MANUAL"):
            self.c.command("setVent",True,10002)
        self.c.command("setMode","MANUAL",10003)
        self.assertTrue(self.c.command("setVent",True,10003)["ventOpen"])
        self.c.command("setMode","SECURITY",10004)
        self.assertFalse(self.c.fan or self.c.light or self.c.vent or self.c.alarm)
        with self.assertRaisesRegex(ValueError,"requires_MANUAL"):
            self.c.command("setLight",True,10004)

    def test_offline_alarm_and_maintenance_priority(self):
        self.c.command("setMode","SECURITY",0)
        self.c.receive(frame(1,motion=True),1)
        st=self.c.command("ackAlarm",True,10001)
        self.assertTrue(st["alarmActive"] and st["alarmAcknowledged"])
        self.assertFalse(st["sensorOnline"])
        self.c.receive(frame(2,motion=False),10002)
        self.assertFalse(self.c.alarm)
        self.c.command("setMode","MANUAL",20002)
        self.c.command("setLight",True,20002)
        self.c.service=True
        self.assertFalse(self.c.state(20003)["lightOn"])
        with self.assertRaisesRegex(ValueError,"maintenance"):
            self.c.command("setLight",True,20003)
    def test_alarm_ack_and_repeat(self):
        self.c.command("setMode","SECURITY",0)
        self.c.receive(frame(1,motion=True),100)
        self.assertTrue(self.c.alarm)
        self.c.command("ackAlarm",True,101)
        self.assertTrue(self.c.alarm and self.c.acknowledged)
        self.c.receive(frame(2,motion=False),200)
        self.assertFalse(self.c.alarm)
        self.c.receive(frame(3,motion=True),300)
        self.assertTrue(self.c.alarm and not self.c.acknowledged)
    def test_unacked_alarm_remains_after_motion_ends(self):
        self.c.command("setMode","SECURITY",0)
        self.c.receive(frame(1,motion=True),0);self.c.receive(frame(2),2)
        self.assertTrue(self.c.alarm)
        self.assertFalse(self.c.command("ackAlarm",True,3)["alarmActive"])
    def test_sequence_wrap_reboot_retired_boot(self):
        for i in (0xfffffffe,0xffffffff,0):
            self.assertEqual(self.c.receive(frame(i),11),ack_for(21,i))
        self.assertIsNone(self.c.receive(frame(0xfffffffe),12))
        self.c.receive(frame(0,boot=22),20)
        self.assertIsNone(self.c.receive(frame(4,boot=21),22))
    def test_duplicate_does_not_refresh_or_reapply(self):
        self.c.receive(frame(),0);self.assertEqual(self.c.receive(frame(),9999),ack_for(21,1))
        self.assertFalse(self.c.state(10000)["sensorOnline"])
        self.assertEqual((self.c.duplicates,self.c.accepted),(1,1))
    def test_bad_frames(self):
        for raw in [b"short",b"ZZ"+frame()[2:],frame(light=101),frame(t=90)]:
            with self.assertRaises(ValueError):self.c.receive(raw,0)
        self.assertIsNone(self.c.last)
    def test_service_locks_outputs(self):
        self.c.receive(frame(1,33),0);self.c.service=True
        self.assertFalse(self.c.state(1)["fanOn"])
        with self.assertRaises(ValueError):self.c.command("setMode","MANUAL",1)
    def test_100_unique_sequences_with_10_lost_acks(self):
        for i in range(1,101):
            self.assertEqual(self.c.receive(frame(i),i*50),ack_for(21,i))
            if i%10==0:self.assertEqual(self.c.receive(frame(i),i*50+1),ack_for(21,i))
        self.assertEqual((self.c.accepted,self.c.duplicates),(100,10))

class SensorTests(unittest.IsolatedAsyncioTestCase):
    async def test_dht20_decode_and_bad_crc(self):
        class Bus:
            def writeto(self,address,b):
                assert address==0x38 and b==b"\xac\x33\x00"
            def readfrom(self,address,n):
                return self.raw
        b=Bus(); payload=bytes.fromhex("188000060000") # 50% RH, 25°C
        b.raw=payload+bytes([crc8(payload)])
        self.assertEqual(await measure(b),(25.0,50.0))
        b.raw=payload+bytes([crc8(payload)^1])
        self.assertEqual(await measure(b),(None,None))

class MemSlot:
    def __init__(self):
        self.blocks=[];self.selected=False
    def writeblocks(self,i,data):
        assert i==len(self.blocks) and len(data)==4096
        self.blocks.append(data)
    def set_boot(self):
        self.selected=True

class OTATests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.image=bytearray((i%251 for i in range(5390)))
        self.image[0]=0xe9;self.image[12:14]=b"\x09\x00"
        self.digest=hashlib.sha256(self.image).hexdigest();self.secret="x"*32
        self.headers={"x-version":"1.1.0","x-sha256":self.digest,"content-length":str(len(self.image)),
                      "x-manifest":sign(self.secret,"1.1.0",len(self.image),self.digest)}
    def reader(self,img):
        r=asyncio.StreamReader();r.feed_data(img);r.feed_eof();return r
    def test_manifest_matches_standard_library(self):
        msg=f"SmartLab-PlatformIO-Control|1.1.0|{len(self.image)}|{self.digest}".encode()
        self.assertEqual(hmac.digest(self.secret.encode(),msg,"sha256").hex(),self.headers["x-manifest"])
        self.assertEqual(validate(self.headers,"1.0.0",self.secret,0x300000),(len(self.image),self.digest))
    def test_signature_version_and_size_rejections(self):
        for headers,current,cap in [(dict(self.headers,**{"x-manifest":"0"*64}),"1.0.0",9999),
                                       (self.headers,"1.1.0",9999),(self.headers,"1.0.0",100)]:
            with self.assertRaises(ValueError):validate(headers,current,self.secret,cap)
    async def test_ota_selects_only_verified_complete_image(self):
        s=MemSlot();await write_app(self.reader(self.image),s,len(self.image),self.digest)
        self.assertTrue(s.selected);self.assertEqual(b"".join(s.blocks)[:len(self.image)],self.image)
    async def test_corrupt_truncated_and_wrong_chip_never_select(self):
        for data,digest in [(self.image,"0"*64),(self.image[:-20],self.digest),(b"x"*len(self.image),self.digest)]:
            s=MemSlot()
            with self.assertRaises((ValueError,asyncio.IncompleteReadError)):
                await write_app(self.reader(data),s,len(self.image),digest)
            self.assertFalse(s.selected)
    def test_platformio_partition_layout(self):
        from csv import reader
        rows = reader((ROOT/"firmware/partitions.csv").read_text().splitlines())
        slots = {r[0]: (int(r[3], 0), int(r[4], 0)) for r in rows if r and not r[0].startswith("#")}
        self.assertEqual(slots["ota_0"], (0x10000, 0x300000))
        self.assertEqual(slots["ota_1"], (0x310000, 0x300000))
        self.assertEqual(slots["nvs"], (0x9000, 0x4000))
