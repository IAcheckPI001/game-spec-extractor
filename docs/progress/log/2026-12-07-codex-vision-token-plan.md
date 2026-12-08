# 2026-12-07 — codex — Kế hoạch ghi token Vision theo job

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent và nhánh** codex, `deploy` @ `7539e84`, giai đoạn 1/2b.
- **Yêu cầu** Tra token đầu vào, đầu ra và thời gian xử lý theo job, có thể đối chiếu đến từng lần gọi Vision.
- **Phạm vi đề xuất** Tra cứu nội bộ trong SQLite. Kế hoạch dựa trên [kiểm tra DB dev](2026-12-07-codex-job-usage-audit.md).

## Kế hoạch triển khai

1. **Migration và dữ liệu cũ.** Tạo bảng `vision_calls` với `call_id` duy nhất, `job_id` có index, số thứ tự lượt worker, tác vụ (`read` hoặc `read_rows`), biến thể ảnh, model, thời điểm gửi, thời lượng, trạng thái và hai cột `input_tokens`, `output_tokens` cho phép NULL. Trong `usage_events`, thêm hai tổng token và `usage_status`, kiểm tra trùng trước khi đặt ràng buộc một dòng cho mỗi job. Cho phép tổng token và cờ gọi LLM nhận NULL khi thiếu bằng chứng lịch sử. Gắn `legacy_unknown` cho dữ liệu cũ, giữ thời gian đã đo. Có thể xác nhận `used_llm=true` bằng kết quả Vision đã lưu, còn token lịch sử để NULL.
2. **Ghi tại điểm gửi Vision.** Truyền ngữ cảnh bất biến của từng job và lượt worker vào reader qua tất cả nhánh song song. Ghi lần gửi sau khi chuẩn bị ảnh thành công. Lấy `resp.usage.input_tokens` và `resp.usage.output_tokens` ngay khi có phản hồi, trước bước kiểm tra nội dung và parse JSON. Cả đọc biến thể lẫn đọc mọi dòng đều đi qua điểm này. Việc chờ lại cùng một future sử dụng cùng bản ghi. SDK hiện cấu hình `max_retries=1`. Đưa lượt gửi lại vào phạm vi đo bằng cách kiểm soát retry tại điểm gửi, giữ điều kiện, giới hạn và backoff hiện có. Mỗi lần gửi mới có ID riêng. [Reader](../../../src/specsnap/pipeline/vision.py) · [Các nhánh gọi Vision](../../../src/specsnap/pipeline/run.py)
3. **Cộng dồn qua các lượt thử.** Lưu cuộc gọi độc lập với transaction hoàn tất job. Tạo bản ghi khi bắt đầu gửi và cập nhật theo cùng `call_id` khi có kết quả. Tính lại tổng từ các dòng chi tiết trong cùng transaction cập nhật bản tổng hợp, áp dụng cả khi worker kết thúc và khi phản hồi về muộn. `used_llm` dựa trên việc gọi Vision, kể cả khi API trả lỗi. Job mới chỉ OCR có hai tổng bằng 0. Khi đã gọi nhưng thiếu usage, dùng trạng thái `partial`, giữ số đã biết và để NULL nếu chưa có số nào. `llm_tokens` là tổng vào + ra khi đủ dữ liệu. Lượt worker tiếp theo dùng chung `job_id`, ghi các lần gửi mới riêng và giữ được usage của lượt thất bại. [Worker](../../../src/specsnap/worker/runner.py)
4. **Tra cứu và thời gian.** Một truy vấn theo `job_id` trả cờ gọi Vision, hai tổng token, mức đầy đủ và `duration_ms`. Với job thành công, giữ cách đo hiện tại của worker cho lượt hoàn tất. Với job thất bại cuối cùng, ghi thời gian của lượt cuối. Có thể xem lịch sử từng lần gọi trong `vision_calls`. Các cuộc gọi có thể chạy song song nên thời gian worker được đo độc lập.

Truy vấn dự kiến sau migration cho một job đã kết thúc:

```sql
SELECT job_id, used_llm, input_tokens, output_tokens,
       llm_tokens, usage_status, duration_ms
FROM usage_events
WHERE job_id = :job_id;
```

## Kiểm chứng khi triển khai

| Ca kiểm thử | Kết quả cần đạt |
|---|---|
| Chỉ OCR, hoặc lỗi chuẩn bị ảnh trước lần gửi đầu tiên | 0 lần gọi, `used_llm=false`, 0 token vào/ra |
| Hai biến thể và một lượt đọc mọi dòng chạy song song | Ba lần gọi. Ví dụ usage 100/10, 120/12 và 80/8 cho tổng 300 vào, 30 ra, `llm_tokens=330` |
| Phản hồi có usage nhưng JSON sai | Giữ token dù bước trích xuất thất bại |
| Timeout hoặc lỗi không có usage | `used_llm=true`, đánh dấu thiếu. Phản hồi về muộn cập nhật đúng lần gọi |
| SDK gửi lại, worker thử lại, ghi lặp một phản hồi | Tính mỗi lần gửi thực tế đúng một lần, gồm cả các lượt thử trước |
| Hai job chạy đồng thời, có một job thất bại cuối cùng | Token gắn đúng job và tra được thời gian của từng job |
| Migration trên bản sao DB cũ | Giữ thời gian xử lý, phân biệt lịch sử chưa đo với job mới chỉ dùng OCR |

Chạy các test reader/worker bằng phản hồi giả có usage cố định, toàn bộ pytest, ruff, mypy và replay để đối chiếu IN/OUT và decision trước/sau. Cập nhật ARCHITECTURE, PIPELINE và CHANGELOG khi triển khai.

## Tài liệu đã cập nhật và bàn giao

Đã thêm đầu việc vào [ROADMAP](../../ROADMAP.md) và liên kết từ [STATUS](../STATUS.md). Bước triển khai đầu tiên là migration trên bản sao SQLite và test ba quy ước dữ liệu cho job chỉ OCR, job thiếu usage và job lịch sử.
