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
2. ~~Lưu ảnh kiểm thử~~ — xong: 12 ảnh / 6 loại trong `datasets/` (xem [datasets/README.md](../../datasets/README.md)); xin khách xác nhận đáp án `proposed`/`ambiguous` và file gốc
3. ~~Spike Giai đoạn 2b~~ — xong: định vị ngược khả thi (trừ keno: OCR không đọc được font điểm ảnh); nhận dạng loại bằng chữ+cấu trúc chưa đủ. Làm **Giai đoạn 2** (cắt/nắn màn hình, OCR, locator) trước, rồi spike lại nhận dạng loại — [ROADMAP 2b](../ROADMAP.md), [nhật ký](log/2026-12-03-claude-screen-type-learning-design.md)
4. Giai đoạn 2 (đang làm, lát cắt đầu xong): pipeline v1 chạy thật cho `lol`. `positional` + profile bảng đỏ/Meters/slot_audit xong. Còn: cắt/nắn màn hình + quality gate, `table_cell` + bộ đọc số keno, nhận dạng loại màn hình
   - Cờ thử nghiệm `SPECSNAP_STICKER_MASK` (off/shadow/on, mặc định off) tô đen tem QR — [ADR-014](../DECISIONS.md); chờ số liệu nhiều ảnh để xác nhận.
   - Luồng chỉ-có-ảnh sau cờ `SPECSNAP_MATCH_SELECT` (match chọn profile, lạ → Vision tổng quát) — [ADR-015](../DECISIONS.md); Vision keno đã chạy thật (8/12 trường đúng, 0 sai im lặng); cần ảnh ngoài mẫu để đo `match` thật.
   - Vòng học v1 xong (bước 2): định vị ngược + rule + hồi quy + đếm `learning → auto` — [ADR-016](../DECISIONS.md). Tiếp: chấm tin cậy để `auto` thật sự `accepted`, lấy mẫu kiểm tra, xử lý lại ảnh sau khi học.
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

| Nhãn | Ngày | accepted_precision | coverage | field_accuracy | Ghi chú |
|---|---|---|---|---|---|
| lol | 2026-12-03 | n/a (v1 chưa tự `accepted`) | 0 | 4/4 (2 ảnh) | `eval/run.py`; chưa cắt màn hình, mẫu quá nhỏ |
| red_table, red_numeric, meters, slot_audit | 2026-12-03 | n/a | 0 | 10/10 giá trị có đáp án (6 ảnh) | profile chọn theo ground truth (oracle); 2 giá trị chờ quy tắc làm tròn; đáp án phần lớn chỉ "đề xuất" |
