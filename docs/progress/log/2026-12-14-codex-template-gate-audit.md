# 2026-12-14 — Codex — Kiểm duyệt chất lượng ảnh và vòng đời template OCR

> Cập nhật lần cuối: 2026-12-14 bởi Codex

- **Agent**: codex
- **Nhánh / commit**: `deploy` @ `74e531a`, gồm phần thay đổi chưa commit của ADR-035 và quality gate.
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: kiểm tra từ upload đến review, đặc biệt 10/10 lần OCR đúng liên tiếp trên các SHA khác nhau, tự duyệt, lấy mẫu và học lại 3/3.

**Kết luận.** Nhánh thông thường hoạt động, nhưng trạng thái `auto` chưa bảo đảm đủ 10 lần OCR độc lập đúng liên tiếp. Có thể lên sớm, giữ `auto` sau khi người dùng sửa sai hoặc quay lại `auto` bằng kết quả cũ. Khuyến nghị hoãn triển khai tự duyệt với dữ liệu hiện tại.

## Đã làm

Đối chiếu [ADR-035](../../DECISIONS.md#adr-035--hai-pha-theo-template-learning-có-vision-auto-chỉ-ocr-và-tự-duyệt), [API](../../API.md) và [pipeline](../../PIPELINE.md) với code. Chạy API và worker trên SQLite tạm, ghi số lần gọi Vision bằng bộ đọc giả lập. Dùng RapidOCR thật cho ca đối chứng 11 ảnh tổng hợp. Mở DB dev chỉ đọc. Không thay đổi code sản phẩm, cấu hình, ngưỡng hay trạng thái template.

## Quyết định / phát hiện

### Các bước đã kiểm tra

| Bước | Kết quả quan sát |
|---|---|
| Kiểm chất lượng trước OCR | Ảnh xám đều, trắng toàn ảnh và chói 70% lần lượt trả `too_blurry`, cả hai mã và `too_much_glare`. Cả ba đều `completed` + `rejected`, `confirmation_required=false`, lý do xác nhận và `result` đều null, `review.status=not_required`. Hai trường vẫn `needs_review` và trống như ví dụ. Không gọi OCR hoặc Vision. |
| Nhận dạng | Với ảnh không nhãn cần `SPECSNAP_MATCH_SELECT=true`. File `.env` local bật cờ này. Template OCR chưa có bản ghi được xử lý như `learning`. Màn hình lạ và template chỉ dùng Vision đi đường khác, luôn cần người xem. |
| Học trên template OCR | RapidOCR thật đọc đúng 11 cặp IN/OUT của 11 PNG khác SHA với nhãn `meters`. Vision giả trả số khác. Ảnh 1–10 đều giữ số OCR, gọi Vision mỗi ảnh một lần và chờ review. Xác nhận ảnh 10 đưa template lên `auto`. Ảnh 11 được `accepted`, `result.source=auto`, tổng số lượt Vision vẫn là 10 khi tắt shadow và audit. |
| Chống đếm trùng | Trong nhánh củng cố, review lại chính job và upload lại cùng SHA sau mẫu tốt đều trả `duplicate_image`, không cộng lượt. 10 lần xác nhận đề xuất Vision trên seed chỉ-Vision đều ghi `confirm_vision`, không lên `auto`. Xem giới hạn bên dưới. |
| Tự duyệt và lấy mẫu | [Cổng template](../../../src/specsnap/pipeline/run.py#L599) yêu cầu khớp trực tiếp, hai ô khác nhau, đủ số và không có cờ tại lúc kiểm tra. Thiếu OUT hoặc có `rounding_unknown` đều trả `needs_review/low_confidence`. Chỉ ảnh đủ điều kiện mới được rút mẫu, mặc định 5% trong worker. Ép lấy mẫu cho kết quả `audit_sample`, gọi Vision và yêu cầu xác nhận. |
| Học lại | Khi sửa được quy tắc làm tròn, template chuyển `relearning`, mỗi ảnh mới có Vision và lý do `learning`. Ba xác nhận đúng trên ba ảnh mới đưa template về `auto`. ADR-035 đã ghi ngưỡng 3/3. |

### Lỗi có thể dẫn tới tự duyệt sai

| Ưu tiên | Tình huống tái hiện và hậu quả | Vị trí và đề xuất |
|---|---|---|
| P1 | **Xác nhận Vision được tính là OCR khi tạo template.** Ảnh lạ có cả hai trường `vision_proposed`. Người dùng xác nhận, hệ thống định vị được số trong dòng OCR rồi tạo quy tắc. Lịch sử khởi tạo bằng `["confirm"]`. Chỉ thêm 9 dự đoán OCR đúng đã lên `auto` và tự duyệt ảnh tiếp. | [Phân loại review](../../../src/specsnap/learning/service.py#L738) chỉ gọi `_ocr_confirm` khi có sẵn template. [Tạo hoặc gộp quy tắc](../../../src/specsnap/learning/service.py#L873) dùng trực tiếp `what`. Giữ mẫu để học, chỉ cộng lượt khi chính quy tắc đang đánh giá đã dự đoán đúng cả hai số **trước** review. |
| P1 | **Sai nhưng không ngắt chuỗi, không hạ trạng thái.** 9 đúng → sửa số OCR không đọc được → 1 đúng vẫn lên `auto`. Khi học lại, 2 đúng → sửa tương tự → 1 đúng cũng lên. Sửa cả job `accepted` và `audit_sample` ra `unlocalized` vẫn giữ `auto`. Ảnh sau audit bị sửa vẫn tự duyệt, không gọi Vision. | [Các nhánh trả về sớm](../../../src/specsnap/learning/service.py#L766) gồm thiếu dòng, [không tìm thấy số hoặc mơ hồ](../../../src/specsnap/learning/service.py#L805) và [không suy ra được quy tắc](../../../src/specsnap/learning/service.py#L828). Ghi nhận lỗi và hạ template gốc một lần trước khi thử học. Khi thiếu bằng chứng, không thay quy tắc bằng số người dùng nhập. |
| P1 | **Review cũ đủ để vượt 3/3.** Ba job đã trích trước khi sửa làm tròn được xác nhận sau khi sửa. Template trở lại `auto` dù chưa chạy ảnh mới nào. Cùng OUT đã xác nhận là 4700.79, quy tắc mới tự duyệt 4701 trong ca giả lập. | [Nạp template theo ID](../../../src/specsnap/learning/service.py#L740) bỏ qua phiên bản của lần trích. [Xét ngưỡng](../../../src/specsnap/learning/service.py#L95) theo thứ tự review. Lưu dấu phiên bản và đợt học lúc dự đoán, kể cả lớp đè seed. Loại kết quả thuộc đợt trước khỏi chuỗi mới. |
| P1 | **Job chạy dở có thể tự duyệt sau khi hạ template.** Giữ worker tại bước OCR, sửa job khác để chuyển template sang `relearning`, rồi cho OCR chạy tiếp. Job vẫn hoàn tất `accepted`. | [Worker nạp kho](../../../src/specsnap/worker/runner.py#L153) trước OCR. [Lúc ghi kết quả](../../../src/specsnap/worker/runner.py#L199) chỉ kiểm tra lượt chạy job. Đối chiếu lại trạng thái và phiên bản trước khi lưu `accepted`. Nếu đã đổi, xử lý lại hoặc yêu cầu review. |
| P1 | **Dữ liệu cũ chưa theo 10/10.** Cả 31 template hoạt động trong DB dev còn lưu 5/5. 6 đang `auto`, trong đó 5 có quy tắc OCR, 1 là Keno chỉ-Vision. Hai template OCR tự học đang `auto` chỉ có 4 và 6 SHA phân biệt trong mẫu `confirmed`. | [Ngưỡng theo settings](../../../src/specsnap/learning/service.py#L87) ưu tiên số đã lưu. [PUT settings](../../../src/specsnap/api/routes/admin.py#L173) chỉ đổi k/n, vẫn giữ lịch sử và trạng thái. Rà lại bằng chứng từng template, hạ các trường hợp không đủ bằng chứng và bắt đầu đếm theo quy tắc mới khi triển khai. |

### Rủi ro còn lại và điểm lệch tài liệu

- **Nguồn số và SHA.** [Điều kiện đếm](../../../src/specsnap/learning/service.py#L113) kiểm tra có giá trị và vắng hai cờ `vision_proposed`, `pipeline_stub`. Không có bằng chứng dương về phiên bản đã dự đoán. `confirm_vision` không cộng vào k nhưng vẫn chiếm một vị trí trong n. Chống trùng chỉ xét mẫu `confirmed` hoặc `corrected` của cùng template. Đã tái hiện cùng SHA sau `unlocalized` vẫn được tính khi gửi lại và xác nhận. Cần phân biệt “trùng mẫu tốt” của ADR-035 với “trùng mọi SHA” trong yêu cầu. [Bộ nhớ chỉ-Vision](../../../src/specsnap/learning/service.py#L693) cũng có thể lưu `confirm` nhưng không tự chạy cổng OCR.
- **Cờ Vision.** Khi `SPECSNAP_CONFIDENCE_SHADOW=true`, [Vision bắt đầu trước OCR](../../../src/specsnap/pipeline/run.py#L691). Đã đo 1 lần gọi cho ảnh `accepted` không audit. Khi tắt, cùng nhánh gọi 0 lần. File `.env` local đặt false, `.env.example` đặt true. Chỉ khởi chạy sau khi biết nhánh nếu cần bảo đảm mọi ảnh `auto` ngoài audit đều chỉ OCR.
- **Cổng tối thiểu.** Giá trị `confidence` không tham gia điều kiện. Thử với 0.55 vẫn được duyệt. Khi gửi `label`, kết quả kiểm tra khớp nhãn chạy bóng có thể là false mà ảnh vẫn được duyệt. Đây là rủi ro của chính tiêu chí đã chọn. Cờ `screen_not_cropped` được [gắn sau cổng](../../../src/specsnap/pipeline/run.py#L763). Pipeline vẫn xử lý toàn ảnh. Cần kiểm chứng vùng màn hình, dòng gộp nhiều nhãn và dấu thập phân trên ảnh độc lập.
- **Chất lượng ảnh.** [Bộ đo](../../../src/specsnap/pipeline/screen.py#L43) dùng độ nét toàn ảnh và tỷ lệ pixel sáng, chưa đo góc chụp hay vùng IN/OUT riêng. `blur < 5` và `glare > 0.6` là so sánh nghiêm ngặt trên số chưa làm tròn. Thử 0.6 và 0.600025 cho hai quyết định khác nhau dù API hiển thị cùng 0.6. PNG 2000×1 hợp lệ gây lỗi OpenCV khi thu nhỏ cạnh ngắn về 0, kết thúc `failed`. Cần kiểm tra kích thước trước resize. Trong 267 kết quả cũ, blur thấp nhất 63.6, glare cao nhất 0.1768 nên chưa đo được tỷ lệ phát hiện ảnh xấu ngoài thực tế.
- **Hợp đồng trả về.** [API §8](../../API.md#L325) và [UI](../../../src/specsnap/ui/index.html#L168) ghi `glare`, code trả `too_much_glare`. Nhánh loại ảnh [dùng stub](../../../src/specsnap/pipeline/run.py#L664) đúng ví dụ nhưng thông báo “pipeline chưa được cài đặt” dễ gây nhầm. [API review](../../../src/specsnap/api/routes/extractions.py#L505) vẫn nhận `values` cho ảnh đã bị từ chối. Thử nghiệm cho `decision=rejected`, `review.status=done`, `result.source=human`. Cần phân biệt không bắt buộc review và cấm review.
- **Theo dõi trạng thái.** [Worker](../../../src/specsnap/worker/runner.py#L240) chỉ lưu ID lúc trích với nguồn `learned:`. Seed đã tự duyệt có thể trả `screen.template_id` và `template_status` null. [API admin](../../../src/specsnap/api/routes/admin.py#L135) vẫn dùng n thường khi `relearning`. Vừa sửa xong hiển thị 9/10 dù chuỗi mới thực tế là 0/3. [Hướng dẫn tích hợp](../../TICH_HOP_API.md#L167) vẫn nêu mặc định 5/5 và luôn duyệt tay. Cần hướng dẫn client đọc `result` khi `accepted` và `review.status=not_required`.

## Kiểm chứng

| Phép đo | Kết quả và giới hạn |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | 250 test repo đạt. [Test 10/10 hiện có](../../../tests/test_learning_api.py#L104) gán trực tiếp hai giá trị. |
| 13 kịch bản cục bộ trên API và worker | 12 ca kiểm tra hành vi với OCR mô phỏng và 1 ca dùng RapidOCR thật. Dùng Vision giả, không gửi ảnh ra ngoài. Cả 13 chạy xong và khớp mô tả ở trên, bao gồm các ca tái hiện lỗi. Script lưu cục bộ trong `data/phase_audit_1214/` ngoài Git. |
| `.venv/Scripts/python.exe -X utf8 eval/replay.py --db data/specsnap.db` | Lần đầu đúng cả cặp 149/267 job. 35 template tự học còn dùng đều ở `learning`. Replay không chạy `template_gate` và [dựng lại trường Vision chỉ với value](../../../eval/replay.py#L305), không đủ để xác minh đếm OCR. |
| Dùng `fields` đã lưu, job đầu tiên của mỗi SHA | Tái tạo được 124/126 đúng như ADR-035 khi bỏ các cờ chung và `reprocessed_after_learning`. **72/126 đã xử lý lại sau review**. Kết quả này có dùng chính đáp án để học, không đo độ chính xác của lần trích đầu tiên. |
| Chạy lại matcher, locator và `template_gate` trên dòng OCR đã lưu, kho template hiện tại, trước lấy mẫu | 213 SHA phân biệt. 61 khớp template OCR đang `auto`, 30 cần review và 31 qua cổng. **30/31 đúng cả cặp, 1 sai IN ở `red_table`** với confidence IN 0.905. Tính theo trường là 61/62 đúng. Nếu giả định mọi template OCR đều `auto`, 90/91 ảnh qua cổng đúng cả cặp. |

Phép đo trên DB dùng số cuối người dùng đã chốt, chọn job đầu theo thời gian cho mỗi SHA. Kho hiện tại đã học trên các ảnh này. Không suy rộng tỷ lệ trên sang ảnh mới hay dịch vụ đang chạy. Chưa kiểm tra Vision trả phí, bản deploy đang phục vụ, tải đồng thời quy mô lớn hoặc bộ ảnh góc nghiêng có đáp án.

## Tài liệu đã cập nhật

- [x] STATUS.md
- [x] ROADMAP.md
- [ ] CHANGELOG.md, DECISIONS.md, OPEN_QUESTIONS.md, ARCHITECTURE/API/PIPELINE/LABELS. Phiên này chỉ kiểm duyệt, không thay đổi hành vi hay chốt quy tắc mới.

## Việc tiếp theo / bàn giao

1. Chặn các đường tự duyệt sớm trong bảng P1. Đưa các tình huống trên vào test hồi quy với kỳ vọng an toàn. Cố định kết quả OCR trước review và tách riêng kết quả sau khi xử lý lại.
2. Kiểm tra lại lịch sử 5/5, các template đang `auto` và cờ shadow trên từng môi trường trước khi bật tự duyệt. Không chứng minh được chuỗi hợp lệ thì nên học lại từ đầu.
3. Đo trên ảnh chưa dùng để học, tách riêng theo SHA và phiên bản. Đánh giá 3/3 sau sửa riêng với 10/10 ban đầu, đối chiếu tỷ lệ sai và mẫu audit trước khi quyết định thay ngưỡng.
