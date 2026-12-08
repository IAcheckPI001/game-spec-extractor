# 2026-12-07 — codex — Kiểm tra log, token Vision và thời gian xử lý

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent và nhánh** codex, `deploy` @ `7539e84`, kiểm tra mã đang có trong workspace.
- **Giai đoạn ROADMAP** Giai đoạn 1 và 2b.
- **Yêu cầu** Xác định dữ liệu ghi nhận theo từng job trong luồng trích ảnh.

## Đã làm

Đối chiếu [reader Vision](../../../src/specsnap/pipeline/vision.py), [pipeline](../../../src/specsnap/pipeline/run.py), [worker](../../../src/specsnap/worker/runner.py), [schema DB](../../../src/specsnap/db/models.py) và [dữ liệu API trả về](../../../src/specsnap/api/serialize.py).

## Phát hiện

- Worker ghi `usage_events.duration_ms` cho lượt xử lý hoàn tất. Khoảng chờ trong hàng đợi và các lượt thử lỗi trước đó nằm ngoài số đo. Pipeline chính lưu thêm `extraction_results.timings_ms` với `ocr` và `total`. Mốc `ocr` tính từ trước khi giải mã ảnh đến sau OCR và lọc cụm chữ. Các nhánh dùng stub trả `total=0`.
- API trả `created_at`, `completed_at` và `checks`. DB còn có `started_at`. Log ứng dụng ghi một số sự kiện chọn template, chấm tin cậy và lỗi.
- [Thiết kế usage_events](../../ARCHITECTURE.md) mô tả thống kê token LLM. Reader hiện chỉ đọc nội dung phản hồi. Worker để `used_llm` và `llm_tokens` theo mặc định. Hai script thử nghiệm `vision_first.py` và `vision_identity_fetch.py` có lấy token đầu vào và đầu ra.

## Kiểm chứng

Truy vấn SQLite chỉ đọc trên `data/specsnap.db`, nối `usage_events` với `extraction_results` theo `job_id`. Tại thời điểm kiểm tra, 217/217 bản ghi ứng với 217 job có `duration_ms > 0` và đều ghi `used_llm=0, llm_tokens=0`. Trong đó 113 job có `json_type(vision) = 'object'`. Job mới nhất trong nhóm có cả số đo OCR và kết quả Vision ghi 7.021 ms cho worker, 6.757 ms cho pipeline và 2.738 ms đến khi hoàn tất bước OCR.

## Tài liệu đã cập nhật

[STATUS.md](../STATUS.md) ghi nhận phần thống kê token còn thiếu. Phiên này kiểm tra hiện trạng bằng mã nguồn và dữ liệu dev có sẵn.

## Bàn giao

Có thể tra thời gian xử lý theo `job_id` trong DB. Hai trường sử dụng LLM hiện chưa đủ dữ liệu để tính chi phí.
