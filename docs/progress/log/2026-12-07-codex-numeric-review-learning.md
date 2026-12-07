# 2026-12-07 — codex — Học từ một lần xác nhận IN/OUT

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent và nhánh** codex, `deploy` tại `7a3fd00`, thay đổi trong thư mục làm việc.
- **Giai đoạn ROADMAP** 2b, vòng học từ review.
- **Yêu cầu** Người dùng chỉ upload, kiểm tra, sửa nếu cần và xác nhận. Kiểm duyệt cách bộ học xử lý ô trùng số và đề xuất cách cải thiện trường hợp thiếu đáp án trong OCR.

## Đã triển khai

- UI gửi một review với `confirmed` hoặc `values`. Đáp án hợp lệ kết thúc việc review kể cả khi hệ thống chưa học được vị trí. Xử lý lại với template vừa học chỉ cập nhật kết quả máy khi tái tạo đúng cả hai giá trị đã duyệt. [UI](../../../src/specsnap/ui/index.html) · [API](../../API.md)
- Khi có nhiều ô hoặc nhiều đơn vị phù hợp, bộ học thử quy tắc định vị trên các tệp độc lập đã được người trong cùng tổ chức duyệt. Xét 120 kết quả gần nhất, bỏ bản trùng SHA-256, lọc theo tập chữ nhãn và độ tương đồng. Một giả thuyết chỉ bị loại khi có một lần đọc rõ trái đáp án. Cả hai quy tắc cần một ảnh quá khứ cùng ủng hộ. Khi các bộ đếm luôn bằng nhau, hệ thống có thể tiếp tục chờ qua nhiều ảnh. Mỗi lượt review mới chạy đối chiếu khi cần; chưa có tác vụ duyệt lại hàng loạt các job cũ. [Bộ đối chiếu](../../../src/specsnap/learning/disambiguate.py) · [ADR-022](../../DECISIONS.md)
- Việc gắn mẫu vào template có sẵn cũng kiểm tra các template đủ điều kiện có cùng chọn ô và đơn vị. Replay dùng SHA-256 và chỉ ghi đáp án sau dự đoán của mỗi ảnh. [Bộ học](../../../src/specsnap/learning/service.py) · [Replay](../../../eval/replay.py)

## Replay trước và sau

Đọc DB dev ở chế độ chỉ đọc. Cố định 153 job đã duyệt theo thứ tự upload, lấy đáp án cuối của từng job. Mỗi lần replay bắt đầu bằng DB học trống. Giữ nguyên OCR và câu trả lời Vision tổng quát đã lưu khi có thể tái sử dụng. Với lần đọc mọi dòng, ưu tiên dữ liệu trong DB rồi mới dùng cache ngoại tuyến theo job ID, tổng cộng 151/153 job có dữ liệu Vision. Trước và sau đều chỉ dùng hai số làm đáp án, kể cả các job từng ghi tọa độ. Dùng `python eval/replay.py --jsonl <snapshot> --vision-cache <cache> --json <details>` và đối chiếu theo job ID.

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Lần đầu đúng cả IN và OUT | 59/153 | 59/153 |
| Lần đầu đúng IN | 87/153 | 87/153 |
| Lần đầu đúng OUT | 63/153 | 63/153 |
| OUT đúng trên nhóm Bill | 10/22 | 10/22 |
| Kết quả học còn `ambiguous` | 56 | 56 |
| Kết quả học `unlocalized` | 20 | 20 |

Bản mới xử lý đúng một review cho mỗi job. Có 22 trường template trả sai cả khi cho phép khác cách làm tròn. 29 ảnh được hai nguồn đồng thuận trong chạy bóng, 9 ảnh đủ điều kiện tự duyệt giả lập. Cả hai nhóm đều có 0 lỗi quan sát được. Điểm cả cặp 71/153 trong [replay của ADR-021](2026-12-07-codex-shared-label-replay.md) có sử dụng vị trí ô từ lịch sử khi mô phỏng review. Hai phép đo có đầu vào khác nhau.

Chạy trực tiếp `photo_5546.jpg` với kho template dev chỉ đọc, OCR cục bộ và Vision tắt. Kết quả lần đầu là `shared_labels`, IN 4612 ở `Coin in`, OUT 4403 ở `ACO`, quyết định `needs_review`. Cặp nhãn đến từ các review Bill trước đó. Quy tắc này đã có từ ADR-021.

## Điểm nghẽn khi OCR hụt số

Trong DB dev thực tế, review cuối của 153 job có 20 `unlocalized` và 9 `ambiguous`. 19/20 job `unlocalized` chưa gắn template, chỉ 2/20 có bản đọc Vision theo dòng ngay trong DB. Trên một lượt upload lạ, lời đoán IN/OUT của Vision và bản đọc có tên từng dòng là hai đầu ra khác nhau. Bản đọc theo dòng chỉ chạy song song OCR khi bật chạy bóng và cổng Vision mở. Bộ nhớ tên dòng hiện phải có một template đích mới ghi được. [Luồng xử lý](../../../src/specsnap/pipeline/run.py) · [Điều kiện ghi bộ nhớ](../../../src/specsnap/learning/service.py)

### Phép thử ngoại tuyến cho bộ nhớ tên dòng tạm thời

1. Dùng dữ liệu Vision theo dòng đã lưu hoặc cache. Khi đã biết đáp án của chính ảnh, có thể tìm **cả hai** giá trị đúng trên các dòng có tên ở **14/20** ca lịch sử sau quy đổi đơn vị và làm tròn. Đây là kiểm tra khả năng tìm thấy đáp án.
2. Phát lại theo thứ tự upload. Nhóm các ảnh có cùng tiêu đề đọc được sau chuẩn hóa và cùng tập ít nhất hai cặp (nhãn, cột) có số đọc rõ. Giữ một lần xác nhận cho mỗi SHA-256 và loại chính tệp hiện tại khỏi bằng chứng. Với mỗi trường, lấy giao của các cách chọn dòng (nhãn, cột, thứ tự xuất hiện), đơn vị và làm tròn từng khớp đáp án ở các ảnh trước trong nhóm.
3. Trước khi xem đáp án của ảnh hiện tại, chỉ gợi ý nếu còn một khóa dòng cho từng trường, hai khóa khác nhau và mọi phép quy đổi còn hợp lệ đều cho cùng số trên dòng đang đọc. Trên 153 job, thử nghiệm gợi ý **22 cặp**, đúng **22**. Trong 20 job lịch sử từng `unlocalized`, gợi ý được **4 cặp**, đúng **4**. Đối chiếu cùng job ID, replay hiện hành đã đúng sẵn 2/4, thêm 2 ảnh có thể cải thiện. 16/20 ca còn lại chưa có gợi ý. Các ảnh có thể đến từ cùng máy.

## Đề xuất và tiêu chí kiểm chứng

Lưu bản đọc Vision có tên dòng khi luồng ảnh lạ được phép gọi Vision. Khi chưa có template OCR đích, lưu giả thuyết nhãn/cột/đơn vị theo nhóm màn hình của tổ chức. Khi ảnh mới đến, đọc số ngay tại dòng đã học trên chính ảnh đó. Trước tiên chạy bóng, đo số ảnh có thêm gợi ý đúng, sai và bỏ trống theo máy hoặc phiên chụp độc lập. Với trường hợp Vision đọc được và OCR ban đầu hụt, thử OCR cục bộ lại ở vùng nhãn/số tương ứng. Bằng chứng độc lập và kiểm tra hồi quy quyết định việc đưa quy tắc vào template OCR. Nếu cả hai nguồn đều hụt thì giữ đáp án đã duyệt cho chính ảnh và chờ bằng chứng từ ảnh khác. Bộ nhớ tạm và lượt OCR lại là đề xuất để triển khai tiếp.

## Kiểm chứng và tài liệu

- 150 test đạt. Có test API xuyên suốt từ hai lượt sửa mơ hồ đến lần trích đúng trên ảnh thứ ba với hai số mới. Các ca cùng tệp, khác tổ chức, luôn trùng số, mâu thuẫn ở trường còn lại và template cùng số khác ô cũng có test. [Test vòng học](../../../tests/test_review_evidence.py) · [Test gắn template](../../../tests/test_template_store.py)
- Ruff lint và format đạt, mypy strict đạt, JavaScript nhúng trong UI qua được `node --check`. `eval/run.py` chạy cục bộ nhận dạng đúng loại trên 24/24 ảnh trong bộ seed. Phép thử không gọi dịch vụ Vision bên ngoài. Chưa đo trên tập máy độc lập hoặc triển khai dịch vụ.
- Đã cập nhật [ADR](../../DECISIONS.md), [API](../../API.md), [kiến trúc](../../ARCHITECTURE.md), [pipeline](../../PIPELINE.md), [roadmap](../../ROADMAP.md), [trạng thái](../STATUS.md), [README](../../../README.md) và [changelog](../../../CHANGELOG.md).
