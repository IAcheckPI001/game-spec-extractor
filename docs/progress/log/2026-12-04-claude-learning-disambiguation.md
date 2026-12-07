# 2026-12-04 — claude — Gỡ mơ hồ khi học (ADR-017)

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit (sau `edc3a1e`)
- **Giai đoạn ROADMAP**: Giai đoạn 2b
- **Yêu cầu**: Chủ dự án gửi ảnh màn hình "RECORD > CURRENT DATA", sửa IN = 19065, OUT = 10356 (= dòng TOTAL ÷ 100). Vòng học v1 không học được (`ambiguous`). Làm mục 1 của đề xuất: chọn ô khi mơ hồ, ưu tiên khớp trọn nhãn, sửa `exclude_rows`, tự sinh `exclude_rows`, kèm ADR-017.

## Đã làm
- `docs/DECISIONS.md`: ADR-017 (Accepted).
- `pipeline/locators.py`: `_full_score` (độ giống toàn bộ nhãn dòng); trong các dòng ngang điểm chuỗi con (chênh < 0.05), dòng có full ≥ 0.85 và hơn đối thủ ≥ 0.10 thắng không cờ; còn lại giữ hành vi cũ. `_excluded`: loại dòng khi khớp loại trừ > neo, hoặc cùng ≥ 0.85 và full với cụm loại trừ > full với neo.
- `learning/derive.py`: `_rival_labels` → `exclude_rows` từ các dòng khác vượt ngưỡng neo; thử có rồi không có `exclude_rows`, chỉ nhận khi locator trả đúng ô và không cờ.
- `learning/localize.py`: `Candidate.line` (chỉ số dòng trong `text_lines`), `localize(..., line=)` giới hạn trong ô đã chọn.
- `learning/service.py`: `check_cells` + `CellError` (dòng có thật, IN ≠ OUT, số khớp ô đúng một cách hiểu); `learn_from_review(..., cells)`; `ambiguous` trả `candidates` (`line`, `text`, `row`, `units`, `bbox`).
- `api/routes/extractions.py`: `ReviewBody.cells`; lỗi → `400 invalid_param` `cells.in|cells.out|cells`, không ghi review.
- `ui/index.html`: khi `ambiguous` hiện danh sách ô dạng nút + khung nét đứt bấm được trên ảnh phóng to; "Học với ô đã chọn" gửi `values` + `cells`. Nhãn khung đặt bên phải để không đè dòng trên; form lightbox canh trên.
- `eval/spike/learn_probe.py`: cờ `--pick` mô phỏng người dùng chọn ô (ô "đúng" = ô profile seed định vị được).
- Sửa lỗi phát sinh từ phiên trước: dấu thay đổi của `LearnedTemplateCache` dựa `max(updated_at)` có thể trùng giá trị trên Windows (đồng hồ ~ms) → bỏ sót đổi trạng thái; thêm số template đang dùng vào dấu.
- `tests/test_disambiguation.py` (7 test, dựng lại màn hình RECORD).

## Quyết định / phát hiện
- ADR-017. Gom giả thuyết qua nhiều mẫu để sau (không gỡ được khi các ảnh cùng một máy cùng số).
- OCR thật đọc nhãn dính liền (`TOTALIN`, `TOTALINCOIN`) — khớp vẫn đúng vì so trên chuỗi compact.
- `TOTAL TICKET OUT` cũng vượt ngưỡng neo `TOTAL IN` (khớp mờ `TOTALTI`) → được đưa vào `exclude_rows`, vô hại.
- Danh sách ứng viên trên UI chỉ giữ trong bộ nhớ trang; tải lại trang phải gửi review lại để nhận.

## Kiểm chứng
- `pytest -q`: 107 passed. `ruff check`, `ruff format --check`, `mypy` (src) qua.
- Eval (`eval/run.py --with-label` và chỉ-có-ảnh): **không đổi** so với trước (diff rỗng) → locator mới không làm lệch profile seed nào trên 24 ảnh.
- `learn_probe.py`: không chọn ô — không đổi (học 5 ảnh; áp chéo đúng 8 / có cờ 12 / sai im lặng 0). Với `--pick`: học **12** ảnh (thêm 5 lol, 2 slot_audit); áp chéo đúng **14** / có cờ 32 / **sai im lặng 0**.
- Chạy thật end-to-end trên server tạm (DB trong scratchpad, `MATCH_SELECT=true`, không Vision) với 2 ảnh khách gửi: ảnh lạ → nhập 19065/10356 → `ambiguous` + 2 ứng viên mỗi trường → bấm khung `1906500` và `1035600` (TOTAL OUT) trên ảnh → `learned`, xử lý lại ra 19065/10356. Upload lại ảnh góc khác → `match` chọn template học, **tự trích 19065 / 10356**; Xác nhận → `reinforced`. Console không lỗi.
- Chưa kiểm: ảnh của máy khác cùng loại (điểm match có thể dưới 0.7 vì template chỉ có 1 dấu vân tay).

## Tài liệu đã cập nhật
- [x] STATUS.md  - [x] ROADMAP.md  - [x] CHANGELOG.md  - [x] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] API/PIPELINE/LABELS

## Việc tiếp theo / bàn giao
- Template nhớ nhiều dấu vân tay (cộng dồn từ mẫu xác nhận).
- CLI học hàng loạt từ `datasets/*/ground_truth.jsonl`.
- Chấm tin cậy để `auto` trả `accepted`.
- Gom giả thuyết qua nhiều mẫu `ambiguous`.
