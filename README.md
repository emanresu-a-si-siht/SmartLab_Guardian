# SmartLab Guardian

Hệ thống giám sát phòng học cho bài tập lớn Internet of Things, dùng hai Yolo UNO ESP32-S3 và một gateway trên PC. Bo Sensor đo DHT20, ánh sáng và PIR. Bo Control nhận ESP-NOW, điều khiển đèn, quạt và cửa gió. PC cung cấp dashboard, lưu sự kiện, chạy mô hình kNN và nối hai thiết bị con với CoreIOT.

**CO3037 – Internet of Things, HK261 · Lớp L02 · Nhóm 2412712_2412040_2412298**

- Lê Huỳnh Gia Phúc (2412712), Đỗ Lê Nhật Minh (2412040), Nguyễn Thái Ngọc (2412298).
- [Video demo hệ thống SmartLab Guardian](https://drive.google.com/file/d/16ME1bPOtN6oaD4Hae0-hI0l0dM6QgRoW/view?usp=drive_link)
- [Dashboard CoreIOT – SmartLab Guardian V2](https://app.coreiot.io/dashboard/86b89db0-f2be-11f1-8f3c-9d5fb269b645?publicId=8acfcbc0-ccef-11f1-93c2-abfd9e7a28d9)

Dashboard có thể hiển thị dữ liệu lịch sử hoặc trạng thái offline khi Gateway hoặc phần cứng ngừng hoạt động. Link công khai không bảo đảm quyền xem mọi dữ liệu hoặc quyền gửi RPC; thao tác điều khiển cần tài khoản được cấp quyền.

## Kiến trúc và tính năng

```mermaid
flowchart LR
  S["Sensor: DHT20 / ADC / PIR"] -->|ESP-NOW S1| C["Control: đèn, quạt, servo, LCD, IR"]
  C -->|ACK A1| S
  S <-->|HTTP state/RPC| G["Gateway PC: kNN, SQLite, local dashboard"]
  C <-->|HTTP state/RPC| G
  G <-->|MQTT Gateway API / RPC| CL["CoreIOT: 2 child, V1/V2, RuleChain, Notification"]
  CL -->|Gói OTA qua HTTPS và PC| G
  G -->|OTA qua LAN| C
```

- AUTO dùng hysteresis nhiệt 30/28 °C, ánh sáng 30/40% và giữ chuyển động 12 s; MANUAL điều khiển tải, kể cả khi Sensor offline (Control 1.0.5 trở lên); SECURITY chốt cảnh báo PIR. Mất mẫu ESP-NOW 10 s: AUTO tắt tải, SECURITY báo lỗi riêng, MANUAL vẫn nhận lệnh nếu đường điều khiển còn hoạt động.
- Control cung cấp Webserver tại bo (T07), LCD1602 và IR học phím. Gateway local (T08/T10) dùng SQLite ghi sự kiện (N06), kNN một lớp trên CPU (T09) và dashboard loopback.
- CoreIOT nhận telemetry và RPC hai chiều (T11/T15); RuleChain tạo/xóa alarm nhiệt, xâm nhập và mất RF (T12); cấu hình notification nhiệt (T13). OTA qua PC xác thực ảnh và kiểm tra phiên bản sau boot (T14).
- Phiên bản build: Sensor 1.0.0, Control 1.0.5, control_ota 1.2.4. Video ghi nhận OTA 1.2.4 → 1.2.5; chưa tìm thấy nguồn/ảnh 1.2.5 tương ứng trong các branch được kiểm tra. Không dùng ảnh 1.1.0 lưu trong firmware/release để demo bản hiện tại.

## Mở dự án PlatformIO

Mở thư mục chứa `platformio.ini` trong VS Code + PlatformIO. Chạy `pio run -e sensor -e control -e control_ota` để build firmware cảm biến, điều khiển và ảnh OTA. Quy trình nạp hai bo Yolo UNO và cấp khóa nằm trong [hướng dẫn phần cứng](docs/phan_cung.md). Gateway trên PC và mô phỏng dùng Python.

## Chạy ngay trên PC

Clone bằng `git clone https://github.com/emanresu-a-si-siht/SmartLab_Guardian.git`, vào thư mục `SmartLab_Guardian` rồi mở terminal. Dùng Python 3.11 trở lên. Gateway, mô phỏng và bộ kiểm thử Python chỉ dùng thư viện chuẩn.

```sh
python -m gateway.app --demo
```

Mở **http://127.0.0.1:8765** trên cùng máy. Windows có thể dùng `py -3` thay cho `python`. Chế độ này khởi chạy hai nút HTTP, một broker MQTT kiểm thử trên loopback và SQLite ở `runtime/bench.sqlite`. Giao diện ghi rõ nguồn mô phỏng. Nhấn Ctrl+C để dừng. Khi mở lại cùng tệp SQLite, nhật ký cũ vẫn còn.

1. Chọn **Nhiệt độ trên 30 °C** rồi **Áp dụng**. Quan sát quạt và cửa gió ở AUTO. Chọn **Nhiệt độ giữa hai ngưỡng**, rồi **Nhiệt độ dưới 28 °C**.
2. Chọn **MANUAL**, nhấn nút quạt hoặc đèn. Chuyển **SECURITY**, chọn **Chuyển động khi bảo vệ**. Xác nhận tại bo, rồi trả cảm biến về bình thường. Trong nhật ký, **Đã xem** ghi thời điểm người dùng xem sự kiện.
3. Chọn **RPC thử đến Sensor**. Broker gửi lệnh qua MQTT, gateway điều phối đến Sensor, giao diện hiện ID và chu kỳ mới sau phản hồi.
4. Chọn **Ngắt nút cảm biến** trong ít nhất 12 giây rồi khôi phục. Quan sát hai sự kiện mất LAN và quá hạn ESP-NOW.

## Chạy với hai bo và CoreIOT

Chuẩn bị hai Yolo UNO ESP32-S3 (flash ≥8 MiB), DHT20, ánh sáng analog, PIR, Tiny RGB, driver quạt, servo, LCD1602 và IR; dùng mạng 2,4 GHz cố định cùng kênh, tắt AP isolation. Tham khảo bảng GPIO, nguồn thấp áp và cách kết nối trong [hướng dẫn phần cứng](docs/phan_cung.md). Thay COM5/COM6 bằng cổng thực tế; chỉ nạp đúng vai trò.

```sh
pio run -e sensor -e control -e control_ota
pio device list
pio run -e sensor -t upload --upload-port COM5
pio run -e control -t upload --upload-port COM6
pio device monitor -p COM5 -b 115200
python -m pip install pyserial
```

Gửi `SLG INFO` trên từng Serial Monitor để lấy MAC STA, sau đó đóng monitor. Thay MAC và SSID ví dụ bên dưới bằng giá trị thực tế; lệnh provision hỏi mật khẩu riêng. Nếu đã có keys, tái sử dụng thay vì tạo lại. Kiểm tra GPIO, lightDark/lightBright và servo trong file cấu hình trước khi deploy.

```sh
python -m tools.provision --ssid TEN_WIFI --sensor-mac 02:11:22:33:44:51 --controller-mac 02:11:22:33:44:52 --channel 6
python -m tools.deploy_node --port COM5 --board runtime/keys/sensor.json
python -m tools.deploy_node --port COM6 --board runtime/keys/controller.json
```

Sao chép `gateway/config.example.json` thành `runtime/gateway.json`; điền URL LAN hai bo, mqtt.host, port và tls đúng listener. Tệp khóa do provision tạo: `runtime/keys/gateway-secrets.json`. Không commit toàn bộ runtime. Kiểm tra vai trò và online trong `/api/snapshot` ở chế độ local-only; mở web bo bằng IP Control, nhập lanKey nếu cần.

Trên CoreIOT tạo SLG-Gateway, bật Is gateway, lấy token và đặt biến môi trường `SLG_GATEWAY_TOKEN` an toàn (Bash: `read -rs SLG_GATEWAY_TOKEN && export SLG_GATEWAY_TOKEN`; PowerShell: dùng Get-Credential). Chạy Gateway, kiểm tra SLG-Sensor/SLG-Control được đăng ký đúng tên và telemetry xuất hiện. Import V1 từ `coreiot/SmartLab.dashboard.json`; V2 import Widget Type `SmartLab.overview.v2.widget.json` trước rồi dashboard `SmartLab.dashboard.v2.json`, kiểm tra hai alias. Import `SmartLab.rulechain.json` và nối nhánh Post telemetry từ Root Rule Chain, giữ Save Timeseries. Trong Notification Center tạo recipient group, template Web và rule Alarm Created loại SLG_HIGH_TEMP/MAJOR theo `notification.json`. Khi thử với tài khoản được cấp quyền, xác nhận RPC two-way `getState`, `setSamplePeriod` (2000–5000 ms), `setMode "MANUAL"` và lệnh tải. Chỉ thao tác tải khi phần cứng an toàn.

OTA: build control_ota, tải riêng `.pio/build/control_ota/firmware.bin` vào package SmartLab-PlatformIO-Control 1.2.4 SHA256 và gán cho SLG-Control nếu phiên bản đang chạy thấp hơn. Đặt token thiết bị Control riêng trong `SLG_CONTROL_DEVICE_TOKEN`. Chỉ chạy lệnh dưới khi thực sự được phép cập nhật bo, nguồn ổn định; đối chiếu UPDATED, firmwareVersion và bootPartition sau boot.

```sh
python -m tools.ota_from_coreiot --cloud https://app.coreiot.io --node http://IP_CONTROL --secrets runtime/keys/gateway-secrets.json
```

Chi tiết cấu hình, IR, fail-safe và nghiệm thu: [Phần cứng](docs/phan_cung.md), [CoreIOT](docs/coreiot.md), [Dashboard V2](docs/coreiot_dashboard_v2.md).

```sh
python -m gateway.app --config runtime/gateway.json --secrets runtime/keys/gateway-secrets.json --local-only
python -m gateway.app --config runtime/gateway.json --secrets runtime/keys/gateway-secrets.json
```

Chạy lần lượt, dừng tiến trình thứ nhất trước khi chạy lệnh thứ hai. Lệnh thứ hai đọc biến môi trường `SLG_GATEWAY_TOKEN`. Địa chỉ hai bo và endpoint MQTT thuộc về mạng của nhóm. Cổng 8883 trong cấu hình mẫu dành cho listener TLS được tenant hỗ trợ.

**T15 – IoT Gateway trên CoreIOT đồng bộ với IoT Gateway local (2,0 điểm).** Trên CoreIOT, `SLG-Gateway` đại diện cho gateway chạy trên PC và có hai thiết bị con là `SLG-Sensor` và `SLG-Control`. PC gửi số đo và trạng thái lên đúng thiết bị con. Ở chiều xuống, PC nhận lệnh từ CoreIOT, chuyển qua LAN đến bo đích và gửi lại kết quả thực thi. Dashboard có hai ô gửi lệnh, **RPC cảm biến** để đổi chu kỳ đo và **RPC điều khiển** để chuyển chế độ hoặc bật quạt. Các bước đối chiếu giữa bo và CoreIOT nằm trong [hướng dẫn T15](docs/coreiot.md#t15).

## Chạy kiểm thử và đo lại

```sh
python -m unittest discover -s tests -v
node tests/rulechain.mjs
node tests/dashboard_v2.mjs
node --check gateway/web/ui.js
python -m tools.measure --out runtime/evidence
```

Lệnh thứ hai dùng Node.js 18+ để chạy bộ lọc JavaScript trong chính file RuleChain. Dữ liệu trong `evidence/` là log phiên PC cũ; không coi là kết quả run mới nhất. CI #38 trên main (d2ab3b82, ngày 20/12/2026 giờ Việt Nam) build cả ba firmware và 40/40 unittest thành công; RuleChain, cú pháp web và measure đạt. Kết quả đo chỉ là loopback/mô phỏng. Lệnh đo lại sinh CSV riêng. Để huấn luyện lại với CSV hai cột `temperature,humidity` của phòng ở trạng thái bình thường, chạy lệnh bên dưới rồi truyền `--model runtime/model.json` cho gateway. Giữ một phiên đo khác để đánh giá.

```sh
python -m tools.train_model data/synthetic_normal.csv runtime/model.json --source synthetic_normal.csv
```

## Thành phần bàn giao

| Đường dẫn | Nội dung |
| --- | --- |
| `report/` | Bản báo cáo trong gói ban đầu (lưu lịch sử); sử dụng báo cáo PDF cuối do nhóm nộp trên LMS |
| `demo/SmartLab_demo_PC.mp4` | 05:09 hoạt động phần mềm, dựng từ phản hồi HTTP và nhật ký thật của lần chạy mô phỏng |
| `firmware/` | Firmware PlatformIO Arduino C++ cho hai vai trò, điều khiển, web tại bo, giao thức ESP-NOW, ghi ảnh OTA |
| `gateway/` | Gateway PC, giao diện web, SQLite, MQTT hai chiều, mô hình kNN đã huấn luyện |
| `coreiot/` | Template gốc, dashboard sinh từ template, RuleChain nhập được và phiếu cấu hình notification |
| `tools/`, `tests/`, `data/` | Cấp cấu hình, nạp bo, OTA, đo thực địa, huấn luyện và bộ dữ liệu tổng hợp |
| `evidence/` | Log kiểm thử, 100 lần RPC, thử giao thức, số liệu AI, vết MQTT và phiên quay |
| `docs/doi_chieu_dac_ta.md` | Ánh xạ FR01–FR09 từ đặc tả đầu vào sang phương án theo thông báo |
| `docs/nghiem_thu.md` | Danh sách cảnh cần quay trên bo thật, cách chốt báo cáo, GitHub và LMS |

## Phạm vi điểm

Các mã T06–T15 có tổng trọng số thiết kế **12,0**. Thông báo giới hạn phần công nghệ ở 8, báo cáo ở 2 và nâng cao ở 1, với điểm BTL cuối cùng tối đa 10. N06 là dashboard riêng có phát hiện và lưu sự kiện. Hai bảng trong báo cáo phân biệt trọng số dự kiến với minh chứng đã có. Log PC chưa xác nhận ESP-NOW trên sóng, hoạt động tải vật lý, tài khoản CoreIOT, notification thực nhận hay cập nhật flash trên bo.

## Nộp bài

Repo đã public. PDF nộp theo tên `L02_2412712_2412040_2412298_BaoCaoIoT.pdf`, cùng URL GitHub và video demo trên LMS tuần 16. Bản báo cáo cũ trong report/ chỉ được giữ để truy xuất lịch sử; không dùng để nộp thay bản mới. Không chia sẻ token, khóa, mật khẩu. Không coi điểm tự đánh giá là điểm chính thức.

## Nguồn gốc

Ý tưởng phòng học, ba chế độ, hai Yolo UNO kế thừa đặc tả SmartLab Guardian; Arduino-ESP32, ESP-NOW, Gateway API và widget nền tảng là các thành phần kế thừa. Nhóm sử dụng AI hỗ trợ lập trình, mô hình thử, bộ kiểm thử, soạn báo cáo và biên tập. Hình ảnh và thử nghiệm thực tế do nhóm thực hiện; phạm vi AI được khai báo trong báo cáo.
