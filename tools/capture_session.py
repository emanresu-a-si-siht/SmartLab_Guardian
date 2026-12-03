"""Capture 5 min 09 s of live HTTP responses. Start gateway.app --demo first."""
import argparse
import json
import time
import urllib.request
from pathlib import Path
timeline=[
 (0,'start','Kiểm thử phần mềm trên PC','Hai nút nhận đầu vào tổng hợp. Gateway, giao diện, SQLite và MQTT chạy trực tiếp.'),
 (16,'normal','Đọc trạng thái phòng','Mỗi chu kỳ, gateway đọc hai địa chỉ HTTP. Biểu đồ dùng thời điểm PC nhận mẫu.'),
 (31,'dark','AUTO · bật đèn','Giảm ánh sáng còn 18% và kích PIR. Bộ điều khiển bật đèn khi có chuyển động.'),
 (47,'warm','AUTO · nhiệt độ vượt ngưỡng','Nhiệt độ trên 30 °C làm quạt bật và cửa gió mở. AI đánh giá cặp nhiệt độ, độ ẩm.'),
 (63,'band','AUTO · giữ trạng thái giữa hai ngưỡng','Nhiệt độ còn khoảng 29 °C. Quạt tiếp tục chạy theo trạng thái trước.'),
 (78,'cool','AUTO · ngưỡng tắt','Khi nhiệt độ xuống dưới 28 °C, quạt tắt, cửa gió đóng. Sự kiện nhiệt độ cao kết thúc.'),
 (95,'manual','MANUAL · nhận lệnh tại gateway','Chuyển sang MANUAL để điều khiển từng đầu ra. Giao diện chờ trạng thái bo trả về.'),
 (108,'fan','MANUAL · bật quạt bằng tay','Lệnh setFan đi từ giao diện qua gateway đến nút điều khiển. Quan sát nút quạt.'),
 (120,'vent','MANUAL · mở cửa gió','Lệnh setVent đổi vị trí cửa gió độc lập với quạt trong chế độ MANUAL.'),
 (133,'security','SECURITY · bật chế độ bảo vệ','Khi chuyển chế độ, các tải thường trở về trạng thái tắt. PIR đang yên.'),
 (145,'intrusion','SECURITY · phát hiện chuyển động','Cạnh chuyển động làm báo động chốt tại bo. Gateway ghi sự kiện vào SQLite.'),
 (160,'boardack','SECURITY · xác nhận trên bo','Xác nhận khi PIR còn kích hoạt. Báo động kết thúc khi tín hiệu chuyển động hạ.'),
 (174,'normal','Nhật ký · lưu vòng đời sự kiện','Khôi phục đầu vào bình thường. Xem thời điểm mở, kết thúc và xác nhận của nhật ký.'),
 (187,'events','Nhật ký · xác nhận đã xem','Gửi yêu cầu Đã xem qua API nhật ký. Thời điểm xác nhận được lưu riêng với lệnh xác nhận trên bo.'),
 (202,'broker','T08 và T15 · RPC qua MQTT','Broker thử phát lệnh theo Gateway API. Gateway chuyển đến Sensor và trả đúng mã yêu cầu.'),
 (218,'fault','Lỗi cảm biến · DHT20','Mẫu lỗi làm trống nhiệt độ và độ ẩm. Gateway tạm dừng chấm điểm AI cho mẫu này.'),
 (234,'loss','Mất nút cảm biến','Ngắt nút cảm biến mô phỏng. Sau ba lần đọc lỗi, gateway đánh dấu nút mất LAN.'),
 (249,'wait','Quá hạn ESP-NOW · 10 giây','Bộ điều khiển đã quá hạn dữ liệu. Nhật ký ghi riêng mất LAN và mất dữ liệu vô tuyến.'),
 (264,'normal','Phục hồi · nhận mẫu mới','Khôi phục Sensor. Gateway đăng ký lại thiết bị con và tiếp tục gửi telemetry.'),
 (278,'auto','Trở về AUTO','Nút điều khiển lại tự quyết định đầu ra. Gateway lưu lịch sử từ các mẫu hợp lệ.'),
 (292,'summary','Phạm vi minh chứng','Video ghi phần mềm trên PC. ESP-NOW vô tuyến, CoreIOT thật, notification và OTA cần quay trên bo.')]

def capture(base, dest):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def call(path,body=None):
        data=None if body is None else json.dumps(body).encode()
        req=urllib.request.Request(base+path,data,{"Content-Type":"application/json"})
        with opener.open(req,timeout=6) as response:
            return json.load(response)
    def action(op):
        def rpc(method,value):
            return call('/api/rpc',{"device":"SLG-Control","method":method,"params":value})
        if op in ("dark","warm","band","cool","intrusion","normal","loss","fault"):
            return call('/api/scene',{"scene":op})
        if op in ("manual","auto","security"):
            return rpc("setMode",op.upper())
        if op in ("fan","vent","boardack"):
            return rpc({"fan":"setFan","vent":"setVent","boardack":"ackAlarm"}[op],True)
        if op=="events":
            item=call('/api/snapshot')["events"][0]
            return call('/api/ack',{"id":item["id"]})
        if op=="broker":
            return call('/api/bench-rpc',{"device":"SLG-Sensor","method":"setSamplePeriod","params":4000})
    start=time.monotonic()
    idx=0
    with dest.open("w",encoding="utf8") as out:
        for sec in range(309):
            while idx+1<len(timeline) and sec>=timeline[idx+1][0]:
                idx+=1
            stamp,op,title,caption=timeline[idx]
            result=action(op) if sec==stamp else None
            snap=call('/api/snapshot')
            snap.pop("history")
            row=dict(second=sec,elapsed=round(time.monotonic()-start,3),chapter=title,caption=caption,
                     operation=op,reply=result,snapshot=snap)
            out.write(json.dumps(row,ensure_ascii=False)+"\n");out.flush()
            if sec==stamp:
                print(sec,op,flush=True)
            time.sleep(max(0,start+sec+1-time.monotonic()))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--url",default="http://127.0.0.1:8765")
    p.add_argument("--output",type=Path,default=Path("evidence/recording.jsonl"))
    a=p.parse_args()
    capture(a.url,a.output)
