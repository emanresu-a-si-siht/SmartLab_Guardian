"""Train from a CSV of *normal* temperature/humidity pairs, ordered in acquisition time."""
import argparse
import csv
import json
from pathlib import Path
from gateway.model import train

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("csv",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--source",required=True)
    args=p.parse_args()
    with args.csv.open(encoding="utf-8-sig",newline="") as f:
        rows=[(float(r["temperature"]),float(r["humidity"])) for r in csv.DictReader(f)]
    if any(not (-40<=t<=85 and 0<=h<=100) for t,h in rows):
        raise SystemExit("out-of-range input")
    model=train(rows,args.source)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(model,indent=2),encoding="utf-8")
    print("training",model["trainingRows"],"calibration",model["calibrationRows"],"threshold",model["threshold"])
