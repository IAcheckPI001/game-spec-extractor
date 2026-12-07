# 2026-12-04 — claude — Bộ replay + template nhiều dấu vân tay (ADR-018)

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit (sau `edc3a1e`; ADR-017 cũng chưa commit)
- **Giai đoạn ROADMAP**: Giai đoạn 2b
- **Yêu cầu**: Sau kiểm duyệt đợt test 102 ảnh ([nhật ký](2026-12-04-claude-test-run-100-audit.md)), chủ dự án chọn "replay + P1": dựng bộ phát lại để đo, rồi làm nhận dạng màn hình (nhiều dấu vân tay, gộp trùng, thử rule khi không khớp).

## Đã làm
- `eval/replay.py`: nạp đợt test từ DB thật (chỉ đọc) hoặc JSONL; phát lại theo thứ tự upload trên DB tạm bằng code pipeline + vòng học thật; review giả lập (xác nhận nếu đúng, sửa nếu sai, `ambiguous` → chọn lại đúng ô người dùng đã chọn từ mẫu học thành công). Không gọi Vision: rơi về Vision tổng quát thì dùng lại số Vision lần đầu. Cờ `--set run.X=…/service.X=…` để thử tham số; chỉ số "trần nhận dạng" (có template sẵn trích đúng không). Đã xuất `datasets/replay/2026-12-04-test-ui.jsonl` (không commit).
- `pipeline/learned.py`: `LearnedTemplate.fingerprints` (tuple), `TemplateStore` (learned + `seed_fingerprints`).
- `pipeline/run.py`: `select_profile` (đổi tên từ `_select_profile`) so khớp mọi dấu vân tay, nhận `seed_extra`; `clean_extraction`; `_supported` → `supported`. `run_pipeline(..., seed_extra=)`.
- `learning/service.py`: `known_templates`, `load_templates`, `TemplateStoreCache` (thay `load_learned_templates`/`LearnedTemplateCache`; dấu thay đổi thêm số mẫu); mẫu tốt cộng dấu vân tay (tối đa 15); `find_link` + outcome `linked`; sửa trên seed → tách template học (`forked_from_seed`); trượt hồi quy → template riêng (`split_after_conflict`); gộp gần trùng (`merged_into_similar`, giống ≥ 0.6); `_reprocess` nhận `profile_source`.
- `learning/consolidate.py` + CLI `consolidate-templates [--apply] [--min-sim]`.
- `worker/runner.py` dùng `TemplateStoreCache`. `/ui`: thông điệp `linked` và giải thích `reason`.
- Test: `tests/test_template_store.py` (7), sửa `test_learning_api.py` (split, fork), `test_worker_bottlenecks.py`, `test_select.py`.
- Tài liệu: ADR-018; API.md §5.5/§9; PIPELINE.md §0, Bước 10; ARCHITECTURE.md; ROADMAP; CHANGELOG; STATUS.

## Quyết định / phát hiện
- **Bỏ "thử rule top-k"** (đã cài, đo, gỡ): 11 ca chọn bằng thử rule chỉ 1 đúng; sai im lặng 9 → 24. Rule của màn hình khác vẫn trích ra số "sạch"; seed khác đơn vị trả ×100; còn đè lên template đã khớp đúng nhưng có cờ.
- **Gắn mẫu chỉ khi đúng từng số**: gắn khi "đúng sau làm tròn" làm mất quy tắc làm tròn (seed `meters` trả `21996.60`) → 43 so với 46.
- **Trần nhận dạng thấp**: trong ~41 ảnh rơi về Vision chỉ ~5 có template sẵn trích đúng. Nhận định "53 ảnh không khớp là nghẽn lớn nhất" ở báo cáo kiểm duyệt là **quá tay**: phần lớn là loại màn hình mới lần đầu, OCR không đọc số, hoặc rule (`positional`) của chính loại đó không áp được sang ảnh khác khung (vd biến thể "3P/TOTAL" bị cắt nhãn).
- Màn hình RECORD đầy đủ giờ dồn về **một** template, mọi ảnh sau đều đúng.

## Kiểm chứng
- `pytest -q`: 114 passed. `ruff check`, `ruff format --check`, `mypy` (src) sạch.
- Replay 102 ảnh (`python eval/replay.py --jsonl datasets/replay/2026-12-04-test-ui.jsonl`):

| | Baseline (code trước) | Sau ADR-018 |
|---|---|---|
| Đúng cả hai (từng số) | 41 | **46** |
| Đúng nếu bỏ qua làm tròn | 51 | **56** |
| Trường đúng / 204 | 107 | 115 |
| Template học | 29 | **20** |
| Tổng lượt review | 137 | 129 |
| Sai im lặng từ template | 9 | 11 |

  Baseline replay khớp lần chạy thật (42 ảnh đúng, 29 template). Thử nghiệm phụ: không cộng dấu vân tay mẫu → 39; không gắn mẫu → 45 (nhưng gắn kiểu "đúng sau làm tròn"); `MERGE_MIN` 0.55/0.6/0.75 không đổi độ chính xác, 0.6 gộp được 2.
- `eval/run.py --with-label` và chỉ-có-ảnh: tổng hợp trường giống nhau ở hai chế độ, không có sai im lặng (`select_profile` không đổi khi chưa có template học).
- `consolidate-templates` chạy thử trên `data/specsnap.db`: **12/29** template gộp được (vd 3 bản trùng RECORD → template `auto`). Sau đó chủ dự án cho phép → đã `--apply`: 12 template nguồn → `disabled` + `settings.merged_into`, mẫu chuyển sang template đích; còn 18 template học đang dùng (2 `auto`, 16 `learning`) + 3 seed; chạy thử lại báo 0 template gộp được. Bản sao trước khi gộp: `data/backups/specsnap-before-consolidate-2026-12-04.db` (khôi phục = chép đè lại `data/specsnap.db` khi dừng server/worker).
- Chưa kiểm: chạy thật qua `/ui` với worker (chỉ kiểm cú pháp JS bằng `node --check`).

## Tài liệu đã cập nhật
- [x] STATUS.md  - [x] ROADMAP.md  - [x] CHANGELOG.md  - [x] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] API/PIPELINE/ARCHITECTURE

## Việc tiếp theo / bàn giao
- Chủ dự án: xác nhận quy tắc làm tròn (lệch ADR-007). (`consolidate-templates --apply` đã chạy.)
- Theo replay, nghẽn còn lại: đơn vị/làm tròn ở màn hình lạ (13 trường chỉ lệch làm tròn + các ca ×100), rule tổng quát hơn `positional`, OCR không đọc số (17 ảnh), chấm tin cậy (11 sai im lặng phải bị chặn trước khi cho `accepted`).
