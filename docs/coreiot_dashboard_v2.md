# SmartLab Guardian Cloud Dashboard V2

V2 không thay thế V1 hoặc template T11. Không đổi firmware/gateway, IP hoặc khóa.

## Import
1. CoreIOT: bật Advanced → Resources → Widget Library → Import widget type (không phải Import widget trong dashboard). Import `coreiot/SmartLab.overview.v2.widget.json`. Nếu cần, tạo bundle SmartLab và thêm widget vào bundle. Kiểm tra FQN `smartlab.guardian_overview_v2` (dashboard tham chiếu `tenant.smartlab.guardian_overview_v2`). Nếu tenant đổi tên FQN, sửa tham chiếu typeFullFqn tương ứng hoặc thêm widget thủ công rồi chọn 2 alias.
2. Dashboards → Add dashboard → Import dashboard → `coreiot/SmartLab.dashboard.v2.json`. Không ghi đè V1. Mặc định giữ dashboard mới ở private. Dashboard nhóm đã cung cấp link xem công khai; không mở thêm quyền RPC/OTA cho khách.
3. Kiểm tra aliases SmartLab / Sensor và SmartLab / Controller resolve đúng một child SLG-Sensor và SLG-Control. Giữ gateway local kết nối MQTT.
4. Tổng quan có 4 thẻ, biểu đồ mẫu nhiệt độ trong phiên, AI, điều khiển mode/tải và ACK. Tab Điều khiển cho phép đổi chu kỳ Sensor, tab Sự kiện chỉ ghi thay đổi quan sát trong phiên. Bên dưới vẫn có biểu đồ lịch sử và cả 2 terminal RPC gốc từ V1. Không có đồng bộ nhật ký SQLite lên cloud; dùng Alarms sau khi thiết lập RuleChain.
5. RPC gọi HTTP two-way của phiên đăng nhập CoreIOT qua ctx.http (không có token trong JSON), đợi phản hồi ok/state rồi chờ telemetry mới. Tải chỉ cho phép trong MANUAL và không bảo trì, kể cả Sensor mất nếu firmware báo manualOfflineSupported=true. Mẫu quá 15s khóa điều khiển, không coi Active trên cloud là trạng thái vật lý hiện thời. Điểm kNN hiển thị ngưỡng hiện hành trong repo 0,583. Kiểm tra quạt/driver trước khi bật.
6. Nếu tenant không cho import custom widget hoặc không hỗ trợ ctx.http, dùng Dashboard V1 và hai terminal RPC để demo; không cần thay đổi gateway.

## Nghiệm thu trên tenant thật
- 4 thẻ cập nhật, biểu đồ phiên/historical chart phân biệt rõ. So sánh với local dashboard.
- setSamplePeriod 4000 rồi 2000, kiểm tra chu kỳ/telemetry; thử chuyển mode, bật/tắt đèn, mở/đóng servo, ACK khi báo động.
- Bấm nhanh: khóa trong khi RPC đang xử lý; thao tác qua remote/local được phản ánh bằng telemetry. Ngắt Sensor trong MANUAL và AUTO/SECURITY; ngắt Controller hoặc dừng gateway >15s, nút khóa. Khôi phục dữ liệu.
- Các sự kiện phiên không thay cho SQLite, không phải minh chứng T12/T13. Giữ bản gốc và bản mở rộng để chứng minh T11.
- Video nghiệm thu cho thấy V2 được sử dụng trên tenant của nhóm. Khả năng tương thích tenant khác và quyền RPC của khách truy cập công khai chưa được xác minh.

Tham khảo: https://thingsboard.io/docs/reference/widgets/widget-api/ và https://thingsboard.io/docs/paas/user-guide/command-and-control/
