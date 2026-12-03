import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from gateway.sim.minihttp import serve
from gateway.app import api
from gateway.bench import Bench
from gateway.bench_broker import Broker
from gateway.cloud import run_cloud
from gateway.hub import Hub,node_request
from gateway.model import detect
from gateway.store import SENSOR,CONTROL,NAMES,Store
from tools.compose_dashboard import compose
ROOT=Path(__file__).resolve().parents[1]

class Integration(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Path(self.tmp.name)/"test.sqlite"
        self.store=Store(self.db);self.bench=Bench();urls=await self.bench.open()
        self.model=json.loads((ROOT/"gateway/model.json").read_text())
        self.hub=Hub(urls,{n:self.bench.key for n in NAMES},self.store,self.model,"bench")
        self.broker=Broker();port=await self.broker.open()
        self.jobs=[asyncio.create_task(self.hub.poll_loop(.08)),
                   asyncio.create_task(run_cloud(self.hub,{"host":"127.0.0.1","port":port,"tls":False,"token":"fixture"},.09))]
        self.web=await serve(api(self.hub,self.bench,self.broker),"127.0.0.1",0)
        self.url="http://127.0.0.1:"+str(self.web.sockets[0].getsockname()[1])
        await self.until(lambda: all(self.latest_telemetry(name) for name in NAMES))
    def latest_telemetry(self, device):
        for topic, payload in reversed(self.broker.trace):
            if topic == "v1/gateway/telemetry" and device in payload:
                return payload[device][-1]["values"]
        return {}
    async def until(self,pred,secs=5):
        async def wait():
            while not pred():
                await asyncio.sleep(.025)
        await asyncio.wait_for(wait(),secs)
    async def asyncTearDown(self):
        for j in self.jobs:j.cancel()
        await asyncio.gather(*self.jobs,return_exceptions=True)
        self.web.close();await self.web.wait_closed()
        await self.bench.close();await self.broker.close();self.store.close();self.tmp.cleanup()
    async def test_gateway_presence_and_telemetry_for_both_children(self):
        self.assertEqual(self.broker.connected,set(NAMES))
        self.assertIn("aiScore", self.latest_telemetry(SENSOR))
        self.assertIn("mode", self.latest_telemetry(CONTROL))
        self.assertTrue(self.latest_telemetry(SENSOR)["dhtValid"])
    async def test_two_device_rpc_applied_and_rejected(self):
        sensor_reply = await self.broker.rpc(SENSOR, "setSamplePeriod", 4000)
        self.assertEqual(sensor_reply["state"]["samplePeriodMs"], 4000)
        self.assertEqual(self.bench.sensor()["samplePeriodMs"], 4000)
        self.assertFalse((await self.broker.rpc(CONTROL, "setFan", True))["ok"])
        mode_reply = await self.broker.rpc(CONTROL, "setMode", "MANUAL")
        self.assertEqual(mode_reply["state"]["mode"], "MANUAL")
        fan_reply = await self.broker.rpc(CONTROL, "setFan", True)
        self.assertTrue(fan_reply["state"]["fanOn"])
        self.assertTrue(self.bench.control()["fanOn"])

        await self.until(lambda: self.latest_telemetry(SENSOR).get("samplePeriodMs") == 4000
                         and self.latest_telemetry(CONTROL).get("fanOn") is True)
        self.assertEqual(self.latest_telemetry(SENSOR)["role"], "sensor")
        self.assertEqual(self.latest_telemetry(CONTROL)["mode"], "MANUAL")
    async def test_manual_offline_local_and_cloud_rpc(self):
        from gateway.bench import clock
        self.bench.choose("loss")
        self.bench.c.last=clock()-10000
        await self.until(lambda: self.hub.states.get(CONTROL,{}).get("sensorOnline") is False)
        self.assertTrue(self.hub.states[CONTROL]["manualOfflineSupported"])
        self.assertFalse((await self.hub.command(CONTROL,"setLight",True))["ok"])
        self.assertTrue((await self.hub.command(CONTROL,"setMode","MANUAL"))["ok"])
        request=lambda msg:asyncio.to_thread(node_request,self.url,"","/api/rpc",msg)
        st=(await request({"device":CONTROL,"method":"setLight","params":True}))["state"]
        self.assertTrue(st["lightOn"])
        self.assertFalse(st["sensorOnline"])
        self.assertTrue((await self.broker.rpc(CONTROL,"setVent",True))["state"]["ventOpen"])
        self.assertTrue((await self.broker.rpc(CONTROL,"setFan",True))["state"]["fanOn"])
        await self.until(lambda:self.latest_telemetry(CONTROL).get("ventOpen") is True
                         and self.latest_telemetry(CONTROL).get("sensorOnline") is False)
        self.assertTrue((await self.hub.command(CONTROL,"setMode","SECURITY"))["ok"])
        self.assertFalse(self.bench.c.light or self.bench.c.fan or self.bench.c.vent)
        self.assertFalse((await self.broker.rpc(CONTROL,"setVent",True))["ok"])
        self.assertFalse(self.bench.c.alarm)
        self.bench.choose("normal")
        await self.until(lambda:self.hub.states[CONTROL]["sensorOnline"] is True)
    async def test_desired_attribute_acknowledged(self):
        await self.broker.emit("v1/gateway/attributes",{"device":SENSOR,"data":{"samplePeriodMs":3000}})
        await self.until(lambda:any(v.get(SENSOR,{}).get("appliedSamplePeriodMs")==3000 for t,v in self.broker.trace if t.endswith("/attributes")))
        self.assertEqual(self.bench.period,3000)
    async def test_disconnect_reannounce_and_reconnect(self):
        self.bench.choose("loss")
        await self.until(lambda:SENSOR not in self.broker.connected)
        self.bench.choose("normal");await self.until(lambda:SENSOR in self.broker.connected)
        self.broker.writer.close()
        await self.until(lambda:self.broker.session_count>=2 and self.broker.connected==set(NAMES),7)
    async def test_store_persistence_ack_and_no_duplicates(self):
        self.bench.choose("warm")
        await self.until(lambda:any(e["kind"]=="HIGH_TEMP" for e in self.store.events()))
        await asyncio.sleep(.3)
        self.bench.choose("cool")
        await self.until(lambda:any(e["kind"]=="HIGH_TEMP" and e["closed"] for e in self.store.events()))
        ev=[e for e in self.store.events() if e["kind"]=="HIGH_TEMP"]
        self.assertEqual(len(ev),1);self.assertTrue(self.store.ack(ev[0]["id"]))
        reopened=Store(self.db)
        self.assertIsNotNone(next(e["acknowledged"] for e in reopened.events() if e["kind"]=="HIGH_TEMP"));reopened.close()
    async def test_http_dashboard_and_device_auth(self):
        request=lambda u,k,path,msg=None:asyncio.to_thread(node_request,u,k,path,msg)
        snap=await request(self.url,"","/api/snapshot")
        self.assertEqual(snap["source"],"bench")
        resp=await request(self.url,"","/api/rpc",{"device":CONTROL,"method":"setMode","params":"MANUAL"})
        self.assertEqual(resp["state"]["mode"],"MANUAL")
        with self.assertRaises(ValueError):
            await request(self.hub.urls[CONTROL],"wrong","/api/rpc",{"method":"setFan","params":True})
    async def test_repeated_cloud_request_preserves_first_outcome(self):
        self.assertTrue((await self.broker.rpc(CONTROL,"setMode","MANUAL"))["ok"])
        req={"device":CONTROL,"data":{"id":900,"method":"setFan","params":True}}
        await self.broker.emit("v1/gateway/rpc",req)
        await self.until(lambda:any(m.get("id")==900 for t,m in self.broker.trace))
        await self.hub.command(CONTROL,"setFan",False)
        await self.broker.emit("v1/gateway/rpc",req)
        await self.until(lambda:sum(m.get("id")==900 for t,m in self.broker.trace)==2)
        self.assertFalse(self.bench.c.fan)

    async def test_served_pages_and_assets(self):
        import urllib.request
        op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def get(url):
            with op.open(url,timeout=2) as r:
                return r.read().decode()
        self.assertIn("Điều khiển tại bo",await asyncio.to_thread(get,self.hub.urls[CONTROL]+"/"))
        self.assertIn('id="events"',await asyncio.to_thread(get,self.url+"/"))
        self.assertIn('api/snapshot',await asyncio.to_thread(get,self.url+"/ui.js"))
        self.assertIn('.panel',await asyncio.to_thread(get,self.url+"/ui.css"))

    async def test_missing_dht_not_sent_as_zero(self):
        self.bench.choose("fault")
        await self.until(lambda:any(any(x["values"].get("dhtValid") is False and "temperature" not in x["values"]
                    and "aiAnomaly" not in x["values"] for x in v.get(SENSOR,[])) for t,v in self.broker.trace if t.endswith("telemetry")))

class AssetTests(unittest.TestCase):
    def test_template_compiles_and_references_resolve(self):
        baseline=json.loads((ROOT/"coreiot/room.template.json").read_text(encoding="utf8"))
        cfg=compose(baseline)
        self.assertEqual(cfg,json.loads((ROOT/"coreiot/SmartLab.dashboard.json").read_text(encoding="utf8")))
        c=cfg["configuration"]
        self.assertEqual(set(c["widgets"]),set(c["states"]["default"]["layouts"]["main"]["widgets"]))
        terminals = {}
        for w in c["widgets"].values():
            for d in w["config"].get("datasources",[]):self.assertIn(d["entityAliasId"],c["entityAliases"])
            for k in w["config"].get("targetDeviceAliasIds",[]):self.assertIn(k,c["entityAliases"])
            if w["type"] == "rpc":
                config = w["config"]
                alias = c["entityAliases"][config["targetDevice"]["entityAliasId"]]
                terminals[config["title"]] = alias["filter"]["entityNameFilter"]
        self.assertEqual(terminals, {"RPC cảm biến": SENSOR, "RPC điều khiển": CONTROL})
    def test_rulechain_indices_and_alarm_pairs(self):
        c=json.loads((ROOT/"coreiot/SmartLab.rulechain.json").read_text(encoding="utf8"))["metadata"]
        for edge in c["connections"]:
            self.assertLess(max(edge["fromIndex"],edge["toIndex"]),len(c["nodes"]))
        types=[n["configuration"]["alarmType"] for n in c["nodes"] if "alarmType" in n["configuration"]]
        self.assertEqual(sorted(types),sorted(["SLG_HIGH_TEMP","SLG_INTRUSION","SLG_RF_OFFLINE"]*2))
    def test_ai_missing_and_two_regimes(self):
        m=json.loads((ROOT/"gateway/model.json").read_text())
        self.assertEqual(detect({"temperature":None,"humidity":66},m),{})
        self.assertFalse(detect({"temperature":25.7,"humidity":65},m)["aiAnomaly"])
        self.assertTrue(detect({"temperature":34,"humidity":65},m)["aiAnomaly"])
