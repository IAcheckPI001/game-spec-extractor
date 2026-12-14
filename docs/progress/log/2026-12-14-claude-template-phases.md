# 2026-12-14 — claude — Hai pha theo template (ADR-035)

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit
- **Giai đoạn ROADMAP**: Giai đoạn 2/2b
- **Yêu cầu**: Template đang học thì dùng thêm Vision; sau 10/10 lần đúng liên tiếp chuyển `auto` chỉ dùng OCR và tự duyệt; người dùng sửa khi `auto` thì học lại với ngưỡng ngắn (phương án c).

## Đã làm
- `docs/DECISIONS.md`: ADR-035; ADR-019 ghi phần tự duyệt bị thay thế.
- `src/specsnap/pipeline/run.py`: `template_gate` (learning / accept / audit / low_confidence); template OCR đang học → `_start_rows` + `_finish_shadow` (Vision đọc mọi dòng); `auto` đạt → `decision = accepted`, `final.source = auto`, trường `accepted`; tham số `audit_rate`.
- `src/specsnap/learning/service.py`: mặc định 10/10; `relearning` 3/3 (`settings.relearn_n/relearn_k`); `_demote` thay mọi chỗ đặt `learning` khi bị sửa; `_ocr_confirm` (số có `vision_proposed`/`pipeline_stub` ghi `confirm_vision`); `_seen_image` bỏ đếm ảnh trùng SHA (kể cả review lại chính job), `reason = duplicate_image`.
- `core/config.py` + `worker/runner.py` + `env.example`: `SPECSNAP_AUDIT_RATE` (0.05).
- Test: `tests/test_template_phases.py` (7 test). `conftest.insert_job` mỗi job một SHA riêng. Sửa 3 test theo ngưỡng mới / ảnh trùng.

## Quyết định / phát hiện
- Kiểm tra tối thiểu ở `auto` = `clean_extraction(..., allowed_reasons=frozenset())` + khớp trực tiếp. Trên DB dev (213 ảnh khác nhau): 126 đạt, 124 đúng (98,4%). Hai ca sai: dòng OCR gộp hai nhãn (`red_table`), OCR mất dấu thập phân (template học).
- Template cũ lưu sẵn `settings.n/k = 5` nên vẫn dùng 5/5; template đã `auto` sẽ tự duyệt ngay sau triển khai.
- `relearning` (đã có trong schema) nay thật sự được dùng.

## Kiểm chứng
- `pytest -q`: 250 passed. `ruff check`, `ruff format --check`, `mypy`: sạch.
- `eval/replay.py --db data/specsnap.db`: đúng cả hai lần đầu 149/267 (không đổi). Template học theo trạng thái: 10/10 → `learning` 35; với `--set service.DEFAULT_N=5 --set service.DEFAULT_K=5` → `auto` 2, `learning` 33. Replay không đi qua `run_pipeline` nên không đo cổng `auto`; số liệu cổng lấy từ phép đo trên DB ở trên.
- Chưa kiểm chứng: chạy thật với Vision (cần API key), chi phí token pha `learning`.

## Tài liệu đã cập nhật
- [x] STATUS.md  - [x] ROADMAP.md  - [x] CHANGELOG.md  - [x] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] API/PIPELINE

## Việc tiếp theo / bàn giao
- Đặt lại `n/k` cho template cũ (`PUT /v1/admin/templates/{id}/settings`) và rà các template đang `auto`.
- Gắn `mixed_row` cho dòng OCR chứa nhiều nhãn; kiểm tra độ lớn/số chữ số so với mẫu tốt của template.
- Báo cáo `template_correction_rate` và kết quả `audit_sample`.
