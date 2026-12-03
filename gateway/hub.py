import asyncio
import json
import urllib.error
import urllib.request
from pathlib import Path
from .model import detect
from .store import SENSOR,CONTROL,NAMES,millis

def node_request(url,key,path="/api/state",data=None):
    headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"}
    raw=None if data is None else json.dumps(data).encode()
    req=urllib.request.Request(url.rstrip("/")+path,raw,headers)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req,timeout=2) as r:
            return json.loads(r.read(32768))
    except urllib.error.HTTPError as exc:
        try:
            reason=json.loads(exc.read(2048)).get("error","node_rejected")
        except ValueError:
            reason="node_rejected"
        raise ValueError(reason) from None

class Hub:
    def __init__(self,urls,keys,store,model,mode):
        self.urls,self.keys,self.store,self.model=urls,keys,store,model
        self.mode=mode
        self.states={}
        self.live=set()
        self.seen={}
        self.failed={n:0 for n in NAMES}
        self.locks={n:asyncio.Lock() for n in NAMES}
        self.cloud="disabled"
        self.last_rpc=None
        self.rpc_cache={}
        self.cloud_count=0
    def accept(self,name,state):
        expected="sensor" if name==SENSOR else "controller"
        if not isinstance(state,dict) or state.get("role")!=expected:
            raise ValueError("wrong_node_role")
        now=millis()
        if name==SENSOR:
            state.update(detect(state,self.model))
        self.store.ingest(name,state,now)
        self.states[name]=state
        self.seen[name]=now
        self.failed[name]=0
        self.live.add(name)
    async def poll(self,name):
        async with self.locks[name]:
            try:
                state=await asyncio.to_thread(node_request,self.urls[name],self.keys[name])
                self.accept(name,state)
            except (OSError,ValueError,KeyError,TypeError):
                self.failed[name]+=1
                if self.failed[name]>=3:
                    self.live.discard(name)
                    self.store.offline(name,millis())
    async def poll_loop(self,period):
        while True:
            await asyncio.gather(*(self.poll(n) for n in NAMES))
            await asyncio.sleep(period)
    async def command(self,name,method,params):
        if name not in NAMES or not isinstance(method,str):
            return {"ok":False,"error":"unknown_target"}
        async with self.locks[name]:
            try:
                result=await asyncio.to_thread(node_request,self.urls[name],self.keys[name],"/api/rpc",
                                               {"method":method,"params":params})
                if result.get("ok") is not True:
                    raise ValueError("node_rejected")
                self.accept(name,result["state"])
            except (OSError,ValueError,KeyError,TypeError) as exc:
                result={"ok":False,"error":str(exc)[:100]}
        self.last_rpc={"device":name,"method":method,"ok":result["ok"],"ts":millis()}
        return result
    def snapshot(self):
        return {"source":self.mode,"cloud":self.cloud,"cloudTransfers":self.cloud_count,
                "nodes":{n:{"online":n in self.live,"seen":self.seen.get(n),"state":self.states.get(n,{})} for n in NAMES},
                "events":self.store.events(),"history":self.store.history(),"lastRpc":self.last_rpc,
                "modelThreshold":round(self.model["threshold"],4)}
