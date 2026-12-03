"""HTTPS assignment fixture to real rollout client to a LAN writer backed by RAM."""
import asyncio
import hashlib
import http.server
import json
import os
import shutil
import ssl
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from gateway.sim.minihttp import serve,json_response
from gateway.sim.nodeweb import routes
from gateway.sim.ota import validate,write_app
from tools.ota_from_coreiot import rollout,TITLE

@unittest.skipUnless(shutil.which("openssl"),"openssl required for the ephemeral loopback TLS certificate")
class OTATransport(unittest.IsolatedAsyncioTestCase):
    async def test_https_assignment_to_lan_and_postboot_version(self):
        size=5300
        sample=bytearray([71])*size;sample[0]=0xe9;sample[12:14]=b"\x09\x00"
        marker=b"SLG-FW1|controller|1.1.0|END\x00"
        sample[100:100+len(marker)]=marker
        await self.exercise(sample)

    async def test_release_image(self):
        from pathlib import Path
        await self.exercise((Path(__file__).resolve().parents[1]/"firmware/release/control-1.1.0-ota.bin").read_bytes())

    async def exercise(self, sample):
        size=len(sample)
        digest=hashlib.sha256(sample).hexdigest()
        states=[];blocks=[];active={"version":"1.0.0"}
        keys={"SLG_CONTROL_DEVICE_TOKEN":"fixture-device","SLG_CONTROL_KEY":"fixture-lan","SLG_OTA_KEY":"s"*40}
        class Assigned(http.server.BaseHTTPRequestHandler):
            def log_message(self,*_):pass
            def send(self,body):
                self.send_response(200);self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
            def do_GET(self):
                if self.path.startswith("/api/v1/fixture-device/attributes?"):
                    self.send(json.dumps({"shared":{"fw_title":TITLE,"fw_version":"1.1.0","fw_size":size,
                                "fw_checksum_algorithm":"SHA256","fw_checksum":digest}}).encode())
                elif self.path.startswith("/api/v1/fixture-device/firmware?title="+TITLE+"&version=1.1.0"):
                    self.send(sample)
                else:self.send_error(404)
            def do_POST(self):
                if self.path!="/api/v1/fixture-device/telemetry":
                    self.send_error(404);return
                states.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send(b"{}")
        class RAM:
            def writeblocks(self,i,data):
                assert i==len(blocks)
                blocks.append(data)
            def set_boot(self):
                active["version"]="1.1.0"
        def state():
            return {"role":"controller","firmwareVersion":active["version"]}
        async def update(headers,reader):
            n,h=validate(headers,active["version"],keys["SLG_OTA_KEY"],3*1024*1024)
            await write_app(reader,RAM(),n,h)
            return json_response(202,{"result":"fixture_boot"})
        node=await serve(routes(state,lambda *_:state(),keys["SLG_CONTROL_KEY"],update),"127.0.0.1",0)
        with tempfile.TemporaryDirectory() as temp:
            cert,key=(Path(temp)/x for x in ("cert.pem","key.pem"))
            await asyncio.to_thread(subprocess.run,["openssl","req","-x509","-newkey","rsa:2048","-nodes",
              "-keyout",str(key),"-out",str(cert),"-days","1","-subj","/CN=localhost",
              "-addext","subjectAltName=IP:127.0.0.1"],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            remote=http.server.ThreadingHTTPServer(("127.0.0.1",0),Assigned)
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
            remote.socket=ctx.wrap_socket(remote.socket,server_side=True)
            thread=threading.Thread(target=remote.serve_forever,daemon=True);thread.start()
            try:
                with patch.dict(os.environ,{"SSL_CERT_FILE":str(cert),"NO_PROXY":"127.0.0.1","no_proxy":"127.0.0.1"}):
                    await asyncio.to_thread(rollout,"https://127.0.0.1:"+str(remote.server_port),
                                    "http://127.0.0.1:"+str(node.sockets[0].getsockname()[1]),keys)
                self.assertEqual(b"".join(blocks)[:size],sample)
                self.assertEqual([m["fw_state"] for m in states],["DOWNLOADING","DOWNLOADED","VERIFIED","UPDATING","UPDATED"])
                self.assertEqual(states[-1]["current_fw_version"],"1.1.0")
            finally:
                await asyncio.to_thread(remote.shutdown);remote.server_close()
                node.close();await node.wait_closed()
