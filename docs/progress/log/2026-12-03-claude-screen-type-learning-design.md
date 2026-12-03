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

## Đã làm (đợt 5 — spike Giai đoạn 2b)
Mã: `eval/spike/{ocr_all,show,analyze,analyze_color,keno_probe}.py` (RapidOCR + OpenCV, chạy trên ảnh gốc, chưa cắt/nắn màn hình; kết quả ở `eval/reports/spike/`, bị gitignore). Mẫu nhỏ (12 ảnh, 6 loại, chỉ 5 ảnh `confirmed`) nên chỉ kết luận định tính.

**(B) Định vị ngược từ số đúng → ô OCR**
- Khả thi với bảng đỏ (3/3, duy nhất), Meters, Bill, LoL, slot audit: số đáp án tìm thấy trong ô OCR đọc được, có xét cent/truncate/round.
- Cần xử lý nhiều ô trùng giá trị: LoL OUT (`TOTAL HANDPAYS` vs `CASHOUT HANDPAYS`), slot audit (khối lặp, một bản bị đọc sai `$2.250.00`, `S824.31`). → vòng học không được tự chọn khi có >1 ô: phải ra `conflict`/hỏi lại, hoặc ưu tiên ô khớp ngữ cảnh (anchor/vị trí).
- **Keno: 0/6 — RapidOCR không đọc được số font điểm ảnh** (6980, 4684 không xuất hiện ở bất kỳ biến thể nào). Phóng to 2–4x, CLAHE, nhị phân Otsu (thường/đảo) đều không giúp, thường còn làm xấu (đọc sai thành `83:0500:0000`, ...). Đây là rủi ro lớn nhất của 2b.

**(A) Nhận dạng loại màn hình**
- Dấu vân tay chữ (trigram) + chuỗi kiểu ô cho leave-one-out 9/10, nhưng **không có một ngưỡng nào tách cùng/khác loại**: cùng loại thấp nhất 0.00 (bảng đỏ có nhãn vs không nhãn), khác loại cao nhất 0.40 (bill vs lol); `red_numeric_001` bị nhận nhầm thành `bill`.
- Thêm màu nền (hue) và số dòng không cứu được (cùng loại min 0.18 vs khác loại max 0.51): ảnh chụp cho màu lệch nhiều giữa các ảnh cùng loại (hue keno 108–155, red 140–177), chưa cắt/nắn màn hình nên nhiễu.
- Kết luận: chữ OCR + cấu trúc đơn giản **không đủ** làm dấu vân tay. Cần tín hiệu hình học (bố cục lưới ô sau khi cắt/nắn màn hình), đặc trưng ảnh (embedding/ORB) và coi "bảng đỏ không nhãn" là mẫu riêng cho tới khi khách xác nhận cùng loại (đúng với ADR-010: loại lạ không bao giờ tự `accepted`).

**Đề xuất (chưa thành ADR, cần chủ dự án duyệt)**
1. Làm Giai đoạn 2 (cắt/nắn màn hình) trước khi tinh chỉnh dấu vân tay; sau đó thử lại spike A với ảnh đã chuẩn hóa + embedding ảnh.
2. Keno cần bộ nhận dạng chữ số riêng (khớp mẫu glyph font điểm ảnh hoặc CNN nhỏ huấn luyện từ ảnh có đáp án) — hoặc Vision LLM chỉ làm ứng viên (không được là nguồn duy nhất cho `accepted`, ADR-005/010).
3. Chưa quyết định giữ RapidOCR hay PaddleOCR (ADR nói PaddleOCR); RapidOCR chạy nhanh và dễ cài trên Windows, nên giữ cho spike.
4. Thu thêm ảnh: mỗi loại ≥3 ảnh `confirmed`, đặc biệt keno rõ nét/độ phân giải cao.

## Đã làm (đợt 6 — Giai đoạn 2, lát cắt đầu)
- Mã mới `src/specsnap/pipeline/`: `textlines.py` (TextLine, gom hàng theo y), `normalize.py` (Bước 7, Decimal), `locators.py` (registry + `row_anchor`), `ocr.py` (RapidOCR nạp lười, khóa RLock), `run.py` (pipeline v1: OCR → locator → chuẩn hóa; chỉ chạy khi client gửi `label` có profile + locator đã cài + có extra `[ocr]`, còn lại rơi về stub). Worker dùng `pipeline.run.run_pipeline`. `eval/run.py` (harness v0). pyproject: extra `ocr`, mypy override, ruff ignore cho `eval/spike`.
- **Chưa làm**: cắt/nắn màn hình, quality gate, `table_cell`/`positional`, keno (OCR không đọc được số), nhận dạng loại màn hình, chấm tin cậy. Vì chưa chấm tin cậy nên v1 **luôn `needs_review`** (`confirmation_reason: unscored`), không bao giờ `accepted`.
- Kiểm chứng: pytest 39 passed (gồm test ảnh LoL thật); ruff + mypy --strict sạch. Eval: LoL 4/4 giá trị đúng (2 ảnh `confirmed`, 2 `derived`; IN 2917/3157, OUT 2001/2106 — OUT đọc `200179` cent, truncate). 10 dòng ground truth bị bỏ qua (nhãn chưa có locator). Mẫu quá nhỏ để kết luận precision.
- Lỗi đã sửa: deadlock do `Lock` không tái nhập trong `ocr.py` (test treo) → `RLock`.

## Đã làm (đợt 7 — locator `positional`)
- `locators.py`: thêm `positional` (kiểu ô P/Z/M/N, `after`/`skip`/`index`, `structure_signature`), và `row_anchor` nay nhận dòng "Nhãn:giá trị" nằm trong cùng một ô OCR (bảng đỏ). `normalize.clean_numeric`: xử lý `S824.31`→`824.31` và dấu nghìn bị đọc thành `.` (`$2.250.00`, `16.960.99`).
- Profile seed mới (draft): `red_table`, `red_numeric`, `meters`, `slot_audit` ở `src/specsnap/labels/`. Chúng cũng hiện trong `GET /v1/labels` cho key test (đã sửa test); IN/OUT của bảng đỏ/Meters vẫn là **đề xuất chưa khách xác nhận**.
- Eval (`eval/run.py`, **chọn profile theo ground truth — "oracle"**, chưa có nhận dạng loại): 14 giá trị có đáp án đều đúng, trong đó 2 giá trị slot_audit OUT đúng sau làm tròn (`824.31`→824, `7323.44`→7323) nhưng quy tắc làm tròn chưa chốt (Q-001) nên giữ `rounding_unknown`; Meters OUT `16960.99` chưa có đáp án. Bỏ qua: keno, bill. Mẫu rất nhỏ, profile được viết sau khi đã xem chính các ảnh này → số liệu lạc quan, chưa phải độ chính xác thật.
- pytest 43 passed, ruff + mypy sạch.

## Đã làm (đợt 8 — quality gate, thử cắt màn hình)
- `pipeline/screen.py`: `assess_quality` (blur = variance Laplacian, glare = tỷ lệ V>250; chỉ loại ảnh hỏng hẳn: blur<5, glare>60%), `decode`, `crop_screen` (nắn 4 góc đã biết → rộng 1600 px). `run_pipeline` giờ trả `rejected` + `reject_reasons` khi ảnh hỏng, ghi `quality` vào kết quả, và gắn lý do `screen_not_cropped` cho mọi trường vì OCR vẫn chạy trên ảnh gốc.
- **Thất bại có chủ đích ghi lại**: bộ dò tứ giác màn hình bằng mặt nạ độ sáng cho khung sai (lol/keno còn lẫn QR và nhãn số máy; bảng đỏ cho tam giác cắt mất chữ — nắn theo khung đó sẽ làm mất số); dò biên Canny + ràng buộc "chứa ≥98% khung chữ OCR" cho 0/12. Nguyên nhân: màn hình bị mép ảnh cắt, viền LED sáng, overlay chỉ phủ một phần màn hình. Dò QR bằng `cv2.QRCodeDetector` cũng 0/12. Tôi đã **xóa** bộ dò thay vì để một detector gây hại.
- Hệ quả: ADR-005 (không đọc ngoài màn hình) **chưa được đảm bảo** — chỉ may mắn là locator neo theo chữ/cấu trúc nên không chọn nhầm nhãn số máy. Cần: detector học máy (spec đã dự kiến v2, ≥300 ảnh gán khung) hoặc cho client gửi 4 góc / khung cắt; trong lúc chờ có thể lọc dòng OCR theo vùng chữ.
- pytest 48 passed, ruff + mypy sạch; eval không đổi (không còn cắt nên số giống đợt 7).

## Đã làm (đợt 9 — C + A: không cắt màn hình)
- [ADR-012](../../DECISIONS.md) (tạm thời) điều chỉnh cách thực thi ADR-005 ở v1; sửa PIPELINE Bước 3 và LABELS.
- `textlines.main_cluster`: loại cụm chữ nhỏ ở xa. Bản đầu "chọn một cụm lớn nhất" **sai**: trên `lol_m11_002` nó bỏ cả khối chứa đáp án (khối voucher dài hơn) → đổi sang chỉ bỏ cụm ≤3 dòng và <25% ký tự. Trên 12 OCR mẫu chỉ bỏ rác/ngày giờ/footer (`BAHELPXT`, `12/2/2026`, `Touch to see details`...), không mất ô đáp án.
- `positional` bắt buộc `structure_signature` (regex); `slot_audit` có chữ ký `MZ{3}MP{3}MZMZ{4,5}MZ{6}MZ` (khớp cả 2 mẫu). Test: số lạ chen vào bị `structure_mismatch`; thiếu chữ ký → `missing_structure_signature`; `main_cluster` không bỏ khối lớn tách rời.
- pytest 51 passed, ruff + mypy sạch; eval giữ nguyên 10/10 (chọn profile theo ground truth). Chữ ký slot_audit viết từ chính 2 ảnh mẫu → có thể quá khít, cần thêm ảnh để nới.
- Chưa làm: test nhiễu trên ảnh thật (chỉ test tổng hợp), nhận dạng loại màn hình.

## Việc tiếp theo / bàn giao
- Giai đoạn 2 tiếp: `table_cell` (keno cần bộ đọc số riêng trước), cắt/nắn màn hình, quality gate, nhận dạng loại màn hình để bỏ "oracle" khỏi eval.
- ~~Lưu ảnh kiểm thử~~ — xong ở đợt 4 bên dưới. (Ghi chú: trước đó tôi nói "8 ảnh", thực tế chỉ có 7 ảnh mới trong phiên; cộng 5 ảnh có sẵn từ 2026-12-02 thành 12.)

## Đã làm (đợt 4 — dữ liệu kiểm thử)
- Chép 7 ảnh mới vào `datasets/<loại>/images/` và ghi `ground_truth.jsonl` cho 6 loại màn hình: `keno` (3), `lol` (2), `red_table` (3), `meters` (1), `bill` (1), `slot_audit` (2) = 12 ảnh. Thư mục `_unassigned/` cũ đã được dọn (2 ảnh bảng đỏ chuyển sang `red_table/`; trùng ảnh mới thì đặt tên `_002`).
- Thêm trường `status` (`confirmed`/`derived`/`proposed`/`ambiguous`) và `labels_visible` vào định dạng ground truth, cập nhật [datasets/README.md](../../../datasets/README.md). Chỉ 5/12 ảnh là `confirmed`; còn `derived` 2, `proposed` 4, `ambiguous` 1.
- Ảnh và `ground_truth.jsonl` bị `.gitignore` chặn nên không có gì để commit ngoài README và tài liệu; đã kiểm tra 12 dòng đều parse được và trỏ đúng file ảnh.
- Phát hiện: `keno_m08_002` và `lol_m11_002` cùng máy với ảnh cũ nhưng khác ảnh (cận cảnh mất cột nhãn / giá trị thời điểm khác) nên giữ làm mẫu mới; `red_numeric_001` là biến thể bảng đỏ **không chữ nhãn** (thứ tự dòng khớp bảng có nhãn, IN = dòng 5, OUT = dòng 4 — đề xuất).
- Giai đoạn 1: khung dịch vụ (`pyproject.toml`, tooling, docker-compose, Alembic), thêm bảng template/mẫu vào migration đầu tiên.
- Spike Giai đoạn 2b trước khi dựng vòng học.
- Hỏi khách các câu Q-005, Q-008, Q-009, Q-010 và Q-001 (làm tròn).
- Cập nhật dòng `Cập nhật lần cuối` ở DECISIONS.md, OPEN_QUESTIONS.md (hai file không có dòng này) nếu muốn đồng bộ chuẩn.
