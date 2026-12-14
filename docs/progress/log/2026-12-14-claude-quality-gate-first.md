# 2026-12-14 — claude — Quality gate chạy đầu pipeline

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit
- **Giai đoạn ROADMAP**: Giai đoạn 2/2b
- **Yêu cầu**: Ảnh khi xử lý luôn qua bước kiểm tra chất lượng và bị trả về ngay khi không đạt (cách B: chuyển kiểm tra lên đầu `run_pipeline`).

## Đã làm
- `src/specsnap/pipeline/run.py`: giải mã + `assess_quality` chạy trước mọi nhánh rơi về `stub` (không nhãn + tắt `match_select`, thiếu OCR, nhãn chỉ-Vision mà cổng đóng). Nhánh `stub` có ảnh tốt nay ghi `quality` (hàm `_with_quality`).
- `tests/test_screen.py`: 3 test mới (ảnh mờ bị loại ở cả 3 nhánh cũ, bytes không giải mã được, ảnh tốt rơi về stub có `quality`).
- `tests/conftest.py`: `PNG` mẫu đổi từ magic bytes + số 0 sang ảnh nhiễu 64×48 giải mã được (ảnh cũ nay bị `unreadable_image`). `tests/test_pipeline_run.py` dùng ảnh này.

## Quyết định / phát hiện
- Hành vi đổi: job trước đây ra `needs_review` từ pipeline giả với ảnh hỏng nay ra `rejected`. Không thêm ADR vì đây là sửa thứ tự cho đúng thiết kế §2 (thất bại sớm).
- Đo trên `data/specsnap.db` (267 kết quả, 214 ảnh): blur thấp nhất 63.6, glare cao nhất 0.177 — chưa ảnh nào chạm ngưỡng; chỉ số toàn ảnh không tương quan với ô `unreadable`. Ngưỡng cần hiệu chỉnh bằng ảnh hỏng thật/giả lập.

## Kiểm chứng
- `pytest -q`: 243 passed. `ruff check`, `ruff format --check`, `mypy`: sạch.
- Không đổi locator/pipeline trích xuất nên không chạy eval harness.
- Chưa kiểm chứng: kết quả `rejected` vẫn đến bất đồng bộ (qua job/webhook), không trả ngay trong response upload.

## Tài liệu đã cập nhật
- [x] STATUS.md  - [ ] ROADMAP.md  - [x] CHANGELOG.md  - [ ] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] PIPELINE

## Việc tiếp theo / bàn giao
- Hiệu chỉnh ngưỡng blur/glare bằng ảnh hỏng; cân nhắc đo chất lượng cục bộ tại ô IN/OUT.
- Nếu cần lỗi đồng bộ lúc upload: thêm quality gate ở tầng API (đổi hợp đồng API.md).
