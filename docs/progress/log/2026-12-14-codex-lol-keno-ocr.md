# 2026-12-14 — Codex — Sửa nhãn LoL và đọc cột MASTER trên Keno

> Cập nhật lần cuối: 2026-12-14 bởi Codex

- **Agent**: codex
- **Nhánh / commit**: `deploy` @ `74e531a`, gồm thay đổi cục bộ chưa commit.
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: sửa LoL và Keno rồi chạy lại 13 vùng ảnh qua tài khoản `gpt-6-luna`. So sánh OCR, tự duyệt sai và token từng ảnh.

## Đã làm

- Tăng phiên bản hai profile lên v2. Giữ ngưỡng khớp nhãn thông thường 0,85. Nếu hỏng tiền tố nhãn IN, chỉ lấy ô số duy nhất ở cuối dòng có hậu tố phù hợp, nằm ngay dưới nhãn đã định. Không dùng số ở dòng trên. Ảnh 08 khôi phục IN, gắn `weak_row_anchor`.
- Nhận dạng tiêu đề tách đôi, xét tiêu đề duy nhất trong nhóm gần điểm khi trích sạch cả cặp. Ảnh 10 về đúng profile LoL, gắn `title_anchor`. Khi mất tiêu đề Keno, yêu cầu đủ dấu hiệu chữ phụ và tiêu đề cột duy nhất.
- Thêm `pixel_column` cho bảng có hai vạch phân cột, sáu hàng và chữ số nhỏ. RapidOCR đọc hai ô độc lập. Bỏ cả cặp khi thiếu đồng thuận, giữ nhánh đề xuất Vision trong pha học. Lưu dấu ô để replay, không đưa chúng vào dấu vân tay.
- Thử cả ba ảnh Keno, cả năm ảnh LoL và năm ảnh loại khác qua FastAPI, hàng chờ, worker, RapidOCR và reader thử nghiệm Codex CLI. Không gửi nhãn hoặc đáp án cho Vision. Giữ nguyên cấu hình provider của dịch vụ.

## Quyết định / phát hiện

[ADR-037](../../DECISIONS.md) giữ các ca có `weak_row_anchor`, `column_position`, `title_anchor` để người dùng xác nhận. Quy tắc làm tròn không thay đổi. Keno dùng lớp đè OUT đã có trong DB ở cả hai lần. Profile gốc vẫn chờ [Q-001](../../OPEN_QUESTIONS.md). Kết quả OCR lấy từ lần trích đầu, trước review. Bản đọc Vision không điền thay OCR trong phép đo.

Cả hai lần cùng 13 SHA gốc và 13 SHA màn hình theo [cách lọc ban đầu](2026-12-14-codex-real-image-eval.md). Đã bỏ toàn bộ dấu vân tay seed đóng gói. Đối chiếu nội dung bảng `reviews`, `screen_templates`, `template_versions`, `template_samples` trên DB dev và cả hai bản sao, không có thay đổi. 268 job ở dev, 281 trên mỗi bản sao. Tất cả 31 template hoạt động đang học. Không gửi review, không học từ đáp án.

## Kiểm chứng

### OCR đúng sau chuẩn hóa

Chấm riêng đáp án đã xác nhận và đáp án suy ra. Có đáp án mà OCR bỏ trống hoặc đi nhánh chỉ Vision thì tính trượt. Thiếu đáp án thì bỏ trường đó và cả cặp khỏi mẫu số. Hai ảnh Slot Audit chỉ có đáp án IN.

| Phạm vi | IN trước → sau | OUT trước → sau | Cả cặp trước → sau |
|---|---:|---:|---:|
| 5 ảnh xác nhận | 3/5 → 5/5 | 4/5 → 5/5 | 3/5 → 5/5 |
| 8 ảnh suy ra | 5/8 → 8/8 | 3/6 → 6/6 | 3/6 → 6/6 |
| Riêng LoL, 1 xác nhận và 4 suy ra | 3/5 → 5/5 | 4/5 → 5/5 | 3/5 → 5/5 |
| Riêng Keno, 1 xác nhận và 2 suy ra | 0/3 → 3/3 | 0/3 → 3/3 | 0/3 → 3/3 |

Số job có quy tắc OCR tăng từ 9 lên 13. Nếu chỉ xét ảnh đã xác nhận có quy tắc OCR ở từng thời điểm, tỷ lệ đúng cặp là 3/4 → 5/5. Khi dùng đầy đủ 5 ảnh cố định, tỷ lệ là 60% → 100%. Ảnh thiếu giá trị ở lần đầu vẫn được tính trên cùng tập.

- **Thực tế**. Hai lần đều có 13 job `completed` và `needs_review`. Không có ảnh được tự duyệt, 0 ảnh tự duyệt sai, chưa thể tính tỷ lệ sai khi tự duyệt.
- **Mô phỏng**. Chỉ đặt trạng thái `auto` trong bộ nhớ, `audit_rate=0`, không gọi Vision. Cả hai lần đều qua cổng ở 12, 13, 15, 17. Sai 0/4, trong đó ba cặp được xác nhận và một cặp suy ra. Các ảnh vừa sửa vẫn cần duyệt. Không coi kết quả mô phỏng là số liệu tự duyệt thật.

### Usage từng ảnh trước → sau

Mã theo bộ dữ liệu trước lọc. Cache là phần đã nằm trong đầu vào. Tổng bằng đầu vào cộng đầu ra. Cột cuối là kết quả mô phỏng sau sửa. Cùng bốn ảnh qua cổng ở lần trước. Token có ngữ cảnh Codex CLI và không cho biết đơn giá hoặc tỷ lệ hạn mức.

| Mã | Loại | Đáp án | Lượt | Token vào | Cache | Token ra | Tổng token | Auto mô phỏng |
|---|---|---|---:|---:|---:|---:|---:|---|
| 03 | Keno | Xác nhận | 3 → 1 | 33.795 → 11.263 | 26.496 → 8.832 | 528 → 571 | 34.323 → 11.834 | Giữ lại |
| 05 | Keno | Suy ra | 3 → 1 | 34.380 → 11.458 | 26.496 → 8.832 | 1.087 → 1.067 | 35.467 → 12.525 | Giữ lại |
| 07 | Keno | Suy ra | 3 → 1 | 34.019 → 11.353 | 26.496 → 8.832 | 1.343 → 928 | 35.362 → 12.281 | Giữ lại |
| 08 | LoL | Xác nhận | 1 → 1 | 11.241 → 11.238 | 8.832 → 8.832 | 412 → 418 | 11.653 → 11.656 | Giữ lại |
| 09 | LoL | Suy ra | 1 → 1 | 11.325 → 11.331 | 0 → 8.832 | 394 → 391 | 11.719 → 11.722 | Giữ lại |
| 10 | LoL | Suy ra | 3 → 1 | 34.100 → 11.364 | 26.496 → 8.832 | 453 → 394 | 34.553 → 11.758 | Giữ lại |
| 11 | LoL | Suy ra | 1 → 1 | 11.328 → 11.325 | 8.832 → 8.832 | 392 → 390 | 11.720 → 11.715 | Giữ lại |
| 12 | LoL | Suy ra | 1 → 1 | 11.364 → 11.364 | 8.832 → 8.832 | 417 → 395 | 11.781 → 11.759 | Đúng |
| 13 | Meters | Xác nhận | 1 → 1 | 11.438 → 11.442 | 8.832 → 8.832 | 253 → 272 | 11.691 → 11.714 | Đúng |
| 15 | Meters | Xác nhận | 1 → 1 | 11.457 → 11.460 | 8.832 → 8.832 | 253 → 253 | 11.710 → 11.713 | Đúng |
| 17 | Bảng đỏ | Xác nhận | 1 → 1 | 11.347 → 11.344 | 8.832 → 8.832 | 296 → 412 | 11.643 → 11.756 | Đúng |
| 23 | Slot Audit | Suy ra IN | 1 → 1 | 11.534 → 11.528 | 8.832 → 8.832 | 474 → 474 | 12.008 → 12.002 | Giữ lại |
| 24 | Slot Audit | Suy ra IN | 1 → 1 | 11.534 → 11.531 | 8.832 → 8.832 | 504 → 484 | 12.038 → 12.015 | Giữ lại |
| **Tổng** | **13 ảnh** | | **21 → 13** | **238.862 → 148.001** | **176.640 → 114.816** | **6.806 → 6.449** | **245.668 → 154.450** | **4 đúng** |

Giảm 91.218 token (37,1%). Ba ảnh Keno và ảnh LoL 10 từ ba lượt xuống một. Sau sửa, 13 lượt đều là `read_rows`, đủ biên nhận khớp với API, `vision_calls`, `usage_events` và CSV. Thời gian worker cộng dồn từ 245,927 giây xuống 234,616 giây. Các lượt Vision trên một ảnh có thể chạy song song.

### Kiểm thử cục bộ

- `pytest -q` đạt 273 test. Có ca ảnh trùng SHA, Keno lên tự duyệt sau đúng 10 lần OCR, không tính đề xuất Vision, giữ ảnh thiếu nhãn, chống lệch hàng đầu, chữ số mâu thuẫn, tiêu đề tách đôi và ứng viên gần điểm. Ruff lint, định dạng và mypy đạt.
- `python -m eval.replay --db data/specsnap.db` giữ nguyên 149/267 cặp đúng ở lần đầu, 186 IN đúng và 161 OUT đúng. Vẫn có 3 ca template sai thiếu cờ locator hoặc định dạng. Đó là số liệu replay, không phải số ảnh đã tự duyệt sai. Lịch sử cũ thiếu ô OCR mới nên không thể đánh giá lại bước cắt chỉ từ dòng chữ.
- Đối chứng `eval/run.py --with-label` qua `data.recognition_1214.harness` chỉ trên 13 vùng màn hình, dùng YAML, không có lớp đè DB, không gọi Vision. 19 trường khớp chính xác, 5 OUT có `rounding_unknown` (3 Keno, 2 Meters), 2 OUT thiếu đáp án. Trong lượt chạy chính có lớp đè DB, năm OUT này đều khớp sau chuẩn hóa.
- Sau lượt chạy tài khoản, thêm ràng buộc khoảng cách hàng đầu và giới hạn phóng to ô. Chạy lại bản cuối với phản hồi Vision đã lưu. Cả 13 ảnh khớp nguồn, chuỗi gốc, khung, giá trị, cờ, bằng chứng OCR và quyết định của lần gửi thật. Không phát sinh lượt Vision bổ sung.
- Báo cáo cục bộ trong `data/recognition_1214/` gồm `comparison.html` mở được từng vùng màn hình và biên nhận, `comparison.csv`, `comparison.json`. Chạy `python -m data.recognition_1214.compare` để tạo lại từ kết quả hai lần. Đã kiểm tra tổng cột CSV và liên kết ảnh. Ảnh, DB, khóa và biên nhận định danh nằm ngoài Git.

## Tài liệu đã cập nhật

- [x] STATUS.md, ROADMAP.md, CHANGELOG.md, DECISIONS.md, LABELS.md, API.md, ARCHITECTURE.md và PIPELINE.md.
- Không thay đổi OPEN_QUESTIONS.md. Cách làm tròn Keno mặc định vẫn chờ xác nhận.

## Việc tiếp theo / bàn giao

13 ảnh này đã dùng phân tích lỗi và từng thuộc bộ tạo seed. Kết quả chỉ đo hồi quy trên các vùng ảnh đã cắt. Cần ảnh độc lập từ máy khác, biến thể góc chụp, bảng thiếu hàng và đáp án đủ hai trường. Đo lại trên template đã lên `auto` bằng các SHA mới.
