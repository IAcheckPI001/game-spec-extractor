# 2026-12-26 — codex — Kiểm tra SPECSNAP_VISION_EFFORT

> Cập nhật lần cuối: 2026-12-26 bởi codex.

- **Agent**: codex
- **Nhánh / commit**: `deploy` @ `9457b2b`
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: Kiểm tra cấu hình `None`.

## Đã làm
Đối chiếu [ADR-042](../../DECISIONS.md), Settings và cách tạo Vision reader.

## Quyết định / phát hiện
OpenAI bỏ qua effort. Với Anthropic, chọn `default` để bỏ tham số khi gửi request.

## Kiểm chứng
Thử biến môi trường trong tiến trình Python riêng với Settings. `None`, `none` và chuỗi rỗng đều gây lỗi. `default` và `low` hợp lệ. Khi không khai báo, giá trị là `low`.

## Tài liệu đã cập nhật
- [x] STATUS.md

## Việc tiếp theo / bàn giao
Không cần đổi cấu hình hoặc cập nhật ROADMAP. Không có vướng mắc mới.
