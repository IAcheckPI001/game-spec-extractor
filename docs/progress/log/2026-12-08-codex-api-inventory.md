# Kiểm kê API, payload và kết quả

Cập nhật lần cuối ngày 2026-12-08 bởi codex.

- **Nhánh và commit** `deploy` tại `2573d45`, giai đoạn 1/2b.
- **Yêu cầu** Liệt kê API đã triển khai và cung cấp ví dụ đầu vào, đầu ra.

## Kết quả và kiểm chứng

Đối chiếu danh sách thao tác từ OpenAPI của ứng dụng với route, serializer và 17 lần gọi bằng HTTP client thử nghiệm. Tất cả 13 cặp method/path trong schema đều có ví dụ thành công. Có mẫu lỗi 401 và 409, hai dạng review và phản hồi ảnh nhị phân được mô tả bằng kiểu MIME và độ dài. Bộ mẫu sử dụng DB tạm cùng dữ liệu giả lập. [Request và response](../../reports/api-examples-2573d45.json)

## Bàn giao

Đã cập nhật [STATUS](../STATUS.md). Backend trên goscan có thể đọc schema của chính tiến trình đang chạy tại `/v1/openapi.json`. Endpoint sửa ngưỡng và endpoint bật/tắt learning chưa được triển khai ở commit này.
