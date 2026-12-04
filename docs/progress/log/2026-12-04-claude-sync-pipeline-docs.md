# 2026-12-04 — claude — Đồng bộ tài liệu với hiện trạng pipeline v1

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit
- **Giai đoạn ROADMAP**: Giai đoạn 2/2b
- **Yêu cầu**: Giải thích luồng trích xuất hiện tại và điểm nghẽn; cập nhật các tài liệu đang lệch với code; sửa các điểm nghẽn worker.

## Đã làm
- `docs/PIPELINE.md`: thêm §0 "Hiện trạng code": bảng thiết kế ↔ code cho từng bước 1–10, cách chạy trong worker, các hạn chế đã biết; đổi dòng trạng thái (trước ghi "chưa có code").
- `AGENTS.md` §6: bỏ mô tả "pipeline GIẢ / chưa có pipeline thật", thay bằng hiện trạng pipeline v1 + vòng học v1, trỏ tới PIPELINE §0.
- `docs/ARCHITECTURE.md`: dòng trạng thái; hàng `worker` ghi rõ hiện dùng `asyncio.to_thread` trong tiến trình API (không phải `ProcessPoolExecutor`), OCR tuần tự do khóa chung.
- `docs/API.md`: dòng trạng thái (trước ghi "chưa triển khai"), liệt kê endpoint đã có, chưa có webhook.
- `docs/progress/STATUS.md`: mô tả giai đoạn, số test (28 → 93), thêm mục sửa điểm nghẽn worker vào "Tiếp theo".

## Quyết định / phát hiện
- Không có quyết định mới; chỉ ghi lại hiện trạng.
- Điểm nghẽn phát hiện khi đọc code (chưa sửa):
  - `worker/runner.py`: `asyncio.wait_for(asyncio.to_thread(...))` hết hạn không dừng thread; thread vẫn giữ `ocr._lock` trong khi job được xếp lại → chạy chồng.
  - Vision: 2 lần đọc tuần tự, mỗi lần `vision_timeout_s=20` với `max_retries=1` → xấu nhất ~80 s > `job_timeout_s=60`.
  - `pipeline/ocr.py`: khóa toàn cục → `worker_concurrency` không tăng thông lượng OCR.
  - `learning/service.py::load_learned_templates`: N+1 truy vấn ở mỗi job; template tự học chỉ giữ 1 dấu vân tay (mẫu đầu).
  - Bước 1 thiếu giới hạn pixel, EXIF, `low_resolution`; HEIC được API nhận nhưng OpenCV không giải mã → `rejected: unreadable_image`.
- `CHANGELOG.md` dòng Giai đoạn 1 nhắc "pipeline giả" là lịch sử, giữ nguyên.

## Phần 2 — Sửa nghẽn worker
- `src/specsnap/pipeline/deadline.py` (mới): `Deadline` + `PipelineTimeout`. `run_pipeline(..., deadline=)` kiểm tra trước tô tem QR, OCR, locator, Vision.
- `worker/runner.py`: tạo `Deadline.after(job_timeout_s)` cho mỗi job; `TimeoutError` (asyncio) và `PipelineTimeout` (pipeline tự dừng) đều ghi `error.code = "job_timeout"` (trước: `TimeoutError`). Đã ghi vào CHANGELOG + API.md.
- `pipeline/run.py::vision_fields`: các lần đọc chạy song song bằng `ThreadPoolExecutor`, giữ thứ tự theo `variants`. Xấu nhất ≈ 2 × `vision_timeout_s` (do thử lại) = 40 s, nằm trong 60 s.
- `learning/service.py`: `load_learned_templates` còn một truy vấn (join phiên bản mới nhất, trước là N+1); `LearnedTemplateCache` nạp lại chỉ khi dấu (số template learned, max `updated_at`, số `template_versions`) đổi. Worker giữ một cache.
- `tests/conftest.py`: fixture `settings` thêm `_env_file=None`. Trước đó `.env` cục bộ bật `SPECSNAP_MATCH_SELECT` làm `test_api.py::test_create_and_complete` lỗi (`rejected` thay vì `needs_review`); xác nhận bằng cách chạy lại với `SPECSNAP_MATCH_SELECT=false` thì qua. Lỗi có từ trước, không do thay đổi phiên này.
- Không đổi: khóa OCR toàn cục. Lý do: onnxruntime đã dùng nhiều lõi cho mỗi lệnh, tách engine có thể chỉ tranh CPU; cần đo trước.

## Kiểm chứng
- `pytest -q`: 100 passed (thêm `tests/test_worker_bottlenecks.py` 6 test + 1 test trong `test_queue_worker.py`). `ruff check`, `ruff format --check`, `mypy` (src) đều qua.
- Không chạy eval: không đổi logic trích xuất (chỉ hạn chót, song song hóa Vision, nạp template).
- Chưa đo thực tế độ trễ Vision trên API thật.

## Tài liệu đã cập nhật
- [x] STATUS.md  - [ ] ROADMAP.md  - [x] CHANGELOG.md  - [ ] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] ARCHITECTURE/API/PIPELINE

## Việc tiếp theo / bàn giao
- Đo thông lượng OCR với `worker_concurrency` 1/2/4 trên máy thật trước khi đổi khóa engine.
- Khi làm cắt màn hình / chấm tin cậy: cập nhật bảng PIPELINE §0 cùng commit.
