# 2026-12-07 — codex — Báo cáo kiến trúc luồng trích ảnh

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent và nhánh** codex, `deploy`, giai đoạn 2/2b.
- **Yêu cầu** Soạn báo cáo HTML trực quan về upload ảnh đã biết và ảnh lạ, vai trò OCR/Vision, review và dùng lại quy tắc.
- **Bàn giao** [Báo cáo HTML độc lập](../../reports/kien-truc-luong-trich-xuat.html) và liên kết trong [STATUS](../STATUS.md).
- **Đối chiếu** Dùng mã nguồn API, worker, pipeline và bộ học hiện hành, gồm ADR-024/025. Ca photo_5461 dùng số của lần upload lịch sử. Mức cải thiện Firelink là phép đo cả nhóm trong replay ADR-025.
- **Kiểm chứng** Chrome mở trực tiếp tệp HTML. Ở chiều rộng 390 và 1280 pixel, tài liệu không tràn ngang. Bốn liên kết mục lục trỏ đúng phần, các nguồn tương đối tồn tại trong dự án. In qua Chrome và kiểm tra PDF cho kết quả bốn trang A4. File HTML có thể gửi riêng và đọc ngoại tuyến.
