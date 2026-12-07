# 2026-12-07 — codex — Kiểm duyệt nhóm ảnh Accounting

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent và nhánh** codex, `deploy`, giai đoạn 2b.
- **Yêu cầu** Kiểm tra vì sao xác nhận nhiều ảnh giống photo_5461 nhưng lượt upload kế tiếp vẫn sai.
- **Phạm vi** Đọc DB dev, ngày upload tính theo UTC+7, job cuối lúc 10:12:32. Trong 11 job đã duyệt, 6 lượt thuộc bố cục Accounting với 25 dòng số cùng thứ tự tiền và phần trăm. Chúng có 4 SHA-256 khác nhau. Đã xem ảnh gốc của photo_5461 và photo_5565, đối chiếu OCR, Vision, quy tắc và review. Cả 11 job đều chưa được xử lý lại sau review theo dấu vết `checks`. Trong 5 job ngoài nhóm, 4 đúng cả hai trường. Photo_5471 thuộc màn MISC CREDIT METER và sai OUT ở lần đầu (260179, người dùng duyệt 2601).

## Lần trích đầu và xác nhận

| Giờ upload | Ảnh | Lần đầu IN / OUT | Đáp án IN / OUT |
|---|---|---|---|
| 10:08:38 | photo_5566.jpg | trống / trống | 14480 / 8064 |
| 10:10:43 | photo_5565.jpg | trống / trống | 2550 / 1125 |
| 10:11:12 | photo_5461.jpg | 0 / 0 | 2350 / 824 |
| 10:11:38 | photo_5569.jpg | trống / trống | 24162 / 10051 |
| 10:12:09 và 10:12:32 | photo_5565.jpg, cùng SHA với lượt trước | trống / trống ở cả hai lượt | 2550 / 1125 |

Cả 6 review lưu thành công và có kết quả học `ambiguous`. Mỗi lượt đã được duyệt trước khi lượt kế tiếp trong nhóm bắt đầu. Template của photo_5461 dùng bản 3 đã có từ 04/12, định vị theo chỉ số ô 11 và 17. Matcher chọn template với điểm 0,82, nhưng cấu trúc ô thực tế lệch chữ ký ở cả hai trường. Locator vẫn trả hai ô `$0.00` kèm `structure_mismatch`. Trên ảnh gốc thấy hai lần $2,350.00 và hai lần $824.31. OCR khớp cả hai ô IN, đọc một ô OUT thành `S824.31` và một ô thành `5824.31`. Đáp án OUT 824 khớp ô đầu sau chuẩn hóa. Vì IN còn hai ứng viên, review chưa sinh phiên bản mới.

Năm lượt còn lại có matcher mơ hồ, rơi vào Vision tổng quát. Hai lần đọc trực tiếp đều để trống IN và OUT. Bản chép mọi dòng trong chạy bóng có số nhưng thiếu tên dòng. Trên ảnh gốc photo_5565, phần nhìn thấy chủ yếu là cột số. Các khóa chữ của bốn tệp lần lượt là `ACCOUNTING` (5566), `CCOUNTING` (5565), `MEM/GOODLU` (5461) và `ACCOUNTING/DENOI` (5569). Hai tệp đầu thiếu hai nhãn tối thiểu để lập chỉ mục. Hai tệp sau khác khóa nhóm. Tăng số ảnh tra cứu sẽ không nối được bốn tệp này.

## Thử nghiệm theo thời gian

Thử trên các job hôm nay có bản chép Vision lưu sẵn, mọi dòng được đánh dấu đọc rõ và mang dấu tiền hoặc phần trăm. Nhóm theo thứ tự hai loại dòng. Các ảnh Accounting đều có 25 dòng gồm 3 dòng phần trăm. Với mỗi trường, lấy giao các vị trí và cách đổi đơn vị/làm tròn từng khớp đáp án trên các SHA trước trong nhóm, loại SHA của ảnh đang xét. Chỉ đưa ra số nếu tất cả giả thuyết còn lại đồng thuận trên ảnh mới và số thô có xuất hiện trong OCR của ảnh đó. Sau dự đoán mới đưa đáp án của lượt này vào lịch sử.

Tính từ 1, IN còn hai vị trí 9/11, OUT còn hai vị trí 17/24. Bản chép mọi dòng đặt các số giống nhau tại hai vị trí của từng trường trên cả bốn ảnh. Phép thử bỏ trống tệp đầu, rồi trả đúng 2550/1125, 2350/824 và 24162/10051 trên ba tệp mới kế tiếp. Hai lượt lặp photo_5565 cũng đúng và được loại khỏi chỉ số 3/3. Phép thử dùng dữ liệu đã lưu, không gọi lại Sonnet. Đối chiếu OCR chỉ chứng minh số có mặt trên ảnh, chưa chứng minh vị trí nghiệp vụ chính xác.

## Kết luận và bàn giao

Ưu tiên kiểm tra hành vi hiển thị giá trị của template khi locator báo lệch cấu trúc. Với loại ảnh thiếu tên dòng, thử cơ chế gợi ý theo cấu trúc cột ở chế độ chạy bóng, giữ mọi vị trí còn phù hợp, dừng gợi ý nếu chúng cho giá trị khác nhau. Cần thêm ảnh máy hoặc phiên chụp khác, đặc biệt ca hai dòng trùng số trước đây bắt đầu tách số. Bằng chứng hiện tại chỉ đủ cho đề xuất gợi ý cần người dùng duyệt. Phiên này cập nhật [trạng thái](../STATUS.md) và nhật ký, không sửa pipeline hoặc dữ liệu người dùng.
