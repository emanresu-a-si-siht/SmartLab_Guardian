# Nghiệm thu và nộp bài

## Video và dashboard chính thức

- [Video demo phần cứng](https://drive.google.com/file/d/16ME1bPOtN6oaD4Hae0-hI0l0dM6QgRoW/view?usp=drive_link) (khoảng 07:34 theo báo cáo)
- [Dashboard CoreIOT V2](https://app.coreiot.io/dashboard/86b89db0-f2be-11f1-8f3c-9d5fb269b645?publicId=8acfcbc0-ccef-11f1-93c2-abfd9e7a28d9)
- `demo/SmartLab_demo_PC.mp4` (05:09) là phiên mô phỏng PC, không thay cho video phần cứng.

| Mốc video phần cứng theo báo cáo | Minh chứng |
| --- | --- |
| 00:52–01:26 | Cảm biến, thay đổi ánh sáng và PIR |
| 01:26–01:55 | AUTO, nhiệt và hysteresis |
| 01:55–02:16 | MANUAL qua IR |
| 02:16–03:02 | SECURITY, báo động và nhật ký |
| 03:02–03:29 | Mất Sensor; không đồng nghĩa mất WAN |
| 03:29–03:49 | HTTP LAN/Webserver; chưa thể hiện thao tác web bo |
| 04:06–04:22 | kNN trên Gateway gửi kết quả lên CoreIOT |
| 04:23–04:34 | Nhật ký SQLite (phiên khác) |
| 04:35–05:31 | Gateway, child, V2 và RPC tới Control |
| 05:31–06:07 | RuleChain và notification xâm nhập; không phải thông báo nhiệt |
| 06:07–07:02 | OTA 1.2.4 → 1.2.5 và phản hồi getState sau khởi động |

Mốc trên lấy từ bản báo cáo và video đã được đối chiếu trước đó; kiểm tra lại nếu video Drive thay đổi. Nhóm xác nhận chức năng ngày 16/12/2026. Thử nghiệm định lượng RF, RPC thực địa, notification nhiệt và tải sau OTA còn thiếu minh chứng đầy đủ. Phần bên dưới là kế hoạch đo bổ sung, không phải kết quả đã đo.

## Biên bản thực địa

Ghi tên tệp CSV, ảnh hoặc mốc video ở từng dòng; sao chép vào phần 4 và bảng tự đánh giá khi số liệu đã có.

| Phép thử | Cách đo và tiêu chí | Kết quả thực tế của nhóm |
| --- | --- | --- |
| ACK và gói lặp | Tối thiểu 100 seq trong cùng bootId. 100 × Δacked/Δsent. Mục tiêu ≥95%. Ghi cả số retry. | Chờ đo |
| RPC đến hai child | 20 lệnh mỗi loại. Đối chiếu phản hồi với đèn/quạt hoặc chu kỳ đo; ghi p50/p95 và số lần lỗi. | Chờ đo |
| Đồng bộ T15 | Chụp quan hệ gateway và hai thiết bị con. Đối chiếu số đo lên CoreIOT, lệnh từ CoreIOT xuống từng bo và telemetry sau thực thi theo [kịch bản T15](coreiot.md#t15). | Video có V2/RPC Control; đo đối chiếu đầy đủ hai child còn thiếu |
| Mất Sensor | Từ gói mới cuối tới lúc Control chuyển offline. Mục tiêu 10 s ± một chu kỳ quan sát. AUTO tắt tải, MANUAL vẫn điều khiển được, SECURITY cảnh báo lỗi không giả lập xâm nhập; kiểm tra hồi phục. | Chờ đo |
| Ngắt và nối lại WAN | AUTO/T07 còn hoạt động; ghi thời gian từ khi WAN trở lại đến khi hai child có telemetry mới. | Chờ đo |
| T09 | Tách phiên thu bình thường và bất thường trước khi gán nhãn. Tính TP/FP/TN/FN, precision và recall trên nhóm giữ lại. | Chờ đo |
| Chuỗi nhiệt và notification | Mở ở ≥30, giữ tới ≤28. Cùng một người nhận, đếm số chuông trên hai lần mở. | Chờ đo |
| OTA | Ghi độ dài ảnh, SHA256, thời gian, slot cũ/mới, phiên bản và RPC sau boot. | Chờ đo |
| SQLite qua restart | Ghi event ID và timestamp, dừng gateway, mở lại cùng đường dẫn DB, đối chiếu. | Chờ đo |

## Khép hồ sơ

Nộp PDF theo mẫu và tên L02_2412712_2412040_2412298_BaoCaoIoT.pdf cùng URL GitHub và video trên LMS tuần 16. Giữ mã nguồn, log, phiên bản kiểm thử và khai báo phạm vi AI. Kiểm tra các liên kết từ phiên không đăng nhập trước khi nộp. Không đưa secrets lên GitHub.
