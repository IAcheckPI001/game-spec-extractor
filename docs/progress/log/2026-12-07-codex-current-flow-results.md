# 2026-12-07 — codex — Báo cáo thay đổi và kết quả luồng hiện tại

> Cập nhật lần cuối ngày 2026-12-07.

- **Yêu cầu và phạm vi** Tổng hợp các lần kiểm thử cho giai đoạn 2b. Nhánh deploy, mã workspace có ADR-026.
- **Bàn giao** Bổ sung kết quả chạy thật, replay theo phiên bản và bốn ví dụ Accounting vào [HTML](../../reports/kien-truc-luong-trich-xuat.html#kiem-thu). Đã kiểm tra PDF ba sơ đồ ở khổ A4 ngang.
- **Kiểm chứng** Chạy pytest toàn bộ, đạt 178 test. Dùng load_from_db và replay trong eval/replay.py với DB eval mở chỉ đọc và 88 bản Vision từ chính bảng extraction_results. Trong 192 job, IN đúng 121, OUT đúng 99, cả cặp đúng 89. Replay có 6 trường sai không cờ, 51 ambiguous, 26 unlocalized và 14 would_accept, sai quan sát được 0.
- **Ca cụ thể** Replay 5461 trống/trống, 5565 đúng 2550/1125, 5566 trống/trống, 5569 đúng 24162/10051. Harness dùng lại kết quả Vision đã lưu khi nhánh cho phép. Chưa có lượt upload thật mới của bốn ảnh trong phiên này.
- **Nguồn so sánh** [Nhật ký chạy thật và các thử nghiệm](2026-12-07-claude-real-flow-eval.md), [ADR-024 đến ADR-026](../../DECISIONS.md). Khi đo đợt sau cần ghi riêng kết quả trước review trên server và lần chạy lại từ cache.
