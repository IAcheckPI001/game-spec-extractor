# 2026-12-14 — claude — Kiểm tra khởi chạy thật sau ADR-035/036/037

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ `74e531a` + thay đổi chưa commit (quality gate, ADR-035, ADR-036, ADR-037, migration 0007)
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: rà lại luồng và các báo cáo gần nhất, xác định luồng đã khởi chạy được chưa.

## Đã làm
- Đọc 4 nhật ký Codex ngày 2026-12-14 (kiểm duyệt cổng, sửa chuỗi OCR, đánh giá 13 ảnh, LoL/Keno).
- Chạy `pytest`, `ruff`, `mypy` trên cây làm việc hiện tại.
- Sao chép DB dev (0007) vào scratchpad bằng SQLite backup, chạy **uvicorn thật** (API + worker + janitor) trên bản sao, `MATCH_SELECT=true`, `ALLOW_EXTERNAL_LLM=false` để ảnh khách hàng không rời máy. Upload 6 ảnh gốc trong `datasets/` (không cắt vùng màn hình) và 1 ảnh mờ tổng hợp với `wait=30`. Không đổi DB dev, đã dừng server và gỡ cấu hình chạy tạm.

## Quyết định / phát hiện
- Không có quyết định mới.
- Mọi template hoạt động đang `learning` 0/10 sau migration 0007, nên hiện **chưa ảnh nào có thể tự `accepted`**; chỉ có pha học.
- Keno trên ảnh gốc (không cắt) rơi về màn hình lạ khi Vision tắt. Kết quả Keno 3/3 của Codex đo trên vùng màn hình cắt tay.
- Đường Vision thật với nhà cung cấp Anthropic chưa được ai chạy; Codex dùng reader thử nghiệm qua Codex CLI.

## Kiểm chứng
- `pytest -q`: 273 passed. `ruff check`, `ruff format --check`, `mypy` (63 tệp): sạch.
- `/healthz` ok. 7/7 job `completed` trong `wait=30`, log server không có lỗi. Không job nào gọi Vision.

| Ảnh | Kết quả | So `ground_truth.jsonl` |
|---|---|---|
| meters_001 | `needs_review`/`learning`, IN 8870, OUT 16960 | IN đúng; OUT đáp án chưa chốt (raw 16960.99) |
| red_labeled_001 | `needs_review`/`learning`, 6777 / 5490 | đúng |
| lol_m11_001 (không nhãn và có `label=lol`) | `needs_review`/`learning`, 2917 / 2001, cờ `mixed_row` ở IN | đúng |
| slot_audit_001 | `needs_review`/`learning`, 2250 / 824 | đúng |
| keno_m08_001 | `needs_review`/`unknown_screen`, không số | Vision tắt nên không đọc được |
| ảnh xám đều | `rejected`/`too_blurry`, 47 ms | đúng hành vi |

- Các ảnh này từng dùng tạo seed nên không phải tập độc lập.

## Tài liệu đã cập nhật
- [x] STATUS.md

## Việc tiếp theo / bàn giao
- Commit toàn bộ thay đổi; trên máy chủ: sao lưu DB, `alembic upgrade head` (0007), khởi động lại worker.
- Chạy thử một ảnh tổng hợp qua Vision Anthropic thật để xác nhận provider và token.
- Thu ảnh mới để các template đạt 10/10 rồi mới đo tự duyệt thật.
