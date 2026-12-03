# datasets/

Ảnh thật của khách hàng + đáp án (ground truth). **Toàn bộ thư mục bị `.gitignore`** (trừ file này) — không bao giờ commit ảnh khách hàng.

## Cấu trúc

```
datasets/
└─ <label>/                  # trùng tên nhãn trong src/specsnap/labels/<label>.yaml
   ├─ images/                # ảnh gốc, giữ nguyên tên file từ khách
   └─ ground_truth.jsonl     # 1 dòng / ảnh
```

## Định dạng `ground_truth.jsonl`

```json
{"image": "images/keno_001.png", "label": "keno", "in": 6980, "out": 4684, "in_raw": "6980.00", "out_raw": "4684.10", "notes": "máy 8, nghiêng nhẹ"}
```

- `in`, `out`: giá trị **sau chuẩn hóa** mà khách mong đợi (đúng với `value` của API).
- `in_raw`, `out_raw`: chuỗi hiển thị trên màn hình (tùy chọn, giúp debug OCR).
- Ảnh không dùng được (khách xác nhận cần chụp lại): `"expected_decision": "rejected"`.

Xem quy trình thu thập trong [docs/LABELS.md](../docs/LABELS.md#4-quy-trình-thêm-nhãn-mới).
