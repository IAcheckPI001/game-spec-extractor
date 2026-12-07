# 2026-12-04 — claude — Spike "Vision đọc trước, OCR kiểm chứng"

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit (sau `edc3a1e`)
- **Giai đoạn ROADMAP**: Giai đoạn 2b / đánh giá lại hướng lõi trích xuất
- **Yêu cầu**: Sau khi đánh giá kế hoạch (đề xuất giữ khung dịch vụ, xây lại lõi trích xuất theo hướng Vision LLM đọc trước, OCR kiểm chứng, template nhớ theo tên dòng), chủ dự án yêu cầu chạy spike trên 102 ảnh đã review để đo.

## Đã làm
- `eval/spike/vision_first.py`:
  - `--fetch`: gọi Vision (`claude-sonnet-5-5`) một lần / ảnh. Vision trả mọi số trên màn hình kèm tên dòng/cột, và đoán thẳng IN/OUT. Kết quả cache ở `datasets/spike/vision_first/` (gitignore).
  - Phân tích, không gọi mạng: phát lại theo thứ tự upload. Template = tập tên dòng, so bằng Jaccard mềm. Từ đáp án, học (tên dòng, cột, thứ tự trùng tên) + đơn vị/làm tròn và thu hẹp qua nhiều mẫu.
  - "Đủ điều kiện tự duyệt" khi: template có ≥ N mẫu, chọn được đúng một dòng, ra đúng một giá trị, và OCR (`text_lines` đã lưu) có cùng chuỗi chữ số cho cả IN và OUT.
- Chi phí: 102 lượt gọi; token vào 78.7k, ra 51.5k (khoảng 770 / 505 mỗi ảnh); khoảng 1–2 phút với 6 luồng.

## Số liệu (102 ảnh)

| Chỉ số | Kết quả |
|---|---|
| Vision có dòng ra đúng đáp án | IN 92, OUT 94, cả hai **90** (OCR hiện tại: 85 ảnh đọc ra cả hai) |
| … và OCR có cùng chuỗi chữ số | IN 77, OUT 84 |
| Vision đoán thẳng IN/OUT | đúng giá trị 23; **đúng chữ số 67** (sai đơn vị/làm tròn, ví dụ `1914500`, `5220.00`) |
| Phát lại theo nghĩa: đúng cả hai | 36 (pipeline hiện tại trên replay: 46) |
| **Đủ điều kiện tự duyệt** | **28, sai 0** (≥ 2 mẫu: 25/0; ≥ 3 mẫu: 22/0) |
| Template sinh ra | 37 |

- Lý do phải review:
  - màn hình chưa biết 35;
  - dòng mơ hồ 19;
  - OCR không xác nhận 14;
  - đơn vị chưa rõ 4;
  - thiếu dòng 2.
- Đúng theo nhóm 20 ảnh: 5, 9, 13, 6, 3, 0.

## Phát hiện
- **Đọc chữ số**: Vision tốt hơn OCR một chút (90 so với 85 ảnh), không vượt trội. Đoán thẳng IN/OUT không dùng được: chỉ 23 đúng giá trị, cần lớp chuẩn hóa học từ review.
- **Đường tự duyệt an toàn** là thứ mới. Pipeline hiện tại chưa có ảnh nào tự duyệt được, còn có 11 ca template trả sai mà không báo. Hướng mới cho 28 ảnh tự duyệt, không sai ca nào.
  - Chưa chứng minh được 99.5%: 0/28 sai chỉ cho cận trên 95% khoảng 10%. Muốn chứng minh 99.5% cần khoảng 600 ca tự duyệt không sai.
  - Bộ test có nhiều ảnh trùng máy (cùng đáp án), nên con số 28 bị thổi lên phần nào.
- **Màn hình chưa biết (35)** chủ yếu do:
  - đợt ảnh cuối bị cắt mất nhãn dòng (nhóm 81–98, tập tên dòng rỗng hoặc chỉ còn mẩu chữ);
  - màn hình chữ Trung, Vision ghi tên dòng là `(unclear)`;
  - loại màn hình lần đầu gặp.
  Nhớ theo tên dòng không cứu được ảnh bị cắt mất nhãn. Ảnh kiểu đó vẫn cần nhớ vị trí, giống cách hiện tại.
- **Có hai số khác nhau mà cùng sai** đều bị chặn đúng. Ví dụ Meters `723CYX`: Vision đọc `8820`, OCR đọc `6,520`, đáp án `6920` → hai nguồn không khớp → review.
- **OCR không xác nhận (14)**: chủ yếu màn hình LCD chấm (`TERMINAL AUDIT`), nơi OCR không đọc ra số nào. Ràng buộc "LLM không là nguồn duy nhất" chặn các ảnh này. Đúng như thiết kế, nhưng đây là trần coverage.

## Kết luận đề xuất
- Không thay hẳn lõi OCR bằng Vision: độ đúng tổng thể thấp hơn (36 so với 46), và thất bại hẳn ở ảnh bị cắt mất nhãn.
- **Nên làm lai**:
  - giữ pipeline hiện tại (rule theo vị trí, đã có vòng học);
  - thêm Vision làm nguồn thứ hai độc lập;
  - học lớp chuẩn hóa (đơn vị/làm tròn) cho Vision từ review;
  - chỉ `accepted` khi template OCR và Vision (theo tên dòng đã học) ra **cùng chữ số và cùng giá trị**, template ở trạng thái `auto`.
  Đây chính là bước "chấm tin cậy" còn thiếu. Spike cho thấy điều kiện "hai nguồn khớp" có precision cao.
- Bước tiếp theo đo được ngay, không gọi thêm Vision: trên replay, đếm số ảnh có template OCR khớp với dự đoán Vision theo nghĩa, và precision của nhóm đó.

## Đo tiếp: đồng thuận OCR template + Vision (cùng ngày)
- Ghép kết quả từng ảnh của `eval/replay.py --json` (code ADR-018, OCR template) với dự đoán Vision của spike (`--export`). Script ghép tạm ở scratchpad.
- Các luật:
  - **A**: OCR template (seed/learned) = Vision theo tên dòng đã học, cả IN và OUT.
  - **B**: OCR template = Vision đoán thẳng, quy về cùng giá trị theo một cách đơn vị/làm tròn. Không cần học gì cho Vision.
  - **Spike**: Vision theo tên dòng + token OCR cùng chữ số.

| Luật tự duyệt | Số ảnh | Sai |
|---|---|---|
| A | 19 | 0 |
| B | 26 | 0 |
| B chặt (dollar, giữ/cắt phần lẻ) | 14 | 0 |
| Spike | 28 | 0 |
| **A hoặc B hoặc Spike** | **36** | **0** |
| (đối chứng) Vision theo tên dòng, không có token OCR | 14 | **6** |

- Cả 8 ca template OCR trả số sai (cả hai có số) đều không đạt đồng thuận, tức đều bị chặn. Trong 41 ảnh template OCR đúng, 27 ảnh đạt A/B.
- Đối chứng cho thấy nguồn OCR độc lập là thứ loại lỗi: chỉ dùng Vision theo tên dòng thì sai 6/14.
- Giới hạn:
  - 0/36 sai chỉ cho cận trên 95% khoảng 8%;
  - nhiều ảnh trùng máy;
  - ngưỡng chưa gắn với trạng thái `auto` (replay không xuất);
  - Vision chỉ đọc một lần / ảnh.
- **Đề xuất ADR chấm tin cậy v1**: `accepted` khi template `auto` **và** (A hoặc B hoặc Spike); còn lại `needs_review`. Ở ngưỡng này, replay ra khoảng 35% ảnh tự duyệt, không sai. Muốn đủ bằng chứng cho 99.5% thì chạy bóng (shadow) trên ảnh thật đến khoảng 600 ca đạt đồng thuận mà không sai.

## Kiểm chứng
- `ruff check` / `ruff format` sạch cho script spike. Không đổi code sản phẩm, không chạy pytest.

## Tài liệu đã cập nhật
- [x] STATUS.md  - [ ] ROADMAP.md  - [ ] CHANGELOG.md  - [ ] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [ ] API/PIPELINE/LABELS

## Việc tiếp theo / bàn giao
- Đã đo "hai nguồn khớp": 36/102 ảnh, sai 0. Tiếp: viết ADR chấm tin cậy v1 + cài đặt (Vision chạy mọi ảnh, học lớp tên dòng/đơn vị cho Vision, `accepted` khi đồng thuận + `auto`), bật chế độ bóng để tích lũy bằng chứng.
- Vẫn chờ: quy tắc làm tròn (lệch ADR-007), số loại màn hình / sản lượng thực tế từ khách.
