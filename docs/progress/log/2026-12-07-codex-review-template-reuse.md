# 2026-12-07 — codex — Từ review mẫu mới đến lần dùng lại template

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent** codex, nhánh `deploy`, mã đang có trong thư mục làm việc.
- **Giai đoạn ROADMAP** 2b, vòng học từ review.
- **Yêu cầu** Xác minh cách hệ thống xử lý mẫu mới, học khi người dùng xác nhận hoặc sửa và dùng kết quả học cho ảnh kế tiếp.

## Đã làm và phát hiện

Đối chiếu [chọn profile](../../../src/specsnap/pipeline/run.py), [API review](../../../src/specsnap/api/routes/extractions.py) và [bộ học](../../../src/specsnap/learning/service.py). Ảnh mới đi qua bước nhận dạng. Với loại lạ và cổng mở, Sonnet đề xuất IN/OUT. Khi người dùng gửi review hợp lệ, API ghi review và gọi bộ học trong cùng giao dịch. Với loại chưa có template, bộ học tìm hai ô ứng với số đã xác nhận và sinh quy tắc. Nếu một template hiện có đã trích đúng, mẫu có thể gắn vào đó. Mẫu mơ hồ cần chọn ô, mẫu thiếu số OCR có thể chỉ lưu được kết quả của ảnh hiện tại. Khi có dữ liệu đọc mọi dòng và template đích, hệ thống còn có thể học ánh xạ tên dòng phía Vision.

Worker kiểm tra thay đổi của kho template mỗi job. Ảnh tiếp theo có thể dùng quy tắc vừa lưu ngay khi nhận dạng khớp. Khi hệ thống xử lý lại ảnh đã review, phiên bản kết quả mới có thể yêu cầu xác nhận thêm một lần. [Hợp đồng review](../../API.md)

## Kiểm chứng

`python -m pytest -q tests/test_learning_api.py tests/test_disambiguation.py tests/test_shared_labels.py tests/test_template_store.py` đạt 31 test. Các ca này dùng dữ liệu kiểm thử cục bộ. Số đo lượt đầu trên ảnh Bill thật nằm trong [nhật ký replay](2026-12-07-codex-shared-label-replay.md).

## Tài liệu đã cập nhật và bàn giao

Cập nhật [STATUS](../STATUS.md). Khi đối chiếu một lượt sửa cụ thể, xem `learning.outcome`, `template_id`, `template_version` nếu có và `learning.reprocessed` trong phản hồi review.
