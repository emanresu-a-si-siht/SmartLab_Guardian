# Cấu hình CoreIOT và nghiệm thu từ xa

## Gateway và hai thiết bị con

`SLG-Gateway` là thiết bị trên CoreIOT đại diện cho gateway chạy trên PC. Hai thiết bị con `SLG-Sensor` và `SLG-Control` lần lượt đại diện cho bo cảm biến và bo điều khiển trong LAN. PC dùng token của gateway để trao đổi dữ liệu và lệnh cho cả hai bo.

1. Vào tenant CoreIOT được cấp. Tạo thiết bị **SLG-Gateway** và bật **Is gateway**. Lấy access token của gateway và thông số MQTT tại mục kết nối thiết bị. Đặt token vào biến `SLG_GATEWAY_TOKEN` trong terminal. PowerShell dùng `$env:SLG_GATEWAY_TOKEN="…"`, bash dùng `export SLG_GATEWAY_TOKEN='…'`.
2. Chỉnh host, port và tls trong `runtime/gateway.json`. Dùng URL MQTT/port tenant cung cấp. Với CA nội bộ, thêm đường dẫn PEM ở thuộc tính `mqtt.ca`. Cấu hình mẫu dùng TLS và kiểm tra chứng thư. Trong lab nếu tenant chỉ cấp TCP 1883, đặt port 1883 và tls false theo hướng dẫn của lớp. Token thuộc nhóm.
3. Chạy gateway thật theo README. Child device **SLG-Sensor** và **SLG-Control** được đăng ký bằng Gateway API sau lần đọc LAN thành công. Nếu tên đã có trong tenant, kiểm tra quyền, device profile và liên kết tới gateway của nhóm trước khi chạy. Trong tenant dùng chung, đề nghị vùng làm việc riêng hoặc đổi đồng bộ tên trong mã, alias và bộ lọc của nhóm.
4. Mở Latest telemetry của hai thiết bị. So sánh seq, mode, firmwareVersion, aiScore với gateway. Đặt shared attribute kiểu integer `samplePeriodMs=3000` ở SLG-Sensor và tìm client attribute `appliedSamplePeriodMs=3000`. Sau khi khôi phục mạng, client đọc lại thuộc tính và đăng ký lại các nút. Chỉ gửi snapshot mới nhất khi nối lại. Lịch sử đã ghi khi mất WAN vẫn nằm ở SQLite.

| Chiều | Topic có tiền tố v1/gateway/ | Ý nghĩa |
| --- | --- | --- |
| PC → server | connect, disconnect | Thông báo trạng thái LAN của từng child |
| PC → server | telemetry | Theo khóa tên child, mỗi mẫu có ts mili giây Unix và values |
| Hai chiều | rpc | Xuống gồm device, data.id, data.method, data.params. Trả cùng topic với device, id và data.ok/state/error |
| Hai chiều | attributes, attributes/request, attributes/response | Role/version, nhận chu kỳ mong muốn, công bố chu kỳ đã áp dụng |

<a id="t15"></a>
## Kiểm tra đồng bộ hai chiều (T15)

| Kiểm tra | Thao tác trên hệ thống của nhóm | Minh chứng quan sát được |
| --- | --- | --- |
| Gateway và thiết bị con | Mở thiết bị `SLG-Gateway` và xem các thiết bị liên kết sau khi PC đã đọc được cả hai bo. | CoreIOT hiển thị gateway cùng `SLG-Sensor` và `SLG-Control`. |
| Dữ liệu từ LAN lên CoreIOT | Thay đổi nhiệt độ hoặc ánh sáng tại Sensor. Đối chiếu `seq` và số đo trên PC với **Latest telemetry** của `SLG-Sensor`. Mở `SLG-Control` để xem `mode` và `fanOn`. | Mẫu mới xuất hiện dưới đúng tên thiết bị con. Lưu tên, thời điểm và giá trị ở hai đầu. |
| Lệnh từ CoreIOT xuống Sensor | Tại ô **RPC cảm biến**, gửi `setSamplePeriod 4000` sau khi xác nhận chu kỳ hiện tại khác 4000 ms. | Sensor đổi chu kỳ sang 4 giây. Trạng thái tại bo và telemetry `samplePeriodMs` của `SLG-Sensor` cùng bằng 4000. |
| Lệnh từ CoreIOT xuống Control | Khi `sensorOnline=true`, tại ô **RPC điều khiển**, gửi `setMode "MANUAL"`. Đặt quạt về tắt rồi gửi `setFan true`. | Quan sát quạt bật tại bo Control. RPC trả `ok=true` và `state.fanOn=true`. Telemetry của `SLG-Control` cập nhật `fanOn=true`. |

Với RPC hai chiều, đối chiếu tên thiết bị và ID giữa yêu cầu và phản hồi trong vết MQTT. Gateway trả kết quả sau khi bo xử lý lệnh. Ghi hình danh sách thiết bị, giá trị trước/sau trên CoreIOT và thao tác tại bo để nghiệm thu T15.

Tệp `evidence/t15_loopback.jsonl` ghi phiên mô phỏng trên PC, gồm bản tin đăng ký, số đo, ba cặp RPC yêu cầu–phản hồi, trạng thái đọc trực tiếp qua HTTP và telemetry sau mỗi lệnh. Chạy lại phép thử bằng `python -m unittest tests.test_stack.Integration.test_two_device_rpc_applied_and_rejected -v`.

## T11 dùng template và điều khiển

Bản cơ sở là `coreiot/room.template.json` do dự án cung cấp. Bản mở rộng `coreiot/SmartLab.dashboard.json` giữ đồ thị lịch sử, thêm alias theo tên hai thiết bị con, bảng môi trường/AI, bảng trạng thái và một ô RPC cho mỗi bo. Import bản mở rộng ở **Dashboards → Add → Import**. Có thể so sánh bản cơ sở với bản mở rộng để chứng minh quá trình sử dụng template. Nếu lớp đã cấp template trên CoreIOT, xuất bản đó rồi chạy bộ ghép để giữ các widget và bố cục sẵn có.

```sh
python -m tools.compose_dashboard coreiot/room.template.json runtime/SmartLab.dashboard.json
```

Nếu giảng viên yêu cầu template có sẵn của nền tảng, dùng bản lớp cung cấp hoặc **Temperature & Humidity sensors** nếu tenant hỗ trợ. Xuất dashboard của template, thay đối số đầu trong lệnh ghép bằng tệp export rồi import kết quả dưới tên mới. Gán alias sensor của dashboard gốc vào SLG-Sensor, giữ alias Control do bộ ghép thêm. Lưu hai bản export trước và sau khi sửa để chứng minh phần kế thừa. [Mẫu Temperature & Humidity sensors của ThingsBoard](https://thingsboard.io/iot-hub/solution-templates/temperature-sensors/)

Kiểm tra alias trong Entity aliases trả đúng một thiết bị. Widget hệ thống phải tương thích với phiên bản tenant. Nếu widget legacy basic_timeseries bị đánh dấu thiếu, thay bằng biểu đồ Time series chart của tenant và gán alias Sensor, các key temperature, humidity. Trong RPC Debug Terminal, chọn **two-way**. Nếu widget của tenant yêu cầu lệnh văn bản, dùng mẫu `setMode "MANUAL"` và `setFan true`. Nếu dùng RPC test hoặc widget có hai trường riêng, điền tên method và tham số JSON đúng kiểu theo bảng.

| Child | Method | Giá trị params JSON | Kết quả quan sát |
| --- | --- | --- | --- |
| SLG-Control | getState | null | Trả snapshot hiện hành |
| SLG-Control | setMode | "AUTO", "MANUAL" hoặc "SECURITY" | mode đổi trong telemetry |
| SLG-Control | setFan / setLight / setVent | true hoặc false | Bo nhận trong MANUAL khi Sensor còn tươi |
| SLG-Control | ackAlarm | true | Cờ acknowledged đổi hoặc alarm kết thúc khi PIR đã hạ |
| SLG-Sensor | setSamplePeriod | Số nguyên 2000–5000 | Nhịp lấy mẫu và trường samplePeriodMs cùng đổi |

## T12 RuleChain và T13 notification

Nhập `SmartLab.rulechain.json` qua màn hình Rule chains. Trong Root Rule Chain của tenant, nối **Post telemetry** của nút Message Type Switch tới một nút **Rule Chain** trỏ đến SmartLab Guardian. Giữ nhánh Save Timeseries hiện có. RuleChain con kiểm tra đúng tên child, role và loại bản tin trước khi xét điều kiện.

| Alarm | Mở | Kết thúc |
| --- | --- | --- |
| SLG_HIGH_TEMP, MAJOR | Sensor hợp lệ và nhiệt độ ≥ 30 °C | Sensor hợp lệ và nhiệt độ ≤ 28 °C |
| SLG_INTRUSION, CRITICAL | Control báo alarmActive=true | Control báo alarmActive=false |
| SLG_RF_OFFLINE, WARNING | Control báo sensorOnline=false | Control báo sensorOnline=true |

Trong Notification Center, tạo recipient group chứa tài khoản sẽ nhận thử. Tạo template Web theo `notification.json`, tạo Notification Rule loại **Alarm**, sự kiện **Created**, loại **SLG_HIGH_TEMP**, độ nghiêm trọng MAJOR, rồi gán template và nhóm nhận. Tệp notification.json là phiếu cấu hình vì ID người nhận do tenant cấp. Dùng tài khoản người nhận để mở biểu tượng chuông. Với chuỗi 31, 32, 29, 27, 31 °C kỳ vọng hai lần tạo mới, một lần clear và hai notification. Chụp thời gian, nguồn alarm và hộp thông báo. ACK nhật ký SQLite, ACK trạng thái trên bo và ACK alarm trên tenant là ba thao tác riêng.

## T14 OTA qua CoreIOT

1. Control đang chạy firmware PlatformIO 1.0.3 (hoặc bản cũ nếu chưa cập nhật) từ slot đang chạy và trả firmwareVersion trong /api/state. Kiểm tra bootPartition qua API. Ghi lại version, boot partition và một RPC thành công.
2. Trong OTA updates trên CoreIOT, tạo firmware package có title chính xác `SmartLab-PlatformIO-Control`, version `1.2.2`, checksum SHA256. Build `pio run -e control_ota` và chọn `.pio/build/control_ota/firmware.bin`. Tệp `firmware/release/control-1.1.0-ota.bin` là ảnh cũ giữ cho kiểm thử hồi quy, không chứa Tiny RGB; không dùng để demo bản cập nhật. Gán package cho **SLG-Control**, loại thiết bị/profile tương ứng. Không tải ảnh USB gộp vào OTA.
3. Lấy **device access token của riêng SLG-Control** và đặt vào `SLG_CONTROL_DEVICE_TOKEN`. Chạy công cụ bên dưới từ PC đã cấp khóa. Công cụ lấy thuộc tính và ảnh được gán qua HTTPS của tenant, rồi chuyển ảnh đã xác thực qua LAN và kiểm tra lại phiên bản sau khi bo khởi động. Đây là lệnh bắt đầu một lần cập nhật có chủ đích.
4. Theo dõi DOWNLOADING, DOWNLOADED, VERIFIED, UPDATING, UPDATED. Ảnh sai chip, sai SHA256/HMAC, thiếu byte hoặc version cũ bị từ chối. Giữ nguồn ổn định, quay việc nạp qua Wi-Fi và thử lại cảm biến, đèn/quạt, RPC sau boot. Nếu thất bại, kiểm tra nguồn, khóa và hai slot OTA, rồi dùng quy trình phục hồi USB trong hướng dẫn phần cứng.

```sh
python -m tools.ota_from_coreiot --cloud https://app.coreiot.io --node http://IP_CONTROL --secrets runtime/keys/gateway-secrets.json
```

Bộ thử PC đã chạy đường HTTPS cấp firmware, công cụ rollout và handler HTTP của nút trong cùng một phép thử với phân vùng RAM. Các ca riêng kiểm tra HMAC, đích ESP32-S3, kích thước, SHA256 và thứ tự chọn slot. Chỉ log boot và version của Control thật mới chứng minh thao tác flash đã thành công.
