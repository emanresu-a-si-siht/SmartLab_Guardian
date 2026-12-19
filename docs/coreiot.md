# Cấu hình CoreIOT và nghiệm thu từ xa

## Gateway và hai thiết bị con

`SLG-Gateway` là thiết bị trên CoreIOT đại diện cho gateway chạy trên PC. Hai thiết bị con `SLG-Sensor` và `SLG-Control` lần lượt đại diện cho bo cảm biến và bo điều khiển trong LAN. PC dùng token của gateway để trao đổi dữ liệu và lệnh cho cả hai bo.

Chạy các lệnh từ thư mục chứa `platformio.ini` với Python 3.11 trở lên. Trước khi kết nối tenant, nạp và cấp khóa cho hai bo theo [hướng dẫn phần cứng](phan_cung.md). Bước cấp khóa tạo `runtime/keys/gateway-secrets.json`.

1. Nếu chưa có `runtime/gateway.json`, sao chép [cấu hình mẫu](../gateway/config.example.json) tới đường dẫn này. Trong `nodes`, điền URL LAN của từng bo, ví dụ `http://192.168.1.41` cho Sensor. Trong `mqtt.host`, chỉ điền tên máy chủ, ví dụ `app.coreiot.io`. Đặt `mqtt.port` và `mqtt.tls` theo listener của tenant. Mẫu dùng cổng 8883 và TLS. Nếu lớp cấp listener TCP 1883, dùng cổng 1883 và `false`. Nếu tenant dùng CA nội bộ, đặt `mqtt.ca` thành đường dẫn tệp PEM trên PC.
2. Chạy gateway ở chế độ LAN và mở `http://127.0.0.1:8765/api/snapshot`. Kiểm tra `source` bằng `hardware`, cả hai nút có `online=true` và `state.role` lần lượt là `sensor` và `controller`. Nếu một nút chưa lên, kiểm tra IP và khóa LAN của đúng bo. Dừng tiến trình bằng Ctrl+C trước bước tiếp theo.

   ```sh
   python -m gateway.app --config runtime/gateway.json --secrets runtime/keys/gateway-secrets.json --local-only
   ```

3. Trên tenant được cấp, tạo **SLG-Gateway**, bật **Is gateway** và lấy access token. Nếu đã có thiết bị cùng tên trong tenant dùng chung, xác nhận cả gateway và hai tên con thuộc nhóm trước khi kết nối. Đặt token trong terminal sẽ chạy gateway. Với PowerShell, dùng `$env:SLG_GATEWAY_TOKEN = (Get-Credential -UserName 'SLG-Gateway' -Message 'Nhập access token vào ô Password').GetNetworkCredential().Password`. Với Bash, dùng `read -rs SLG_GATEWAY_TOKEN && export SLG_GATEWAY_TOKEN`. Khởi động gateway trong cùng terminal bằng lệnh sau.

   ```sh
   python -m gateway.app --config runtime/gateway.json --secrets runtime/keys/gateway-secrets.json
   ```

4. Đợi `cloud="connected"` và `cloudTransfers` tăng trong snapshot. Sau khi đọc thành công từng bo, gateway đăng ký **SLG-Sensor** (kiểu `SmartLab Sensor`) và **SLG-Control** (kiểu `SmartLab Controller`). Trong **Latest telemetry**, đối chiếu `bootId`, `seq` và số đo trên Sensor, `mode` và `fanOn` trên Control với trạng thái tại PC.
5. Ở **Shared attributes** của **SLG-Sensor**, đặt `samplePeriodMs` bằng số nguyên `3000`. Kiểm tra `appliedSamplePeriodMs=3000` trong **Client attributes** và `samplePeriodMs=3000` trong telemetry. Khi kết nối lại, gateway đăng ký lại các nút đang online, đọc lại chu kỳ mong muốn của Sensor và gửi trạng thái mới nhất. Các mẫu Sensor mà PC đã thu trong thời gian mất WAN vẫn tra được trong `runtime/lab.sqlite`.

| Chiều | Topic có tiền tố v1/gateway/ | Ý nghĩa |
| --- | --- | --- |
| PC → server | connect, disconnect | Thông báo trạng thái LAN của từng child |
| PC → server | telemetry | Theo khóa tên child, mỗi mẫu có ts mili giây Unix và values |
| Hai chiều | rpc | Xuống gồm device, data.id, data.method, data.params. Trả cùng topic với device, id và data.ok/state/error |
| Hai chiều | attributes | PC công bố `role`, `firmwareVersion` và chu kỳ đã áp dụng. Server gửi thay đổi của shared attribute. |
| PC → server | attributes/request | Đọc `samplePeriodMs` khi Sensor được đăng ký. |
| Server → PC | attributes/response | Trả giá trị thuộc tính đã yêu cầu. |

Các topic trong bảng dùng chung tiền tố `v1/gateway/`. [Tham chiếu MQTT Gateway API](https://thingsboard.io/docs/reference/gateway-mqtt-api/)

<a id="t15"></a>
## Kiểm tra đồng bộ hai chiều (T15)

Để gửi lệnh từ hai ô RPC trong bảng, nhập dashboard theo [hướng dẫn T11](#t11) và chọn chế độ **two-way**.

| Kiểm tra | Thao tác trên hệ thống của nhóm | Minh chứng quan sát được |
| --- | --- | --- |
| Gateway và thiết bị con | Mở thiết bị `SLG-Gateway` và xem các thiết bị liên kết sau khi PC đã đọc được cả hai bo. | CoreIOT hiển thị gateway cùng `SLG-Sensor` và `SLG-Control`. |
| Dữ liệu từ LAN lên CoreIOT | Thay đổi nhiệt độ hoặc ánh sáng tại Sensor. Đối chiếu `seq` và số đo trên PC với **Latest telemetry** của `SLG-Sensor`. Mở `SLG-Control` để xem `mode` và `fanOn`. | Mẫu mới xuất hiện dưới đúng tên thiết bị con. Lưu tên, thời điểm và giá trị ở hai đầu. |
| Lệnh từ CoreIOT xuống Sensor | Tại ô **RPC cảm biến**, gửi `setSamplePeriod 4000` sau khi xác nhận chu kỳ hiện tại khác 4000 ms. | Sensor đổi chu kỳ sang 4 giây. Trạng thái tại bo và telemetry `samplePeriodMs` của `SLG-Sensor` cùng bằng 4000. |
| Lệnh từ CoreIOT xuống Control | Khi `sensorOnline=true`, tại ô **RPC điều khiển**, gửi `setMode "MANUAL"`. Đặt quạt về tắt rồi gửi `setFan true`. | Quan sát quạt bật tại bo Control. RPC trả `ok=true` và `state.fanOn=true`. Telemetry của `SLG-Control` cập nhật `fanOn=true`. |

Với RPC hai chiều, đối chiếu tên thiết bị và ID giữa yêu cầu và phản hồi trong vết MQTT. Gateway trả kết quả sau khi bo xử lý lệnh. Ghi hình danh sách thiết bị, giá trị trước/sau trên CoreIOT và thao tác tại bo để nghiệm thu T15.

Tệp `evidence/t15_loopback.jsonl` ghi phiên mô phỏng trên PC, gồm bản tin đăng ký, số đo, ba cặp RPC yêu cầu–phản hồi, trạng thái đọc trực tiếp qua HTTP và telemetry sau mỗi lệnh. Chạy lại phép thử bằng `python -m unittest tests.test_stack.Integration.test_two_device_rpc_applied_and_rejected -v`.

<a id="t11"></a>
## T11 dùng template và điều khiển

Bản cơ sở là `coreiot/room.template.json` do dự án cung cấp. Bản mở rộng `coreiot/SmartLab.dashboard.json` giữ đồ thị lịch sử, thêm alias theo tên hai thiết bị con, bảng môi trường/AI, bảng trạng thái và một ô RPC cho mỗi bo. Import bản mở rộng ở **Dashboards → Add → Import**. Có thể so sánh bản cơ sở với bản mở rộng để chứng minh quá trình sử dụng template. Nếu lớp đã cấp template trên CoreIOT, xuất bản đó rồi chạy bộ ghép để giữ các widget và bố cục sẵn có.

```sh
python -m tools.compose_dashboard coreiot/room.template.json runtime/SmartLab.dashboard.json
```

Nếu giảng viên yêu cầu template có sẵn của nền tảng, dùng bản lớp cung cấp hoặc **Temperature & Humidity sensors** nếu tenant hỗ trợ. Xuất dashboard của template, thay đối số đầu trong lệnh ghép bằng tệp export rồi import kết quả dưới tên mới. Gán alias sensor của dashboard gốc vào SLG-Sensor, giữ alias Control do bộ ghép thêm. Lưu hai bản export trước và sau khi sửa để chứng minh phần kế thừa. [Mẫu Temperature & Humidity sensors của ThingsBoard](https://thingsboard.io/iot-hub/solution-templates/temperature-sensors/)

Kiểm tra alias trong Entity aliases trả đúng một thiết bị. Widget hệ thống phải tương thích với phiên bản tenant. Nếu widget legacy basic_timeseries bị đánh dấu thiếu, thay bằng biểu đồ Time series chart của tenant và gán alias Sensor, các key temperature, humidity. Trong RPC Debug Terminal, chọn **two-way**. Nếu widget của tenant yêu cầu lệnh văn bản, dùng mẫu `setMode "MANUAL"` và `setFan true`. Nếu dùng RPC test hoặc widget có hai trường riêng, điền tên method và tham số JSON đúng kiểu theo bảng.

| Child | Method | Giá trị params JSON | Kết quả quan sát |
| --- | --- | --- | --- |
| SLG-Sensor hoặc SLG-Control | getState | `null` | Trả trạng thái hiện hành của bo đích trong `state` |
| SLG-Control | setMode | "AUTO", "MANUAL" hoặc "SECURITY" | mode đổi trong telemetry |
| SLG-Control | setFan / setLight / setVent | true hoặc false | Bo nhận trong MANUAL, kể cả mất Sensor từ Control 1.0.5; bảo trì từ chối |
| SLG-Control | ackAlarm | true | Khi có báo động, kiểm tra `alarmAcknowledged`. Nếu PIR đã hạ và dữ liệu Sensor còn mới, `alarmActive` và `alarmAcknowledged` cùng về false. |
| SLG-Sensor | setSamplePeriod | Số nguyên 2000–5000 | Nhịp lấy mẫu và trường samplePeriodMs cùng đổi |

## T12 RuleChain và T13 notification

Nhập [SmartLab.rulechain.json](../coreiot/SmartLab.rulechain.json) qua màn hình Rule chains. Trong Root Rule Chain của tenant, nối **Post telemetry** của nút Message Type Switch tới một nút **Rule Chain** trỏ đến SmartLab Guardian. Giữ nhánh Save Timeseries hiện có. RuleChain con kiểm tra đúng tên child, role và loại bản tin trước khi xét điều kiện.

| Alarm | Mở | Kết thúc |
| --- | --- | --- |
| SLG_HIGH_TEMP, MAJOR | Sensor hợp lệ và nhiệt độ ≥ 30 °C | Sensor hợp lệ và nhiệt độ ≤ 28 °C |
| SLG_INTRUSION, CRITICAL | Control báo alarmActive=true | Control báo alarmActive=false |
| SLG_RF_OFFLINE, WARNING | Control báo sensorOnline=false | Control báo sensorOnline=true |

Trong Notification Center, tạo recipient group chứa tài khoản sẽ nhận thử. Tạo template Web theo [phiếu cấu hình notification](../coreiot/notification.json), rồi tạo Notification Rule loại **Alarm** với sự kiện **Created**, loại **SLG_HIGH_TEMP** và độ nghiêm trọng **MAJOR**. Gán template và nhóm nhận.

Bắt đầu khi Sensor có số đo hợp lệ ≤ 28 °C và alarm nhiệt đã đóng. Lần lượt cho CoreIOT nhận các mức 31, 32, 29, 27, 31 °C. Đợi số đo của từng bước xuất hiện trên tenant trước khi chuyển bước. Ở 31 °C đầu tiên alarm mở, qua 32 và 29 °C alarm vẫn mở, ở 27 °C alarm đóng, và ở 31 °C cuối alarm mới được tạo. Mở biểu tượng chuông của tài khoản nhận, đối chiếu hai thông báo với hai lần tạo alarm. Ghi lại thời gian và thiết bị nguồn. ACK nhật ký SQLite, ACK trạng thái trên bo và ACK alarm trên tenant là ba thao tác riêng.

## T14 OTA qua CoreIOT

1. Control đang chạy firmware PlatformIO 1.0.5 (hoặc bản cũ nếu chưa cập nhật) từ slot đang chạy và trả firmwareVersion trong /api/state. Kiểm tra bootPartition qua API. Ghi lại version, boot partition và một RPC thành công.
2. Chỉ OTA khi người vận hành cho phép và ảnh mới hơn firmware đang chạy. Trong OTA updates trên CoreIOT, tạo firmware package có title chính xác `SmartLab-PlatformIO-Control`, version `1.2.4`, checksum SHA256. Build `pio run -e control_ota` và chọn `.pio/build/control_ota/firmware.bin`. Tệp `firmware/release/control-1.1.0-ota.bin` là ảnh cũ giữ cho kiểm thử hồi quy, không chứa các cập nhật Tiny RGB, LCD và IR; không dùng để demo bản cập nhật. Gán package cho **SLG-Control**, loại thiết bị/profile tương ứng. Không tải ảnh USB gộp vào OTA. Video nghiệm thu ghi nhận 1.2.4 → 1.2.5; các branch được kiểm tra chưa cung cấp nguồn tạo ảnh 1.2.5, vì vậy không gán nhãn 1.2.5 cho ảnh build 1.2.4.
3. Lấy **device access token của riêng SLG-Control** và đặt vào `SLG_CONTROL_DEVICE_TOKEN`. Chạy công cụ bên dưới từ PC đã cấp khóa. Công cụ lấy thuộc tính và ảnh được gán qua HTTPS của tenant, rồi chuyển ảnh đã xác thực qua LAN và kiểm tra lại phiên bản sau khi bo khởi động. Đây là lệnh bắt đầu một lần cập nhật có chủ đích.
4. Theo dõi DOWNLOADING, DOWNLOADED, VERIFIED, UPDATING, UPDATED. Ảnh sai chip, sai SHA256/HMAC, thiếu byte hoặc version cũ bị từ chối. Giữ nguồn ổn định, quay việc nạp qua Wi-Fi và thử lại cảm biến, đèn/quạt, RPC sau boot. Nếu thất bại, kiểm tra nguồn, khóa và hai slot OTA, rồi dùng quy trình phục hồi USB trong hướng dẫn phần cứng.

```sh
python -m tools.ota_from_coreiot --cloud https://app.coreiot.io --node http://IP_CONTROL --secrets runtime/keys/gateway-secrets.json
```

Theo dõi `DOWNLOADING → DOWNLOADED → VERIFIED → UPDATING → UPDATED`. Ảnh sai chip, sai SHA256/HMAC, thiếu byte hoặc version cũ bị từ chối. Giữ nguồn ổn định khi nạp. Khi công cụ báo `UPDATED`, gửi lại `getState`, kiểm tra `firmwareVersion=1.2.4` (hoặc đúng phiên bản package mới hơn đã gán) và ghi tên phân vùng mới. Đối chiếu với `fw_state` và `current_fw_version` trong telemetry của **SLG-Control**, rồi thử lại cảm biến, đèn/quạt và RPC sau boot. Nếu cập nhật thất bại, kiểm tra phiên bản đang chạy, package được gán, khóa và nguồn của bo trước khi quyết định nạp lại qua USB.

## Kiểm tra lại trên PC

```sh
python -m unittest discover -s tests -v
node tests/rulechain.mjs
node tests/dashboard_v2.mjs
```

Bộ thử Python đối chiếu dashboard với template, chạy RPC qua MQTT và HTTP trên loopback, và thử OTA qua HTTPS với phân vùng RAM. Hai ca HTTPS cần `openssl` trên PATH. Phép so sánh quy tắc AUTO bằng C++ cần `g++`. Node.js chạy các bộ lọc trong tệp RuleChain. Khi nghiệm thu trên hệ thống thật, lưu thêm thông báo nhận trên tài khoản, log boot, kết quả RPC và hình ảnh cơ cấu sau cập nhật theo [kịch bản nghiệm thu](nghiem_thu.md).
