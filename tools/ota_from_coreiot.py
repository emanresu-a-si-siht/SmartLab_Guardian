"""Apply the controller's assigned CoreIOT firmware package through its LAN gateway."""
import argparse
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from gateway.sim.ota import sign,version_tuple
from gateway.hub import node_request
TITLE="SmartLab-PlatformIO-Control"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None
def rollout(cloud,node,secrets):
    if not cloud.startswith("https://") or not secrets["SLG_CONTROL_DEVICE_TOKEN"]:
        raise ValueError("HTTPS CoreIOT address and controller device token required")
    base=cloud.rstrip("/")+"/api/v1/"+urllib.parse.quote(secrets["SLG_CONTROL_DEVICE_TOKEN"],safe="")
    op=urllib.request.build_opener(NoRedirect())
    local=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def query(path,body=None,binary=False):
        raw=None if body is None else json.dumps(body).encode()
        req=urllib.request.Request(base+path,raw,{"Content-Type":"application/json"})
        with op.open(req,timeout=30) as r:
            return r.read(0x300001) if binary else r.read(16384)
    def report(state,**extra):
        query("/telemetry",dict(fw_state=state,**extra));print(state,flush=True)
    keys="fw_title,fw_version,fw_checksum,fw_checksum_algorithm,fw_size"
    m=json.loads(query("/attributes?sharedKeys="+keys))["shared"]
    current=node_request(node,secrets["SLG_CONTROL_KEY"])
    if current["role"]!="controller" or m.get("fw_title")!=TITLE or m.get("fw_checksum_algorithm","").upper()!="SHA256":
        raise ValueError("controller, firmware title or SHA256 policy mismatch")
    version=m["fw_version"]
    if version_tuple(version)<=version_tuple(current["firmwareVersion"]):
        raise ValueError("no newer package assigned")
    try:
        report("DOWNLOADING",current_fw_title=TITLE,current_fw_version=current["firmwareVersion"])
        image=query("/firmware?"+urllib.parse.urlencode({"title":TITLE,"version":version}),binary=True)
        digest=hashlib.sha256(image).hexdigest()
        if not 256<=len(image)<=0x300000 or ("fw_size" in m and int(m["fw_size"])!=len(image)):
            raise ValueError("package size")
        if digest!=m["fw_checksum"].lower() or image[0]!=0xe9 or image[12:14]!=b"\x09\x00":
            raise ValueError("wrong hash or ESP32-S3 image")
        if ("SLG-FW1|controller|"+version+"|END\0").encode() not in image:
            raise ValueError("wrong role or version")
        report("DOWNLOADED"); report("VERIFIED")
        headers={"Authorization":"Bearer "+secrets["SLG_CONTROL_KEY"],"X-Version":version,"X-SHA256":digest,
                 "X-Manifest":sign(secrets["SLG_OTA_KEY"],version,len(image),digest),"Content-Type":"application/octet-stream"}
        req=urllib.request.Request(node.rstrip("/")+"/api/ota",image,headers)
        report("UPDATING")
        with local.open(req,timeout=120) as r:
            if r.status!=202:
                raise ValueError("device did not accept the image")
        for _ in range(40):
            time.sleep(2)
            try:
                st=node_request(node,secrets["SLG_CONTROL_KEY"])
                if st["firmwareVersion"]==version and st["role"]=="controller":
                    report("UPDATED",current_fw_title=TITLE,current_fw_version=version)
                    return
            except (OSError,ValueError):
                pass
        raise ValueError("boot version verification timed out")
    except Exception as exc:
        try:
            report("FAILED",fw_error=type(exc).__name__)
        except OSError:
            pass
        raise
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--cloud",default="https://app.coreiot.io")
    p.add_argument("--node",required=True)
    p.add_argument("--secrets",type=Path,required=True)
    a=p.parse_args()
    values=json.loads(a.secrets.read_text(encoding="utf8"))
    values["SLG_CONTROL_DEVICE_TOKEN"]=os.environ["SLG_CONTROL_DEVICE_TOKEN"]
    try:
        rollout(a.cloud,a.node,values)
    except Exception as exc:
        # urllib errors can embed the access-token URL. Print only the class/status.
        print("OTA failed:",type(exc).__name__,getattr(exc,"code",""),str(exc) if type(exc) is ValueError else "")
        raise SystemExit(1)
