"""A loopback-only Gateway API fixture, not a CoreIOT or ThingsBoard instance."""
import asyncio
import contextlib
import json
import struct

async def read_frame(r):
    header=(await r.readexactly(1))[0]
    size=0; weight=1
    for _ in range(4):
        n=(await r.readexactly(1))[0]
        size+=(n&127)*weight
        if n<128:
            break
        weight*=128
    else:
        raise ValueError("bad length")
    if size>262144:
        raise ValueError("oversize")
    return header,await r.readexactly(size)

def wire(header,payload):
    size=len(payload); length=bytearray()
    while size>=128:
        length.append(128+size%128); size//=128
    length.append(size)
    return bytes([header])+length+payload

class Broker:
    def __init__(self):
        self.writer=None; self.server=None; self.next_id=50
        self.trace=[]; self.connected=set(); self.replies={}; self.subscriptions=set()
        self.session_count=0
    async def open(self):
        self.server=await asyncio.start_server(self.client,"127.0.0.1",0)
        return self.server.sockets[0].getsockname()[1]
    async def emit(self,topic,obj):
        if not self.writer or topic not in self.subscriptions:
            raise OSError("no_subscriber")
        topic_bytes=topic.encode()
        body=struct.pack("!H",len(topic_bytes))+topic_bytes+json.dumps(obj).encode()
        self.writer.write(wire(0x30,body))
        await self.writer.drain()
    async def rpc(self,name,method,params):
        if name not in self.connected:
            raise ValueError("device_not_registered")
        self.next_id+=1
        rid=self.next_id
        future=asyncio.get_running_loop().create_future()
        self.replies[(name,rid)]=future
        try:
            await self.emit("v1/gateway/rpc",{"device":name,"data":{"id":rid,"method":method,"params":params}})
            answer=await asyncio.wait_for(future,5)
            return dict(answer,requestId=rid)
        finally:
            self.replies.pop((name,rid),None)
    async def client(self,reader,w):
        self.writer=w; self.connected=set(); self.subscriptions=set()
        try:
            while True:
                head,data=await read_frame(reader)
                kind=head>>4
                if kind==1:
                    if data[:7]!=b"\x00\x04MQTT\x04":
                        return
                    self.session_count+=1
                    w.write(wire(0x20,b"\x00\x00"))
                elif kind==8:
                    pos=2; codes=[]
                    while pos<len(data):
                        n=int.from_bytes(data[pos:pos+2],"big");pos+=2
                        self.subscriptions.add(data[pos:pos+n].decode());pos+=n
                        codes.append(data[pos]);pos+=1
                    w.write(wire(0x90,data[:2]+bytes(codes)))
                elif kind==3:
                    n=int.from_bytes(data[:2],"big")
                    topic=data[2:2+n].decode();rest=data[2+n:]
                    if head&6:
                        w.write(wire(0x40,rest[:2]));rest=rest[2:]
                    obj=json.loads(rest)
                    self.trace.append((topic,obj))
                    self.trace=self.trace[-500:]
                    if topic.endswith("/connect"):
                        self.connected.add(obj["device"])
                    elif topic.endswith("/disconnect"):
                        self.connected.discard(obj["device"])
                    elif topic.endswith("/rpc") and "id" in obj:
                        fut=self.replies.get((obj["device"],obj["id"]))
                        if fut and not fut.done():
                            fut.set_result(obj["data"])
                    elif topic.endswith("/attributes/request"):
                        await self.emit("v1/gateway/attributes/response",{"device":obj["device"],"id":obj["id"],"shared":{}})
                elif kind==12:
                    w.write(wire(0xd0,b""))
                elif kind==14:
                    break
                await w.drain()
        except (OSError,ValueError,asyncio.IncompleteReadError):
            pass
        finally:
            if self.writer is w:
                self.writer=None
            w.close()
            with contextlib.suppress(OSError):
                await w.wait_closed()
    async def close(self):
        if self.writer:
            self.writer.close()
        if self.server:
            self.server.close()
            await self.server.wait_closed()
