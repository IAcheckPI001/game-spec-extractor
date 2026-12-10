# Kiểm duyệt webhook GoScan trước khi commit

Cập nhật ngày 10/12/2026 bởi Codex trên nhánh deploy, từ 393a3fa.

Đã đối chiếu phạm vi tổ chức và khóa live, vòng đời sự kiện, chữ ký, retry, schema, ví dụ cấu hình và tài liệu tích hợp. Chạy lại toàn bộ pytest đạt 240 test. Ruff check và format đạt, mypy strict đạt trên 62 file. Alembic upgrade, check, downgrade về 0005 và upgrade lại lên 0006 đều đạt trên SQLite thử nghiệm riêng.

Nghiệm thu với endpoint thực của khách vẫn chờ phía GoScan.
