# 2026-12-10 — Codex — Webhook GoScan và kiểm thử

Nhánh `deploy`, baseline `393a3fa`. Thực hiện giai đoạn 1 theo [kế hoạch GoScan](../../KE_HOACH_WEBHOOK_GOSCAN.md). Bản thay đổi hiện ở working tree trên máy dev.

## Kiểm tra toàn repo

240 test pytest đạt trong 57,70 giây. Ruff check, Ruff format --check và mypy strict đạt. Chạy CLI mặc định trên SQLite của ca hết lượt hiển thị đúng một dòng exhausted, attempts=6 và HTTP 503.

## Phạm vi và kết quả T1–T5

- T1. Hai sự kiện được kiểm tra với job GoScan/live, GoScan/test, tổ chức khác/live và test, URL trống. Bản ghi và HTTP body được đối chiếu với GET, cả khi client truyền URL riêng hoặc trùng metadata.
- T2. Gây lỗi trong bước ghi thông báo làm rollback kết quả. Đã thử hai tiến trình Uvicorn nối tiếp trên loopback với SQLite riêng. Lượt đầu không kết nối được đầu nhận, sau đó dừng cưỡng bức tiến trình và khởi động lại. Đầu nhận mới thấy hai POST có chữ ký đúng, cùng mã upload vì lần đầu trả lời chậm hơn timeout thử nghiệm. Dòng nhận trạng thái delivered ở lượt thứ 3, job vẫn có đúng một lượt xử lý.
- T3. Test gồm OCR timeout rồi thành công, lỗi lưu lặp lại, lỗi ảnh mất, lượt xử lý cũ, giới hạn lần claim. Job lỗi hết lượt có một sự kiện failed và worker xử lý được job tiếp theo.
- T4–T5. Đầu nhận giả lập tự tính HMAC từ byte HTTP body, trả timeout, redirect, 404, 503 và 204. Kiểm tra số lần giao, lease hết hạn, trạng thái exhausted và log. OpenAPI mô tả webhook, hai header và schema payload. CLI đọc từ cùng SQLite của instance.
- Migration trên bản sao DB dev đi qua 0005 → 0006 → 0005 → 0006. Hai lượt alembic check không có thay đổi. integrity_check trả ok. So sánh toàn bộ dòng của bốn bảng job, kết quả, review, template với DB nguồn bằng EXCEPT hai chiều đều khớp, gồm 263 job, 310 review và 58 template.
- Đã cập nhật API.md, TICH_HOP_API.md, ARCHITECTURE.md, ADR-034, ROADMAP.md, CHANGELOG.md, file mẫu biến môi trường và kế hoạch. Phê duyệt từ khách và kiểm tra trên goscan còn chờ.

## T6. Upload ảnh thật và replay OCR

Chạy backend baseline và bản mới qua HTTP client ASGI, worker thật, hai bản sao SQLite cùng điểm xuất phát, `match_select=true`, tắt Vision bên ngoài. Chọn đủ năm ảnh có manifest confirmed và cả hai giá trị đáp án. Cả năm review gửi đáp án đều trả 200. Trên cả hai bản, tất cả ảnh có decision needs_review, confirmation_required=true, 0 lượt gọi Vision. Không gửi ảnh khách ra ngoài.

| Ảnh | IN trước / sau | OUT trước / sau | Giây trước / sau |
|---|---|---|---|
| keno_m08_001 | null / null | null / null | 4,62 / 4,34 |
| keno_m09_001 | null / null | null / null | 2,70 / 2,98 |
| lol_m11_001 | 2917 / 2917 | 2001 / 2001 | 5,86 / 5,64 |
| slot_audit_001 | 2250 / 2250 | 824 / 824 | 2,28 / 2,45 |
| slot_audit_002 | 13160 / 13160 | 7323 / 7323 | 2,30 / 2,64 |

Thời gian trên đo từ lúc xử lý job tới sau GET và review, một lần mỗi phiên bản. Hai ảnh Keno đều thiếu số ở cả hai bản khi đóng cổng Vision. Replay trên cùng 102 bản ghi đã review cho 51/102 đúng cả hai số ở lần đọc đầu của cả hai phiên bản. So từng dòng báo cáo replay sau khi chuẩn hóa ID template tự sinh cho kết quả giống nhau. Chưa đo với dịch vụ Vision trả phí hoặc tải đồng thời trên goscan.

## Bàn giao

Webhook mặc định tắt. Bước tiếp theo trên server là xác minh mount SQLite, backup, áp migration, kiểm tra healthz và review, sau đó cấu hình org, endpoint và secret cho đợt nghiệm thu với GoScan. [Runbook và mục khách hàng xác nhận](../../KE_HOACH_WEBHOOK_GOSCAN.md)
