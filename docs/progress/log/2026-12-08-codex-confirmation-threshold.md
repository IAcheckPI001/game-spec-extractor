# Kiểm tra ngưỡng xác nhận và tự duyệt

Cập nhật lần cuối ngày 2026-12-08 bởi codex.

- **Nhánh và commit** `deploy` tại `2573d45`, giai đoạn 2b.
- **Yêu cầu** Xác minh số lần xác nhận để lên `auto`, cơ chế học và quyết định của worker.

## Kết quả

Template lấy ngưỡng từ `settings.k` và `settings.n`, mặc định 5/5. Khi củng cố template đang học, bộ học xét `n` kết quả gần nhất và yêu cầu đủ `n` lượt, trong đó có ít nhất `k` lượt `confirm`. Review một job nhiều lần có thể cộng nhiều lượt. Những mẫu thiếu ô OCR hoặc còn mơ hồ có thể được lưu mà không cập nhật bộ đếm. [Bộ học](../../../src/specsnap/learning/service.py) · [Review](../../../src/specsnap/api/routes/extractions.py)

Worker lưu quyết định từ pipeline. Nhánh trích thành công trả `needs_review`. ADR-019 chỉ ghi nhận `would_accept` khi chấm bóng, còn ảnh không đạt kiểm tra chất lượng có thể bị `rejected`. [Pipeline](../../../src/specsnap/pipeline/run.py)

## Kiểm chứng

Trên SQLite thử nghiệm, tạo template từ một lần sửa, rồi gọi API xác nhận **cùng một job** năm lần. Lượt thứ tư trả cửa sổ 5, xác nhận đúng 4, trạng thái `learning`. Lượt thứ năm trả cửa sổ 5, xác nhận đúng 5, trạng thái `auto`. Quyết định của job vẫn là `needs_review`.

Đã chạy sáu mô-đun pytest về API vòng học, chấm bóng, xử lý ô mơ hồ, làm tròn, đa ô và template chỉ-Vision. Kết quả **55 passed**. Phép kiểm trên bản code local dùng dữ liệu giả lập. Số đếm riêng của từng template trên goscan có thể tra với `GET /v1/admin/templates`, scope `admin`.

## Bàn giao

Đã cập nhật [STATUS](../STATUS.md). Hạng mục tích lũy bằng chứng chạy bóng và bật tự duyệt thật ở [ROADMAP](../../ROADMAP.md) vẫn đang mở. Khi đánh giá số ảnh độc lập, cần phân biệt job hoặc ảnh riêng với số lượt review mà bộ đếm hiện tại ghi nhận.
