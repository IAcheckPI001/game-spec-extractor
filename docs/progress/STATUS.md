# Trạng thái dự án

> Cập nhật lần cuối: 2026-12-04 bởi claude (đồng bộ tài liệu với hiện trạng pipeline v1)
> File này **ghi đè** — luôn phản ánh hiện tại. Lịch sử nằm trong [log/](log/).

## Giai đoạn hiện tại

**Giai đoạn 1 — Khung dịch vụ** (phần lớn xong): API + hàng chờ bền (SQLite) + worker + janitor + `/ui`; 100 test. Còn: webhook, `image_url`, pre-commit, kiểm chứng Docker.

**Giai đoạn 2/2b — đang làm**: pipeline v1 chạy thật (RapidOCR toàn ảnh, `row_anchor`/`positional`, nhận dạng loại màn hình, Vision LLM sau cổng, vòng học v1) nhưng **chưa cắt màn hình, chưa chấm tin cậy → luôn `needs_review`**. Hiện trạng từng bước: [PIPELINE.md §0](../PIPELINE.md#0-hiện-trạng-code-pipeline-v1-2026-12-04). Thiết kế theo [ADR-010](../DECISIONS.md) và [ADR-011](../DECISIONS.md).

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
   - Giao diện kiểm thử `/ui` xong (2026-12-03): upload, bảng IN/OUT sửa tại chỗ, zoom + khung ô, lọc, phân trang, Xác nhận/Chỉnh sửa — [API.md §9](../API.md), [nhật ký](log/2026-12-03-claude-test-ui.md). Chạy luồng thật cần `SPECSNAP_MATCH_SELECT=true`. Còn: `bbox` đang là pixel `[x0,y0,x1,y1]` trên ảnh gốc (lệch hợp đồng tỉ lệ trong API.md) — chốt khi làm cắt màn hình.
5. ~~Sửa điểm nghẽn worker~~ — xong 2026-12-04 ([nhật ký](log/2026-12-04-claude-sync-pipeline-docs.md)): hạn chót hợp tác, Vision đọc song song, cache template tự học. Còn mở: đo thông lượng OCR khi `worker_concurrency > 1` (khóa engine chung) trước khi quyết định tách engine/tiến trình
6. (Song song, phía khách) thu thập ảnh + đáp án cho `keno`, `lol`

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
