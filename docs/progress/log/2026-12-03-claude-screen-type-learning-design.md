# 2026-12-03 — claude — Thiết kế nhận dạng loại màn hình & học mẫu

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit
- **Giai đoạn ROADMAP**: Giai đoạn 0 (đổi hướng thiết kế) → thêm Giai đoạn 2b
- **Yêu cầu**: Chủ dự án thử trích xuất IN/OUT trên nhiều ảnh (có và không có chữ nhãn), muốn luồng "chỉ ảnh → trả số → người dùng xác nhận/sửa → hệ thống học để các ảnh tương tự sau trích đúng", rồi chốt ADR-010 và cập nhật tài liệu.

## Đã làm
- Thêm [ADR-010](../../DECISIONS.md) (Accepted, 2026-12-03) và dòng vào bảng tổng hợp.
- Cập nhật [API.md](../../API.md): `label` tùy chọn; `POST /review` hỗ trợ `confirmed`/`values` + `learning.outcome`; trường `screen`, `revision`, `bbox`, `rounding`; webhook `extraction.reprocessed`; endpoint `/v1/admin/templates`; mã lỗi `unknown_label`/`label_mismatch` chỉ khi có gửi nhãn.
- Cập nhật [PIPELINE.md](../../PIPELINE.md): Bước 4 thành nhận dạng loại màn hình, thêm 4c (màn hình lạ), Bước 10 (vòng học), logic `confirmation_required`, eval theo template.
- Cập nhật [ARCHITECTURE.md](../../ARCHITECTURE.md): bảng `screen_templates`, `template_versions`, `template_samples`, cột mới ở `extraction_jobs`/`reviews`, bảo mật, metrics.
- Cập nhật [LABELS.md](../../LABELS.md): locator `positional`, `rounding: unknown`, bảng nhãn/mẫu từ ảnh đợt đầu, mục 5 (học tự động).
- Cập nhật [ROADMAP.md](../../ROADMAP.md) (Giai đoạn 2b, rủi ro mới, chỉ số), [OPEN_QUESTIONS.md](../../OPEN_QUESTIONS.md) (Q-007 ghi chú, Q-008, Q-009, Q-010), [AGENTS.md](../../../AGENTS.md) (mục 1, mục 5, từ điển), [STATUS.md](../STATUS.md), [CHANGELOG.md](../../../CHANGELOG.md).

## Đã làm (đợt 2 — lưu trữ)
- Thêm [ADR-011](../../DECISIONS.md): SQLite (WAL) + thư mục ảnh cục bộ; hoãn Redis/PostgreSQL/MinIO; hàng chờ bền trong bảng `extraction_jobs`; chính sách dọn dữ liệu và sao lưu; điều kiện chuyển sang PostgreSQL/Redis/S3. Ghi chú trạng thái ADR-001 (phần Redis).
- Sửa [ARCHITECTURE.md](../../ARCHITECTURE.md) (sơ đồ, thành phần, công nghệ, kiểu dữ liệu SQLite, mục dọn dữ liệu, biến môi trường, triển khai), [ROADMAP.md](../../ROADMAP.md) (Giai đoạn 1, rủi ro), [AGENTS.md](../../../AGENTS.md) mục 7, [STATUS.md](../STATUS.md), [CHANGELOG.md](../../../CHANGELOG.md).
- Giả định: chủ dự án đã chọn hướng A (SQLite) khi hỏi về dọn dữ liệu và hoãn Redis; chưa nói rõ "đồng ý ADR-011" bằng lời.

## Đã làm (đợt 3 — Giai đoạn 1: khung dịch vụ)
- Code: `pyproject.toml`, `src/specsnap/{core,db,storage,queue,pipeline/stub,worker,api}`, `cli.py`, `main.py`, Alembic `migrations/versions/0001_initial_schema.py`, `Dockerfile`, `docker-compose.yml`, `env.example`, 28 test trong `tests/`.
- Hàng chờ bền trong bảng `extraction_jobs` (claim nguyên tử bằng `UPDATE ... RETURNING`), worker retry/timeout, janitor (job treo, ảnh hết hạn, idempotency hết hạn, dữ liệu debug cũ, sao lưu, `integrity_check`/`VACUUM`).
- Sửa [ROADMAP.md](../../ROADMAP.md) (tick Giai đoạn 1 theo đúng thực tế), [AGENTS.md](../../../AGENTS.md) mục 6, [ARCHITECTURE.md](../../ARCHITECTURE.md) (cột mới ở job/result), [STATUS.md](../STATUS.md), [CHANGELOG.md](../../../CHANGELOG.md), `.gitignore` (thêm `data/`, `backups/`).

## Kiểm chứng (đợt 3)
- `pytest`: 28 passed. `ruff check` + `ruff format --check`: sạch. `mypy --strict` trên `src`: không lỗi.
- Alembic: `upgrade head` → `check` (không lệch với model) → `downgrade base` → `upgrade head` đều thành công trên SQLite trống.
- Chạy thật: `alembic upgrade head`, `cli create-key`, `uvicorn`, `curl` upload ảnh với `wait=5` → `completed`/`needs_review`; gọi không auth → 401. Tìm thấy và sửa lỗi in tiếng Việt trên console Windows (cp1252) ở CLI.
- **CHƯA kiểm chứng**: `Dockerfile`/`docker-compose.yml` (máy dev không có Docker); chạy nhiều worker/tiến trình thật; hiệu năng ghi đồng thời SQLite; webhook (chưa làm); pipeline thật (chỉ có bản giả).
- Sự cố đã xử lý: `ruff format .` làm đổi khối code Python trong `docs/PIPELINE.md` → đã khôi phục và loại `*.md` khỏi ruff.

## Quyết định / phát hiện
- [ADR-010](../../DECISIONS.md): đầu vào chỉ ảnh; template (seed `keno`/`lol` + tự học); vòng đời `learning`→`auto`→`relearning` với `n=k=5` mặc định và lấy mẫu kiểm tra 5–10%; Vision LLM chỉ đề xuất ở màn hình lạ và phân tích lý do sai, không thay số khách; học chỉ khi số khớp ô OCR đọc được; hồi quy không dùng LLM; kho template dùng chung.
- Kết quả trích từ ảnh đợt đầu (đề xuất, chưa khách xác nhận trừ ghi chú): keno máy 8 → IN 6980 / OUT 4684; lol máy 11 → IN 3157 / OUT 2106 (210679 cent, truncate); bảng đỏ → `Insert Coin` 6837 / `Refund Credits` 5620 (đề xuất); Meters → `Total In` 8870 / `Total Out` 16960.99 (làm tròn chưa rõ); Bill → mơ hồ (`Coin in` 4602 / `ACO` 4378 hoặc `A` 15802 / `B` 15578); slot audit overlay không nhãn → (2250, 824) và (13160, 7323) do người dùng xác nhận.
- Rủi ro đã ghi nhận: n nhỏ không chứng minh được precision 99.5%; vòng lặp xác nhận sai chỉ chặn được một phần, trường hợp khách luôn chọn nhầm cùng một dòng thật cần báo cáo lấy mẫu định kỳ.
- ADR-004, 005, 006, 007 giữ nguyên hiệu lực; ADR-010 mở rộng ADR-004. ADR-008 (đa nguồn OCR) vẫn Proposed, phụ thuộc Q-005.

## Kiểm chứng
- Chỉ thay đổi tài liệu, không có code nên không chạy test/eval. Chưa kiểm tra tự động liên kết nội bộ giữa các file markdown.
- Chưa kiểm chứng tính khả thi của nhận dạng loại màn hình và định vị ngược trên ảnh thật → làm spike (ROADMAP 2b) trước khi dựng vòng học.

## Tài liệu đã cập nhật
- [x] STATUS.md  - [x] ROADMAP.md  - [x] CHANGELOG.md  - [x] DECISIONS.md  - [x] OPEN_QUESTIONS.md  - [x] ARCHITECTURE/API/PIPELINE/LABELS (+ AGENTS.md)

## Việc tiếp theo / bàn giao
- Lưu 8 ảnh kiểm thử đợt đầu + đáp án vào `datasets/` (không commit ảnh khách hàng).
- Giai đoạn 1: khung dịch vụ (`pyproject.toml`, tooling, docker-compose, Alembic), thêm bảng template/mẫu vào migration đầu tiên.
- Spike Giai đoạn 2b trước khi dựng vòng học.
- Hỏi khách các câu Q-005, Q-008, Q-009, Q-010 và Q-001 (làm tròn).
- Cập nhật dòng `Cập nhật lần cuối` ở DECISIONS.md, OPEN_QUESTIONS.md (hai file không có dòng này) nếu muốn đồng bộ chuẩn.
