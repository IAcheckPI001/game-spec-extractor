# 2026-12-14 — Codex — Đánh giá 13 ảnh máy và usage Vision

> Cập nhật lần cuối: 2026-12-14 bởi Codex

- **Agent**: codex
- **Nhánh / commit**: `deploy` @ `74e531a`, gồm các thay đổi ADR-036 chưa commit.
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: đo độ chính xác OCR IN/OUT, số ảnh tự duyệt sai và usage từng ảnh thực tế qua tài khoản `gpt-6-luna`.

## Đã làm

1. Kiểm tra 24 tệp ảnh gốc và 102 bản ghi replay. Cả 102 replay đều đã có trong mẫu học. SHA-256 của 24 tệp ảnh không trùng với 213 ảnh đã học, nhưng cả 24 từng dùng tạo dấu vân tay seed theo [quy trình tạo kho](../../../eval/build_fingerprints.py).
2. So sánh pixel và đối sánh SIFT sau căn chỉnh. Loại 6 ảnh tương quan từ 0,90 với ảnh đã học và 5 ảnh khác trùng cặp số tham chiếu trong lịch sử. Cặp số trùng có thể thuộc ảnh khác nhau, đây là cách lọc thận trọng. Chủ dự án đồng ý dùng 13 ảnh còn lại và tối đa 39 lượt Vision.
3. Tách vùng màn hình thủ công để loại viền, QR, nhãn dán. Dùng bản sao DB dev `0007`, vô hiệu toàn bộ dấu vân tay đóng gói ở cả matcher và bộ nạp mẫu. Giữ profile YAML, quy tắc và mẫu DB. Chạy FastAPI qua ASGI, hàng chờ, worker, RapidOCR và reader thử nghiệm dùng Codex CLI. Mỗi ảnh gửi một lần, không kèm nhãn, không đưa đáp án vào model.
4. Chấm lần trích đầu. Chủ dự án xác nhận riêng ba cặp của hai ảnh Meters và một ảnh bảng đỏ sau khi worker đã trả kết quả. Lưu đáp án riêng trong `data/real_holdout_1214/eval_only.json`, không gửi review. Đối chiếu nội dung bốn bảng review, mẫu, phiên bản và template giữa DB thử và DB dev thấy giống nhau. Số job tương ứng 281 và 268.

## Quyết định / phát hiện

**Tất cả 13 job đều hoàn tất và cần review**. Trong DB, 31 template hoạt động đều đang học sau migration. Không có ảnh được tự duyệt, không có ảnh tự duyệt sai. Chưa thể tính tỷ lệ tự duyệt sai thực tế.

Thử riêng cổng bằng cách giả định các template OCR ở `auto` trong bộ nhớ và tắt lấy mẫu. Chạy lại RapidOCR trên cùng vùng ảnh, kiểm tra nguồn và số trùng lần đầu trước khi so quyết định. **4/13 qua cổng**, cả ba ảnh có đáp án người dùng và một ảnh LoL có đáp án suy ra đều đúng cả cặp. Chưa đủ mẫu để ước lượng rủi ro vận hành. Không ép trạng thái trong DB, không phát sinh lượt Vision ở bước này.

- Ảnh 08 có đủ chữ số trong dòng OCR nhưng nhận nhầm nhãn dòng. Điểm khớp 0,783 thấp hơn ngưỡng 0,85, mất IN.
- Ảnh 10 có hai template gần điểm nhau, đi nhánh Vision tổng quát và sai IN theo đáp án suy ra. Khi dùng profile LoL đã biết với cùng dòng OCR, cả hai số khớp. Ảnh 09 và 11 nhận dạng nhờ tiêu đề, cổng giữ lại dù cả hai số đúng.
- Ba ảnh Keno đều qua nhánh Vision và chưa có cặp đề xuất khớp hoàn toàn. Hai ảnh Slot Audit chỉ có đáp án IN. Cổng chặn cả hai do cấu trúc không khớp.

## Kiểm chứng

### Đúng chính xác theo trường và cặp

| Phạm vi | Số ảnh | IN | OUT | Cả cặp |
|---|---:|---:|---:|---:|
| Có quy tắc OCR, đáp án xác nhận | 4 | 3/4 (75%) | 4/4 (100%) | 3/4 (75%) |
| Có quy tắc OCR, đáp án suy ra | 5 | 5/5 | 3/3 | 3/3 |
| OCR tự trích đúng trên toàn nhóm xác nhận | 5 | 3/5 (60%) | 4/5 (80%) | 3/5 (60%) |
| OCR tự trích đúng trên toàn nhóm suy ra | 8 | 5/8 | 3/6 | 3/6 |
| Trường API trả, gồm Vision, nhóm xác nhận | 5 | 3/5 | 4/5 | 3/5 |
| Trường API trả, gồm Vision, nhóm suy ra | 8 | 6/8 | 4/6 | 3/6 |

Chấm sau chuẩn hóa bằng so sánh chính xác từng số. Thiếu giá trị khi có đáp án tính là trượt. Loại khỏi mẫu số nếu thiếu đáp án. 9/13 ảnh có quy tắc OCR, 4 ảnh đi nhánh Vision. Hai hàng toàn nhóm tính ảnh đi nhánh Vision là OCR chưa tự trích được. Không dùng câu trả lời Vision làm đáp án. Ảnh đã tách vùng và các quy tắc YAML từng được xây dựng trên bộ mẫu này, nên chưa đại diện cho một tập ảnh hoàn toàn mới.

### Usage theo ảnh

Mã ảnh là vị trí trong danh sách dữ liệu trước lọc. Xem tên file, cặp IN/OUT, SHA, từng lượt Vision và thời gian trong báo cáo cục bộ. Token cache đã nằm trong đầu vào.

| Mã | Loại | Đáp án | Lượt | Vào | Đã cache | Ra | Tổng | Qua cổng mô phỏng |
|---|---|---|---:|---:|---:|---:|---:|---|
| 03 | Keno | Xác nhận | 3 | 33.795 | 26.496 | 528 | 34.323 | Không |
| 05 | Keno | Suy ra | 3 | 34.380 | 26.496 | 1.087 | 35.467 | Không |
| 07 | Keno | Suy ra | 3 | 34.019 | 26.496 | 1.343 | 35.362 | Không |
| 08 | LoL | Xác nhận | 1 | 11.241 | 8.832 | 412 | 11.653 | Không |
| 09 | LoL | Suy ra | 1 | 11.325 | 0 | 394 | 11.719 | Không |
| 10 | LoL | Suy ra | 3 | 34.100 | 26.496 | 453 | 34.553 | Không |
| 11 | LoL | Suy ra | 1 | 11.328 | 8.832 | 392 | 11.720 | Không |
| 12 | LoL | Suy ra | 1 | 11.364 | 8.832 | 417 | 11.781 | Đúng |
| 13 | Meters | Xác nhận | 1 | 11.438 | 8.832 | 253 | 11.691 | Đúng |
| 15 | Meters | Xác nhận | 1 | 11.457 | 8.832 | 253 | 11.710 | Đúng |
| 17 | Bảng đỏ | Xác nhận | 1 | 11.347 | 8.832 | 296 | 11.643 | Đúng |
| 23 | Slot Audit | Suy ra IN | 1 | 11.534 | 8.832 | 474 | 12.008 | Không |
| 24 | Slot Audit | Suy ra IN | 1 | 11.534 | 8.832 | 504 | 12.038 | Không |
| **Tổng** | **13 ảnh** | | **21** | **238.862** | **176.640** | **6.806** | **245.668** | **4 đúng** |

Đã đối chiếu từng biên nhận CLI với API, `vision_calls`, `usage_events` và tổng CSV. 9 ảnh có một lượt đọc dòng dùng 105.963 token. 4 ảnh cần ba lượt đọc dùng 139.705 token. Thời gian worker cộng dồn 245,927 giây. Token gồm ngữ cảnh Codex, không dùng để suy ra giá API hoặc phần trăm hạn mức.

### Tệp cục bộ trong `data/real_holdout_1214/`

- `report.html` mở chi tiết vùng ảnh, nguồn kết quả và biên nhận khi bấm tên ảnh. `usage.csv` có một dòng cho mỗi ảnh. `results.json` có cả 11 ảnh loại, so sánh từng trường và các lượt gọi.
- Chạy lại `.venv/Scripts/python.exe -X utf8 -m data.real_holdout_1214.finalize` chỉ chấm và kiểm tra kết quả cục bộ, dùng biên nhận sẵn có. Không chạy lại `live.py` để chấm.
- Không đưa ảnh, dữ liệu gốc, khóa hoặc biên nhận có ID vào Git. Không đổi code dịch vụ, cấu hình, provider hoặc DB dev.

## Tài liệu đã cập nhật

- [x] STATUS.md và ROADMAP.md
- Không thay đổi hành vi hoặc hợp đồng. Giữ nguyên CHANGELOG.md, DECISIONS.md, OPEN_QUESTIONS.md, ARCHITECTURE.md, API.md, PIPELINE.md và LABELS.md.

## Việc tiếp theo / bàn giao

Thu thập ảnh mới sau mốc tạo seed, có đáp án độc lập ngay cả ở ảnh không đạt. Đo riêng phần ảnh thực sự được tự duyệt khi template đã đạt chuỗi. Kiểm tra lỗi nhãn OCR ở LoL và phân biệt template gần điểm trước khi thay ngưỡng.
