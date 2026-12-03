"""Generate LAN/OTA credentials for a new lab installation, outside the repository."""
import argparse
import getpass
import json
import os
import re
import secrets
from pathlib import Path

def mac(value):
    if not re.fullmatch(r"([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}",value):
        raise argparse.ArgumentTypeError("expected six hexadecimal pairs separated by colons")
    return value.lower()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--ssid",required=True)
    p.add_argument("--sensor-mac",required=True,type=mac)
    p.add_argument("--controller-mac",required=True,type=mac)
    p.add_argument("--channel",type=int,choices=range(1,14),default=6)
    p.add_argument("--out",type=Path,default=Path("runtime/keys"))
    args=p.parse_args()
    if args.sensor_mac==args.controller_mac:
        raise SystemExit("two different STA MACs required")
    args.out.mkdir(mode=0o700,parents=True,exist_ok=True)
    paths=[args.out/n for n in ("sensor.json","controller.json","gateway-secrets.json")]
    if any(f.exists() for f in paths):
        raise SystemExit("choose a new --out folder or reuse the existing keys")
    base=Path(__file__).resolve().parents[1]
    example=json.loads((base/"firmware/board.example.json").read_text())
    password=getpass.getpass("Wi-Fi password: ")
    radio=secrets.token_hex(16); ota=secrets.token_hex(32)
    lan=[secrets.token_urlsafe(28) for _ in range(2)]
    for i,(role,peer) in enumerate((("sensor",args.controller_mac),("controller",args.sensor_mac))):
        obj=dict(example,role=role,peerMac=peer,ssid=args.ssid,wifiPassword=password,channel=args.channel,
                 lanKey=lan[i],radioKeyHex=radio,otaKey=ota if role=="controller" else secrets.token_hex(32))
        with paths[i].open("x",encoding="utf8") as f:
            os.chmod(paths[i],0o600); json.dump(obj,f,indent=2)
    with paths[2].open("x",encoding="utf8") as f:
        os.chmod(paths[2],0o600)
        json.dump(dict(SLG_SENSOR_KEY=lan[0],SLG_CONTROL_KEY=lan[1],SLG_OTA_KEY=ota),f,indent=2)
    print("Created three private files in",args.out)
