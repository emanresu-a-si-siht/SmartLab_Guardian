"""Produce independently repeatable CPU/loopback evidence; never overwrites the delivered run by default."""
import argparse
import asyncio
import csv
import json
import math
import platform
import statistics
import tempfile
import time
from pathlib import Path
from gateway.sim.logic import Controller,pack_sample,ack_for
from gateway.bench import Bench
from gateway.bench_broker import Broker
from gateway.cloud import run_cloud
from gateway.hub import Hub
from gateway.model import detect
from gateway.store import Store,CONTROL,SENSOR,NAMES

ROOT=Path(__file__).resolve().parents[1]
async def until(pred):
    async def wait():
        while not pred():await asyncio.sleep(.01)
    await asyncio.wait_for(wait(),6)

async def measure(out):
    out.mkdir(exist_ok=True,parents=True)
    model=json.loads((ROOT/"gateway/model.json").read_text())
    confusion={"TP":0,"FP":0,"TN":0,"FN":0}
    with (ROOT/"data/synthetic_holdout.csv").open() as f:
        for row in csv.DictReader(f):
            truth=bool(int(row["expectedAnomaly"]))
            result=detect({k:float(row[k]) for k in ("temperature","humidity")},model)["aiAnomaly"]
            confusion[("T" if result==truth else "F")+("P" if result else "N")]+=1
    tp,fp,fn=(confusion[k] for k in ("TP","FP","FN"))
    ai=dict(confusion,precision=tp/(tp+fp),recall=tp/(tp+fn),F1=2*tp/(2*tp+fp+fn),
            threshold=model["threshold"],testRows=sum(confusion.values()))
    c=Controller();acked=0;frames=0
    with (out/"radio_logic.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["seq","transmissions","acceptedTotal","duplicatesTotal","ackObserved"])
        for seq in range(1,101):
            frame=pack_sample(23,seq,27,62,55,False)
            copies=1+(seq%10==0)
            for attempt in range(copies):
                ack=c.receive(frame,seq*2000+attempt*220);frames+=1
            observed=ack==ack_for(23,seq);acked+=observed;w.writerow([seq,copies,c.accepted,c.duplicates,int(observed)])
    with tempfile.TemporaryDirectory() as temp:
        store=Store(Path(temp)/"run.sqlite");bench=Bench();urls=await bench.open()
        hub=Hub(urls,{n:bench.key for n in NAMES},store,model,"bench")
        broker=Broker();port=await broker.open()
        jobs=[asyncio.create_task(hub.poll_loop(.15)),asyncio.create_task(run_cloud(hub,
              {"host":"127.0.0.1","port":port,"token":"loopback","tls":False},.2))]
        try:
            await until(lambda:hub.cloud_count>0)
            await broker.rpc(CONTROL,"setMode","MANUAL")
            lat=[]
            with (out/"rpc_loopback.csv").open("w",newline="") as f:
                w=csv.writer(f);w.writerow(["sample","requestId","method","requested","applied","roundtrip_ms"])
                for i in range(100):
                    value=bool(i%2);start=time.perf_counter_ns()
                    reply=await broker.rpc(CONTROL,"setFan",value)
                    ms=(time.perf_counter_ns()-start)/1e6
                    assert reply["ok"] and reply["state"]["fanOn"]==value
                    lat.append(ms);w.writerow([i+1,reply["requestId"],"setFan",value,reply["state"]["fanOn"],round(ms,4)])
            await broker.rpc(SENSOR,"setSamplePeriod",3000)
            await broker.emit("v1/gateway/attributes",{"device":SENSOR,"data":{"samplePeriodMs":4000}})
            await until(lambda:any(m.get(SENSOR,{}).get("appliedSamplePeriodMs")==4000 for t,m in broker.trace if t.endswith("/attributes")))
            with (out/"mqtt_contract.jsonl").open("w",encoding="utf8") as f:
                for topic,obj in broker.trace:
                    f.write(json.dumps({"fixture":"loopback","direction":"gateway_to_broker","topic":topic,"payload":obj},ensure_ascii=False)+"\n")
        finally:
            for job in jobs:job.cancel()
            await asyncio.gather(*jobs,return_exceptions=True)
            await bench.close();await broker.close();store.close()
    stats={"environment":platform.python_implementation()+" "+platform.python_version(),"scope":"host logic, synthetic observations, HTTP and MQTT loopback",
           "rpc":{"n":len(lat),"p50_ms":round(statistics.median(lat),4),"p95_ms":round(sorted(lat)[math.ceil(.95*len(lat))-1],4),"max_ms":round(max(lat),4)},
           "ai":ai,"radioLogic":{"unique":100,"transmissions":frames,"applicationAcks":acked,"duplicates":c.duplicates,"applied":c.accepted,"physicalRF":False}}
    (out/"metrics.json").write_text(json.dumps(stats,indent=2),encoding="utf8")
    print(json.dumps(stats,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,default=Path("runtime/evidence"))
    asyncio.run(measure(p.parse_args().out))
