import argparse
import asyncio
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from gateway.sim.minihttp import serve,read_json,json_response
from .bench import Bench
from .bench_broker import Broker
from .cloud import run_cloud
from .hub import Hub
from .store import SENSOR,CONTROL,Store

HERE=Path(__file__).resolve().parent

def api(hub,bench,broker=None):
    files={"/":("index.html","text/html"),"/ui.js":("ui.js","text/javascript"),"/ui.css":("ui.css","text/css")}
    async def handler(method,target,headers,reader):
        # This unauthenticated console is deliberately bound to the PC loopback.
        host=headers.get("host","").split(":")[0]
        if host not in ("127.0.0.1","localhost"):
            return json_response(403,{"error":"loopback_only"})
        origin=headers.get("origin")
        if origin and urlsplit(origin).netloc!=headers.get("host"):
            return json_response(403,{"error":"origin"})
        if method=="GET" and target in files:
            name,mime=files[target]
            return 200,mime+"; charset=utf-8",(HERE/"web"/name).read_bytes()
        if method=="GET" and target=="/api/snapshot":
            return json_response(200,hub.snapshot())
        if method!="POST" or headers.get("content-type","").split(";")[0]!="application/json":
            return json_response(404,{"error":"route"})
        msg=await read_json(reader,headers)
        if target=="/api/rpc":
            result=await hub.command(msg.get("device"),msg.get("method"),msg.get("params"))
            return json_response(200 if result["ok"] else 409,result)
        if target=="/api/ack":
            ok=hub.store.ack(int(msg["id"]))
            return json_response(200 if ok else 404,{"ok":ok})
        if target=="/api/bench-rpc" and broker:
            try:
                reply=await broker.rpc(msg["device"],msg["method"],msg.get("params"))
            except (OSError,ValueError,TimeoutError) as exc:
                reply={"ok":False,"error":str(exc)}
            return json_response(200 if reply["ok"] else 409,reply)
        if target=="/api/scene" and bench:
            bench.choose(msg["scene"])
            return json_response(200,{"ok":True})
        return json_response(404,{"error":"route"})
    return handler

async def main(args):
    bench=None
    cloud=None
    broker=None
    cfg={}
    if args.demo:
        bench=Bench()
        urls=await bench.open()
        broker=Broker()
        cloud={"host":"127.0.0.1","port":await broker.open(),"tls":False,"token":"loopback-test"}
        keys={n:bench.key for n in urls}
    else:
        cfg=json.loads(args.config.read_text(encoding="utf8"))
        urls=cfg["nodes"]
        local=json.loads(args.secrets.read_text(encoding="utf8")) if args.secrets else {}
        keys={SENSOR:os.environ.get("SLG_SENSOR_KEY") or local["SLG_SENSOR_KEY"],
              CONTROL:os.environ.get("SLG_CONTROL_KEY") or local["SLG_CONTROL_KEY"]}
        if not args.local_only:
            cloud=dict(cfg["mqtt"],token=os.environ["SLG_GATEWAY_TOKEN"])
    db=args.db or Path("runtime")/("bench.sqlite" if bench else "lab.sqlite")
    db.parent.mkdir(parents=True,exist_ok=True)
    store=Store(db)
    model=json.loads(args.model.read_text(encoding="utf8"))
    hub=Hub(urls,keys,store,model,"bench" if bench else "hardware")
    server=await serve(api(hub,bench,broker),"127.0.0.1",args.port)
    jobs=[asyncio.create_task(hub.poll_loop(cfg.get("pollSeconds",1)))]
    if cloud:
        jobs.append(asyncio.create_task(run_cloud(hub,cloud,cfg.get("cloudPeriodSeconds",3))))
    print("SmartLab | http://127.0.0.1:%d | %s | %s"%(args.port,hub.mode,db),flush=True)
    try:
        await asyncio.gather(*jobs)
    finally:
        for j in jobs:
            j.cancel()
        await asyncio.gather(*jobs,return_exceptions=True)
        server.close(); await server.wait_closed()
        if bench:
            await bench.close()
        if broker:
            await broker.close()
        store.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--demo",action="store_true")
    g.add_argument("--config",type=Path)
    p.add_argument("--secrets",type=Path)
    p.add_argument("--local-only",action="store_true")
    p.add_argument("--port",default=8765,type=int)
    p.add_argument("--db",type=Path)
    p.add_argument("--model",type=Path,default=HERE/"model.json")
    try:
        asyncio.run(main(p.parse_args()))
    except KeyboardInterrupt:
        pass
