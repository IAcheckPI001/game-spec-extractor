# 2026-12-26 — claude — Khảo sát giải pháp OCR/Vision, tìm chỗ sai và chậm

> Chỉ nghiên cứu và đo. Không đổi code, không cài gói vào venv dự án, DB mở chỉ đọc.

## Số đo trên dữ liệu của mình

**Chỗ sai** (222 ảnh khác nhau đã review trong `data/specsnap.db`, lấy lần review đầu tiên):

| | Số ảnh |
|---|---|
| Khách xác nhận đúng ngay | 104 |
| Phải sửa, OCR đã đọc được cả hai số | 86 |
| Phải sửa, OCR thiếu ít nhất một số | 32 |

- "Đọc được" chấp nhận khác đơn vị cent và làm tròn, nên có thể trùng ngẫu nhiên với số nhỏ.
- 203/222 ảnh có từ ngày 03–07/12, trước nhiều bản sửa. Đây không phải tỷ lệ đúng của code hiện tại.
- 52/118 lần sửa có kết quả học `ambiguous`, 30 `unlocalized`.

**Chỗ chậm** (284 job, gồm cả job trước ADR-041/042): tổng p50 5,5 s, p90 11,4 s; OCR p50 2,1 s, p90 5,5 s.

**Cấu hình RapidOCR 1.4.4 (PP-OCRv4)**: 56 ảnh (cứ 4 ảnh lấy 1), chạy xen kẽ, máy dev i3-1115G4, không GPU rời.

| Cấu hình | p50 ms | p90 ms | Đọc được cả hai số |
|---|---|---|---|
| Hiện tại | 3268 | 6431 | 47/56 |
| Tắt bước phân loại hướng chữ | 3190 | 6044 | 47/56 |
| Thu cạnh dài về 1280 | 2201 | 5566 | 43/56 |
| Thu cạnh dài về 960 | 2318 | 5461 | 43/56 |
| Thu cạnh dài về 736 | 2488 | 5195 | 43/56 |
| 960, 2 luồng | 2353 | 4992 | 43/56 |

- Với cấu hình hiện tại, nhận dạng chữ mất 2,3 s, dò vùng chữ 0,9 s (p50). Nút thắt là model nhận dạng.
- Thu nhỏ ảnh nhanh hơn khoảng 30% nhưng mất thêm 4 ảnh. Không nên dùng.
- Kích thước ảnh trung vị chỉ 621×480.

## Số công bố bên ngoài (chưa kiểm trên ảnh của mình)

| Giải pháp | Tốc độ | Nguồn |
|---|---|---|
| PP-OCRv6 tiny / small, CPU Xeon 8350C, OpenVINO | 0,20 / 0,59 s mỗi ảnh | [bài báo](https://arxiv.org/html/2606.13108v1) |
| PP-OCRv4 mobile, cùng điều kiện | 0,60 s | như trên |
| Google Document AI / Textract / Azure Document Intelligence | 0,62 / 1,2 / 1,4 s | [open-ocr](https://open-ocr.com/rankings) |
| Gemini 3.5 Flash-Lite / Claude Haiku 5.5 | 1,7 / 3,6 s | như trên |
| Claude Sonnet 5.6 `low` | 3,29 s, đúng 86,7% | [Roboflow](https://playground.roboflow.com/evals/ocr) |
| Gemini 3.5 Flash-Lite `low` / Haiku 5.5 `low` | 4,65 s, 65,8% / 9,16 s, 61,2% | như trên |

- Trong bài báo, độ đúng nhận dạng nhóm "Screen": v6 small 79,7%, v6 tiny 71,2%, v5 mobile 57,6%. Số này đọc qua bản tóm tắt bảng, cần đối chiếu trước khi trích dẫn.
- RapidOCR hỗ trợ PP-OCRv6 từ [3.9.0](https://newreleases.io/project/github/RapidAI/RapidOCR/release/v3.9.0), ở gói `rapidocr` (gói đang dùng là `rapidocr-onnxruntime`).
- Hai bảng xếp hạng đo tài liệu quét và ảnh đời thực, không phải màn hình máy chơi game.

## Chạy thử PP-OCRv6 trên `img/` (39 ảnh, đều có đáp án đã duyệt)

`rapidocr` 3.10.1 trong venv riêng ngoài repo, máy dev i3-1115G4, chạy xen kẽ hai vòng, cấu hình mặc định. Vòng 1 chậm hơn hẳn ở mọi cấu hình, chưa rõ nguyên nhân; bảng ghi vòng 1 / vòng 2.

| Model | p50 ms | p90 ms | Tổng 39 ảnh (s) | Đọc được cả hai số |
|---|---|---|---|---|
| PP-OCRv4 (đang dùng) | 4615 / 2911 | 10702 / 5413 | 225 / 123 | 33/39 |
| v6 tiny, ONNX Runtime | 1013 / 646 | 2209 / 1061 | 45 / 26 | 30/39 |
| v6 tiny, OpenVINO | 1099 / 549 | 2240 / 1231 | 49 / 26 | 30/39 |
| v6 small, ONNX Runtime | 3483 / 2394 | 6178 / 4050 | 150 / 99 | 31/39 |
| v6 small, OpenVINO | 2292 / 1415 | 7169 / 2536 | 123 / 60 | 31/39 |

- Hai bộ máy chạy cho chữ giống hệt nhau trên 39/39 ảnh.
- Cả ba model trượt 5/5 ảnh Keno và `baccarat/photo_5449`. Pipeline có bộ đọc Keno riêng (ADR-037), phép đo này không gồm bộ đó.
- Tiny trượt thêm 3 ảnh so với bản đang dùng: `photo_5548` mất hẳn số; `photo_5457` đọc `$8,990.00` thành `$8.990.00`; `photo_5461` đọc `$824.31` thành `5824.31` (nguy hiểm vì vẫn là một số hợp lệ).
- Small trượt thêm 2 ảnh: `photo_5548` và `lol/photo_5555` (thiếu IN).
- Chỉ đo OCR có đọc ra số hay không, chưa đo pipeline chọn đúng ô IN/OUT với chữ của model mới.

## Kết hợp tiny và PP-OCRv4 trên 222 ảnh

Chạy OCR thật trên 222 ảnh (mỗi SHA một lần), rồi phát lại bằng `eval/replay.py` với code chọn ô và vòng học hiện tại. Kho học bắt đầu trống, không gọi Vision mới. Script đo nằm ngoài repo. Điều kiện đọc lại không dùng đáp án: "thiếu" = màn hình lạ hoặc thiếu IN/OUT; "có cờ" = thêm mọi kết quả không qua `clean_extraction`.

| Phương án | Đúng cả hai | Ảnh sai không cờ | OCR p50 / p90 ms | Tổng OCR (s) | Ảnh phải đọc hai lần |
|---|---|---|---|---|---|
| Chữ OCR lưu trong DB (đối chứng) | 111 | 3 | — | — | — |
| Chỉ PP-OCRv4 | 113 | 3 | 2505 / 4616 | 628 | 0 |
| Chỉ v6 tiny | 92 | 6 | 548 / 997 | 142 | 0 |
| Tiny, đọc lại khi thiếu | 114 | 6 | 1527 / 4880 | 474 | 113 |
| Tiny, đọc lại khi thiếu hoặc có cờ | 120 | 6 | 2367 / 5356 | 572 | 151 |

- So từng ảnh với chỉ PP-OCRv4: "khi thiếu" thêm 17, mất 16; "thiếu hoặc có cờ" thêm 9, mất 2 (kiểm định dấu hai phía p ≈ 0,07, chưa chắc chắn).
- Ví dụ sai không cờ mới: IN `5840` thành `55840`.
- Với chỉ PP-OCRv4, 89/222 ảnh không khớp template nào và rơi về Vision tổng quát hoặc trống, chỉ 14 ảnh đúng (số Vision dùng lại từ lần chạy cũ). Nhóm đi qua template OCR đúng 98/126.
- 17 ảnh có sẵn template trích đúng nhưng vẫn rơi về Vision.
- Kết luận: không đưa phương án kết hợp vào hệ thống. Tốc độ giảm ít, số ảnh sai không cờ tăng từ 3 lên 6.

## Việc tiếp theo

1. Tăng số ảnh nhận ra đúng loại màn hình, bắt đầu từ 17 ảnh có sẵn template đúng mà vẫn rơi về Vision. Đã làm một phần: [nhật ký](2026-12-26-claude-anchored-rival.md).
2. Tăng tốc bằng cách giữ model PP-OCRv4 và chạy qua OpenVINO. Với v6 small, đổi sang OpenVINO giảm khoảng 40% thời gian ở vòng 2 mà chữ không đổi; chưa đo với PP-OCRv4.
3. Cloud và Vision khác chỉ thử khi được phép gửi ảnh khách ra ngoài ([Q-005](../../OPEN_QUESTIONS.md)).
