import json
try:
    from minihttp import json_response, read_json
except ImportError:
    from .minihttp import json_response, read_json

PAGE = """<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>SmartLab · Web trên bo</title><style>body{background:#f0f5f3;color:#18382e;font:16px system-ui;margin:32px auto;padding:0 18px;max-width:700px}input,button,select{font:inherit;padding:8px;margin:4px}pre{background:white;padding:16px;line-height:1.45;white-space:pre-wrap}h1{font-size:28px}</style>
<h1>Điều khiển tại bo</h1><p>Kết nối qua Wi-Fi nội bộ. Nhập khóa LAN của bo để xem trạng thái và gửi lệnh.</p>
<label>Khóa LAN <input id=k type=password autocomplete=off></label><button id=read>Đọc trạng thái</button>
<p><select id=mode><option>AUTO</option><option>MANUAL</option><option>SECURITY</option></select><button id=m>Đổi chế độ</button></p>
<p><select id=act><option value=setLight>Đèn</option><option value=setFan>Quạt</option><option value=setVent>Cửa gió</option></select><button id=on>Bật / mở</button><button id=off>Tắt / đóng</button><button id=ack>Xác nhận báo động</button></p>
<pre id=result>Chờ đọc trạng thái</pre><script>
const $=s=>document.getElementById(s);async function run(method,params){try{let o={headers:{Authorization:'Bearer '+$('k').value}};if(method){o.method='POST';o.headers['Content-Type']='application/json';o.body=JSON.stringify({method,params})}
let r=await fetch(method?'/api/rpc':'/api/state',o);$('result').textContent=JSON.stringify(await r.json(),null,2)}catch(e){$('result').textContent=String(e)}}
$('read').onclick=()=>run();$('m').onclick=()=>run('setMode',$('mode').value);$('on').onclick=()=>run($('act').value,true);$('off').onclick=()=>run($('act').value,false);$('ack').onclick=()=>run('ackAlarm',true);
setInterval(()=>{if($('k').value&&document.visibilityState==='visible')run()},2500)</script></html>""".encode()

def routes(state, command, token, ota=None):
    async def handle(method, path, headers, reader):
        if method == "GET" and path == "/":
            return 200, "text/html; charset=utf-8", PAGE
        if headers.get("authorization") != "Bearer " + token:
            return json_response(401, {"error":"authorization_required"})
        if method == "GET" and path == "/api/state":
            return json_response(200, state())
        if method == "POST" and path == "/api/rpc":
            body = await read_json(reader, headers)
            try:
                result = command(body["method"], body.get("params"))
            except ValueError as exc:
                return json_response(409, {"ok":False, "error":str(exc)})
            return json_response(200, {"ok":True, "state":result})
        if method == "POST" and path == "/api/ota" and ota:
            return await ota(headers, reader)
        return json_response(404, {"error":"unknown_route"})
    return handle
