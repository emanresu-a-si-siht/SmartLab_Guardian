"""Recreate the labelled, synthetic data. No measurements from a real room."""
import csv
import random
from pathlib import Path
OUT=Path(__file__).resolve().parents[1]/"data"

def normal(r):
    centre = r.choice([(25.7,65),(28.9,52)])
    return round(r.gauss(centre[0],.65),2), round(r.gauss(centre[1],2.4),2)

def make():
    with (OUT/"synthetic_normal.csv").open("w",newline="") as f:
        w=csv.writer(f); w.writerow(["temperature","humidity"])
        r=random.Random(261)
        for _ in range(240):
            w.writerow(normal(r))
    with (OUT/"synthetic_holdout.csv").open("w",newline="") as f:
        w=csv.writer(f); w.writerow(["temperature","humidity","expectedAnomaly"])
        r=random.Random(5261)
        for _ in range(120):
            w.writerow([*normal(r),0])
        for i in range(60):
            t,h=r.choice([(34.0,65),(24.0,50),(28.0,70)])
            w.writerow([round(r.gauss(t,.9),2),round(r.gauss(h,2.8),2),1])
if __name__=="__main__":
    make()
