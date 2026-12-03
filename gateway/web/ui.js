"use strict";

const byId = id => document.getElementById(id);
const SENSOR = "SLG-Sensor";
const CONTROL = "SLG-Control";
const modes = Array.from(document.querySelectorAll("[data-mode]"));
const actuators = Array.from(document.querySelectorAll("[data-act]"));
const navigation = Array.from(document.querySelectorAll("nav a"));
const eventNames = {
  HIGH_TEMP: "Nhiệt độ cao", AI_ANOMALY: "Mẫu môi trường bất thường",
  INTRUSION: "Chuyển động khi bảo vệ", RF_OFFLINE: "Mất dữ liệu ESP-NOW",
  NODE_OFFLINE: "Nút mất kết nối LAN"
};
const cloudNames = {disabled: "chưa bật", connected: "đã kết nối", offline: "mất kết nối", connecting: "đang kết nối"};
const clock = new Intl.DateTimeFormat("vi-VN", {hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false});
const calendar = new Intl.DateTimeFormat("vi-VN", {weekday: "long", day: "numeric", month: "long", year: "numeric"});
const timeText = value => value ? clock.format(value) : "—";
const numberText = (value, digits = 1) => Number.isFinite(value)
  ? value.toLocaleString("vi-VN", {minimumFractionDigits: digits, maximumFractionDigits: digits}) : "—";
let snapshot;
let reachable = false;
let sending = false;
let currentRead;
let renderedEvents;

function badge(id, message, tone = "") {
  const element = byId(id);
  element.textContent = message;
  element.className = ("badge " + tone).trim();
}

function updateControls() {
  const node = snapshot?.nodes[CONTROL];
  const state = reachable && node?.online ? node.state : {};
  const ready = Boolean(reachable && node?.online && !state.maintenance);
  for (const button of modes) {
    button.setAttribute("aria-pressed", String(state.mode === button.dataset.mode));
    button.disabled = !ready || sending;
  }
  for (const button of actuators) {
    const on = state[button.id];
    button.setAttribute("aria-pressed", on == null ? "mixed" : String(on));
    button.disabled = !ready || sending || (!state.sensorOnline && state.manualOfflineSupported !== true) || state.mode !== "MANUAL" || on == null;
    button.firstElementChild.textContent = on == null ? "—" : button.id === "ventOpen" ? (on ? "Mở" : "Đóng") : (on ? "Bật" : "Tắt");
  }
  byId("controlHint").textContent = !reachable ? "Chờ kết nối với gateway." : !node.online ? "Bo Control đang ngoại tuyến."
    : state.maintenance ? "Bo đang bảo trì." : !state.sensorOnline
      ? state.manualOfflineSupported !== true ? "Mất Sensor; firmware hiện tại khóa điều khiển tải."
        : state.mode === "MANUAL" ? "Mất Sensor · MANUAL độc lập; điều khiển tải vẫn khả dụng."
        : state.mode === "SECURITY" ? "Mất Sensor · không thể phát hiện xâm nhập mới."
        : "Mất Sensor · AUTO đưa tải về an toàn; có thể chọn MANUAL."
      : state.mode === "MANUAL" ? "Có thể điều khiển đèn, quạt và cửa gió." : "Chọn MANUAL để điều khiển từng thiết bị.";
  byId("alarm").disabled = !ready || sending || !state.alarmActive || state.alarmAcknowledged;
  const benchReady = reachable && snapshot?.source === "bench" && !sending;
  byId("apply").disabled = byId("scene").disabled = !benchReady;
  byId("cloudCmd").disabled = !benchReady || !snapshot.nodes[SENSOR].online || snapshot.cloud !== "connected";
  for (const button of byId("rows").querySelectorAll("button")) button.disabled = !reachable || sending;
}

async function post(path, body) {
  const response = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body), signal: AbortSignal.timeout(10000)});
  const reply = await response.json();
  if (!response.ok || reply.ok === false) throw new Error(reply.error || "Yêu cầu bị từ chối");
  return reply;
}

async function runAction(feedbackId, action) {
  if (sending || !reachable) return;
  const feedback = byId(feedbackId);
  sending = true;
  updateControls();
  feedback.classList.remove("error");
  feedback.textContent = "Đang gửi yêu cầu…";
  try {
    feedback.textContent = await action();
    if (currentRead) await currentRead;
    await refresh();
  } catch (error) {
    feedback.classList.add("error");
    feedback.textContent = "Chưa xác nhận được yêu cầu. " + error.message;
  } finally {
    sending = false;
    updateControls();
  }
}

function command(method, params, message) {
  return runAction("feedback", async () => {
    await post("/api/rpc", {device: CONTROL, method, params});
    return message;
  });
}
for (const button of modes) button.onclick = () => command("setMode", button.dataset.mode, "Đã chuyển sang " + button.dataset.mode + ".");
for (const button of actuators) button.onclick = () => command(button.dataset.act, !snapshot.nodes[CONTROL].state[button.id], "Đã cập nhật " + button.getAttribute("aria-label").toLocaleLowerCase("vi") + ".");
byId("alarm").onclick = () => command("ackAlarm", true, "Bo đã nhận xác nhận báo động.");
byId("apply").onclick = () => runAction("benchFeedback", async () => {
  const select = byId("scene");
  await post("/api/scene", {scene: select.value});
  return "Đã áp dụng kịch bản “" + select.selectedOptions[0].textContent + "”.";
});
byId("cloudCmd").onclick = () => runAction("benchFeedback", async () => {
  const period = snapshot.nodes[SENSOR].state.samplePeriodMs === 4000 ? 2000 : 4000;
  const reply = await post("/api/bench-rpc", {device: SENSOR, method: "setSamplePeriod", params: period});
  return "RPC #" + reply.requestId + " · Sensor đã áp dụng chu kỳ " + reply.state.samplePeriodMs + " ms.";
});
byId("rows").onclick = event => {
  const button = event.target.closest("button[data-event]");
  if (button) return runAction("eventFeedback", async () => {
    await post("/api/ack", {id: Number(button.dataset.event)});
    return "Đã đánh dấu sự kiện là đã xem.";
  });
};

function drawChart() {
  const rows = (snapshot?.history || []).slice(-Number(byId("range").value));
  const values = rows.map(row => row.temperature).filter(Number.isFinite);
  const canvas = byId("chart");
  const {width, height} = canvas.getBoundingClientRect();
  if (!width || !height) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  const left = 31, right = width - 8, top = 12, bottom = height - 26;
  const min = Math.floor(Math.min(26, ...values)) - 1;
  const max = Math.ceil(Math.max(30, ...values)) + 1;
  const start = rows[0]?.ts, end = rows.at(-1)?.ts;
  const x = t => start === end ? (left + right) / 2 : left + (right - left) * (t - start) / (end - start);
  const y = v => bottom - (bottom - top) * (v - min) / (max - min);
  ctx.font = '12px "Segoe UI", sans-serif';
  ctx.fillStyle = "#c6dacf";
  for (const tick of [min, 28, 30, max]) {
    ctx.setLineDash(tick === 30 ? [5, 5] : []);
    ctx.strokeStyle = tick === 30 ? "#d3a373" : "#3c6358";
    ctx.beginPath();
    ctx.moveTo(left, y(tick));
    ctx.lineTo(right, y(tick));
    ctx.stroke();
    ctx.fillText(tick + "°", 0, y(tick) + 4);
  }
  ctx.setLineDash([]);
  ctx.strokeStyle = "#c7ef96";
  ctx.lineWidth = 2.7;
  ctx.lineJoin = "round";
  const fill = ctx.createLinearGradient(0, top, 0, bottom);
  fill.addColorStop(0, "rgba(194,238,143,.31)");
  fill.addColorStop(1, "rgba(194,238,143,.015)");
  let segment = [];
  function plotSegment() {
    if (!segment.length) return;
    ctx.beginPath();
    ctx.moveTo(x(segment[0].ts), y(segment[0].temperature));
    for (const row of segment.slice(1)) ctx.lineTo(x(row.ts), y(row.temperature));
    ctx.stroke();
    const tail = segment.at(-1);
    ctx.lineTo(x(tail.ts), bottom);
    ctx.lineTo(x(segment[0].ts), bottom);
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.fillStyle = "#d4f7a9";
    ctx.beginPath();
    ctx.arc(x(tail.ts), y(tail.temperature), 3, 0, Math.PI * 2);
    ctx.fill();
    segment = [];
  }
  for (const row of rows) {
    if (!Number.isFinite(row.temperature) || (segment.length && row.ts - segment.at(-1).ts > 9000)) plotSegment();
    if (Number.isFinite(row.temperature)) segment.push(row);
  }
  plotSegment();
  if (rows.length) {
    ctx.fillStyle = "#c6dacf";
    ctx.fillText(timeText(start), left, height - 5);
    if (end !== start) {
      ctx.textAlign = "right";
      ctx.fillText(timeText(end), right, height - 5);
    }
  }
  byId("chartEmpty").hidden = Boolean(values.length);
  canvas.setAttribute("aria-label", values.length ? "Lịch sử nhiệt độ, " + values.length + " mẫu hợp lệ, từ " + numberText(Math.min(...values)) + " đến " + numberText(Math.max(...values)) + " °C." : "Chưa có số đo nhiệt độ hợp lệ.");
}

function paintEvents(events) {
  const signature = JSON.stringify(events);
  if (signature === renderedEvents) return;
  renderedEvents = signature;
  const body = byId("rows");
  const focused = body.contains(document.activeElement) ? document.activeElement.dataset.event : null;
  body.replaceChildren();
  byId("eventsCount").textContent = events.length + " gần nhất";
  for (const event of events) {
    const row = body.insertRow();
    for (const value of [timeText(event.opened), eventNames[event.kind] || event.kind, event.device]) row.insertCell().textContent = value;
    const status = document.createElement("span");
    status.className = event.closed ? "badge" : "badge warning";
    status.textContent = event.closed ? "Đã kết thúc " + timeText(event.closed) : "Đang mở";
    row.insertCell().append(status);
    const cell = row.insertCell();
    if (event.acknowledged) cell.textContent = "Đã xem " + timeText(event.acknowledged);
    else {
      const button = document.createElement("button");
      button.textContent = "Đã xem";
      button.dataset.event = event.id;
      cell.append(button);
      if (button.dataset.event === focused) button.focus({preventScroll: true});
    }
  }
  if (!events.length) {
    const cell = body.insertRow().insertCell();
    cell.colSpan = 5;
    cell.textContent = "Chưa ghi nhận sự kiện.";
  }
}

function paint() {
  const sensor = snapshot?.nodes[SENSOR];
  const control = snapshot?.nodes[CONTROL];
  const state = reachable && sensor?.online ? sensor.state : {};
  const bench = snapshot?.source === "bench";
  byId("today").textContent = calendar.format(new Date());
  if (snapshot) byId("source").textContent = bench ? "Mô phỏng trên PC" : "Hai bo Yolo UNO";
  const cloud = snapshot?.cloud;
  if (reachable) badge("link", (bench ? "Broker mô phỏng · " : "CoreIOT · ") + (cloudNames[cloud] || cloud), cloud === "connected" ? "good" : cloud === "offline" ? "warning" : "");
  else badge("link", "Mất kết nối gateway", "warning");
  byId("last").textContent = sensor?.seen ? "Lần đọc Sensor · " + timeText(sensor.seen) : "Chờ mẫu đầu tiên";
  byId("temperature").textContent = numberText(state.temperature);
  byId("humidity").textContent = numberText(state.humidity);
  byId("light").textContent = numberText(state.lightPercent, 0);
  byId("motion").textContent = state.motion == null ? "—" : state.motion ? "Phát hiện" : "Yên tĩnh";
  byId("therm").textContent = !reachable ? "Chờ gateway" : !sensor.online ? "Sensor ngoại tuyến" : state.temperature == null ? "Lỗi đọc DHT20" : "DHT20";
  byId("aiStatus").textContent = state.aiAnomaly == null ? "Chờ mẫu hợp lệ" : state.aiAnomaly ? "AI phát hiện mẫu bất thường" : "Mẫu nằm trong vùng đã học";
  byId("aiScore").textContent = "Khoảng cách kNN " + numberText(state.aiScore, 3) + " · ngưỡng " + numberText(snapshot?.modelThreshold, 3);
  byId("aiStatus").closest(".ai").classList.toggle("warning", state.aiAnomaly === true);
  const rf = reachable && control?.online && control.state.sensorOnline;
  badge("rf", !reachable ? "Chờ gateway" : !control.online ? "Bo ngoại tuyến" : rf ? "ESP-NOW ổn định" : "ESP-NOW quá hạn", rf ? "good" : "warning");
  byId("bench").hidden = !bench;
  if (snapshot) paintEvents(snapshot.events);
  updateControls();
  drawChart();
}

function refresh() {
  if (currentRead) return currentRead;
  currentRead = (async () => {
    try {
      const response = await fetch("/api/snapshot", {signal: AbortSignal.timeout(4000)});
      if (!response.ok) throw new Error("Gateway");
      snapshot = await response.json();
      reachable = true;
    } catch {
      reachable = false;
    }
    paint();
  })().finally(() => { currentRead = null; });
  return currentRead;
}
function selectNav() {
  const target = navigation.find(link => link.hash === location.hash) || navigation[0];
  for (const link of navigation) {
    if (link === target) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  }
}
window.addEventListener("hashchange", selectNav);
byId("range").onchange = drawChart;
new ResizeObserver(drawChart).observe(byId("chart").parentElement);
selectNav();
refresh();
setInterval(refresh, 1000);
