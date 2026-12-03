"""MQTT 3.1.1 client for a single, bounded Gateway API session (QoS 1)."""
import asyncio
import json
import ssl
import struct
import time
import uuid

def field(value):
    raw=value.encode()
    return struct.pack("!H",len(raw))+raw

def packet(head, body):
    length=len(body)
    encoded=bytearray()
    while True:
        part=length % 128
        length//=128
        encoded.append(part | (128 if length else 0))
        if not length:
            return bytes([head])+encoded+body

async def read_packet(reader):
    first=(await reader.readexactly(1))[0]
    length=0
    for shift in (0,7,14,21):
        n=(await reader.readexactly(1))[0]
        length |= (n&127)<<shift
        if not n&128:
            if length>262144:
                raise ValueError("MQTT packet limit")
            return first,await reader.readexactly(length)
    raise ValueError("MQTT length")

class Session:
    def __init__(self):
        self.reader=self.writer=None
        self.mid=0
        self.pending={}
        self.inbox=asyncio.Queue(64)
        self.pump=None
    async def connect(self, host, port, token, tls=True, ca=None):
        ctx=ssl.create_default_context(cafile=ca) if tls else None
        async with asyncio.timeout(8):
            self.reader,self.writer=await asyncio.open_connection(host,port,ssl=ctx)
        body=field("MQTT")+bytes((4,0x82))+struct.pack("!H",30)+field("slg-"+uuid.uuid4().hex[:15])+field(token)
        await self.send(0x10,body)
        async with asyncio.timeout(8):
            head,reply=await read_packet(self.reader)
        if head!=0x20 or reply!=b"\x00\x00":
            raise ConnectionError("MQTT CONNACK rejected")
        self.pump=asyncio.create_task(self._read())
    async def send(self,head,body):
        self.writer.write(packet(head,body))
        async with asyncio.timeout(8):
            await self.writer.drain()
    async def request(self,head,expected,build):
        self.mid=self.mid%65535+1
        mid=self.mid
        fut=asyncio.get_running_loop().create_future()
        self.pending[(expected,mid)]=fut
        try:
            await self.send(head,build(struct.pack("!H",mid)))
            async with asyncio.timeout(6):
                return await fut
        finally:
            self.pending.pop((expected,mid),None)
    async def subscribe(self,topics):
        result=await self.request(0x82,9,lambda mid:mid+b"".join(field(t)+b"\x01" for t in topics))
        if len(result)!=len(topics) or any(x>1 for x in result):
            raise ConnectionError("subscriptions rejected")
    async def publish(self,topic,obj):
        raw=json.dumps(obj,separators=(",",":"),allow_nan=False).encode()
        await self.request(0x32,4,lambda mid:field(topic)+mid+raw)
    async def _read(self):
        while True:
            async with asyncio.timeout(45):
                head,body=await read_packet(self.reader)
            kind=head>>4
            if kind in (4,9):
                mid=struct.unpack("!H",body[:2])[0]
                future=self.pending.get((kind,mid))
                if future and not future.done():
                    future.set_result(body[2:])
            elif kind==3:
                n=struct.unpack("!H",body[:2])[0]
                topic=body[2:2+n].decode()
                rest=body[2+n:]
                qos=(head>>1)&3
                if qos not in (0,1):
                    raise ValueError("unsupported QoS")
                mid=rest[:2] if qos else None
                try:
                    value=json.loads(rest[2:] if qos else rest)
                    if isinstance(value,dict):
                        self.inbox.put_nowait((topic,value))
                except (ValueError,UnicodeError):
                    pass
                if mid:
                    await self.send(0x40,mid)
            elif kind!=13:
                raise ConnectionError("unexpected MQTT packet")
    async def close(self):
        if self.pump:
            self.pump.cancel()
            await asyncio.gather(self.pump,return_exceptions=True)
        if self.writer:
            self.writer.close()
            try:
                await self.writer.wait_closed()
            except OSError:
                pass
