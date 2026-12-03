# SmartLab Guardian

Hệ thống giám sát phòng học cho bài tập lớn Internet of Things, dùng hai Yolo UNO ESP32-S3 và một gateway trên PC. Bo Sensor đo DHT20, ánh sáng và PIR. Bo Control nhận ESP-NOW, điều khiển đèn, quạt và cửa gió. PC cung cấp dashboard, lưu sự kiện, chạy mô hình kNN và nối hai thiết bị con với CoreIOT.


## Mở dự án PlatformIO

Mở thư mục chứa `platformio.ini` trong VS Code + PlatformIO. Chạy `pio run -e sensor -e control -e control_ota` để build firmware cảm biến, điều khiển và ảnh OTA. Quy trình nạp hai bo Yolo UNO và cấp khóa nằm trong [hướng dẫn phần cứng](docs/phan_cung.md). Gateway trên PC và mô phỏng dùng Python.

## Chạy ngay trên PC

Giải nén, mở terminal tại thư mục chứa README này. Dùng Python 3.11 trở lên. Gateway, mô phỏng và bộ kiểm thử Python chỉ dùng thư viện chuẩn.

```sh
python -m gateway.app --demo
```

Mở **http://127.0.0.1:8765** trên cùng máy. Windows có thể dùng `py -3` thay cho `python`. Chế độ này khởi chạy hai nút HTTP, một broker MQTT kiểm thử trên loopback và SQLite ở `runtime/bench.sqlite`. Giao diện ghi rõ nguồn mô phỏng. Nhấn Ctrl+C để dừng. Khi mở lại cùng tệp SQLite, nhật ký cũ vẫn còn.

1. Chọn **Nhiệt độ trên 30 °C** rồi **Áp dụng**. Quan sát quạt và cửa gió ở AUTO. Chọn **Nhiệt độ giữa hai ngưỡng**, rồi **Nhiệt độ dưới 28 °C**.
2. Chọn **MANUAL**, nhấn nút quạt hoặc đèn. Chuyển **SECURITY**, chọn **Chuyển động khi bảo vệ**. Xác nhận tại bo, rồi trả cảm biến về bình thường. Trong nhật ký, **Đã xem** ghi thời điểm người dùng xem sự kiện.
3. Chọn **RPC thử đến Sensor**. Broker gửi lệnh qua MQTT, gateway điều phối đến Sensor, giao diện hiện ID và chu kỳ mới sau phản hồi.
4. Chọn **Ngắt nút cảm biến** trong ít nhất 12 giây rồi khôi phục. Quan sát hai sự kiện mất LAN và quá hạn ESP-NOW.

## Chạy với hai bo và CoreIOT

Thực hiện theo [hướng dẫn phần cứng](docs/phan_cung.md) để xác định MAC STA, cấu hình khóa, nạp runtime và ứng dụng. Trong [hướng dẫn CoreIOT](docs/coreiot.md), tạo gateway, đặt Access Token, nhập dashboard và RuleChain, thiết lập notification. Tệp khóa riêng nằm trong `runtime/keys`.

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
python -m tools.measure --out runtime/evidence
```

Lệnh thứ hai dùng Node.js 18+ để chạy bộ lọc JavaScript trong chính file RuleChain. Kết quả của lần chạy đã đóng gói ở `evidence/`. Lệnh đo lại sinh CSV riêng. Để huấn luyện lại với CSV hai cột `temperature,humidity` của phòng ở trạng thái bình thường, chạy lệnh bên dưới rồi truyền `--model runtime/model.json` cho gateway. Giữ một phiên đo khác để đánh giá.

```sh
python -m tools.train_model data/synthetic_normal.csv runtime/model.json --source synthetic_normal.csv
```

## Thành phần bàn giao

| Đường dẫn | Nội dung |
| --- | --- |
| `report/` | Báo cáo PDF 6 phần, bản Word chỉnh sửa được, bảng tự đánh giá và bảng phân công |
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

## Kho Git

Bản sao Git trong `depot/SmartLab_Guardian.bundle` giữ mã nguồn, tài liệu, commit khởi tạo, lần bổ sung T15 và lần chuyển sang PlatformIO, có ghi tác giả AI. Chạy `git clone depot/SmartLab_Guardian.bundle ../SmartLab_Git` để làm việc tiếp và đẩy lên repo của nhóm.

## Bản nộp của nhóm

Tệp Word để sẵn vị trí điền mã lớp, nhóm, họ tên/MSSV, đóng góp, URL GitHub và URL video. Hoàn thiện theo mẫu chính thức của lớp, thay các vị trí này, bổ sung số liệu trên bo, xuất `[Mã lớp]_[Mã nhóm]_BaoCaoIoT.pdf`. Commit theo từng phần việc do thành viên thực sự thực hiện. Repo cần public hoặc cấp quyền giảng viên. Tuần 16 nộp PDF, liên kết GitHub và video trên LMS.

## Nguồn gốc

Ý tưởng phòng học, ba chế độ và hai Yolo UNO kế thừa đặc tả SmartLab Guardian được cung cấp. Cấu trúc tiêu chí lấy từ thông báo BTL của môn học. Arduino-ESP32, ESP-NOW, Gateway API và widget nền tảng là các thành phần kế thừa. Mã nguồn ứng dụng, gateway, mô hình thử, giao diện, bộ kiểm thử và hồ sơ trong gói được soạn với trợ giúp AI. Tài liệu kỹ thuật và phạm vi sử dụng AI được ghi trong báo cáo.
