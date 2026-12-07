# 2026-12-07 — codex — Vì sao sửa ảnh Bill chưa giúp ảnh kế tiếp trả đúng OUT

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent** codex, nhánh `deploy` tại `edc3a1e`, dùng mã hiện có trong thư mục làm việc.
- **Giai đoạn ROADMAP** 2b và chấm đồng thuận chạy bóng ở giai đoạn 3.
- **Yêu cầu** Kiểm tra Sonnet có đọc ảnh song song với OCR và vì sao vòng học chưa tận dụng được các lượt sửa trên màn hình Bill (TotalBill).

## Đã làm

Kiểm tra các cờ mà `Settings()` nạp trong môi trường dev, các lượt đọc Vision và review cuối trong `data/specsnap.db` ở chế độ chỉ đọc. Chạy riêng ảnh người dùng gửi bằng RapidOCR, nạp kho template dev như worker, bật chọn profile, truyền `vision=None`. Sau khi matcher báo mơ hồ, chạy từng locator ứng viên để xác định ô nó sẽ lấy. Ảnh được xử lý cục bộ, không gọi thêm VLM hay tạo job.

## Phát hiện

- Model cấu hình là `claude-sonnet-5-5`. Cổng Vision, nhận dạng tự động và `confidence_shadow` đều bật. Có API key và tổ chức trong DB cho phép dùng Vision. 49/153 kết quả trong DB có dữ liệu đọc mọi dòng và chấm chạy bóng. Mã gửi ảnh trực tiếp cho Sonnet, khởi động `read_rows` trước khi chạy OCR. Với template OCR, locator quyết định giá trị trả cho người dùng. Bộ nhớ Vision theo tên dòng chỉ dùng để chấm đồng thuận. Khi matcher trả mơ hồ và cổng mở, prompt Vision tổng quát yêu cầu đề xuất IN/OUT mà không chứa bảng ánh xạ của hai ứng viên Bill. [Chọn profile và chạy bóng](../../../src/specsnap/pipeline/run.py) · [Prompt tổng quát](../../../src/specsnap/pipeline/generic_vision.py)
- Trên ảnh gửi kèm, có thể nhìn và đọc trực tiếp `Coin in = 4612`, `ACO = 4403`, `A = 15819` và `B = 15610`. RapidOCR đọc được cả bốn số. Hai template gần nhất đều đã học bộ nhớ Vision `in → coin in`, `out → aco`, từ lần lượt 5 và 4 mẫu. Cả hai còn ở trạng thái `learning`. Đây là căn cứ đề xuất 4612/4403 cho ảnh này. Quy ước cho mọi biến thể Bill còn mở ở [Q-010](../../OPEN_QUESTIONS.md).
- Ở nhánh OCR, hai template lại dùng thứ tự các ô số. Điểm khớp 0,8943 và 0,8683, chênh khoảng 0,026, dưới mức 0,08. Matcher trả `ambiguous`. Khi thử riêng, cả hai lấy đúng IN 4612 và đều báo `structure_mismatch`. Một template lấy OUT 4403 ở chỉ số 4, template kia lấy OUT 0 ở chỉ số 3 (chỉ số bắt đầu từ 0). Ứng viên thứ ba lấy cặp A/B 15819/15610 và không phát cảnh báo locator. Các kết quả thử riêng không phải kết quả API. [Matcher](../../../src/specsnap/pipeline/match.py) · [Sinh rule OCR từ review](../../../src/specsnap/learning/derive.py)
- Trên màn nhiều cột, `row_anchor` có thể trả ô số cuối hàng dù ô ngay sau nhãn mới là đích. Khi không thể tái tạo đúng ô của mẫu bằng nhãn, bộ học có thể lưu chỉ số vị trí. Cải thiện trên chính ảnh vừa sửa không bảo đảm chỉ số đó vẫn trỏ đúng ô ở ảnh sau. Quy tắc Vision được lưu theo từng template nên hai template đã học cùng một cặp nhãn vẫn có thể cạnh tranh ở bước chọn loại. [Locator](../../../src/specsnap/pipeline/locators.py) · [Học từ review](../../../src/specsnap/learning/service.py)

## Kiểm chứng

| Dữ liệu | Kết quả |
|---|---|
| 13 job có tiêu đề Vision chuẩn hóa tương ứng với Bill/TotalBill và có review, trên 12 nội dung ảnh phân biệt theo SHA-256 | Cặp số ở hai dòng Vision ghi rõ `Coin in` và `ACO` khớp review ở 12/13 job. Một job thiếu dòng đọc rõ tên `ACO` theo phép so khớp nhãn. Cặp Sonnet đoán thẳng đúng 11/13. Một lần Sonnet đã đọc đúng dòng `ACO = 4328` nhưng lại đoán `OUT = 0`. |
| 49 kết quả chạy bóng trong DB dev, cả 49 đã review | 10 đồng thuận, 1 lệch review (Meters, OUT 3590.08 so với 3590). Trong 3 ca đủ thêm điều kiện template `auto`, sai 0. Đây là số quan sát trực tiếp trong DB tại thời điểm kiểm tra. |
| Tệp Bill người dùng gửi | Không tìm thấy kết quả cũ khớp SHA-256 hoặc tên tệp trong 153 kết quả. Lần thử cục bộ dừng sau bước chọn template vì tắt Vision có chủ ý. Giá trị Sonnet sẽ đề xuất trực tiếp cho đúng tệp này chưa được đo. |

## Tài liệu đã cập nhật

- [Trạng thái dự án](../STATUS.md)
- [Checklist đánh giá](../../ROADMAP.md)

## Việc tiếp theo / bàn giao

Đo trên ảnh từ máy hoặc phiên chụp khác một locator lấy số ngay sau nhãn, trước nhãn kế tiếp. Với ứng viên mơ hồ, thử dùng ánh xạ tên dòng chung khi các template ứng viên thống nhất và có bằng chứng OCR đúng ô trên ảnh mới. Đếm riêng số OUT đúng lần đầu, số OUT chọn nhầm cột và số ảnh cần duyệt. Phép thử lịch sử trên 18 ảnh Bill cho thấy cách chọn ô kế nhãn nâng OUT đúng từ 2 lên 11. [Kiểm duyệt Bill](2026-12-04-claude-test-db-audit.md)
