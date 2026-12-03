# datasets/

Ảnh thật của khách hàng + đáp án (ground truth). **Toàn bộ thư mục bị `.gitignore`** (trừ file này) — không bao giờ commit ảnh khách hàng.

## Cấu trúc

```
datasets/
└─ <thư mục>/                # nhãn seed (keno, lol) hoặc loại màn hình chưa có nhãn (red_table, meters, bill, slot_audit)
   ├─ images/                # ảnh gốc, giữ nguyên tên file từ khách
   └─ ground_truth.jsonl     # 1 dòng / ảnh
```

Theo [ADR-010](../docs/DECISIONS.md) client không cần gửi nhãn, nên loại màn hình chưa có profile được gom theo `screen_type`. Thư mục hiện có: `keno`, `lol`, `red_table` (bảng đỏ), `meters` (bảng "Meters"), `bill` (bảng "Bill"), `slot_audit` (menu kiểm toán phủ lên màn hình slot).

## Định dạng `ground_truth.jsonl`

```json
{"image": "images/keno_001.png", "label": "keno", "in": 6980, "out": 4684, "in_raw": "6980.00", "out_raw": "4684.10", "notes": "máy 8, nghiêng nhẹ"}
```

- `label`: tên nhãn seed hoặc `null` (khi đó nên có `screen_type`).
- `status` — độ tin cậy của đáp án:
  - `confirmed`: khách/người dùng đã xác nhận đúng ảnh này;
  - `derived`: suy ra bằng quy tắc đã chốt từ ảnh cùng máy/cùng nhãn (chưa xác nhận riêng ảnh này);
  - `proposed`: đề xuất của agent, **chờ khách xác nhận**;
  - `ambiguous`: chưa chọn được cặp IN/OUT (để `in`/`out` = `null`).
  Eval chỉ tính accuracy trên `confirmed` (và `derived` khi báo cáo riêng); bỏ qua `proposed`/`ambiguous`.
- `labels_visible`: `false` nếu cột chữ nhãn dòng không thấy trong ảnh (kiểm thử locator theo vị trí).
- `in`, `out`: giá trị **sau chuẩn hóa** mà khách mong đợi (đúng với `value` của API); `null` nếu chưa biết.
- `in_raw`, `out_raw`: chuỗi hiển thị trên màn hình (tùy chọn, giúp debug OCR).
- Ảnh không dùng được (khách xác nhận cần chụp lại): `"expected_decision": "rejected"`.

Xem quy trình thu thập trong [docs/LABELS.md](../docs/LABELS.md#4-quy-trình-thêm-nhãn-mới).
