# 2026-12-14 — claude — Chặn bộ nhớ dòng chéo giữa các loại màn hình (ADR-039)

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ `74e531a` + thay đổi chưa commit
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: các job thử nghiệm với OpenAI trả IN/OUT sai; sửa lỗi bộ nhớ dòng của template khác ghi đè đề xuất Vision.

## Đã làm
- Phân tích 10 job ngày 2026-12-14 (DB dev, chỉ đọc): 4 job khớp template OCR đều đúng; 6 job sai là 2 ảnh Keno chụp nguyên khung không được nhận dạng (điểm khớp 0,57 / 0,66 < 0,7), rơi về Vision tổng quát. Review của cả 6 ra `unlocalized`.
- `pipeline/run.py`: `memory_similarity` (điểm giống màn hình giữa ảnh và từng template có bộ nhớ dòng), `apply_row_memory` nhận `similarity` và bỏ template < `ROW_MEMORY_MIN_SIM` (0,4); `_matcher_store` dùng chung với `select_profile`.
- `pipeline/learned.py` + `learning/service.py`: `TemplateInfo.fingerprint` cho template chỉ-Vision.
- `eval/replay.py`: truyền cùng cổng. Test: 2 test mới trong `tests/test_row_memory.py`, sửa 1 test cũ (đặt điểm giống tường minh).

## Quyết định / phát hiện
- ADR-039. Ngưỡng chọn từ 19 trường từng bị bộ nhớ dòng thay: hai ca sai có điểm 0,37 và 0,35; ca đúng phần lớn ≥ 0,47.
- Vấn đề còn lại (chưa sửa): Keno ảnh gốc không nhận dạng được; Vision tổng quát (gpt-6-luna) đọc lệch dòng/cột MASTER–PERIOD–BILL và mất chữ số, kết quả khác nhau giữa các lần trên cùng ảnh; `read_rows` mất tên dòng.

## Kiểm chứng
- `pytest -q`: 279 passed. `ruff check`, `ruff format --check`, `mypy`: sạch.
- Phát lại Mức 0 trên 33 job Vision tổng quát đã lưu (scratchpad, bản sao DB): trường đúng 34/66 → 36/66, không trường nào tệ đi; RSTZNZ IN 0 → 7380.00.
- `eval/replay.py --db data/specsnap.db`: 152/277 đúng cả cặp, giống hệt khi đặt ngưỡng 0 (replay ít có bản đọc mọi dòng nên không đi qua cổng).

## Tài liệu đã cập nhật
- [x] DECISIONS.md (ADR-039)  - [x] CHANGELOG.md  - [x] PIPELINE.md  - [x] STATUS.md

## Việc tiếp theo / bàn giao
- Nhận dạng Keno trên ảnh gốc (tiêu đề gần đúng `TERNINAL`, chữ phụ MASTER/PERIOD/QUANTITY) hoặc tự cắt màn hình.
- Tạm thời: client gửi `label=keno` cho ảnh Keno.
