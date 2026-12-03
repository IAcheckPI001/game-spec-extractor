# Tài liệu SpecSnap

> Đây là **tài liệu sống**: luôn phản ánh trạng thái hiện tại của hệ thống, được cập nhật cùng với code. Người và AI agent (Claude, Codex, ...) đều tuân theo quy tắc ở [AGENTS.md](../AGENTS.md).

## Mục lục

| File | Trả lời câu hỏi | Loại |
|---|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Hệ thống gồm những gì, dữ liệu lưu ở đâu, bao lâu? | Sống |
| [API.md](API.md) | Gọi dịch vụ thế nào, nhận về gì? | Sống — hợp đồng |
| [PIPELINE.md](PIPELINE.md) | Ảnh được xử lý qua những bước nào, tin cậy tính ra sao? | Sống |
| [LABELS.md](LABELS.md) | Nhãn cấu hình thế nào, thêm nhãn mới ra sao? | Sống |
| [ROADMAP.md](ROADMAP.md) | Mục tiêu, giai đoạn, đã xong gì? | Sống — checklist |
| [DECISIONS.md](DECISIONS.md) | Vì sao làm như vậy? | Append-only |
| [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | Còn chờ khách trả lời gì? | Sống |
| [progress/STATUS.md](progress/STATUS.md) | Bây giờ đang ở đâu, ai làm gì, tiếp theo là gì? | Ảnh chụp hiện tại |
| [progress/log/](progress/log/) | Từng phiên đã làm gì? | Append-only, 1 file/phiên |
| [../CHANGELOG.md](../CHANGELOG.md) | Sản phẩm thay đổi gì qua từng phiên bản? | Append-only |
| [templates/](templates/) | Mẫu nhật ký phiên, ADR, onboarding nhãn | Mẫu |

## Ba lớp ghi nhận tiến độ

```
STATUS.md      ── "bây giờ"        ── ghi đè, ngắn, luôn đúng hiện tại
progress/log/  ── "đã xảy ra gì"   ── mỗi phiên 1 file, không sửa file cũ
CHANGELOG.md   ── "sản phẩm đổi gì" ── theo phiên bản, cho người dùng API
DECISIONS.md   ── "vì sao"          ── quyết định có lý do, không xóa
```

## Quy ước viết

- Tiếng Việt, giữ thuật ngữ kỹ thuật tiếng Anh (endpoint, queue, locator, ...).
- Đầu mỗi file sống có dòng `> Cập nhật lần cuối: YYYY-MM-DD`.
- Mỗi sự thật chỉ nằm ở **một** file; file khác link tới, không chép lại.
- Ngày tháng dạng tuyệt đối `YYYY-MM-DD`, không viết "hôm qua", "tuần sau".
- Tham chiếu chéo: `ADR-xxx`, `Q-xxx`, link tương đối tới heading.
