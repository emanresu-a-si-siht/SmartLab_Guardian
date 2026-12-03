const $ = id => document.getElementById(id);
const CT='SLG-Control', SE='SLG-Sensor';
let state={}, active=null;
const names={HIGH_TEMP:'Nhiệt độ cao',AI_ANOMALY:'Mẫu môi trường bất thường',INTRUSION:'Chuyển động khi bảo vệ',RF_OFFLINE:'Mất dữ liệu ESP-NOW',NODE_OFFLINE:'Nút mất kết nối LAN'};
function timeText(n){return n?new Date(n).toLocaleTimeString('vi-VN',{hour12:false}):'—'}
function num(n,d=1){return n==null?'—':Number(n).toLocaleString('vi-VN',{minimumFractionDigits:d,maximumFractionDigits:d})}
async function post(path,body){let r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});let v=await r.json();if(!r.ok||v.ok===false)throw Error(v.error||'Yêu cầu bị từ chối');return v}
async function rpc(method,params){try{await post('/api/rpc',{device:CT,method,params});$('feedback').textContent='Bo đã áp dụng lệnh '+method;await refresh()}catch(e){$('feedback').textContent=e.message}}
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>rpc('setMode',b.dataset.mode));
document.querySelectorAll('[data-act]').forEach(b=>b.onclick=()=>rpc(b.dataset.act,!state[b.id]));
$('alarm').onclick=()=>rpc('ackAlarm',true);
$('apply').onclick=async()=>{try{await post('/api/scene',{scene:$('scene').value});$('feedback').textContent='Đã đổi đầu vào mô phỏng';setTimeout(refresh,300)}catch(e){$('feedback').textContent=e.message}};
$('cloudCmd').onclick=async()=>{try{let current=active.nodes[SE].state.samplePeriodMs;let v=current===4000?2000:4000;let reply=await post('/api/bench-rpc',{device:SE,method:'setSamplePeriod',params:v});$('feedback').textContent='RPC #'+reply.requestId+' · Sensor đã áp dụng chu kỳ '+reply.state.samplePeriodMs+' ms';await refresh()}catch(e){$('feedback').textContent=e.message}};
function draw(rows){
 let c=$('chart'),r=c.getBoundingClientRect(),ratio=window.devicePixelRatio||1;
 c.width=Math.max(1,r.width*ratio);c.height=Math.max(1,r.height*ratio);let g=c.getContext('2d');g.scale(ratio,ratio);
 const L=33,R=r.width-14,T=11,B=r.height-24, span=Math.max(1,rows.at(-1)?.ts-rows[0]?.ts||1);
 const vals=rows.map(v=>v.temperature).filter(v=>v!=null);
 let lo=Math.floor(Math.min(26,...vals))-1,hi=Math.ceil(Math.max(30,...vals))+1;
 const xx=t=>L+(R-L)*(t-rows[0].ts)/span, yy=v=>B-(B-T)*(v-lo)/(hi-lo);
 g.font='11px system-ui';g.fillStyle='#596f63';
 for(const v of [lo,28,30,hi]){let y=yy(v);g.strokeStyle=v===30?'#cda886':'#dbe4d9';g.setLineDash(v===30?[4,4]:[]);g.beginPath();g.moveTo(L,y);g.lineTo(R,y);g.stroke();g.fillText(v+'°',2,y+4)}
 g.setLineDash([]);g.strokeStyle='#267054';g.lineWidth=2.8;g.beginPath();let prev=null;
 for(const row of rows){if(row.temperature==null){prev=null;continue}let x=xx(row.ts),y=yy(row.temperature);if(prev===null||row.ts-prev>9000)g.moveTo(x,y);else g.lineTo(x,y);prev=row.ts}g.stroke();
 if(vals.length===1){const q=rows.find(q=>q.temperature!=null);g.beginPath();g.arc(xx(q.ts),yy(q.temperature),3,0,Math.PI*2);g.fill()}
 if(rows.length){g.fillText(timeText(rows[0].ts),L,B+18);g.textAlign='right';g.fillText(timeText(rows.at(-1).ts),R,B+18)}
}
function paint(data){
 active=data;const s=data.nodes[SE],c=data.nodes[CT],a=s.online?s.state:{};
 state=c.online?c.state:{};
 $('source').textContent=data.source==='bench'?'Mô phỏng trên PC':'Hai bo Yolo UNO';
 const cloud={disabled:'chưa bật',connected:'đã kết nối',offline:'mất kết nối',connecting:'đang kết nối'};
 $('link').textContent=(data.source==='bench'?'Broker MQTT thử · ':'CoreIOT · ')+(cloud[data.cloud]||data.cloud);
 $('last').textContent='Lần đọc cảm biến gần nhất '+timeText(s.seen);
 $('temperature').textContent=num(a.temperature);$('humidity').textContent=num(a.humidity);
 $('light').textContent=num(a.lightPercent,0);$('motion').textContent=a.motion==null?'—':a.motion?'Phát hiện':'Yên tĩnh';
 $('therm').textContent=!s.online?'Nút cảm biến ngoại tuyến':a.temperature==null?'Lỗi đọc DHT20':'DHT20';
 $('aiStatus').textContent=a.aiAnomaly==null?'Chờ mẫu môi trường hợp lệ':a.aiAnomaly?'AI phát hiện mẫu bất thường':'Mẫu nằm trong vùng đã học';
 $('aiScore').textContent='Khoảng cách kNN '+num(a.aiScore,3)+' · ngưỡng '+num(data.modelThreshold,3);
 $('aiDot').classList.toggle('warn',a.aiAnomaly===true);
 $('rf').textContent=!c.online?'Bo ngoại tuyến':state.sensorOnline?'ESP-NOW có dữ liệu':'ESP-NOW quá hạn';
 document.querySelectorAll('[data-mode]').forEach(b=>{b.classList.toggle('selected',state.mode===b.dataset.mode);b.disabled=!c.online});
 document.querySelectorAll('[data-act]').forEach(b=>{let on=state[b.id];b.classList.toggle('active',!!on);b.disabled=!state.sensorOnline||state.mode!=='MANUAL';b.textContent=on==null?'—':b.id==='ventOpen'?(on?'Mở':'Đóng'):(on?'Bật':'Tắt')});
 $('alarm').disabled=!state.alarmActive||state.alarmAcknowledged;
 $('bench').hidden=data.source!=='bench';draw(data.history);
 const body=$('rows');body.replaceChildren();$('eventsCount').textContent=data.events.length+' gần nhất';
 for(const e of data.events){let tr=body.insertRow();for(const val of [timeText(e.opened),names[e.kind]||e.kind,e.device,e.closed?'Đã kết thúc '+timeText(e.closed):'Đang mở'])tr.insertCell().textContent=val;
 let td=tr.insertCell();if(e.acknowledged){td.textContent=timeText(e.acknowledged)}else{let b=document.createElement('button');b.textContent='Đã xem';b.onclick=async()=>{try{await post('/api/ack',{id:e.id});await refresh()}catch(ex){$('feedback').textContent=ex.message}};td.append(b)}}
 if(!data.events.length){const cell=body.insertRow().insertCell();cell.colSpan=5;cell.textContent='Chưa ghi nhận sự kiện.'}
}
async function refresh(){try{const r=await fetch('/api/snapshot');paint(await r.json())}catch(e){$('link').textContent='Mất kết nối gateway'}}
window.addEventListener('resize',()=>{if(active)draw(active.history)});refresh();setInterval(refresh,1000);
