# Đối chiếu đặc tả ban đầu với thông báo bài tập lớn

Căn cứ chấm là ThongBao_BaiTapLon_IoT.docx, mục 2–4. Tài liệu SmartLab_Guardian_Dac_ta_ky_thuat(1).pdf là phương án ban đầu. Hai bản gốc nằm trong thư mục tai_lieu_goc của gói ZIP.

| Yêu cầu ban đầu | Quyết định triển khai | Ánh xạ và căn cứ |
| --- | --- | --- |
| FR01. Đo môi trường, chuyển động và khoảng cách | Giữ DHT20, ADC ánh sáng và PIR. Bỏ cảm biến siêu âm vì nghiệp vụ cảnh báo chỉ dùng chuyển động. | Dữ liệu phục vụ T06, T09. I²C trên Arduino-ESP32 chưa đáp ứng điều kiện Tasmota để tính T01. |
| FR02. ESP-NOW giữa hai Yolo UNO | Giữ xác nhận tầng ứng dụng, seq/bootId, chống trùng và timeout. Bổ sung lọc peer và mã hóa radio. | T06, 1,5 điểm. Cần log và video hai bo. |
| FR03. AUTO và cơ cấu chấp hành | Giữ đèn, quạt, cửa gió, ngưỡng 30/28 °C và 30/40% sáng. Dùng 12 giây giữ chuyển động để quan sát được trong demo. | Nghiệp vụ thể hiện qua T06, T07, T10. |
| FR04. Điều khiển tay | Control nhận lệnh từ RPC, web nội bộ và remote IR. Lệnh IR dùng chung logic điều khiển trên bo. | T07, T08, T10, T11. IR không có mã tính điểm riêng. |
| FR05. SECURITY | Giữ báo động chuyển động, màu LED và xác nhận. Tách ACK trên bo, xác nhận nhật ký tại PC và ACK alarm trên tenant. | T12, N06. Có thử nghiệp vụ chốt và phục hồi. |
| FR06. LCD 1602 | Control hiển thị chế độ và trạng thái trên LCD1602 I2C. Cấu hình mẫu bật `lcdEnabled` và `irEnabled` trong `firmware/board.example.json`. | LCD 1602 thông thường chưa đáp ứng N03 về LVGL. |
| FR07. Kết nối, lịch sử, RuleChain | Chọn mô hình qua gateway trên PC. Cả hai nút là child. Thêm quản lý kết nối, RPC hai đích, đồng bộ shared attribute, kNN và SQLite. | T08, T09, T10, T11, T12, T13, T15. Một cấu hình RuleChain, một bộ quy tắc notification và hai giao diện riêng. |
| FR08. OTA Control | Nhận gói firmware gán từ CoreIOT qua PC, nạp ảnh ứng dụng ESP32-S3 vào slot kế tiếp và đối chiếu phiên bản sau khởi động. | T14. Thử PC có bộ nhớ thay thế; cần quay nạp và boot vật lý. |
| FR09. BLE và dashboard riêng | Bỏ BLE đọc/cấu hình tham số. Giữ dashboard tự phát triển với phát hiện, lưu và xác nhận sự kiện. | BLE cho cấu hình điện thoại chưa chứng minh cảm biến BLE theo T03. Đăng ký N06. |

Nhóm đăng ký T06–T15 với tổng trọng số 12,0, cùng N06. Phần công nghệ chỉ được công nhận tối đa 8. Trần điểm toàn bài và trách nhiệm chứng minh từng mục được ghi trong mục 3.4 của thông báo BTL.
