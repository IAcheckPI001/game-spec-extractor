# 2026-12-07 — claude — Đánh giá luồng thật trên 39 ảnh khách ngày 07/12

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ `7a3fd00` (không sửa code; working tree còn thay đổi chưa commit của codex: ADR-021/022/023, migration 0004)
- **Giai đoạn ROADMAP**: Giai đoạn 2/2b
- **Yêu cầu**: Người dùng gom ảnh khách mới nhất vào `img/**`. Yêu cầu chạy luồng thật: upload, rồi xác nhận/sửa IN/OUT trên `/ui` theo đáp án. Sau đó đánh giá:
  - OCR trích xuất ra sao;
  - Vision LLM trích xuất ra sao;
  - các ca sai được xử lý thế nào khi sửa;
  - ảnh tương tự upload sau có cải thiện không.

## Đã làm

- **Chuẩn bị DB đánh giá riêng**:
  - Chép `data/backups/specsnap-before-0004-20261207-095519-710207.db` sang `data/eval-20261207/specsnap.db`, rồi `alembic upgrade head` lên 0004.
  - `data/specsnap.db` (DB dev) **không bị đụng tới**.
  - Bản sao này đã chứa sẵn template học từ các phiên trước, kể cả review của 9 ảnh mà khách đã nhập sáng nay. Vì vậy số liệu dưới đây phản ánh hệ thống **ở trạng thái đã học trước 09:55**.
- **Server đánh giá**: chạy cổng 8077 với cấu hình:
  - `SPECSNAP_MATCH_SELECT=true`, `SPECSNAP_CONFIDENCE_SHADOW=true`, janitor tắt, `worker_concurrency=1`;
  - Vision bật theo `.env` (Sonnet, `allow_external_llm=true`).
  - Cấu hình khởi chạy nằm ở `.claude/launch.json` (`specsnap-eval`).
- **Đáp án 39 ảnh**:
  - 9 ảnh: lấy từ review trong DB dev, khớp theo SHA-256.
  - 30 ảnh: claude đọc IN/OUT trên ảnh, người dùng duyệt. Người dùng sửa 2 ảnh `animal_sea_dragon` (5475: 299017/226722; 5574: 301898/228717).
  - Bảng làm tròn của đáp án: bỏ phần lẻ (VD keno 4884.10 → 4884, Meters 22116.75 → 22116).
- **Luồng từng ảnh** (theo thứ tự số ảnh, 4–17 giây/ảnh):
  1. Upload qua `POST /v1/extractions` (cùng endpoint `/ui` dùng). Browser pane không chọn được file cục bộ nên không upload qua giao diện.
  2. Mở `/ui`, nhập IN/OUT, nhấn Enter để Xác nhận. UI gửi `confirmed:true` nếu khớp số máy đọc, còn lại gửi `values`.
  3. Đọc ghi chú kết quả học trên UI.
  4. Chỉ upload ảnh kế tiếp sau đó, để ảnh sau hưởng lợi từ việc học của ảnh trước.
- **Phân tích**: các script trong scratchpad của phiên (không commit) đọc JSON lần đầu của từng job, cùng các bảng `extraction_results.vision/shadow`, `reviews.learning_outcome`, `template_versions`, `template_samples` của DB eval.

## Kết quả

### Tổng quan lần đầu (trước khi review)

| Chỉ số | Kết quả |
|---|---|
| Đúng cả IN và OUT | **19/39** (49%) |
| IN đúng | 26/39 |
| OUT đúng | 22/39 |
| Tự duyệt giả lập (`would_accept`) | 4/39, sai 0 (5445, 5448, 5457, 5543) |
| Sau review + xử lý lại (revision 2) | 8 job xử lý lại, **8/8 đúng** → đúng cả hai: 19 → **23/39** |

### Theo đường đi

| Đường | Số ảnh | Đúng cả hai | Ghi chú |
|---|---|---|---|
| Template OCR (seed/học) | 19 | 14 | Sai: firelink 5461 (template học trả $0.00, `structure_mismatch`); lol 5471/5554/5556/5557 IN `field_not_found` (5556 còn OCR đọc 102531 thành 192531 → OUT 1925) |
| `shared_labels` (ADR-021) | 2 | 2 | tycoon 5447, 5546 |
| Vision tổng quát (matcher không chọn được) | 18 | 3 | Chỉ baccarat 5449, 5548 và guanyu 5547 đúng |

### Theo nhóm máy

| Nhóm | Ảnh | Đúng lần đầu | Vấn đề chính |
|---|---|---|---|
| the_dog_1 | 2 | 2 | — (`red_numeric`) |
| monkey_king | 1 | 1 | — (`red_table`, A/B/S, tự duyệt giả lập) |
| guanyu | 2 | 2 | 5547 (bản phân giải cao) không khớp `red_table` (0.65 < ngưỡng), nhưng Vision + OCR chứng thực đúng |
| animal_sea_dragon | 2 | 2 | Template học đúng; Vision chọn sai ngữ nghĩa (总押分/总得分 thay vì 投币/下分) |
| tycoon | 2 | 2 | Qua `shared_labels` |
| casnio_game | 4 | 3 | 5562 không khớp `meters` (0.69); Vision đúng số nhưng OUT giữ `21045.21` (`rounding_unknown`) |
| baccarat | 2 | 2 | Qua Vision tổng quát |
| monster_awaken | 2 | 1 | 5544 matcher mơ hồ → Vision trả số cent (1914500/1035600) |
| lol | 13 | 4 | IN `field_not_found` ×4; matcher mơ hồ → Vision trả số cent / chọn dòng TOTAL DROP BOX ×5 |
| keno | 5 | 0 | OCR không đọc font điểm ảnh; matcher không nhận ra; Vision IN đúng 4/5, OUT đúng số nhưng còn phần lẻ 3/5, sai 2/5 |
| firelink | 5 | 0 | Template học trả $0.00; 4 ảnh matcher mơ hồ → Vision không trả in/out_guess |

### OCR

- Khi matcher chọn đúng template, OCR đúng cả hai 14/19 ảnh.
- Lỗi OCR thật sự chỉ thấy ở lol 5556 (đọc 102531 thành 192531).
- Các lỗi còn lại do định vị: lol thiếu IN, firelink chọn sai ô.

### Matcher

- 18/39 ảnh rơi về Vision tổng quát dù **đã có template cho loại đó**:
  - lol ×5, firelink ×4, keno ×5, monster, guanyu, baccarat, casino.
- Lý do: `ambiguous`, vì top-1 và top-2 cách nhau < biên. Ví dụ firelink 0.90 vs 0.82, lol 0.79 vs 0.73. Hoặc `below_threshold` khi ảnh độ phân giải cao (55xx) so với template học từ ảnh nhỏ (54xx).
- Đây là nguyên nhân lớn nhất làm hụt kết quả lần đầu.

### Vision LLM

Vision chạy trên cả 39 ảnh: tạo đề xuất khi rơi về tổng quát, chạy bóng khi đã có template. Kết quả `in_guess`/`out_guess` so với đáp án:

| Trường | Đúng | Đúng số, cần làm tròn | Thiếu ×100 (đọc số cent) | Sai | null |
|---|---|---|---|---|---|
| IN | 22 | 0 | 7 | 3 | 7 |
| OUT | 7 | 7 | 14 | 4 | 7 |

- **Cent ×100**: lol (12 OUT, 5 IN) và monster. Vision trả số thô không dấu thập phân. Vision tổng quát không biết thang đo, còn template thì biết.
- **Sai ngữ nghĩa**: sea_dragon ×2 chọn cặp tổng điểm; lol 5560 chọn TOTAL DROP BOX; keno 5473 đọc 15125 (thật 15225) nhưng tự đánh `legible=false`.
- **null**:
  - firelink ×5: Vision đọc đủ các ô tiền nhưng không đọc được tên dòng, nên không đoán IN/OUT.
  - the_dog ×2: màn hình không có nhãn chữ.
- Không có ca nào Vision là nguồn duy nhất cho một kết quả được duyệt (ADR-019 giữ đúng).

### Chấm tin cậy chạy bóng (ADR-019)

- `would_accept` 4/39, **sai 0**.
- Meters 5561/5563 đồng thuận A/B/S và đúng, nhưng không đủ điều kiện vì template `meters` đang `learning`.
- Độ phủ còn thấp (10%).

### Review và học

| learning_outcome | Số | Gồm |
|---|---|---|
| reinforced | 14 | xác nhận đúng trên template có sẵn |
| learned | 3 | 5447, 5546 (tycoon, `merged_into_similar`), 5547 (guanyu → `tpl_…6QX` v2) |
| linked | 5 | 5548 baccarat; 5552, 5555, 5560 → seed `lol`; 5562 → seed `meters` |
| ambiguous | 11 | firelink ×5, lol ×5 (5471, 5554, 5556, 5557, 5573), monster 5544 |
| unlocalized | 6 | keno ×5, baccarat 5449 |

- **Trong 20 ca phải sửa**:
  - 4 ca (`linked`) học được. Cả 4 được xử lý lại và ra đúng.
  - **16 ca không học được gì** (11 `ambiguous`, 5 `unlocalized`), nên sai lầm sẽ lặp lại.
- **Không có template mới.** 3 template có phiên bản mới (tycoon ×2, guanyu). 39 `template_samples`: 22 `confirmed`, 11 `ambiguous` (5 gắn template: `lol` ×4, firelink ×1; 6 không gắn), 6 `unlocalized`.

### Ảnh tương tự upload sau có cải thiện không?

**Có, nhưng hẹp và không ổn định.**

- **Có cải thiện**:
  - Mọi ca `linked`/`learned` đều tự sửa đúng chính ảnh đó khi xử lý lại.
  - Sau 5562 (`linked` → meters), 5563 khớp `meters` trực tiếp và đúng. Tuy nhiên 5561 đã khớp `meters` từ trước đó, nên không chắc do việc học.
- **Không cải thiện**:
  - lol: sau khi link 5552, các ảnh 5555, 5560, 5573 vẫn bị matcher mơ hồ và rơi về Vision.
  - keno ×5 và firelink ×5: sai suốt từ đầu đến cuối, review không sinh ra học.
  - Cặp ảnh cùng máy (54xx ảnh nhỏ / 55xx ảnh lớn, cùng số đếm): template học từ ảnh nhỏ không chuyển sang được ảnh lớn ở guanyu, baccarat, monster, keno.

## Quyết định / phát hiện

- **Nút thắt số 1 là matcher, không phải OCR.**
  - Gợi ý: khi top-2 mơ hồ, chạy trích với cả hai template rồi chọn bên qua kiểm tra cấu trúc. Nếu top-2 cùng nhãn seed (VD đều `lol`), dùng chuẩn hóa của nhãn đó cho Vision.
- **firelink (Accounting)**: số tiền IN xuất hiện 2 lần trên màn ($2,550.00 ở hai ô), nên định vị ngược luôn `ambiguous`. Template học v3 (`tpl_…RKK`) đang chọn cột $0.00. Cần xem lại theo [log codex Accounting](2026-12-07-codex-accounting-review-audit.md): giữ nhiều vị trí đồng thuận qua nhiều ảnh.
- **lol IN `field_not_found`** 4/12 ảnh lol qua OCR, review `ambiguous`. Vision đọc được IN ở cả 12 ảnh. Cần làm `row_anchor` lol chịu lỗi tốt hơn.
- **keno**: OCR không đọc được, nên `unlocalized` vĩnh viễn với kiến trúc hiện tại. Vision đọc đúng 4/5 IN. Quy tắc phần lẻ vẫn chờ Q-001. Đáp án keno trong đợt này do claude đọc và bỏ phần lẻ, **chưa phải xác nhận của khách**.
- Không có quyết định kiến trúc mới, nên không thêm ADR.

## Kiểm chứng

- 39/39 job `completed`, 39/39 review ghi vào DB eval (19 `confirm`, 20 `correct`). UI hiện "Đã duyệt" cho từng ảnh.
- Không chạy lại pytest, vì không sửa code.
- **Chưa kiểm chứng**:
  - Đáp án của 30 ảnh là do claude đọc (người dùng duyệt), chưa đối chiếu với file gốc của khách.
  - Chưa đo lại lần hai: upload lại cùng 39 ảnh sau khi học để tách rõ "cải thiện nhờ học".

## Phần 2 — Phân tích chất lượng ảnh và cài Mức 0 (ADR-024)

### Chất lượng ảnh
- Độ nét (Laplacian) 212–4102, lóa ≤ 0.12, độ tin cậy OCR trung vị ≥ 0.86 ở 38/39 ảnh. Chất lượng kỹ thuật không phải nguyên nhân chính.
- Ảnh 480×640 đúng 9/13, ảnh 1200×1600 chỉ đúng 10/26.
- Cùng cảnh nhưng khác độ phân giải đã làm đổi kết quả matcher (guanyu 0.97 → 0.65). Nguyên nhân: OCR chạy trên ảnh gốc, không thu về kích thước chuẩn, và dấu vân tay phụ thuộc số dòng chữ.
- firelink: khung hình cắt mất cột tên dòng. keno: OCR đọc được nhãn nhưng không đọc được số nào.

### Mức 0
- `vision_rows.predict` giờ giữ giá trị mà mọi dòng đã nhớ cùng cho ra sau quy đổi. Thêm `predict_any`, dò trong bộ nhớ của mọi template.
- `run.apply_row_memory` chạy ở nhánh Vision tổng quát. Pipeline luôn đọc mọi dòng ở nhánh này (cả khi tắt chạy bóng) và lưu vào `out.vision` để review dạy được bộ nhớ.
- Hằng `run.ROW_MEMORY` cho phép replay tắt Mức 0 bằng `--set run.ROW_MEMORY=0`.
- `eval/replay.py` áp Mức 0 khi có `--vision-cache`.
- Test mới: `tests/test_row_memory.py` (5 test).

### Kiểm chứng
- ruff, ruff format, mypy sạch; pytest 157 passed.
- Dùng code mới trên các dòng Vision thật của 18 ảnh rơi về Vision, với bộ nhớ lấy từ DB trước đợt chạy: đúng cả hai 3/18 → **9/18**, trường Mức 0 sai 0.
  - Sửa được lol 5552, 5555, 5560, 5573, monster 5544, casino 5562.
- Replay `data/eval-20261207/specsnap.db` với vision cache 88 job (192 ảnh), Mức 0 bật so với tắt:
  - Đúng cả hai 79 → 84 (44%); thêm 6 trường đúng, 0 trường xấu đi; riêng 39 ảnh 22 → 24.
  - Chạy bóng: agree 24, would_accept 15, sai 0.
- Replay dựng template lại từ đầu nên matcher chọn khác server thật: nhiều ảnh lol khớp seed `lol` ngay. Vì vậy mức tăng trong replay nhỏ hơn.
- **Chưa kiểm chứng**: chưa upload lại trên server thật; chưa đo chi phí thêm lần đọc mọi dòng khi tắt chạy bóng.

## Tài liệu đã cập nhật

- [x] STATUS.md
- [ ] ROADMAP.md
- [x] CHANGELOG.md
- [x] DECISIONS.md (ADR-024)
- [ ] OPEN_QUESTIONS.md
- [x] API.md
- [x] PIPELINE.md
- [ ] ARCHITECTURE, LABELS

## Việc tiếp theo / bàn giao

1. Matcher mơ hồ:
   - Thử trích theo cả top-2 rồi chọn theo kiểm tra cấu trúc.
   - Đo bằng `eval/replay.py` trên 39 ảnh này: DB eval `data/eval-20261207/specsnap.db` có đủ review.
2. Vision tổng quát: áp dụng thang đo/làm tròn của nhãn khi các ứng viên matcher cùng nhãn (lol, monster).
3. firelink: xử lý số trùng trong định vị ngược; tắt hoặc sửa `tpl_01M8ZKD6Q5FBNG9SP051QA3RKK` v3.
4. lol: anchor IN chịu lỗi OCR.
5. Xin khách xác nhận đáp án keno/Meters (phần lẻ) — Q-001, Q-010.
6. `img/` chứa ảnh khách, **không commit**. Thư mục này **chưa có trong `.gitignore`**: cần thêm vào hoặc chuyển ảnh sang `datasets/`. DB eval nằm trong `data/` (đã bị ignore).
