# Trạng thái dự án

> Cập nhật lần cuối: 2026-12-03 bởi claude
> File này **ghi đè** — luôn phản ánh hiện tại. Lịch sử nằm trong [log/](log/).

## Giai đoạn hiện tại

**Giai đoạn 1 — Khung dịch vụ** (phần lớn xong, 2026-12-03): API + hàng chờ bền (SQLite) + worker + janitor chạy với **pipeline giả**; 28 test, ruff, mypy strict đều qua; đã chạy thử server thật bằng uvicorn. Còn: webhook, artifacts, `image_url`, pre-commit, kiểm chứng Docker. Chưa có pipeline thật (Giai đoạn 2). Thiết kế theo [ADR-010](../DECISIONS.md) và [ADR-011](../DECISIONS.md).

## Đang làm

| Task | Agent / người | Bắt đầu | Ghi chú |
|---|---|---|---|
| — | | | |

## Tiếp theo (theo thứ tự ưu tiên)

1. Hoàn tất Giai đoạn 1: kiểm chứng `docker compose up` trên máy có Docker; webhook có chữ ký + retry; pre-commit; (tùy) artifacts, `image_url` — [ROADMAP §3](../ROADMAP.md#giai-đoạn-1--khung-dịch-vụ-tuần-2)
2. Lưu 8 ảnh kiểm thử đợt đầu + đáp án vào `datasets/` (keno, lol, bảng đỏ, Meters, Bill, slot audit overlay ×2)
3. **Spike Giai đoạn 2b** (sớm, trước khi dựng vòng học): kiểm tra nhận dạng loại màn hình và định vị ngược từ số đúng — [ROADMAP 2b](../ROADMAP.md)
4. Giai đoạn 2: thay pipeline giả bằng pipeline thật (cắt/nắn màn hình, OCR toàn màn hình, locator, parser), eval harness
5. (Song song, phía khách) thu thập ảnh + đáp án cho `keno`, `lol`

## Bị chặn / chờ

| Việc | Chờ gì | Tham chiếu |
|---|---|---|
| Kích hoạt nhãn `keno` | Quy tắc phần thập phân | [Q-001](../OPEN_QUESTIONS.md) |
| Nguồn OCR B (Vision LLM) | Khách cho phép gửi ảnh ra ngoài | [Q-005](../OPEN_QUESTIONS.md) |
| Eval có ý nghĩa | Bộ ảnh + đáp án (≥ 30–50/nhãn) | ROADMAP Giai đoạn 0 |
| Chốt IN/OUT cho bảng Bill, bảng đỏ, Meters; làm tròn các loại mới | Khách xác nhận | [Q-010](../OPEN_QUESTIONS.md) |
| Vision LLM đề xuất ở màn hình lạ / phân tích lý do sai | Q-005 (cho phép gửi ảnh ra ngoài) | [Q-005](../OPEN_QUESTIONS.md), [ADR-010](../DECISIONS.md) |
| Giá trị `n`, `k`, `audit_rate`; template dùng chung org | Số liệu pilot / khách | [Q-009](../OPEN_QUESTIONS.md), [Q-008](../OPEN_QUESTIONS.md) |

## Số liệu eval mới nhất

Chưa có.

| Nhãn | Ngày | accepted_precision | coverage | field_accuracy | Ghi chú |
|---|---|---|---|---|---|
| | | | | | |
