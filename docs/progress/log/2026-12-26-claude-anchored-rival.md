# 2026-12-26 — claude — Gỡ ca matcher mơ hồ bằng chữ nhãn (ADR-043)

## Nguyên nhân của 17 ảnh

17 ảnh có sẵn template trích đúng nhưng rơi về Vision tổng quát (phát lại 222 ảnh, chữ PP-OCRv4 chạy lại).

- 14 ảnh: matcher báo mơ hồ. `rivals_agree` đòi mọi đối thủ trích sạch, một template không đọc được cũng chặn cả nhóm.
- 3 ảnh: điểm giống 0,65–0,68, dưới ngưỡng 0,7.

## Thử nghiệm

| Luật | Đúng cả hai | Trường sai không cờ |
|---|---|---|
| Trước khi sửa | 113/222 | 3 |
| Mọi đối thủ trích sạch duy nhất | 124 | 11 |
| Cần hai đối thủ sạch, hoặc đối thủ đứng đầu sạch | 121 | 4 |
| **Theo chữ nhãn, không ai đọc ra số khác (đã chọn)** | **119** | **3** |

Rule chỉ theo vị trí hay cho ra số trông sạch mà sai (VD IN = 0). Rule theo chữ nhãn sai một ca (`19085` → `85`), ca đó có đối thủ đọc ra số khác nên bị chặn.

DB eval 192 ảnh: 99 → 105, trường sai không cờ 4 → 4. So từng ảnh, không ảnh hay trường nào đang đúng bị hỏng ở cả hai bộ.

## Kết quả trên 17 ảnh

- 6 ảnh nay dùng đúng template: cả 6 thuộc hai template học gần trùng nhau, nên mức tăng này tập trung ở một loại màn hình.
- 5 ảnh vốn đã đúng nhờ số Vision của lần chạy cũ.
- 6 ảnh vẫn sai hoặc trống. Phần lớn chỉ có rule theo vị trí, hoặc có đối thủ đọc ra số khác. Nới thêm sẽ tăng số sai không cờ.

## Giới hạn

- Hai bộ ảnh trùng nhau 181 ảnh, và luật được rút ra từ chính bộ 222 ảnh. Cần đo trên ảnh mới.
- Phát lại không gọi Vision và bắt đầu với kho học trống. Chưa chạy qua server thật.

## Kiểm tra

- 306 test đạt (chạy ba nhóm song song), gồm 6 test mới ở `tests/test_anchored_rival.py`. Ruff check, format và mypy strict đạt.
- Chưa commit.

## Tiếp theo

- Còn 38 trong 52 ca mơ hồ không có template nào trích đúng, chủ yếu `structure_mismatch` ở rule theo vị trí. Đây là nhóm lớn nhất còn lại.
- Đo PP-OCRv4 qua OpenVINO để tăng tốc.
