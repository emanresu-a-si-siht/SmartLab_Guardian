import asyncio
import logging
import json
import time
from .mqtt import Session
from .store import NAMES,SENSOR

BASE="v1/gateway/"
LOG=logging.getLogger("coreiot")

async def handle(hub,session,topic,obj):
    name=obj.get("device")
    if name not in NAMES:
        return
    data=obj.get("data",{})
    if topic==BASE+"rpc" and isinstance(data,dict) and "id" in data and "method" in data:
        rid=data["id"]
        if type(rid) not in (int,str):
            return
        ident=(name,rid)
        signature=json.dumps([data["method"],data.get("params")],sort_keys=True)
        now=time.monotonic()
        cached=hub.rpc_cache.get(ident)
        if cached and cached[0]>now and cached[1]==signature:
            result=cached[2]
        else:
            result=await hub.command(name,data["method"],data.get("params"))
            if len(hub.rpc_cache)>=128:
                hub.rpc_cache.pop(next(iter(hub.rpc_cache)))
            hub.rpc_cache[ident]=(now+60,signature,result)
        await session.publish(topic,{"device":name,"id":data["id"],"data":result})
    elif name==SENSOR and topic in (BASE+"attributes",BASE+"attributes/response"):
        # Older Gateway API replies use "value", newer servers return "shared".
        values=obj.get("shared",obj.get("values",obj.get("data",{})))
        period=values.get("samplePeriodMs") if isinstance(values,dict) else None
        if period is None and "value" in obj:
            period=obj["value"]
        if isinstance(period,dict):
            period=period.get("samplePeriodMs")
        if type(period) is int and 2000<=period<=5000:
            result=await hub.command(name,"setSamplePeriod",period)
            if result.get("ok"):
                await session.publish(BASE+"attributes",{name:{"appliedSamplePeriodMs":result["state"]["samplePeriodMs"]}})

async def sync_loop(hub,s,period):
    announced=set()
    last={}
    req=0
    while True:
        online=hub.live.copy()
        for name in sorted(announced-online):
            await s.publish(BASE+"disconnect",{"device":name})
            announced.remove(name); last.pop(name,None)
        for name in sorted(online-announced):
            await s.publish(BASE+"connect",{"device":name,"type":"SmartLab Sensor" if name==SENSOR else "SmartLab Controller"})
            announced.add(name)
            st=hub.states[name]
            await s.publish(BASE+"attributes",{name:{"firmwareVersion":st["firmwareVersion"],"role":st["role"]}})
            if name==SENSOR:
                req+=1
                await s.publish(BASE+"attributes/request",{"device":name,"id":req,"client":False,
                                "key":"samplePeriodMs","sharedKeys":"samplePeriodMs"})
        batch={}
        for name in sorted(announced & online):
            ts=hub.seen[name]
            if ts != last.get(name):
                values={k:v for k,v in hub.states[name].items() if v is not None}
                if name==SENSOR:
                    values["dhtValid"]=values.get("temperature") is not None
                batch[name]=[{"ts":ts,"values":values}]
                last[name]=ts
        if batch:
            await s.publish(BASE+"telemetry",batch)
            hub.cloud_count+=1
        await asyncio.sleep(period)

async def inbox_loop(hub,s):
    while True:
        topic,obj=await s.inbox.get()
        await handle(hub,s,topic,obj)

async def heartbeat(s):
    while True:
        await asyncio.sleep(12)
        await s.send(0xc0,b"")

async def run_cloud(hub,cfg,period=2):
    backoff=1
    while True:
        s=Session()
        workers=[]
        try:
            hub.cloud="connecting"
            await s.connect(cfg["host"],cfg["port"],cfg["token"],cfg.get("tls",True),cfg.get("ca"))
            await s.subscribe([BASE+"rpc",BASE+"attributes",BASE+"attributes/response"])
            hub.cloud="connected"
            backoff=1
            workers=[asyncio.create_task(f) for f in (sync_loop(hub,s,period),inbox_loop(hub,s),heartbeat(s))]
            done,_=await asyncio.wait([s.pump,*workers],return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (OSError,ValueError,asyncio.IncompleteReadError,asyncio.TimeoutError,asyncio.QueueFull) as exc:
            LOG.warning("MQTT disconnected (%s)",type(exc).__name__)
        finally:
            for w in workers:
                w.cancel()
            await asyncio.gather(*workers,return_exceptions=True)
            await s.close()
            hub.cloud="offline"
        await asyncio.sleep(backoff)
        backoff=min(30,backoff*2)
