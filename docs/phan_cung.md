# Lắp và chạy hai Yolo UNO

## Chuẩn bị

Hai Yolo UNO ESP32-S3, hai cáp USB dữ liệu, DHT20, module ánh sáng analog, PIR, module quạt có driver nhận logic 3,3 V, servo và nguồn tải phù hợp. Dùng module Tiny RGB (4 LED NeoPixel) ngoài làm đèn phòng; trong SECURITY, Tiny RGB và NeoPixel tích hợp trên Control cùng báo động. PC và hai bo cùng mạng 2,4 GHz, router cố định kênh (mặc định 6), tắt AP/client isolation. Ví dụ OTA đã chọn biến thể Yolo UNO có flash ít nhất 8 MiB theo cấu hình flash của template Yolo UNO, chẳng hạn module ghi N16R8. Đọc chữ in trên module và dung lượng do esptool báo trước khi chọn ảnh firmware.

| Nút | Tín hiệu | GPIO SoC trong cấu hình mẫu | Kiểm tra khi lắp |
| --- | --- | ---: | --- |
| Sensor | SDA / SCL của DHT20 | 11 / 12 | Quét I²C ở 100 kHz, địa chỉ 0x38. Cấp theo module dùng logic 3,3 V. |
| Sensor | Ánh sáng ADC / PIR | 1 / 8 | Điện áp tín hiệu về ESP32 trong miền 3,3 V. Đo ADC khi tối và khi sáng để điền hai đầu mút. |
| Control | Tiny RGB ngoài / NeoPixel báo động tích hợp | 18 / 45 | Cắm Tiny RGB vào cổng trắng D9–D10, tín hiệu D9. Kiểm tra pinout đúng phiên bản bo. |
| Control | IN của module driver quạt | 10 | Driver kích mức cao. Cấp tải qua driver đúng dòng định mức. |
| Control | Tín hiệu PWM servo | 17 | PWM 50 Hz, bắt đầu 1000–1500 µs. Căn lại hai vị trí theo cơ cấu. |
| Control | LCD1602 SDA / SCL | 11 / 12 | I2C1, LCD HD44780 + PCF8574, mức logic 3,3 V. |
| Control | Mắt thu IR | 6 | Cổng D3 (đối chiếu pinout); logic 3,3 V. |

Tiny RGB dùng 4 LED GRB 800 kHz, sáng trắng mức 32/255 khi `lightOn` bật. GPIO18 là mặc định dự kiến cho D9; đối chiếu sơ đồ chân thực tế. Tham khảo [hướng dẫn OhStem](https://wiki.ohstem.vn/smart_home_uno/bat_tat_den) và [mẫu Arduino](https://wiki.ohstem.vn/yolo_uno/arduino_yolo_uno/led_rgb). Có thể đổi `roomPixelPin` trong `runtime/keys/controller.json` và nạp cấu hình lại. Cấu hình NVS cũ không có trường này tự dùng GPIO18; `lightPin` cũ không còn điều khiển đèn phòng. Không cần cấp lại khóa.

Các số là GPIO của SoC trong `board.example.json`. Tra sơ đồ chân đúng phiên bản Yolo UNO và lần dây SIG tới GPIO này, hoặc sửa số ở từng tệp cấu hình. Không diễn giải Dn trên đầu Grove thành GPIOn. Tắt nguồn khi cắm dây. Nối chung mass nguồn điều khiển với driver/servo. Chỉ dùng tải mô hình thấp áp. Tham khảo pinout Yolo UNO do nhà sản xuất cung cấp và tài liệu ESP32-S3 chính thức.

## Build và nạp bằng PlatformIO

Mở thư mục SmartLab_Guardian có platformio.ini trong VS Code và dùng PlatformIO Core CLI. Theo bài hướng dẫn VS Code và LAB2, dự án dùng template Yolo UNO (ESP32-S3), Arduino C++ và FreeRTOS. LAB3 hướng dẫn nối DHT20 qua SDA11/SCL12. WebServer và LAB1 CoreIOT cung cấp mẫu đọc trạng thái và điều khiển qua mạng.

```sh
pio run -e sensor -e control -e control_ota
pio device list
pio run -e sensor -t upload --upload-port COM5
pio run -e control -t upload --upload-port COM6
pio device monitor -p COM5 -b 115200
```

Thay cổng theo máy. Sao lưu các tệp trên bo trước khi chuyển từ MicroPython. Sau khi nạp, gửi dòng `SLG INFO` qua Serial Monitor ở từng bo để lấy MAC STA. Đóng Serial Monitor trước khi cấp cấu hình. Cài pySerial trên PC bằng `python -m pip install pyserial`. Cấu hình ghi vào NVS và được giữ qua OTA.

## Cấu hình và nạp ứng dụng

Thay hai địa chỉ ví dụ bằng MAC STA đã đọc. Lệnh cấp khóa hỏi mật khẩu Wi-Fi trong terminal và lưu tệp riêng vào `runtime/keys`. Trước khi nạp, chỉnh GPIO, mốc sáng/tối và hai độ rộng xung servo trong các tệp của từng bo.

```sh
python -m tools.provision --ssid TEN_WIFI --sensor-mac 02:11:22:33:44:51 --controller-mac 02:11:22:33:44:52 --channel 6
python -m tools.deploy_node --port COM5 --board runtime/keys/sensor.json
python -m tools.deploy_node --port COM6 --board runtime/keys/controller.json
```

Xem console `pio device monitor -p COM5 -b 115200` hoặc bảng DHCP của router để lấy IP. Log Wi-Fi in IP khi đã nối. Sao chép `gateway/config.example.json` thành `runtime/gateway.json`, thay hai URL thật. Mở `http://IP_CONTROL/` trong LAN, nhập `lanKey` của Control để thao tác T07. Giao diện trên PC tại cổng 8765 dùng địa chỉ loopback. Đặt chỗ DHCP cho 2 MAC để IP không đổi sau reboot.

## Kiểm tra Tiny RGB sau cập nhật

Tắt nguồn Control trước khi cắm Tiny RGB. Nạp lại môi trường `control` qua USB, giữ cấu hình NVS. Trên web Control, chọn MANUAL khi Sensor online rồi bật/tắt đèn: cả bốn LED ngoài phải sáng trắng/tắt; NeoPixel báo động không đổi. Thử AUTO với tối + PIR và mất Sensor quá 10 giây: lệnh chiếu sáng phải tuân theo logic hiện có. Nếu không sáng, kiểm tra nguồn 3,3 V, cổng, dây và ánh xạ GPIO; chưa coi trạng thái web là bằng chứng LED đã sáng thực tế.

## Kiểm tra báo động SECURITY (bổ sung từ Control 1.0.2 / OTA 1.2.1)

1. Khi Sensor online, chuyển SECURITY, để PIR về false và bảo đảm không có báo động đang chốt.
2. Kích PIR: `alarmActive=true`, `alarmAcknowledged=false`. Cả Tiny RGB (4 LED) và NeoPixel tích hợp nhấp nháy đỏ đồng bộ theo chu kỳ 1 giây (500 ms sáng, 500 ms tắt); giá trị kênh đỏ lần lượt 48/255 và 96/255.
3. Nhấn Xác nhận báo động khi PIR còn true: hai đèn sáng cam liên tục. Khi PIR về false, báo động kết thúc và cả hai tắt. Nếu xác nhận khi PIR đã false, báo động kết thúc ngay.
4. Kiểm tra báo động mới sau khi xóa; thử chuyển AUTO/MANUAL và điều khiển đèn trắng. Tiny RGB chỉ ưu tiên màu báo động trong SECURITY. LED tích hợp tiếp tục cảnh báo nếu báo động còn chốt. `lightOn` vẫn là lệnh chiếu sáng, không phản ánh ánh sáng báo động. Logic chốt/ACK và trạng thái an toàn giữ nguyên; báo động đang chốt không tự xóa khi Sensor offline, cả hai LED tắt trong bảo trì.

Không đổi chân GPIO hay cấu hình NVS cho thay đổi này. Kiểm thử native chỉ xác nhận màu/nhịp dự kiến; phải quan sát đèn vật lý khi nghiệm thu.

## LCD 1602 (bổ sung từ Control 1.0.3 / OTA 1.2.2)

Tắt nguồn, cắm LCD OhStem vào I2C1 của Control (SDA GPIO11/SCL GPIO12). Kiểm tra module 3,3 V; với backpack 5 V có pull-up lên 5 V cần chuyển mức phù hợp, không đưa 5 V vào GPIO ESP32. [Hướng dẫn OhStem](https://wiki.ohstem.vn/yolo_uno/yolo_uno_khoi_lenh/hien_thi/lcd_1602).

- Cấu hình cũ tự bật LCD với `lcdAddress=0` (dò 0x21, 0x27, 0x3F theo thứ tự). Chỉ dùng một LCD trên bus này, hoặc đặt địa chỉ 7 bit cụ thể trong `runtime/keys/controller.json` (33 = 0x21, 39 = 0x27, 63 = 0x3F), sau đó deploy lại cấu hình. `lcdSda`, `lcdScl` mặc định 11/12, `lcdEnabled=false` tắt tính năng. Driver dành cho PCF8574 với sơ đồ chân RS=P0, RW=P1, EN=P2, BL=P3, D4..D7=P4..P7.
- LCD không làm thay đổi ESP-NOW, RPC hay logic AUTO/MANUAL/SECURITY. Cập nhật tối đa mỗi 250 ms, chỉ ghi hàng thay đổi; giao tiếp ngoài khóa trạng thái, có timeout và thử lại sau 5 s nếu mất LCD. AUTO luân phiên số đo và trạng thái tải mỗi 3 giây; MANUAL hiển thị LED/F/V (1 bật/mở, 0 tắt/đóng); SECURITY hiển thị ROOM SECURE, INTRUDER ALERT! hoặc ACK - WAIT PIR. Mất Sensor hiển thị SENSOR OFFLINE, riêng MANUAL từ 1.0.5 hiển thị MANUAL OFFLINE và trạng thái tải nếu không có báo động đang chốt; lỗi DHT20 hiển thị T:-- / H:--; bảo trì hiển thị OTA / MAINT.
- Nạp riêng `control` qua USB, giữ nguyên NVS và Sensor. Kiểm tra Serial có LCD online at 0x21 (hoặc địa chỉ đã dò). Nếu có đèn nền nhưng không có chữ, chỉnh biến trở CONTRAST; kiểm tra dây, địa chỉ và loại backpack. Nếu không có LCD, các chức năng cũ vẫn phải chạy.
- Kiểm thử cả ba mode, báo động/ACK/clear, mất Sensor >10 s, mất LCD (ngắt nguồn trước khi tháo dây), kiểm tra lại HTTP/ACK và Tiny RGB. Chỉ nghiệm thu khi LCD thật hiển thị đúng.

## IR Remote (bổ sung từ Control 1.0.4 / OTA 1.2.3)

Ngắt nguồn Controller trước khi cắm mắt thu IR OhStem 3,3 V vào D3–D4, dùng tín hiệu D3 (mặc định GPIO6, kiểm tra đúng sơ đồ bo). Tham khảo https://wiki.ohstem.vn/yolo_uno/yolo_uno_khoi_lenh/cam_bien/ir. Không nhầm với PIR trên Sensor. Dùng Arduino-IRremote 4.4.1, chỉ nhận tín hiệu, không dùng LED feedback. Cấu hình cũ mặc định bật bộ thu, có thể đặt irEnabled=false hoặc irPin theo GPIO thực tế trong controller.json rồi deploy lại.

Sau khi nạp Control và mở Serial Monitor 115200, nhấn một nút để thấy IR RX protocol=... address=... command=.... Không tự gán mã phím chưa xác minh; mặc định phím chưa học không điều khiển gì.

Gõ lần lượt lệnh dưới đây (Enter) rồi nhấn đúng một nút remote trong 15 giây. Chờ IR SAVED trước khi học phím khác.

| Lệnh USB | Chức năng |
| --- | --- |
| SLG IR LEARN 1 | AUTO |
| SLG IR LEARN 2 | MANUAL |
| SLG IR LEARN 3 | SECURITY |
| SLG IR LEARN 4 | Đảo trạng thái đèn |
| SLG IR LEARN 5 | Đảo trạng thái quạt |
| SLG IR LEARN 6 | Đảo trạng thái cửa gió |
| SLG IR LEARN 7 | Xác nhận báo động |

SLG IR LIST xem các phím, SLG IR CANCEL hủy học, SLG IR CLEAR xóa toàn bộ bảng phím. Bảng lưu riêng NVS slg-ir, giữ qua reset và OTA; không cấp lại khóa. Không cho một mã dùng nhiều chức năng. Khi học phím không thực thi lệnh; bỏ repeat và frame lỗi. Sau khi học, IR gọi cùng command() như Webserver: lệnh tải chỉ hợp lệ trong MANUAL (kể cả mất Sensor từ Control 1.0.5), bảo trì từ chối; ACK giữ nguyên logic chốt. Kiểm tra từng nút, giữ nút, phím lạ, mất Sensor, reset và đồng bộ LCD/Webserver. Chú ý remote IR không có xác thực mật mã; chỉ dùng mô hình demo tin cậy, không dùng làm khóa an ninh thật. Không thử quạt nếu driver chưa được kiểm chứng.

Nếu Serial Monitor không gửi newline, dùng pio device monitor -p COM12 -b 115200 --eol LF --echo. Không có tín hiệu: kiểm tra pin remote, hướng mắt thu, dây, GPIO và log IR ready. Không xóa NVS để sửa lỗi IR.

## MANUAL độc lập khi mất Sensor (Control 1.0.5 / OTA 1.2.4)

- Ngắt nguồn riêng Sensor, giữ Control và LAN. Sau 10 giây kể từ mẫu mới cuối, sensorOnline=false, số đo null. AUTO tắt đèn/quạt và đóng cửa gió; SECURITY giữ tải tắt, LED onboard nhấp nháy xanh dương (500 ms sáng/tắt) nếu chưa có báo động chốt. Không tạo báo động xâm nhập giả. Nếu báo động đã chốt, đỏ/cam ưu tiên và không tự xóa khi mất Sensor; chỉ xóa sau ACK và PIR false từ mẫu mới.
- MANUAL vẫn nhận lệnh tải qua Webserver, IR, gateway local và RPC CoreIOT nếu đường truyền tương ứng còn hoạt động. Giữ trạng thái tải do người dùng chọn khi mất/khôi phục Sensor trong MANUAL; đổi mode vẫn reset tải trước khi áp dụng logic mode mới. Bảo trì OTA luôn khóa tải.
- Kiểm tra LCD MANUAL OFFLINE và LED/F/V; Dashboard cảnh báo ESP-NOW quá hạn nhưng cho phép nút tải trong MANUAL với firmware hỗ trợ. RF_OFFLINE vẫn ghi SQLite và gửi CoreIOT nếu kết nối. Khi dùng firmware cũ, Dashboard vẫn khóa tải nếu Sensor mất.
- Test MANUAL lúc khởi động không Sensor, mất Sensor khi tải đang bật, bật/tắt tải sau timeout, nối lại Sensor, chuyển AUTO/SECURITY, ACK và bảo trì. Quan sát phần cứng thật; không thử quạt khi driver chưa được xác minh.

## Thử độc lập tại bàn

Che và chiếu sáng module rồi đọc `lightRaw16` để ghi `lightDark`, `lightBright`. Hai giá trị có thể tăng hoặc giảm tùy module. Chạy AUTO với kịch bản tối + PIR cho đèn, tăng/giảm nhiệt độ quanh 30/28 °C cho quạt và cửa gió. Thay đổi ngưỡng thử phải ghi vào biên bản. Với SECURITY, thử một cạnh PIR, xác nhận khi PIR còn cao rồi chờ PIR hạ. Ngắt WAN, giữ router hoạt động để phân biệt đường ESP-NOW/LAN và cloud. Tắt Sensor trên 10 giây để kiểm tra trạng thái an toàn trên Control.

```sh
python -m tools.field_capture --config runtime/gateway.json --secrets runtime/keys/gateway-secrets.json --seconds 240 --out runtime/field_run_01.csv
```

Với cùng bootId và chu kỳ 2 giây, lấy hiệu hai bộ đếm acked/sent sau ít nhất 100 seq đã kết thúc. Loại lượt đang chờ ACK ở ranh giới đo, giữ log Serial gốc. Đo độ trễ cơ cấu từ khung hình video hoặc máy phân tích logic. Cột hostHttpMs chỉ đo thời gian đọc HTTP.
