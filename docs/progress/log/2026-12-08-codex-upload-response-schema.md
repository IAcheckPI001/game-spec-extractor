# Biên nhận upload trong Swagger

Cập nhật lần cuối ngày 08/12/2026 bởi Codex. Nhánh `deploy`, cơ sở `e512aab`.

Đã bổ sung schema và ví dụ cho HTTP 202 của `POST /v1/extractions`, mô tả phản hồi chi tiết HTTP 200 khi chờ hoặc gửi lại. Đã đối chiếu năm trường biên nhận với OpenAPI sinh từ ứng dụng. Bộ `tests/test_api.py` đạt 14/14 trên SQLite tạm, bao gồm tạo job, chờ và gửi lại cùng khóa. Đã cập nhật [hợp đồng](../../API.md) và STATUS. Bản sửa ở máy dev, chờ phát hành lên goscan.
