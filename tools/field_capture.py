"""Record LAN readings from physical nodes; preserve NULL and failed requests as empty CSV cells."""
import argparse
import csv
import datetime as dt
import json
import os
import time
from pathlib import Path
from gateway.hub import node_request
from gateway.store import SENSOR,CONTROL,NAMES
FIELDS=["hostUtc","role","hostHttpMs","ok","firmwareVersion","bootId","seq","sent","acked","retries","received",
        "duplicates","sensorAgeMs","sensorOnline","samplePeriodMs","temperature","humidity","lightPercent",
        "motion","mode","lightOn","fanOn","ventOpen","alarmActive","error"]
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--config",type=Path,required=True);p.add_argument("--secrets",type=Path,required=True)
    p.add_argument("--seconds",type=int,default=240)
    p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    cfg=json.loads(a.config.read_text());secrets=json.loads(a.secrets.read_text())
    keys={SENSOR:secrets["SLG_SENSOR_KEY"],CONTROL:secrets["SLG_CONTROL_KEY"]}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("x",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,extrasaction="ignore");w.writeheader()
        start=time.monotonic()
        while time.monotonic()-start<a.seconds:
            cycle=time.monotonic()
            for n in NAMES:
                t=time.monotonic()
                try:row=dict(node_request(cfg["nodes"][n],keys[n]),ok=True)
                except (OSError,ValueError) as ex:row={"ok":False,"error":type(ex).__name__}
                row.update(hostUtc=dt.datetime.now(dt.timezone.utc).isoformat(),hostHttpMs=round((time.monotonic()-t)*1000,2))
                row.setdefault("role","sensor" if n==SENSOR else "controller")
                w.writerow(row)
            f.flush();time.sleep(max(0,1-time.monotonic()+cycle))
