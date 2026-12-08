# Tra cứu trường bắt buộc trong API POST

Cập nhật lần cuối ngày 2026-12-08 bởi Codex.

- **Nhánh và commit** `deploy` tại `e512aab`, giai đoạn 4.
- **Yêu cầu** Phân biệt trường bắt buộc và tùy chọn cho mỗi POST, dùng dấu sao đỏ.
- **Đã làm** Đối chiếu bốn route với logic kiểm tra đầu vào. Bổ sung bảng tra, mô tả Swagger và ràng buộc OpenAPI cho upload và hai dạng review.
- **Kiểm chứng** Đọc schema OpenAPI sinh từ app, kiểm tra trường bắt buộc của bốn POST, bao gồm trường hợp cancel không có body. 23 test API và vòng học đạt. Ruff và mypy đạt.
- **Bàn giao** [Tài liệu khách hàng](../../TICH_HOP_API.md), [hợp đồng API](../../API.md), roadmap, changelog và STATUS đã cập nhật. Phiên này chưa triển khai lên goscan.
