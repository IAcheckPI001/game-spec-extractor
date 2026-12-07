# 2026-12-07 — codex — Khả năng nhận dạng màn hình và trích IN/OUT

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent** codex, nhánh `deploy` tại `edc3a1e`, đánh giá trên mã hiện có trong thư mục làm việc.
- **Giai đoạn ROADMAP** 2/2b và chấm tin cậy chạy bóng ở giai đoạn 3.
- **Yêu cầu** Đánh giá luồng phân tích ảnh hiện đọc được gì, sai ở đâu và khi nào có thể tự duyệt.

## Đã làm

Đối chiếu [pipeline §0](../../PIPELINE.md), [điểm vào pipeline](../../../src/specsnap/pipeline/run.py), [locator](../../../src/specsnap/pipeline/locators.py) và [kiểm duyệt 139 job](2026-12-04-claude-test-db-audit.md). Chạy hai phép đo cục bộ. Phép đầu đọc lại ảnh với RapidOCR. Phép sau phát lại các dòng OCR và kết quả Vision đã lưu, học sau mỗi review trên SQLite tạm. Cả hai đều dùng mã trong thư mục làm việc và không gọi Vision bên ngoài.

## Kiểm chứng

| Phép đo | Kết quả | Phạm vi diễn giải |
|---|---|---|
| `eval/run.py` · 24 ảnh, chỉ gửi ảnh, bật chọn profile, Vision tắt | Nhận đúng tên loại 24/24. Trong 5 ảnh có đáp án khách xác nhận (10 trường), 4 trường đúng chính xác, 2 OUT chờ quy tắc làm tròn, 4 trường keno không có kết quả. | Dấu vân tay seed từng được xây từ chính 24 ảnh này. Trong lần thử trước, khi bỏ từng ảnh đang xét khỏi kho, matcher nhận đúng 15, coi 9 là lạ và nhầm 0. [Thử nghiệm nhận dạng](2026-12-03-claude-screen-type-learning-design.md) |
| `eval/replay.py --jsonl datasets/replay/2026-12-04-test-ui.jsonl --vision-cache datasets/spike/vision_first` · 102 ảnh theo thứ tự upload | Lần đầu đúng IN 65/102, OUT 51/102, cả hai 46/102. Theo nhánh, seed đúng cả hai 19/27, template học 22/31, nhánh dùng lại kết quả Vision tổng quát 5/41. Ba ảnh còn lại không có kết quả tổng quát để dùng lại. | Phép đo chọn template, chọn ô và chuẩn hóa sau OCR. Có 11 trường template trả số sai kể cả khi bỏ qua khác biệt làm tròn. |
| Chạy bóng trên cùng replay | 31/102 ảnh có đồng thuận, 9/102 đạt thêm điều kiện template `auto`. Không thấy lỗi trong hai nhóm. Cận trên tỉ lệ sai 95% theo báo cáo lần lượt là 9,7% và 33,3%. | Luật từng được chỉnh bằng bộ này. Cần bằng chứng độc lập trên ảnh mới để đối chiếu ngưỡng 0,5% của [ADR-019](../../DECISIONS.md). |

## Phát hiện

- Khi gửi ảnh không nhãn, worker cần `SPECSNAP_MATCH_SELECT=true` để chọn profile. Với profile phù hợp, RapidOCR đọc toàn ảnh, bộ lọc giữ cụm chữ chính, locator lấy số theo nhãn dòng hoặc vị trí, rồi profile quy đổi đơn vị và làm tròn. Ảnh quá mờ, quá lóa hoặc không giải mã được có thể bị `rejected`. Kết quả trích thành công vẫn là `needs_review`. Bộ dò và cắt màn hình tự động còn thiếu nên chữ ngoài màn hình vẫn có thể lọt vào OCR. [Pipeline hiện tại](../../PIPELINE.md)
- Trong kiểm duyệt ngày 04-12, OCR có số tương ứng đáp án ở 248/278 trường. Đầu ra lần đầu đúng IN 93/139, OUT 61/139 và cả hai 57/139. Seed bảng đỏ có nhãn đúng cả hai 13/14. Trên màn hình Bill nhiều cột, locator có thể nhận đúng tên dòng rồi lấy số cuối hàng của nhãn khác. Phép thử cục bộ chọn số kế sau nhãn nâng OUT từ 2/18 lên 11/18. Với keno LCD và ảnh chụp xa, OCR có thể mất hẳn chữ số. [Kiểm duyệt và thử nghiệm Bill](2026-12-04-claude-test-db-audit.md)
- Trong spike Vision trên 102 ảnh, các dòng đọc được chứa đủ hai đáp án ở 90 ảnh. Khi yêu cầu chọn thẳng cặp IN/OUT, chỉ 23 ảnh đúng cả hai giá trị sau khi so chính xác với review. Các nhầm lẫn gồm chọn sai dòng, cent/dollar và phần lẻ. [Spike Vision](2026-12-04-claude-vision-first-spike.md)
- ROADMAP mục 2b còn ghi matcher chưa nối vào pipeline. Mã và tài liệu hiện trạng mô tả nhánh chọn profile theo cờ, và phép đo 24 ảnh đã đi qua nhánh này. Điểm lệch được ghi nhận để đối chiếu mục tiêu của checklist.

## Tài liệu đã cập nhật

- [Trạng thái và số liệu eval](../STATUS.md)
- [Checklist đánh giá giai đoạn 2](../../ROADMAP.md)

## Việc tiếp theo / bàn giao

Thử locator chọn số kế sau nhãn trên ảnh Bill từ máy hoặc phiên chụp khác. Đo số ảnh đúng cả hai, số OUT chọn nhầm cột và số trường trả sai có giá trị trước/sau, đồng thời chạy lại trên nhóm bảng đỏ có nhãn. Thu ảnh gốc LCD để đánh giá riêng phần mất chữ số. Hai phép đo trong phiên đều chưa kiểm tra API/worker đang triển khai hoặc chất lượng tự duyệt trên ảnh mới độc lập.
