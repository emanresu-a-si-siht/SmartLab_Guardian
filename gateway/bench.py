"""Two local HTTP endpoints and simulated radio. All measurements are synthetic."""
import asyncio
import math
import secrets
import time
from gateway.sim.logic import Controller,pack_sample
from gateway.sim.minihttp import serve
from gateway.sim.nodeweb import routes
from .store import SENSOR,CONTROL

SCENES=("normal","dark","warm","band","cool","intrusion","fault","loss")
def clock():
    return time.monotonic_ns()//1000000

class Bench:
    def __init__(self):
        self.c=Controller()
        self.boot=secrets.randbits(31)
        self.seq=0
        self.period=2000
        self.scene="normal"
        self.readings={}
        self.servers=[]
        self.force=asyncio.Event()
        self.task=None
        self.key=secrets.token_urlsafe(24)
        self.emit()
    def choose(self,scene):
        if scene not in SCENES:
            raise ValueError("scene")
        self.scene=scene
        self.force.set()
    def emit(self):
        if self.scene=="loss":
            return
        self.seq+=1
        temp,rh,light,motion={
            "normal":(25.8,64,65,False),"dark":(26.0,64,18,True),
            "warm":(32.5,63,42,False),"band":(29.3,53,50,False),
            "cool":(27.2,62,55,False),"intrusion":(26.4,62,19,True),
            "fault":(None,None,45,False)}[self.scene]
        wiggle=.23*math.sin(self.seq*.33)
        if temp is not None:
            temp,rh=round(temp+wiggle,2),round(rh+1.4*math.cos(self.seq*.29),2)
        raw=pack_sample(self.boot,self.seq,temp,rh,light,motion)
        self.c.receive(raw,clock())
        self.readings=dict(bootId=self.boot,seq=self.seq,temperature=temp,humidity=rh,
                           lightPercent=light,motion=motion,sent=self.seq,acked=self.seq,retries=0)
    def sensor(self):
        if self.scene=="loss":
            raise ValueError("bench_sensor_disconnected")
        return dict(self.readings,role="sensor",firmwareVersion="bench-1",samplePeriodMs=self.period)
    def control(self):
        return dict(self.c.state(clock()),role="controller",firmwareVersion="bench-1")
    def scommand(self,method,value):
        if self.scene=="loss":
            raise ValueError("bench_sensor_disconnected")
        if method=="getState":
            return self.sensor()
        if method!="setSamplePeriod" or type(value) is not int or not 2000<=value<=5000:
            raise ValueError("unsupported_method_or_params")
        self.period=value
        return self.sensor()
    def ccommand(self,method,value):
        self.c.command(method,value,clock())
        return self.control()
    async def loop(self):
        while True:
            try:
                await asyncio.wait_for(self.force.wait(),self.period/1000)
            except TimeoutError:
                pass
            self.force.clear()
            self.emit()
    async def open(self):
        urls={}
        for name,state,cmd in [(SENSOR,self.sensor,self.scommand),(CONTROL,self.control,self.ccommand)]:
            srv=await serve(routes(state,cmd,self.key),"127.0.0.1",0)
            self.servers.append(srv)
            urls[name]="http://127.0.0.1:"+str(srv.sockets[0].getsockname()[1])
        self.task=asyncio.create_task(self.loop())
        return urls
    async def close(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
        for s in self.servers:
            s.close()
            await s.wait_closed()
