# Tư vấn triển khai Docker lên server

Cập nhật lần cuối ngày 2026-12-08 bởi codex.

- **Nhánh và commit** `deploy` tại `7539e84`, Giai đoạn 1.
- **Yêu cầu** Đề xuất cách triển khai từ GitHub lên server và giới hạn quyền đọc, sửa file cấu hình.

## Đã làm

Đối chiếu [Dockerfile](../../../Dockerfile), [Compose](../../../docker-compose.yml), các extra trong [pyproject.toml](../../../pyproject.toml) và cách [Settings](../../../src/specsnap/core/config.py) đọc cấu hình. Đề xuất build từ commit đã chọn, giữ volume tại `/data` và chỉ mở API qua reverse proxy HTTPS trên host.

## Phát hiện và kiểm chứng

Dockerfile chỉ cài gói cơ bản. Khi thiếu OCR, pipeline có thể trả kết quả giả, còn endpoint `/healthz` chỉ kiểm tra API và kết nối DB. Thư mục làm việc trong image là `/app`. Trên server Linux chạy Docker rootful mặc định, quản trị viên có thể giữ file cấu hình ở `/etc/specsnap/production.env` (thư mục 0700, file 0600, chủ sở hữu root) rồi bind mount chỉ đọc vào `/app/.env`. Người có quyền quản trị host, Docker hoặc mã chạy trong bản phát hành thuộc phạm vi tin cậy.

## Bàn giao

Đã cập nhật [STATUS](../STATUS.md). Chưa build hoặc triển khai lên server. Hạng mục kiểm chứng Docker trong ROADMAP còn mở. Bước tiếp theo là thử image có extra OCR với một ảnh có đáp án và kiểm tra dữ liệu sau khi tạo lại container.
