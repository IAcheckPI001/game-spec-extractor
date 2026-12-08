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
- Commit 7539e84. Sau đó khởi động lại server eval và upload lại 18 ảnh Vision: đúng cả hai 9/18 (lần đầu 3/18), không gửi review.
- **Chưa kiểm chứng**: chưa đo chi phí thêm lần đọc mọi dòng khi tắt chạy bóng.

## Phần 3 — Luật cặp ô cho firelink (ADR-025)

### Chẩn đoán
- Màn Accounting là một cột khoảng 25 ô không nhãn. IN nằm ở ô 8 và ô 10; OUT nằm ở ô 17 và ô 24. Hai ô của mỗi trường luôn bằng nhau, nên `localize` báo `ambiguous` và ADR-022 không tách được. Kết quả: không review firelink nào ngày 07/12 học được.
- Positional đếm mọi ô số trên ảnh nên bị lệch:
  - số huy hiệu ở mép phải (`24@821,679`);
  - `$0.00` bị OCR đọc lệch (`S0.00`, `$O.00`, `吉典S0.00`, `00'05`, `00'0S`, `00.OS`). Các ô này bị xếp loại X/T nên rơi khỏi chuỗi.

### Thay đổi
- `locators.is_zero_money` và `kind_of`: nhận các dạng `$0.00` đọc lệch là Z.
- `locators.main_column`, `position_cells`: tùy chọn `column: main` cho positional.
- `derive_field`: ưu tiên spec cột chính. Đổi `_anchor_for` → `anchor_for`. Thêm `pair_location`.
- `localize.pair_up`: đúng hai ô không nhãn, cùng giá trị, đơn vị và cách làm tròn → `unique` + `twin`. Service lưu `fields[k].pair`.
- `run.extract_fields`: đọc cả ô cặp, áp chuẩn hóa của ô chính; gắn `pair_disagree` hoặc `pair_missing`.
- `run.rivals_agree`: khi matcher mơ hồ, nếu mọi đối thủ trích sạch và ra cùng IN/OUT thì dùng template đứng đầu, kèm `rivals_agree`.
- `eval/replay.py`: thêm `flags` cho từng ảnh và chỉ số "sai không cờ".
- Test mới `tests/test_pair_cells.py` (18 test). Lần đầu, 8 test cũ hỏng vì ghép cả hai dòng có nhãn khác nhau chỉ trùng số (`OUT PAID`/`OUT OTHER`). Đã siết luật: chỉ ghép ô không nhãn.

### Kiểm chứng
- ruff, ruff format, mypy sạch; pytest 175 passed.
- Replay với `--vision-cache`, so với baseline HEAD 7539e84 (chạy trong worktree tạm):

| DB | Đúng cả hai | Sai có số | Sai không cờ | `ambiguous` | Template học còn dùng |
|---|---|---|---|---|---|
| eval 192 ảnh | 84 → **88** | 28 → 27 | 7 → 6 | 66 → 52 | 12 → 18 |
| dev 163 ảnh | 62 → **69** | 28 → 25 | 5 → 4 | 63 → 47 | 12 → 18 |

- Nhóm firelink (OCR chứa "ccounting"):
  - eval: đúng cả hai 4/11 → 6/11, trường đúng 12 → 14;
  - dev: 3/12 → 8/12, trường đúng 12 → 18;
  - `ambiguous` 4 → 0 (eval), 6 → 0 (dev).
- photo_5565 và photo_5569 giờ đúng cả hai (trước đây IN = 0 và IN = 28).
- Xấu đi trên eval (6 ảnh):
  - 5 ảnh trước đây seed `slot_audit` khớp đúng. photo_5566, photo_5567 và dan-…026214 rơi về Vision vì matcher mơ hồ giữa seed và template cặp mới. dan-…096343 và dan-…027937 khớp template học từ biến thể "Master Accounting" và trả 0; đều có cờ.
  - 1 ảnh màn khác (dan-…106033) học tách template; OUT = 0, có cờ.
- `rivals_agree` kích hoạt 2 lần, cả 2 đúng.
- Thử thêm `column: main` cho seed `slot_audit`: không tăng ảnh đúng, sai có số +1, nên đã hoàn lại.
- **Chưa kiểm chứng**: chưa chạy trên server thật; DB dev và DB eval chưa có template cặp. Template cũ không tự có `pair`; chỉ review mới tạo ra.

## Phần 4 — Spike: Vision nhận dạng máy / loại màn hình

### Câu hỏi
Vision có nhận ra ảnh thuộc máy hay game nào, để xác định nhãn và đặc trưng không?

### Cách làm
- Một prompt riêng hỏi:
  - tiêu đề và đường dẫn menu;
  - tên game và hãng, kèm bằng chứng (chữ hoặc logo **trên màn hình**);
  - hãng đoán theo phong cách giao diện;
  - bố cục, tiêu đề cột, nhãn dòng (không lấy số);
  - màu chủ đạo, có phủ lên hình game hay không.
- Chạy trên 88 ảnh có bộ đệm Vision, mỗi ảnh một lần gọi (`claude-sonnet-5-5`). Trung bình 1721 token vào, 431 token ra.
- Đáp án nhóm: thư mục game của 39 ảnh mới (`img/<game>/`).
- Script: `eval/spike/vision_identity_fetch.py` và `eval/spike/vision_identity_analyze.py`.

### Kết quả
- **Vision không nhận ra tên game.**
  - 84/88 ảnh không có tên game. Màn kế toán/menu không in tên game.
  - Có 4 ảnh có tên: `Crocodile Tycoon` (logo, 2 ảnh), `Link Fortunes` (1 ảnh firelink) và `LINK`.
- **Hãng chỉ đọc được khi in trên màn hình.**
  - Keno: `Leisure Time Tech` đọc được ở 5/5 ảnh.
  - `Tycoon`: 1 ảnh.
  - "Hãng đoán theo phong cách" hầu hết là `low` và tự mâu thuẫn trong cùng nhóm: lol lúc thì Aristocrat, lúc thì Bally Alpha. Không dùng được, và dễ bịa.
- **Đặc trưng mô tả màn hình thì ổn định trong từng nhóm.** Tiêu đề, nhãn dòng, bố cục và màu nhất quán: firelink luôn là `single_column_unlabeled` + Accounting + xanh lá; lol là `MISC CREDIT METER` + xanh dương/vàng; keno là `TERMINAL AUDIT` + Leisure.
- **Đoán nhóm game bằng ảnh gần nhất:**

| Phép đo | Dấu vân tay OCR (matcher hiện tại) | Đặc trưng Vision | OCR + Vision |
|---|---|---|---|
| Leave-one-out trên 39 ảnh có nhãn | 29/39 | 36/39 | **37/39** |
| Theo thứ tự upload, chỉ dùng ảnh đến trước (38 ảnh; 10 ảnh là ảnh đầu tiên của nhóm nên không thể đúng) | 23/28 | 27/28 | **28/28** |

  - Hai ca sai còn lại của OCR + Vision là guanyu ↔ monkey_king. Hai thư mục này cùng màn bảng đỏ, nên có thể không phải lỗi loại màn hình.
- **Ảnh rơi về Vision trong đợt chạy thật:**
  - Keno: 3/4 ảnh có ảnh gần nhất theo Vision là keno (OCR chỉ 1/4).
  - Firelink: cả OCR lẫn Vision đều trỏ về nhóm Accounting.

### Kết luận
- Không nên dùng Vision để "gọi tên máy/game" làm nhãn, vì thông tin đó không có trên màn hình. Chỉ dùng tên hoặc hãng khi bằng chứng là chữ hay logo trên màn hình.
- Nên dùng **đặc trưng mô tả màn hình** (tiêu đề/menu, nhãn dòng, bố cục, màu) làm tín hiệu thứ hai của matcher, cạnh dấu vân tay OCR. Không dùng nó làm nguồn duy nhất để chọn template.
- **Chưa đo:**
  - tác động lên IN/OUT khi đưa tín hiệu này vào `match`. Cần đặc trưng Vision cho cả 192 ảnh replay (hiện mới có 88);
  - ngưỡng điểm;
  - chi phí nếu gộp vào prompt đọc mọi dòng.
- Mẫu nhỏ: 39 ảnh có nhãn, nhiều nhóm chỉ có 1–2 ảnh.

### Đo tiếp: đưa đặc trưng Vision vào chọn template (replay)
- Lấy đặc trưng cho 104 ảnh replay còn thiếu, nên đã đủ 192/192 ảnh (tổng 192 lần gọi Vision).
- Cờ thử chỉ có trong `eval/replay.py`: `--vision-identity <thư mục> [--vid accept=0.6 ...]`. Pipeline thật không đổi.
- Luật thử, áp dụng khi matcher bỏ cuộc (mơ hồ hoặc dưới ngưỡng):
  - điểm mỗi template = 0.5 × điểm OCR + 0.5 × độ giống đặc trưng Vision lớn nhất so với các ảnh mẫu đã duyệt của template;
  - chỉ xét template có điểm OCR ≥ 0.5;
  - nhận khi điểm ≥ `accept` và cách template kế ≥ 0.05;
  - `clean=1` đòi trích sạch, không có cờ nào.
- Kết quả trên DB eval, 192 ảnh, với bộ đệm Vision. Baseline là code hiện tại: đúng cả hai 88, trường đúng 217, sai 90, sai không cờ 6.

| Biến thể | Số ảnh được chọn | Đúng cả hai | Trường đúng | Trường sai | Sai không cờ |
|---|---|---|---|---|---|
| clean=0, accept=0.5 | 20 | **92** | 221 | 88 | 6 |
| clean=0, accept=0.6 | 16 | 91 | 219 | 88 | 6 |
| clean=1, accept=0.6 | 3 | 89 | 218 | 89 | 6 |
| clean=0, accept=0.7 | 5 | 85 | 212 | 94 | 6 |

- Lợi ích nhỏ và nhạy với ngưỡng: accept=0.7 làm kết quả xấu đi. Ở mọi biến thể, các ca sai mới đều có cờ, không có sai im lặng.
- **Nút thắt không nằm ở nhận dạng.**
  - Trong 20 ảnh được chọn (accept=0.5), chỉ 5 ảnh có sẵn một template trích sạch, đúng cả hai ("trần" của replay). Luật thử chọn trúng đúng template đó 4/5 lần.
  - 65 ảnh còn lại vẫn rơi về Vision; chỉ 3 ảnh trong số đó có template như vậy.
  - Nghĩa là khi đã nhận đúng loại màn hình, phần lớn template học vẫn không trích đúng: positional dễ vỡ, `structure_mismatch`, OCR hụt số.
  - Lưu ý: "trần" đòi trích sạch, nên có thể đánh giá thấp. Có 8 ảnh được chọn vẫn đúng cả hai dù mang cờ `structure_mismatch`.
- **Kết luận:**
  - Đặc trưng Vision nhận đúng loại màn hình tốt hơn OCR, nhưng chưa đáng đưa vào pipeline lúc này: lợi tối đa khoảng +4 ảnh / 192 và phụ thuộc ngưỡng.
  - Nên ưu tiên làm template trích đúng (nới chữ ký cấu trúc, gộp template trùng, OCR lại vùng số).
  - Giữ đặc trưng Vision cho hai việc: gom ảnh lạ theo nhóm và phân định khi đã có template tốt.

## Phần 5 — Nới chữ ký cấu trúc (ADR-026)

- Chẩn đoán (`structure_mismatch` trên template positional tự học): chữ ký là chuỗi kiểu ô chính xác của một ảnh; ảnh sau lệch ±1 ô Z/P, thêm ô 0 ở đầu cột, mất ô tiền đầu (ảnh cắt), hoặc M/N lẫn nhau (mất `$`, ô 0 đọc thành số).
- Đã thử, đo trên DB eval (baseline ADR-025: đúng cả hai 88, sai không cờ 6, trường học có `structure_mismatch` 46):

| Biến thể | Đúng cả hai | Sai không cờ | `structure_mismatch` |
|---|---|---|---|
| Căn chỉnh chuỗi (M,N → V), chắc khi ratio ≥ 0.75 | — | 16 | — |
| + đòi mốc khác lớp hai phía + rơi về chỉ số tuyệt đối | 86 | 7 | 30 |
| Hạng trong kiểu ô + đoạn Z/P ±1 | 89 | 6 | 46 |
| **+ hai đầu cho thêm/bớt Z/P (chọn)** | **89** | **6** | **42** |

- DB dev: đúng cả hai 69 → 70, sai không cờ 4 → 4. Trường học đúng và sạch: eval 30 → 35, dev 26 → 31.
- Thay đổi ảnh (eval): +dan-1796357096343, +dan-1796373851937 (IN), +dan-1796374027937; −dan-1796373553517 (OUT rỗng, có cờ).
- `structure_mismatch` còn lại chủ yếu là mất ô tiền đầu cột và M/N lẫn nhau — cố ý vẫn gắn cờ vì làm lệch hạng.
- Code: `locators.loose_signature`, positional `{kind, rank}`; `derive.derive_field` sinh dạng này. Test: `tests/test_pair_cells.py` (178 test pass, ruff + mypy sạch).

## Phần 6 — Màn TERMINAL AUDIT không học được (ADR-027)

- Báo cáo người dùng: ảnh keno sau khi sửa/xác nhận báo "OCR chưa đủ bằng chứng để học quy tắc", lần sau vẫn sai.
- Kiểm tra DB: 10 review của màn này (DB dev + eval) đều `unlocalized`, đường `generic`. OCR đọc 0 chữ số (font điểm ảnh), chỉ đọc nhãn và `TERHINAL AUDIT`. Vision đọc đúng mọi số; sai duy nhất là OUT còn phần lẻ (4884.10 so với 4884).
- Nguyên nhân: matcher xếp `keno` đứng đầu nhưng 0.53–0.68 < 0.7 → Vision tổng quát → không có template để gắn bộ nhớ dòng hay cách làm tròn. `title_anchor` trong profile chưa được dùng.
- Sửa: `run.title_anchor_rescue` (ADR-027). Test `tests/test_title_anchor.py`, `test_vision_only_seed_learns_rounding_without_ocr_digits`; 183 test pass, ruff + mypy sạch.
- Pipeline thật, Vision thật, 3 ảnh keno: cả ba `seed:keno` qua tiêu đề; IN 7380/15225/6825 đúng; OUT 4884.10/8168.55/2583.50 (đúng chữ số, `rounding: TBD`).
- Replay (cùng DB, tắt/bật bằng `--set run.TITLE_RESCUE=0`): eval 192 ảnh đúng cả hai 89 → 94, sai không cờ 6 → 6; dev 207 ảnh 103 → 109, 4 → 4. Lợi chủ yếu từ màn Meters và một ảnh lol. Replay báo keno "none" vì không mô phỏng locator Vision của seed.
- Lưu ý: một review ghi IN = 7390 cho ảnh mà lần chụp khác đọc 7380 (ext_01M97P76DWAQ44662WF8Q7KTJ1) — nên xem lại.

## Tài liệu đã cập nhật

- [x] STATUS.md
- [ ] ROADMAP.md
- [x] CHANGELOG.md
- [x] DECISIONS.md (ADR-024 → ADR-027)
- [ ] OPEN_QUESTIONS.md
- [x] API.md
- [x] PIPELINE.md
- [x] LABELS.md (`column`, `pair`, ô Z đọc lệch)
- [ ] ARCHITECTURE

## Việc tiếp theo / bàn giao

1. Matcher mơ hồ:
   - Thử trích theo cả top-2 rồi chọn theo kiểm tra cấu trúc.
   - Đo bằng `eval/replay.py` trên 39 ảnh này: DB eval `data/eval-20261207/specsnap.db` có đủ review.
2. Vision tổng quát: áp dụng thang đo/làm tròn của nhãn khi các ứng viên matcher cùng nhãn (lol, monster).
3. firelink: đã có luật cặp ô (ADR-025). Còn lại:
   - gộp các template trùng màn hình (seed `slot_audit` + template học);
   - ~~nới chữ ký cấu trúc~~ (ADR-026, xong một phần: còn ảnh mất ô tiền đầu cột và M/N lẫn nhau);
   - tắt hoặc sửa `tpl_01M8ZKD6Q5FBNG9SP051QA3RKK` v3.
4. lol: anchor IN chịu lỗi OCR.
5. Xin khách xác nhận đáp án keno/Meters (phần lẻ) — Q-001, Q-010.
6. `img/` chứa ảnh khách, **không commit**. Thư mục này **chưa có trong `.gitignore`**: cần thêm vào hoặc chuyển ảnh sang `datasets/`. DB eval nằm trong `data/` (đã bị ignore).
