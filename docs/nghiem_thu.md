# Nghiệm thu và nộp bài

## Video thực nghiệm trên hai Yolo UNO

Video đi kèm gói dài 05:09, dựng từ phản hồi của gateway và các thao tác API trong một phiên chạy thật trên PC với tín hiệu tổng hợp. Dùng bảng dưới để quay bổ sung một video 7–8 phút trên đúng hệ thống của nhóm. Cho hai bo, thiết bị nhận lệnh và đồng hồ xuất hiện trong cùng khung hình khi đo độ trễ. Che token, khóa Wi-Fi và khóa OTA trước khi quay.

| Thời gian gợi ý | Hành động cần quay | Bằng chứng cần giữ |
| --- | --- | --- |
| 00:00–00:45 | Giới thiệu hai Yolo UNO, PC, sơ đồ dây và tenant của nhóm | Hai bo đang cấp nguồn, MAC STA rút gọn, tên hai child chính xác |
| 00:45–01:35 | Che sáng, kích PIR, đổi nhiệt độ qua 30 và 28 °C ở AUTO | T06. Hai console với bootId/seq/ACK tương ứng, tải thật và CSV 100 gói |
| 01:35–02:20 | Mở web bằng IP Control. Ngắt WAN nhưng giữ LAN. MANUAL bật đèn/quạt | T07. URL local, phản hồi và vật lý thay đổi khi lệnh thành công |
| 02:20–03:20 | Mở SLG-Gateway và hai thiết bị con trên CoreIOT. Đối chiếu mẫu Sensor với PC, đổi chu kỳ Sensor thành 4 giây rồi bật quạt ở Control trong MANUAL. | T08/T10/T15. Lưu tên thiết bị, giá trị trước/sau, ID lệnh và phản hồi. Quay quạt thật cùng trạng thái fanOn của SLG-Control. |
| 03:20–04:20 | Tăng nhiệt độ, mở dashboard từ template, theo dõi RuleChain và chuông | T11/T12/T13. Alias, widget RPC, alarm tạo/kết thúc và thông báo nhận trên tài khoản thật |
| 04:20–05:15 | Ghi nhận môi trường thường và một mẫu lệch. Mở Latest telemetry aiScore/aiAnomaly | T09. Nhãn tham chiếu của người quan sát, kết quả mô hình ở PC và trên server |
| 05:15–06:05 | Chuyển SECURITY, kích PIR hai lần cùng đợt, nhấn xác nhận, khởi động lại gateway | N06. Một sự kiện mở trong đợt, giữ nguyên ID qua restart, có thời gian đóng và xác nhận |
| 06:05–07:35 | Gán firmware 1.2.4 trên CoreIOT, nạp qua Wi-Fi, quay slot/version và một lệnh sau reboot | T14. Ảnh trước 1.0.5 (hoặc bản USB đang chạy), sau 1.2.4, SHA256 và trạng thái UPDATED. Có thể cắt khoảng chờ và ghi thời lượng thật. |
| 07:35–08:00 | Mở bảng tự đánh giá và nêu hạn chế đo | Trích số liệu thực tế, mã tiêu chí, timestamp đoạn phim và commit liên quan |

## Biên bản thực địa

Ghi tên tệp CSV, ảnh hoặc mốc video ở từng dòng; sao chép vào phần 4 và bảng tự đánh giá khi số liệu đã có.

| Phép thử | Cách đo và tiêu chí | Kết quả thực tế của nhóm |
| --- | --- | --- |
| ACK và gói lặp | Tối thiểu 100 seq trong cùng bootId. 100 × Δacked/Δsent. Mục tiêu ≥95%. Ghi cả số retry. | Chờ đo |
| RPC đến hai child | 20 lệnh mỗi loại. Đối chiếu phản hồi với đèn/quạt hoặc chu kỳ đo; ghi p50/p95 và số lần lỗi. | Chờ đo |
| Đồng bộ T15 | Chụp quan hệ gateway và hai thiết bị con. Đối chiếu số đo lên CoreIOT, lệnh từ CoreIOT xuống từng bo và telemetry sau thực thi theo [kịch bản T15](coreiot.md#t15). | Chờ minh chứng trên CoreIOT và hai bo thật |
| Mất Sensor | Từ gói mới cuối tới lúc Control chuyển offline. Mục tiêu 10 s ± một chu kỳ quan sát. AUTO tắt tải, MANUAL vẫn điều khiển được, SECURITY cảnh báo lỗi không giả lập xâm nhập; kiểm tra hồi phục. | Chờ đo |
| Ngắt và nối lại WAN | AUTO/T07 còn hoạt động; ghi thời gian từ khi WAN trở lại đến khi hai child có telemetry mới. | Chờ đo |
| T09 | Tách phiên thu bình thường và bất thường trước khi gán nhãn. Tính TP/FP/TN/FN, precision và recall trên nhóm giữ lại. | Chờ đo |
| Chuỗi nhiệt và notification | Mở ở ≥30, giữ tới ≤28. Cùng một người nhận, đếm số chuông trên hai lần mở. | Chờ đo |
| OTA | Ghi độ dài ảnh, SHA256, thời gian, slot cũ/mới, phiên bản và RPC sau boot. | Chờ đo |
| SQLite qua restart | Ghi event ID và timestamp, dừng gateway, mở lại cùng đường dẫn DB, đối chiếu. | Chờ đo |

## Khép hồ sơ

1. Nhóm tối đa 3 sinh viên. Điền mã lớp, mã nhóm, họ tên, MSSV. Xác nhận công việc thực tế và commit của từng người trong bảng phân công, lưu ý từng thành viên có thể được vấn đáp.
2. Đối chiếu bố cục với file báo cáo mẫu của giảng viên. Hai tài liệu đầu vào của gói này gồm thông báo và đặc tả. Báo cáo Word bám 6 mục trong thông báo; nhóm cần áp mẫu chính thức khi có tệp đó.
3. Kho Git ngoại tuyến kèm gói lưu bản cơ sở và lần bổ sung T15 của Codex. Để tiếp tục từ lịch sử này, ở thư mục đã giải nén chạy `git clone depot/SmartLab_Guardian.bundle ../SmartLab_Git`. Làm việc trong thư mục vừa clone. Mỗi thành viên commit đúng phần mình sửa, theo trình tự thực tế.
4. Tạo repo GitHub của nhóm. Trong bản clone, đặt remote qua `git remote set-url origin <URL-repo-của-nhóm>` rồi `git push -u origin main`. Chọn public hoặc cấp quyền đọc cho giảng viên. Mở URL từ tài khoản có quyền tương đương để kiểm tra.
5. Đăng video demo thật với quyền xem phù hợp, chèn URL video và URL GitHub vào báo cáo Word, ghi commit được dùng để demo. Xuất PDF theo tên mã lớp/nhóm. Nộp trên LMS tuần 16 theo thông báo. File ZIP hỗ trợ bàn giao nội bộ, với ba sản phẩm nộp được liệt kê trong thông báo.
