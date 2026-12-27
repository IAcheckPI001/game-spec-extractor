# 2026-12-27 — claude — Đánh giá bộ ảnh mẫu mới (160 ảnh)

## Việc đã làm

Chạy luồng hiện tại (bản đang chưa commit, có ADR-043; template lấy từ bản sao `data/specsnap.db`) trên `datasets/mau-anh/`. Vision được thay bằng bộ ghi giả: không ảnh nào gửi ra ngoài. Không sửa code sản phẩm.

- 160 file, 155 ảnh không trùng, chưa ảnh nào có trong DB cũ. 90 ảnh 1200×1600, 70 ảnh 480×640.
- **Không có đáp án.** "Sai rõ" là do agent nhìn ảnh đánh giá, là cận dưới; chủ dự án cần điền số đúng vào `datasets/mau-anh-ket-qua.csv`.

## Kết quả

- 69 ảnh (43%) phải chờ Vision. 87 ảnh đọc đủ hai số bằng quy tắc OCR, trong đó ít nhất 30 ảnh sai rõ.
- Không ảnh nào được tự duyệt. Ít nhất 3 số sai không kèm cờ nào về vị trí/định dạng (ảnh `7013`, cùng một số ở nhóm Misc Credit Meter và Counter).
- Ảnh 480×640: sai rõ 18/70; ảnh 1200×1600: 12/90 (lẫn với khác biệt loại màn hình).
- Cổng chất lượng không loại ảnh nào.

| Loại màn hình | Ảnh | Chờ Vision | Ghi chú |
|---|---|---|---|
| Misc Credit Meter (số nguyên) | 36 | 28 | Nhãn bị cắt mép trái; vài ảnh đọc nhầm ô |
| Credit Meter 3 số `$` | 19 | 16 | 3 ảnh đọc bằng quy tắc đều sai; nhãn bị cắt |
| Meters (Attendant) | 24 | 0 | Tốt; ảnh nghiêng ghép lệch hàng |
| Master Accounting (xanh lá) | 24 | 1 | Không có nhãn trong khung; template vị trí cho 11 ảnh `0/0`, 2 ảnh lấy số tem máy làm IN |
| Terminal Audit | 15 | 10 | 5 ảnh đọc được trông đúng |
| Bắn cá: bảng đỏ có nhãn | 9 | 0 | 3 ảnh nghiêng cho IN = OUT |
| Bắn cá: bảng đỏ chỉ số | 12 | 4 | |
| Bắn cá: bảng tiếng Trung | 6 | 3 | |
| Bắn cá: 3P/TOTAL | 5 | 5 | Chưa có quy tắc |
| Counter | 5 | 2 | 3 ảnh đọc bằng quy tắc đều sai |
| Bill (TotalBill) | 5 | 0 | 2 ảnh `0` |

**Quan hệ giữa các mẫu:** tem số máy cho thấy các tủ 11–18, 29–32 có hai màn (Misc Credit Meter và Credit Meter `$`). Tủ 19–23 là Meters, 24–28 Master Accounting, 8–10 Terminal Audit.

**Ghi chú ADR-005:** template vị trí của Master Accounting đã lấy số trên tem dán ngoài màn hình làm IN (2 ảnh). Đây là vi phạm ràng buộc, cần sửa.

## Thử nghiệm xoay thẳng (đã đưa vào code, xem cuối file)

Lấy góc nghiêng trung vị của các dòng chữ, trượt tọa độ ô chữ rồi mới ghép nhãn–số (không OCR lại). Trên 33 ảnh Meters và bảng đỏ có nhãn: 7 ảnh đổi từ thiếu/sai sang số trông đúng (`7388`, `7389`, `7390`, `7391`, `7151`, `7370`, `7374`), 26 ảnh giữ nguyên. Chưa thử trên bộ 222 ảnh có đáp án.

## Tiếp theo (đề xuất, chờ chủ dự án chọn)

1. ~~Đưa xoay thẳng vào `row_anchor`~~ đã làm.
2. Chặn template vị trí đọc ngoài vùng màn hình; `0` hoặc IN = OUT thì gắn cờ.
3. Yêu cầu chụp đủ cả cột tên dòng (nhiều ảnh mất nhãn).
4. Web khách quét QR trên tem và gửi `machine_id` (dịch vụ không tự đọc, giữ ADR-005).

## Đưa khử nghiêng vào code (ADR-044)

`textlines.deskew`, dùng trong `row_anchor`; test `tests/test_deskew.py`. Phát lại: DB dev đúng cả hai 164 → 171, trường sai không cờ 3 → 1; DB eval 105 → 109, 4 → 2; mỗi bộ một trường xấu đi (`photo_2370` OUT). Ảnh mới: đổi 8, gồm 7 đúng hơn và `7040` được IN nhưng mất OUT; chờ Vision vẫn 69. `pytest` 309 đạt, `ruff check`, `ruff format --check`, `mypy` sạch. Chưa commit.
