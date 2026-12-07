# 2026-12-04 — claude — Học cách làm tròn theo template (ADR-020)

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit (sau `edc3a1e`; ADR-017/018/019 cũng chưa commit)
- **Giai đoạn ROADMAP**: Giai đoạn 2b — vòng học
- **Yêu cầu**: "Làm việc 1 và 2, seed dùng lớp đè trong DB".
  - Việc 1: người dùng sửa chỉ bỏ phần lẻ (VD Meters `OUT 11921.95 → 11921`) thì hệ thống phải học được cách làm tròn cho loại màn hình đó.
  - Việc 2: gom bằng chứng làm tròn qua nhiều mẫu; thêm `drop_fraction`; hồi quy chặt; sửa chạy bóng.

## Đã làm
- **`learning/rounding.py`** (mới). Các hàm:
  - `unrounded` (raw sau quy đổi đơn vị) và `consistent_modes`;
  - `classify`: phân loại trường thành `exact` / `rounding_only` / `different`;
  - `decide` / `plan`: chỉ đổi trường chưa chốt, thu hẹp `drop_fraction`, trái cách đã chốt thì báo mâu thuẫn;
  - `evidence`: giao bằng chứng qua các mẫu, chạy lại locator;
  - `with_rounding`.
- **`learning/service.py`**:
  - `_learn_ocr`: thay khối "`agrees` → xác nhận" bằng `classify`. Đúng số thì xác nhận; chỉ khác làm tròn thì gọi `_learn_rounding`; còn lại đi luồng sửa cũ.
  - `_learn_rounding` chạy theo thứ tự:
    1. lấy giao bằng chứng (mẫu tốt cũ, `settings.rounding_evidence`, ảnh hiện tại) rồi `plan`;
    2. chạy hồi quy chặt;
    3. ghi kết quả: template học thì thêm phiên bản mới, seed thì ghi `settings.overrides`;
    4. `_reprocess`.
    Template `auto` bị hạ về `learning`. Outcome: `learned` (`reason = rounding:out=truncate`), `rounding_conflict`, `rounding_pending`.
  - Lần xác nhận đúng cũng cộng bằng chứng vào template (`_note_rounding`). Khi rule học ra phiên bản mới thì xóa bằng chứng cũ.
  - `known_templates` áp lớp đè lên trường của seed; `load_templates` đưa `overrides` vào `TemplateInfo`.
  - `relearn_rounding(session, apply)` cùng CLI `python -m specsnap.cli relearn-rounding [--apply]` (mặc định chạy thử).
- **`learning/localize.py`**: khi cả `truncate` và `round_half_up` cùng khớp thì ra `drop_fraction` (trước đây là `unknown`). Nhờ đó template học từ `4684.10 → 4684` cũng trả `4684` cho ảnh sau.
- **`learning/derive.py`**: `spec_reproduces(..., strict=)` so đúng số cho các trường đổi cách làm tròn.
- **`pipeline/normalize.py`**: thêm `drop_fraction`. Phần lẻ < .50 thì bỏ; ≥ .50 thì giữ số lẻ và gắn `rounding_unknown`.
- **`pipeline/learned.py`**: `TemplateInfo.overrides`, `apply_overrides` (chỉ cho đè khóa `rounding`, trả bản sao).
- **`pipeline/run.py`**: áp lớp đè seed trước khi trích. **Worker** luôn nạp kho template qua cache, vì seed có nhãn cũng cần lớp đè.
- **`pipeline/vision_rows.py`**: khi trường OCR còn `rounding_unknown`, chạy bóng không tính đồng thuận A/B.
- **`eval/replay.py`**: áp lớp đè seed; gắn tag `learned+rounding:`.
- **Test**: thêm `tests/test_rounding_learning.py` (10 test):
  - lõi thuần, `drop_fraction`, lớp đè;
  - giao bằng chứng; chạy bóng;
  - qua review API: template học (học truncate, gửi lại thì không lặp, ảnh sau cắt phần lẻ, sửa ngược hướng thì mâu thuẫn); seed meters qua lớp đè; `relearn_rounding` từ mẫu cũ.
  - Sửa kỳ vọng trong `test_learning_api.py`: `4684.10` nay ra `4684`.

## Quyết định / phát hiện
- **ADR-020**. Giá trị YAML đã chốt (`none`/`truncate`) không tự đổi; trái chiều thì báo `rounding_conflict`. Ghi rõ chỗ lệch với ADR-007 / Q-010.
- **`relearn-rounding` chạy thử trên `data/specsnap.db`** (không sửa gì):
  - 2 template học: `out unknown → truncate`;
  - seed `meters`: `out → drop_fraction`;
  - seed `slot_audit`: `out → truncate`;
  - seed **`red_numeric`: mâu thuẫn ở cả in/out.** YAML ghi `none`, nhưng 7 mẫu người dùng đều bỏ phần lẻ. Cần khách xác nhận (Q-010).
- **Replay**: trong 12 trường còn lệch làm tròn, 9 nằm ở luồng màn hình lạ (Vision tổng quát, `generic_reused`). ADR này không chạm tới luồng đó, vì không có template OCR để học. 3 trường còn lại là lần đầu gặp, nên học xong mới có tác dụng cho ảnh sau.

## Kiểm chứng
- `pytest -q`: **133 passed**. `ruff check`, `ruff format --check`, `mypy` (src) đều sạch.
- `eval/replay.py --jsonl datasets/replay/2026-12-04-test-ui.jsonl --vision-cache datasets/spike/vision_first`:

  | Chỉ số | Trước | Sau |
  |---|---|---|
  | Đúng cả hai | 46 | 46 |
  | Sai im lặng | 11 | 11 |
  | Trường chỉ lệch làm tròn | 13 | 12 |
  | Học làm tròn | — | 3 lần |
  | Chạy bóng | đồng thuận 31, sai 0 | đồng thuận 31, sai 0 |
- `eval/run.py --with-label`: tổng hợp trường không đổi.
- **Chưa kiểm**: chạy thật qua `/ui` + worker.

## Tài liệu đã cập nhật
- [x] STATUS.md  - [x] ROADMAP.md  - [x] CHANGELOG.md  - [x] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] API/PIPELINE/LABELS/ARCHITECTURE

## Áp lên DB dev (chủ dự án cho phép: "Sao lưu rồi áp")
- Bản sao trước khi áp: `data/backups/specsnap-before-relearn-rounding-2026-12-04.db` (SQLite backup API).
- `relearn-rounding --apply` đã áp cho 4 template:
  - `tpl_01M8ZKD6Q5FBNG9SP051QA3RKK`, `tpl_01M8ZKR0P44DQPT41507K2HV9R`: OUT → `truncate` (phiên bản mới);
  - seed `meters` (lúc này đã có 2 mẫu, nên ra `truncate` thay cho `drop_fraction` như lần chạy thử), seed `slot_audit`: OUT → `truncate` (lớp đè trong DB).
- `red_numeric` mâu thuẫn, không đổi.
- Chạy thử lại sau khi áp: chỉ còn `red_numeric`.

## Việc tiếp theo / bàn giao
- Chủ dự án: xác nhận cách làm tròn của `red_numeric` và các loại màn hình mới (Q-010). Server đang chạy tự nạp lại kho template (dấu thay đổi), không cần khởi động lại.
- Sau đó: làm tròn ở luồng màn hình lạ (Vision tổng quát); hiển thị outcome làm tròn trên `/ui`.
