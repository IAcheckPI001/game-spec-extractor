# Câu hỏi còn mở

> Khi có câu trả lời: ghi câu trả lời + ngày, đổi trạng thái thành `Answered`, tạo/cập nhật ADR trong [DECISIONS.md](DECISIONS.md) và sửa tài liệu liên quan. Không xóa câu hỏi đã trả lời.

| ID | Câu hỏi | Ảnh hưởng | Trạng thái |
|---|---|---|---|
| Q-001 | **Keno — phần thập phân**: khi phần lẻ khác `.00` (VD `7089.75`), `value` trả `7089.75` giữ nguyên hay làm tròn `7090`? Mẫu `4684.10 → 4684` chưa phân biệt được. | `keno.yaml` `rounding` | **Open** — chặn kích hoạt `keno` |
| Q-002 | Nhãn bảng đỏ (ảnh mẫu đợt 1) và các nhãn khác: tên nhãn, IN/OUT là trường nào? Gửi theo [mẫu onboarding](templates/label-onboarding.md). | Danh mục nhãn | Open |
| Q-003 | Web khách hàng có gửi `machine_id` không? IN/OUT có phải bộ đếm lũy kế (chỉ tăng, trừ khi reset)? | Bật check lịch sử | Open |
| Q-004 | Chính sách lưu ảnh ([ADR-009](DECISIONS.md)) có chấp nhận không? Có cho dùng ảnh đã duyệt để cải thiện mô hình? Hay dùng `image_url` / `ephemeral`? | Retention, dataset | Open |
| Q-005 | Có được gửi ảnh sang dịch vụ AI bên ngoài (Anthropic/OpenAI) không? | Nguồn OCR B ([ADR-008](DECISIONS.md)) | Open |
| Q-006 | Sản lượng ảnh/ngày, thời gian phản hồi mong muốn? | Sizing worker, SLA | Open |
| Q-007 | Khi `needs_review`, ai duyệt — nhân viên phía khách (qua web của họ) hay đội vận hành SpecSnap? | Có cần UI review nội bộ | Open — theo [ADR-010](DECISIONS.md) người dùng web khách xác nhận/sửa số; còn cần khách chốt có chấp nhận quy trình này, và ai xem báo cáo lấy mẫu định kỳ |
| Q-008 | Kho template tự học có dùng chung giữa các org (khách) không, hay tách riêng từng org? | `screen_templates.org_id` | Open — mặc định ADR-010: dùng chung (chỉ chia sẻ quy tắc, không chia sẻ ảnh); hiện chỉ có một khách nên chưa gấp |
| Q-009 | Giá trị `n`, `k`, `audit_rate`, ngưỡng `match_accept` mặc định (đề xuất `n=k=5`, `audit_rate` 5–10%) có phù hợp rủi ro nghiệp vụ của khách không? | Mức tự động hóa vs. độ an toàn | Open — chỉnh theo số liệu thật sau pilot |
| Q-010 | Bảng "Bill" (`Coin in`/`ACO` hay `A`/`B`?) và bảng đỏ (`Insert Coin`/`Refund Credits`?): cặp IN/OUT đúng là gì? Quy tắc làm tròn cho các loại màn hình mới (Meters, bảng đỏ, slot audit)? | Template các loại mới | Open |

## Đã trả lời

| ID | Câu hỏi | Trả lời | Ngày | ADR |
|---|---|---|---|---|
| Q-A01 | Trích xuất những trường nào, có dùng công thức? | Chỉ IN/OUT, không công thức | 2026-12-02 | ADR-003 |
| Q-A02 | Keno lấy cột nào? | MASTER | 2026-12-02 | ADR-006 |
| Q-A03 | LoL OUT lấy dòng nào? | `TOTAL HANDPAYS` | 2026-12-02 | ADR-006 |
| Q-A04 | Quy tắc cắt phần lẻ áp dụng cho nhãn nào? | Chỉ LoL | 2026-12-02 | ADR-007 |
| Q-A05 | Có trích xuất QR / dữ liệu ngoài màn hình? | Không | 2026-12-02 | ADR-005 |
