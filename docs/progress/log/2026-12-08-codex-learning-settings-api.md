# API cấu hình vòng học và hướng dẫn tích hợp

Cập nhật lần cuối ngày 2026-12-08 bởi codex.

- **Nhánh** `deploy`, bắt đầu từ `2573d45`, giai đoạn 2b.
- **Yêu cầu** Chỉnh ngưỡng k/n, bật tắt learning qua API và cung cấp tài liệu ba bước tích hợp với ví dụ đầu vào, đầu ra.

## Đã làm

Thêm hai API lưu vào JSON settings hiện có, kiểm soát scope của template dùng chung và tổ chức. Review tạm dừng học vẫn lưu đáp án cuối, bỏ cập nhật template, bộ nhớ Vision và lịch sử đối chiếu ô. Replay đọc trạng thái review để chỉ dùng đáp án tạm dừng cho đánh giá. Hướng dẫn khách có request/response cho upload, polling, xác nhận đúng, sửa số, tham chiếu lỗi và hai thao tác quản trị.

## Kiểm chứng

- Pytest toàn bộ: 224 passed. Các test mới kiểm tra quyền, chặn tự cấp scope, biên k/n, hiệu lực ở review kế tiếp, tính ổn định khi gửi lại thiết lập, tách tổ chức và giữ đáp án khi tắt học.
- Ruff lint/format đạt, mypy strict đạt trên 59 file nguồn. Đã parse các khối JSON trong hướng dẫn, kiểm tra hai payload review và hai route cấu hình trong OpenAPI.
- Chạy `eval/replay.py --db data/specsnap.db` trước và sau thay đổi, DB đầu vào chỉ đọc. Cả hai lượt có 263 ảnh, đúng cả hai ở lần đầu 146/263, IN đúng 183, OUT đúng 158. Sai thiếu cờ 4 trường. Cả hai kết thúc với 4 template học ở trạng thái auto và 31 ở learning.

## Bàn giao

Đã cập nhật [hợp đồng](../../API.md), [hướng dẫn cho khách](../../TICH_HOP_API.md), kiến trúc, pipeline, ADR-032, roadmap, changelog và trạng thái. Chưa phát hành trên goscan. Khi triển khai cần rebuild dịch vụ và cấp scope `templates:configure` bằng CLI cho quản trị viên được phép quản lý template dùng chung.
