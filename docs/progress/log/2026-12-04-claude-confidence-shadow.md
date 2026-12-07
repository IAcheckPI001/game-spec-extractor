# 2026-12-04 — claude — Chấm tin cậy v1 chạy bóng (ADR-019)

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit (sau `edc3a1e`; ADR-017/018 cũng chưa commit)
- **Giai đoạn ROADMAP**: Giai đoạn 3 — chấm tin cậy (làm sớm, chạy bóng)
- **Yêu cầu**: "Viết ADR chấm tin cậy và cài chế độ chạy bóng". Làm sau spike "Vision đọc trước, OCR kiểm chứng" ([nhật ký](2026-12-04-claude-vision-first-spike.md)): đồng thuận hai nguồn đạt 36/102 ảnh, sai 0.

## Đã làm
- **ADR-019** trong `DECISIONS.md`:
  - luật đồng thuận A / B / S;
  - tự duyệt = template `auto` + đạt luật;
  - chạy bóng trước;
  - điều kiện bật thật: cận trên tỉ lệ sai 95% ≤ 0,5%;
  - nới ADR-010 cho phía Vision học cả khi OCR không đọc ra số.
- **`pipeline/vision_rows.py`** (mới):
  - `VisionRows` cùng prompt đọc mọi dòng;
  - xử lý số: `parse_raw`, `apply_combo` (dollar/cent × giữ / cắt / làm tròn), `ocr_has` (token OCR đúng chuỗi chữ số);
  - bộ nhớ theo tên dòng: `keyed_rows` (tên, cột, thứ tự trùng tên), `predict`, `learn_spec` (learned / narrowed / reset / partial / unreadable; bỏ dòng không tên);
  - `score_shadow` (A/B/S, bỏ số 0) và `shadow_check`.
- **`pipeline/vision.py`**: `AnthropicVisionReader.read_rows` (tách `_ask` dùng chung), protocol `RowsReader`.
- **`pipeline/run.py`**:
  - `run_pipeline(shadow=, template_info=)`: gọi `read_rows` song song với OCR (`_start_rows`), chấm cuối pipeline (`_finish_shadow`).
  - Chỉ ghi `out.vision`, `out.shadow` và check `confidence_shadow`. Vision lỗi / quá hạn không làm hỏng job, `decision` không đổi.
  - Chỉ số do OCR template trích mới được tính vào luật A/B; profile Vision (keno, màn hình lạ) thì không.
- **`pipeline/learned.py`**: `TemplateInfo` (id, status, vision_spec); `TemplateStore.info` theo nguồn profile.
- **`learning/service.py`**:
  - `load_templates` điền `info` (gồm seed chỉ có Vision);
  - `learn_from_review` = `_learn_ocr` (code cũ) + `_learn_vision`: thu hẹp `settings.vision_spec` của template mà job thuộc về, kể cả `unlocalized`, và trả `learning.vision`.
- **`learning/shadow_report.py`** + CLI `python -m specsnap.cli shadow-report`: số ca đồng thuận / lẽ ra tự duyệt, số sai so với review cuối, cận trên 95% (0 lỗi → 3/n; có lỗi → Wilson).
- **Cấu hình**: `confidence_shadow` (`SPECSNAP_CONFIDENCE_SHADOW`, mặc định false). Worker nạp kho template khi `match_select` hoặc `confidence_shadow`, rồi truyền `template_info`, lưu `vision`/`shadow`.
- **DB**: cột `extraction_results.vision`, `.shadow`; migration `0003`.
  - Đã thử upgrade / check / downgrade / upgrade trên DB tạm.
  - **Đã áp vào `data/specsnap.db`** (chỉ thêm 2 cột rỗng). Bản sao trước đó: `data/backups/specsnap-before-0003-2026-12-04.db`.
- **`eval/replay.py --vision-cache DIR`**: chấm chạy bóng + học phía Vision bằng code thật trên Vision cache của spike.
- **`eval/spike/vision_first.py`**: thêm `--export` (dự đoán từng ảnh) và `status` (dùng để đo đồng thuận).
- **Test**: `tests/test_confidence_shadow.py` (9 test):
  - số và quy đổi;
  - học / thu hẹp / bỏ dòng không tên / mơ hồ;
  - luật A/B/S, số 0, màn hình lạ;
  - cận trên;
  - `_finish_shadow` không đổi decision và chịu được Vision lỗi;
  - `_start_rows` khi reader không hỗ trợ;
  - học `vision_spec` qua review API, và không đụng tới spec khi job không có Vision.
- **Tài liệu**: DECISIONS (ADR-019), API.md (§5.5 `learning.vision`, check `confidence_shadow`, §9), PIPELINE.md (§0 bước 8/9/10, Bước 9), ARCHITECTURE.md (cột, `settings.vision_spec`, biến môi trường), ROADMAP, CHANGELOG, STATUS, `env.example`.

## Quyết định / phát hiện
- **Replay bằng code thật lúc đầu ra 38 ca đồng thuận, sai 1.** Đó là ảnh "Master Accounting" bị cắt mất nhãn, Vision chỉ ghi được dòng không tên: luật S chọn dòng `$0.00` thứ n, và token OCR "0.00" lại khớp. Đã thêm hai bộ lọc:
  - dòng không tên không làm mốc;
  - số 0 không tính là bằng chứng.
  Sau đó: **đồng thuận 31, sai 0** (cận trên 95% khoảng 9,7%); lẽ ra tự duyệt (template `auto`) 9, sai 0; theo luật A 20 / B 26 / S 23.
  - Hai bộ lọc được chỉnh trên chính bộ dữ liệu này, nên chưa phải bằng chứng độc lập. Đây chính là lý do phải chạy bóng.
  - Spike ra 36 vì spike khớp template bằng tập tên dòng; replay dùng nhận dạng thật, và ít ca đạt S hơn sau khi bỏ dòng không tên.
- Prompt đọc mọi dòng rút gọn câu chữ của `in_guess` / `out_guess` để vừa giới hạn dòng. Nghĩa giữ nguyên, nhưng chưa gọi lại Vision để đo prompt mới.
- Màn hình lạ khi bật chạy bóng gọi Vision 2 lần (đọc IN/OUT tổng quát + đọc mọi dòng). Có thể gộp sau.

## Kiểm chứng
- `pytest -q`: **123 passed**. `ruff check`, `ruff format --check`, `mypy` (src) sạch.
- `alembic upgrade head` / `check` / `downgrade 0002` / `upgrade head` trên DB tạm: không lệch model.
- `eval/run.py --with-label`: tổng hợp trường không đổi (chạy bóng mặc định tắt).
- `eval/replay.py --jsonl datasets/replay/2026-12-04-test-ui.jsonl`: đúng cả hai 46, sai im lặng 11 (không đổi). Thêm `--vision-cache datasets/spike/vision_first`: đồng thuận 31, sai 0; học phía Vision: learned 18, narrowed 33, unreadable 19, reset 3, partial 3.
- `python -m specsnap.cli shadow-report` chạy được trên DB thật (chưa có dữ liệu chạy bóng).
- **Chưa kiểm**: chạy thật qua `/ui` + worker với `SPECSNAP_CONFIDENCE_SHADOW=true` (gọi `read_rows` thật trong pipeline).

## Tài liệu đã cập nhật
- [x] STATUS.md  - [x] ROADMAP.md  - [x] CHANGELOG.md  - [x] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] API/PIPELINE/ARCHITECTURE

## Việc tiếp theo / bàn giao
- Chủ dự án: bật `SPECSNAP_CONFIDENCE_SHADOW=true` (cùng `SPECSNAP_ALLOW_EXTERNAL_LLM=true`, `SPECSNAP_MATCH_SELECT=true`), khởi động lại server, test qua `/ui` như bình thường, định kỳ chạy `python -m specsnap.cli shadow-report`.
- Sau đó: gộp hai lượt Vision ở màn hình lạ; hiển thị "lẽ ra tự duyệt" trên `/ui`; khi đủ bằng chứng → ADR bật `accepted` + `audit_rate`.
- Vẫn chờ: quy tắc làm tròn (lệch ADR-007), sản lượng và số loại màn hình thực tế.
