# 2026-12-07 — codex — Ghi token Vision theo lần gửi và theo job

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent và nhánh** codex, `deploy` @ `7539e84`, giai đoạn 1/2b.
- **Yêu cầu** Triển khai [kế hoạch](2026-12-07-codex-vision-token-plan.md) và kiểm tra retry, timeout.

## Đã làm

Migration `0005` tạo `vision_calls` và mở rộng `usage_events`. Mỗi lần gửi HTTP, kể cả retry bên trong SDK, có ID riêng. Số liệu được lưu vào SQLite trước khi phân tích nội dung trích xuất. Worker mở một dòng tổng hợp cho mỗi job, ghi thời gian cho cả lượt thành công và lỗi. Khi phản hồi đến sau khi job hết hạn, bản ghi lần gửi và tổng token được cập nhật trong cùng transaction.

## Quyết định và phát hiện

Ngữ cảnh job và lượt worker đi cùng mỗi reader. Các lần đọc ảnh gốc, ảnh tăng tương phản và đọc mọi dòng có thể chạy song song qua cùng HTTP client. Cột `usage_status` phân biệt số đầy đủ, số biết một phần và dữ liệu lịch sử. [ADR-028](../../DECISIONS.md)

## Kiểm chứng

- Toàn bộ pytest đạt 207/207. Ruff lint, kiểm tra định dạng và mypy strict đều đạt.
- 28 test Vision và worker đạt. Test gọi SDK thật với HTTP server giả trên loopback và ảnh tổng hợp. Pipeline keno chạy hai biến thể và đọc mọi dòng, tổng đúng 300 token vào và 30 token ra. Ghi lại cùng một phản hồi giữ nguyên tổng 330.
- HTTP 503 rồi 200 có nội dung sai JSON vẫn ghi được 41/5 cho lần thành công. Hai lần timeout đường truyền đều để token NULL. Khi worker timeout và retry xong trước phản hồi cũ, tổng đã biết là 60/6, sau đó đủ 100/10. Hai job đồng thời có số liệu và thời gian riêng.
- Replay cùng DB eval trước và sau phần ghi token, 192 ảnh. IN đúng 117, OUT đúng 96, cả cặp đúng 87, có 6 trường sai không cờ ở cả hai lượt.
- Kiểm tra migration trên bản sao SQLite của DB dev qua upgrade/check/downgrade/upgrade. Áp dụng `0005` vào `data/specsnap.db` khi hàng đợi rỗng, sau khi sao lưu qua SQLite backup API tại `data/backups/specsnap-before-0005-20261207-083354-324877.db`. Cả 218 job giữ nguyên thời gian. Có 167 job có bằng chứng dùng Vision từ kết quả hoặc check đọc thành công, 51 job chưa xác định. Token vào/ra lịch sử để NULL. `integrity_check` trả `ok`, `foreign_key_check` không trả dòng nào.

## Tài liệu đã cập nhật và bàn giao

[Kiến trúc và truy vấn theo job](../../ARCHITECTURE.md#usage_events), [pipeline](../../PIPELINE.md), [quyết định](../../DECISIONS.md), [roadmap](../../ROADMAP.md), [changelog](../../../CHANGELOG.md) và [trạng thái](../STATUS.md). Người dùng chọn giữ nguyên tiến trình Uvicorn dev đang chạy. Các job được worker mới xử lý từ lần khởi động kế tiếp sẽ có dữ liệu ghi nhận.
