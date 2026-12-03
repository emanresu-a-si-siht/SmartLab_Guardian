"""Extend an exported dashboard; keep the template's existing states, widgets and positions."""
import argparse
import copy
import json
import uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,"urn:smartlab:"+name))
def alias(name,device):
    key=uid("alias/"+device)
    return key,{"id":key,"alias":name,"filter":{"type":"entityName","entityType":"DEVICE",
                "entityNameFilter":device,"resolveMultiple":False}}
def key(name):
    return {"name":name,"type":"timeseries","label":name,"settings":{}}
def widget(kind,bundle,widget_type,title,alias_id,fields=()):
    ident=uid("widget/"+title)
    config={"title":title,"showTitle":True,"showLegend":True,"useDashboardTimewindow":True,
            "settings":{},"actions":{},"datasources":[]}
    if kind=="rpc":
        config["targetDevice"]={"type":"entity","entityAliasId":alias_id}
        config["targetDeviceAliasIds"]=[alias_id]
        config["targetDeviceAliasId"]=alias_id
    else:
        config["datasources"]=[{"type":"entity","entityAliasId":alias_id,"dataKeys":[key(k) for k in fields]}]
    return ident,{"id":ident,"typeFullFqn":"system."+bundle+"."+widget_type,"isSystemType":True,
                  "bundleAlias":bundle,"typeAlias":widget_type,"type":kind,"config":config,
                  "sizeX":12,"sizeY":5,"row":0,"col":0}
def add(layout,widgets,entry,row,col,width,height):
    ident,obj=entry
    widgets[ident]=dict(obj,sizeX=width,sizeY=height,row=row,col=col)
    layout["widgets"][ident]={"row":row,"col":col,"sizeX":width,"sizeY":height}
def compose(source):
    target=copy.deepcopy(source)
    for k in ("id","tenantId","customerId","assignedCustomers","externalId","version","createdTime"):
        target.pop(k,None)
    target["title"]="SmartLab Guardian"
    cfg=target["configuration"]; aliases=cfg.setdefault("entityAliases",{})
    sensor=alias("SmartLab / Sensor","SLG-Sensor")
    control=alias("SmartLab / Controller","SLG-Control")
    aliases.update([sensor,control])
    # The supplied baseline uses this alias. Other tenants keep their original bindings.
    for a in aliases.values():
        if a.get("alias")=="Room telemetry":
            a["filter"]=sensor[1]["filter"].copy()
    root=next((s for s in cfg["states"].values() if s.get("root")),next(iter(cfg["states"].values())))
    layout=root["layouts"]["main"]; widgets=cfg["widgets"]
    col_count=int(layout.get("gridSettings",{}).get("columns",24))
    col_count=max(2,col_count); half=col_count//2
    start=max((p.get("row",0)+p.get("sizeY",5) for p in layout["widgets"].values()),default=0)
    add(layout,widgets,widget("latest","cards","entities_table","Môi trường và AI",sensor[0],
                           ["temperature","humidity","lightPercent","motion","aiScore","aiAnomaly","samplePeriodMs"]),start,0,col_count,4)
    add(layout,widgets,widget("latest","cards","entities_table","Trạng thái thực thi",control[0],
                           ["mode","fanOn","lightOn","ventOpen","sensorOnline","alarmActive"]),start+4,0,half,5)
    add(layout,widgets,widget("rpc","control_widgets","rpc_debug_terminal","RPC điều khiển",control[0]),
        start+4,half,col_count-half,5)
    add(layout,widgets,widget("rpc","control_widgets","rpc_debug_terminal","RPC cảm biến",sensor[0]),
        start+9,0,col_count,5)
    return target
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("template",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args();data=compose(json.loads(args.template.read_text(encoding="utf-8-sig")))
    args.output.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
