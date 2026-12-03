# Changelog

Định dạng theo [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), phiên bản theo [SemVer](https://semver.org/). Ghi những thay đổi ảnh hưởng tới **hành vi/hợp đồng của dịch vụ** (API, kết quả trích xuất, nhãn). Tiến độ làm việc hằng ngày ghi ở [docs/progress/log/](docs/progress/log/).

## [Unreleased]

### Added
- Tài liệu thiết kế: kiến trúc, đặc tả API v1, pipeline trích xuất, cấu hình nhãn.
- Profile nhãn `keno` v1 và `lol` v1 (`status: draft`).
- Khung ghi nhận tiến độ cho AI agent: `AGENTS.md`, `CLAUDE.md`, `docs/progress/`.
- Thiết kế (ADR-010): nhận dạng loại màn hình từ ảnh, template tự học từ xác nhận/sửa số của người dùng (`learning` → `auto` → `relearning`), locator `positional`, endpoint review hỗ trợ `confirmed`, trường `screen`/`revision`/`learning` trong API, webhook `extraction.reprocessed`, endpoint admin `/v1/admin/templates`.

### Changed
- Thiết kế lưu trữ (ADR-011): dùng SQLite (WAL) + thư mục ảnh cục bộ, hàng chờ trong bảng job; hoãn Redis, PostgreSQL, MinIO. Thêm chính sách dọn dữ liệu và sao lưu định kỳ.
- Thiết kế API: `label` trong `POST /v1/extractions` chuyển từ **bắt buộc** sang **tùy chọn** (ADR-010). `unknown_label` / `label_mismatch` chỉ xảy ra khi client có gửi `label`.
