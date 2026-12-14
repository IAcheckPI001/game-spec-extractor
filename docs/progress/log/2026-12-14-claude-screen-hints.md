# 2026-12-14 — claude — Nhận dạng màn hình khi OCR đọc kém (ADR-040)

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ `74e531a` + thay đổi chưa commit
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: người dùng chỉ upload ảnh; nhận ra mẫu màn hình (Keno chụp nguyên khung) thay vì rơi về Vision tổng quát.

## Đã làm
- `pipeline/run.py`:
  - `marker_present` + `_ocr_norm`: chữ phụ so gần đúng sau khi đổi ký tự OCR hay nhầm; `title_anchor_rescue` cho phép cứu bằng chữ phụ + tiêu đề cột khi template không đứng thứ hai.
  - `vision_title_profile` + `seed_labels`: tiêu đề Vision → đúng một seed, có luật mơ hồ (chữ nằm trong tiêu đề seed khác).
  - Nhánh màn hình lạ: chạy `read_rows` song song với `vision_fields` tổng quát; khớp tiêu đề → chuyển sang seed, gắn `title_anchor`, `vision_title`; không khớp → dùng kết quả tổng quát đã chạy. Không gọi `read_rows` lần hai.
- `tests/test_screen_hints.py`: 5 test (chữ phụ gần đúng, cứu Keno khi không đứng thứ hai, khớp tiêu đề và ca mơ hồ METER, chuyển seed trong pipeline, giữ tổng quát khi tiêu đề lạ).
- `LABELS.md`, `PIPELINE.md`, `CHANGELOG.md`, ADR-040.

## Quyết định / phát hiện
- Ca XKJ4EB: Vision đọc `METER (partially cut off)` trên màn hình LoL; luật đầu tiên đưa nhầm về Meters. Đã thêm luật mơ hồ.
- Ảnh EW52YK, WW8RJC (Vision không đọc được tiêu đề) là Keno, được nhận nhờ chữ phụ OCR.

## Kiểm chứng
- `pytest -q`: 284 passed. `ruff check`, `ruff format --check`, `mypy`: sạch.
- Chạy lại chọn template trên 46 SHA từng rơi về Vision tổng quát (bản sao DB): 12 ảnh Keno vào `seed:keno` (8 OCR, 4 tiêu đề Vision), không kéo nhầm ảnh khác loại.
- Chữ phụ gần đúng trên 219 SHA đã review: 11 khớp, đều Keno.
- `eval/replay.py --db data/specsnap.db`: đúng cả cặp 152/277 (không đổi); trường sai IN 32→28, OUT 54→46; trường trống +16 vì replay không gọi Vision cho `seed:keno`. Với `--set run.TITLE_RESCUE=0`: 146/277.
- Chưa đo: số đúng thật của đường Keno trên ảnh gốc (cần gọi Vision), token tăng khi chuyển seed.

## Tài liệu đã cập nhật
- [x] DECISIONS.md (ADR-040)  - [x] CHANGELOG.md  - [x] PIPELINE.md  - [x] LABELS.md  - [x] STATUS.md

## Việc tiếp theo / bàn giao
- Chạy lại các ảnh Keno đã thử qua Vision thật để đo IN/OUT trên đường `seed:keno`.
- Lưu dấu nhận dạng từ review `unlocalized` (tiêu đề Vision) để lần sau nhận ra mẫu chưa có trong seed.
