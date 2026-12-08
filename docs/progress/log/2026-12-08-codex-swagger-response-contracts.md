# 2026-12-08 — codex — Responses trong Swagger

- Agent Codex, nhánh `deploy`, cơ sở `e512aab`.
- Giai đoạn 1. Yêu cầu đối chiếu và cấu hình phần Responses của các API tại `/docs`.

## Đã làm

Đối chiếu 15 thao tác với các route, serializer và error handler. Bổ sung schema theo mã HTTP, ví dụ cho luồng extraction và MIME nhị phân cho ảnh. Tài liệu nêu lỗi validation HTTP 400.

## Quyết định

Theo xác nhận của người dùng, schema quality mô tả blur và glare khi pipeline đã đo, hoặc object rỗng. Dữ liệu review có thể giữ giá trị OCR thập phân dạng chuỗi khi khách xác nhận.

## Kiểm chứng

Test hồi quy tải trang Swagger và schema qua HTTP, kiểm tra response JSON, ảnh gốc, upload lặp, hủy và lỗi. Đã đối chiếu thêm 16 response JSON từ báo cáo HTTP trước đó. Ruff, format và mypy đạt.

## Tài liệu và bàn giao

Đã cập nhật API.md, ROADMAP.md, STATUS.md và CHANGELOG.md. Thay đổi ở bản làm việc local. Khi triển khai, kiểm tra `/v1/openapi.json` trên goscan.
