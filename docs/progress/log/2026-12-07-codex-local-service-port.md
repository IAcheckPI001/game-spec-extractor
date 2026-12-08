# Chuyển cổng SpecSnap local

Cập nhật lần cuối ngày 2026-12-07 bởi Codex trên nhánh `deploy`.

Người dùng cần giải phóng cổng 8000. Đã khởi chạy Uvicorn tại `127.0.0.1:8001` và cập nhật lệnh cùng các URL trong README.

Đã kiểm tra tiêu đề giao diện SpecSnap tại `/ui` và phản hồi `ok` tại `/healthz`. SQLite có 218 job hoàn tất. Sau khi kiểm tra lại hàng chờ, đã dừng tiến trình SpecSnap cũ. Kiểm tra TCP xác nhận cổng 8000 trống và 8001 đang lắng nghe.
