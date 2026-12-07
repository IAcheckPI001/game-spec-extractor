# 2026-12-07 — codex — Tra lịch sử theo nhóm màn hình

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent và nhánh** codex, `deploy`, thay đổi trong thư mục làm việc.
- **Giai đoạn và yêu cầu** Giai đoạn 2b. Chọn nhóm màn hình trước khi lấy 120 ảnh đối chứng, kiểm tra lần trích đầu của A3 sau khi xác nhận A2.

## Đã làm

Mỗi lần review ghi khóa nhóm từ tập nhãn OCR đã chuẩn hóa. Bộ học truy vấn review cùng nhóm và tổ chức theo thứ tự upload giảm dần. Mỗi SHA-256 khác ảnh hiện tại chỉ được tính một lần sau khi đạt ngưỡng bố cục. Bộ học dừng khi đủ 120 ảnh hợp lệ. [Mã đối chiếu](../../../src/specsnap/learning/disambiguate.py) · [ADR-023](../../DECISIONS.md)

## Replay trước và sau

Dùng cùng bộ replay của dự án và DB tạm mới cho mỗi lần chạy. Tạo 124 bản ghi dòng OCR mô phỏng theo thứ tự A1, 121 ảnh B có số khác nhau, A2, A3. A1 có OUT 50 ở hai dòng. A2 có IN 110 ở hai dòng. A1 phân biệt được dòng IN, A2 phân biệt được dòng OUT. A3 có hai số mới. Dùng IN/OUT làm đáp án mỗi lượt, chấm lần trích đầu trước khi học đáp án của chính ảnh. [Test tái lập](../../../tests/test_review_evidence.py)

| Quan sát | Trước | Sau |
|---|---|---|
| Xác nhận A1 | `ambiguous` | `ambiguous` |
| Xác nhận A2 với IN 110, OUT 60 | `ambiguous` | `learned` |
| A3 ở lượt trích đầu | Cả hai trường trống | Template đã học trả IN 357, OUT 82 |

Chạy lại bằng `python -m pytest -q tests/test_review_evidence.py -k interleaved`. Replay kiểm tra chọn nhóm, học và đọc số trên dữ liệu OCR cố định. Sai số nhận dạng ký tự từ ảnh thật cần đo riêng. Nếu tập nhãn chữ khác nhau do OCR hụt hoặc đọc sai, hai ảnh có thể vào hai nhóm.

## Kiểm chứng và DB dev

- Bộ test đầy đủ đạt 152 test, gồm kiểm tra giới hạn theo SHA-256 độc lập mới nhất. Ruff lint/format và mypy đạt. Eval OCR cục bộ nhận dạng đúng loại 24/24 ảnh seed.
- Nâng bản sao DB từ 0003 lên 0004, kiểm tra khóa của từng review với tập nhãn lưu, hạ bản sao về 0003 rồi nâng lại thành công. Trong 153 kết quả người dùng đã duyệt, 118 đủ nhãn để lập chỉ mục, tạo thành 101 nhóm chữ.
- Đã sao lưu DB dev bằng SQLite backup, áp migration 0004 vào `data/specsnap.db` và kiểm tra `PRAGMA quick_check` trả `ok`. Bản sao trước thay đổi ở `data/backups/specsnap-before-0004-20261207-095519-710207.db`.

## Tài liệu và bước tiếp theo

Đã cập nhật [kiến trúc](../../ARCHITECTURE.md), [pipeline](../../PIPELINE.md), [quyết định](../../DECISIONS.md), [roadmap](../../ROADMAP.md), [trạng thái](../STATUS.md) và [changelog](../../../CHANGELOG.md). Việc tiếp theo là đo mức độ ổn định của tập nhãn trên các lần chụp thực tế của cùng loại màn hình.
