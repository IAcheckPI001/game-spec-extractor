# Changelog

Định dạng theo [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), phiên bản theo [SemVer](https://semver.org/). Ghi những thay đổi ảnh hưởng tới **hành vi/hợp đồng của dịch vụ** (API, kết quả trích xuất, nhãn). Tiến độ làm việc hằng ngày ghi ở [docs/progress/log/](docs/progress/log/).

## [Unreleased]

### Added
- Tài liệu thiết kế: kiến trúc, đặc tả API v1, pipeline trích xuất, cấu hình nhãn.
- Profile nhãn `keno` v1 và `lol` v1 (`status: draft`).
- Khung ghi nhận tiến độ cho AI agent: `AGENTS.md`, `CLAUDE.md`, `docs/progress/`.
- Thiết kế (ADR-010): nhận dạng loại màn hình từ ảnh, template tự học từ xác nhận/sửa số của người dùng (`learning` → `auto` → `relearning`), locator `positional`, endpoint review hỗ trợ `confirmed`, trường `screen`/`revision`/`learning` trong API, webhook `extraction.reprocessed`, endpoint admin `/v1/admin/templates`.

- Giai đoạn 1: khung dịch vụ chạy được với pipeline giả (luôn `needs_review`): `POST/GET/list/cancel/review /v1/extractions`, `GET /v1/labels`, admin API key, CLI `create-key`, hàng chờ bền trong SQLite, worker (retry/timeout), janitor (dọn dữ liệu, sao lưu), migration Alembic `0001`, `Dockerfile`/`docker-compose.yml` (chưa chạy thử).

- Giao diện kiểm thử `/ui` (tắt bằng `SPECSNAP_ENABLE_UI=false`): upload ảnh, bảng IN/OUT sửa tại chỗ, phóng to ảnh có khung ô, lọc nhãn/trạng thái, phân trang 20 dòng/trang, nút Xác nhận/Chỉnh sửa. Xem [API.md §9](docs/API.md).
- API: `GET /v1/extractions/{id}/artifacts/original` (trả thẳng ảnh gốc; `screen`/`crop_*` chưa có); `GET /v1/extractions` thêm `offset`, `total`, `review_status` và `label=other`.

### Changed
- `Extraction.label` và bộ lọc `label` dùng **nhãn hiệu lực** (nhãn client gửi, hoặc template seed pipeline đã chọn) thay vì chỉ nhãn client gửi.
- Thiết kế lưu trữ (ADR-011): dùng SQLite (WAL) + thư mục ảnh cục bộ, hàng chờ trong bảng job; hoãn Redis, PostgreSQL, MinIO. Thêm chính sách dọn dữ liệu và sao lưu định kỳ.
- Thiết kế API: `label` trong `POST /v1/extractions` chuyển từ **bắt buộc** sang **tùy chọn** (ADR-010). `unknown_label` / `label_mismatch` chỉ xảy ra khi client có gửi `label`.
- Job quá `job_timeout_s` ghi `error.code = "job_timeout"` (trước là `TimeoutError`). Pipeline tự dừng ở bước kế tiếp khi quá hạn thay vì chạy tiếp ngầm sau khi job đã được thử lại.
- Vision LLM: các lần đọc độc lập của một ảnh chạy song song (độ trễ ≈ một lần gọi thay vì cộng dồn).
