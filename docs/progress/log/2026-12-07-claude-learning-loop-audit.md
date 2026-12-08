# 2026-12-07 — claude — Kiểm duyệt vòng học: vì sao sửa rồi mà không cải thiện

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ `7539e84` + working tree chưa commit (ADR-025/026/027). Không sửa code sản phẩm.
- **Giai đoạn ROADMAP**: Giai đoạn 2/2b
- **Yêu cầu**: Người dùng hỏi vì sao một ảnh đã được người dùng sửa và xác nhận mà luồng học không cải thiện, dù đã có đáp án đúng và ảnh. Cần đánh giá thực tế cả OCR, cách hình thành template và cách Vision LLM xác định. Cần đề xuất phương pháp nhận đặc trưng ảnh hoặc cải thiện vòng học.

## Đã làm

- Đọc code vòng học (`learning/service.py`, `localize.py`, `derive.py`, `disambiguate.py`, `rounding.py`) và pipeline (`run.py`, `match.py`, `fingerprint.py`, `locators.py`, `vision_rows.py`, `textlines.py`).
- **Phép đo mới, "replay hai lượt"** (script tạm trong scratchpad, không commit):
  - Lượt 1 phát lại mọi job đã review theo thứ tự, dùng `eval/replay.py` và học thật.
  - Lượt 2 đưa lại **chính các ảnh đó**, sau khi đã học hết đáp án.
  - Ảnh sai ở lượt 2 là ảnh **đã có đáp án vàng mà hệ thống vẫn không nhớ**. Đây là chỉ số trực tiếp của câu hỏi.
  - Vision dùng lại bản đọc mọi dòng đã lưu trong `extraction_results.vision`, không gọi API.
- Phân loại các ca lượt 2 vẫn sai: chạy `localize` trên `text_lines`, đối chiếu dòng Vision đã lưu và nhãn dòng của ô.
- Đo độ giống vân tay OCR giữa các ảnh cùng máy. Nhóm lấy theo thư mục `img/<game>/` của 39 ảnh ngày 07/12, khớp theo SHA-256.
- Thử giả định (chỉ monkeypatch trong replay, không sửa code): mở rộng luật cặp ô (ADR-025) cho ô **có nhãn** và ô **khác đơn vị**. Hai ô lệch số thì vẫn gắn `pair_disagree`.

## Kết quả đo

### Replay hai lượt (code hiện tại)

| DB | Số ảnh | Lượt 1 đúng cả hai | Lượt 2 đúng cả hai (ảnh đã dạy) | Sai không cờ từ template, lượt 1 → lượt 2 |
|---|---|---|---|---|
| eval `data/eval-20261207` | 192 | 94 | **120** (72 ảnh đã dạy vẫn sai) | 6 → **10** |
| dev `data/specsnap.db` | 218 | 111 | **137** | 4 → **8** |

Sau khi học, số sai không cờ **tăng**: template mới chiếm phần match của ảnh thuộc template khác, và ảnh đó trả sai mà không có cờ.

### Vì sao 72 ảnh (eval) đã dạy vẫn sai ở lượt 2

| Kết quả học ở lượt 1 | Số ảnh | Nguyên nhân gốc |
|---|---|---|
| `ambiguous`: số đúng nằm ở **2 ô**, phần lớn **có nhãn** | 45 | Một đại lượng in hai lần, xem chi tiết dưới |
| `unlocalized`: OCR không có số | ≈ 20 | keno không đọc được chữ số (font điểm ảnh); OCR đọc lệch 1 chữ số; ảnh cũ |
| Đã học nhưng matcher không chọn lại | 4 | Template trùng màn hình làm matcher mơ hồ (VD 0.94 vs 0.91), ảnh rơi về Vision |
| Khác | 3 | — |

Ví dụ ô trùng số:

| Ảnh | Trường | Các ô cùng giá trị |
|---|---|---|
| monster 5445 | OUT 10356 | `TOTAL OUT 1035600` và `TOTAL DROP POINTS 1035600` |
| lol 4384, 5556 | IN 2607 | `TOTAL DROP BOX 260700` (cent) và `BILLS IN 2607` (đô) |
| dan-…3799267 | OUT 4328 | `ACI 4328` và `TOTAL HOLD 4328` |

### Giả định: luật cặp ô cho ô có nhãn và ô khác đơn vị

| DB | Lượt 1 | Lượt 2 | Sai không cờ lượt 1 / lượt 2 | `ambiguous` | Template học |
|---|---|---|---|---|---|
| eval | 94 → **113** | 120 → **162** | 6 → 4 / 10 → 1 | 50 → 1 | 14 → 34 |
| dev | 111 → **133** | 137 → **180** | 4 → 2 / 8 → 1 | 54 → 1 | 14 → 34 |

- Bản vá làm số template học tăng mạnh (14 → 34) do fork/split thêm. Cần làm cùng gộp template và matcher mới (mục 4), nếu không matcher sẽ càng mơ hồ.
- 34 ca `unlocalized` không đổi: bản vá không chạm tới chúng. Đó là phần của đề xuất 2.

### Phần 2: cài luật đa ô (ADR-029)

Người dùng duyệt việc cài đề xuất 1. So với bản thử, có thêm hai chốt an toàn:
- Cả hai nhãn đều gọi tên trường (`OUT PAID` / `OUT OTHER`) → vẫn `ambiguous`.
- Một nhãn gọi tên trường kia (`IN OTHER` khi tìm OUT) → vẫn `ambiguous`. Chốt này do test `conflicting_pair` phát hiện: bản thử đã học nhầm trường hợp đó.

Ô cặp lưu đơn vị riêng trong `pair.unit`. Khi trích, hai ô coi là khớp nếu bằng nhau, hoặc bên còn phần lẻ cắt/làm tròn ra đúng bên kia.

| DB | Lượt 1 | Lượt 2 | Sai không cờ lượt 1 / lượt 2 | `ambiguous` | Template học |
|---|---|---|---|---|---|
| eval | 94 → **108** | 120 → **155** | 6 → 5 / 10 → 1 | 50 → 5 | 14 → 31 |
| dev | 111 → **126** | 137 → **171** | 4 → 3 / 8 → 1 | 54 → 7 | 14 → 31 |

Code:
- `learning/localize.py`: `names_field`, `pair_up(..., field)`.
- `learning/service.py`: truyền `field`; ô cặp dùng đơn vị riêng.
- `learning/derive.py`: `pair_location` giữ `unit`.
- `pipeline/run.py`: `extract_fields` dùng đơn vị cặp; `_same_quantity`.

Test:
- Mới: `tests/test_multi_cell.py`.
- Sửa `tests/test_disambiguation.py`: OUT của màn RECORD (`TOTAL OUT` = `TOTAL DROP POINTS`) giờ học thẳng, chỉ IN còn hỏi ô.

### Phần 3: tách học nhận dạng khỏi học vị trí (ADR-030)

Thay đổi:
- Review `unlocalized`/`ambiguous` không gắn template, mà Vision đọc đúng cả hai số ở dòng có tên → tạo template chỉ-Vision. Template này có vân tay và bộ nhớ dòng, không có rule OCR, không vào matcher, và góp bộ nhớ cho Mức 0 dưới khóa `vision:<id>`.
- Template chỉ-Vision đã "nhận" ảnh thì được thu hẹp, hoặc học lại nếu dự đoán sai, thay vì tạo trùng.
- Review `ambiguous` trên template sẵn có học bộ nhớ dòng nhưng không bao giờ `reset` (trả `kept`).

Replay hai lượt: **không ảnh nào đổi kết quả** so với ADR-029.
- eval: 108/155.
- dev: 126/171. Lần chạy sau ra 127/172, nhưng chỉ vì DB dev có thêm một review mới (218 → 219 ảnh); trên 218 ảnh chung không ảnh nào khác.
- Template chỉ-Vision được tạo 3; `kept` 3 lần.

Vì sao không có lợi trên dữ liệu cũ:
- Ở dev, 20/34 review `unlocalized` là ảnh cũ chưa có bản đọc mọi dòng của Vision.
- keno đi qua `seed:keno`, mà nhánh Vision của seed chưa dùng bộ nhớ dòng. Replay cũng không mô phỏng nhánh này, nên các ảnh keno hiện là `none`.
- Ca monster (dan-…375155379) thì ADR-029 đã sửa xong trước đó.

Thay đổi được giữ lại vì an toàn và có test (`tests/test_vision_only.py`, 212 test pass; ruff, mypy sạch). Lợi ích phải đo trên ảnh mới qua server thật.

### Phần 4: keno — nhánh Vision của seed

Phép thử theo thứ tự thời gian, chỉ dùng bộ nhớ học từ các review trước, trên 12 job `seed:keno` và 6 job tổng quát có bản đọc mọi dòng (DB dev).

- **Vision đọc được nhãn dòng** (5549, 5550, 5551, 5483, lần 2 của 3310): lần đầu đã đúng nhờ ADR-027 (tiêu đề), lần đọc trực tiếp và làm tròn học theo ADR-020. Bộ nhớ tên dòng cho cùng số, không thêm gì. Đề xuất cũ "seed dùng bộ nhớ tên dòng" vì vậy **không có lợi**.
- **Vision không đọc được nhãn** (photo_3121 ×3, 5485, lần đầu của 3310):
  - Dòng có `label` là null / `MASTER line 1` / `row 1`, nên `in_guess`/`out_guess` null và kết quả trống. Bộ nhớ tên dòng ra `row_missing`.
  - Nhưng số trong cột MASTER đúng hết, và IN/OUT luôn là số thứ 1/thứ 2 của cột: 6480.00/4480.10, 6825.00/2583.50, 12065.00/6989.55.
- **Vision đọc sai số**: 5472 đọc 4584.10 thay vì 4884.10. Không có nguồn thứ hai để bắt lỗi, vì OCR không đọc được số keno.
- Một review ghi IN = 7390 cho photo_5472, trong khi các lần khác là 7380. Nên xem lại.

Đề xuất sửa:
- Bộ nhớ dự phòng theo (cột, thứ tự trong cột), chỉ dùng khi dòng không có tên.
- Chỉ chốt khi ≥ 2 mẫu có nhãn xác nhận cùng vị trí.
- Luôn `needs_review`.

### Phần 5: đo bộ nhớ vị trí trên toàn bộ ảnh (chưa cài code)

Mô phỏng theo thứ tự thời gian trên mọi job có review và có bản đọc mọi dòng của Vision (dev 128 job, eval 88 job). Dự đoán chỉ dùng bộ nhớ học từ job trước; khóa tạm theo `screen_title` chuẩn hóa. Luật học: vị trí = giao các ô có nhãn ra đúng số qua các mẫu, chốt khi ≥ 2 mẫu.
- Luật "đúng một ô có nhãn ra số" bỏ sót keno, vì `CASH IN` có ở cả cột MASTER lẫn PERIOD. Phải giữ **tập vị trí**, và khi dự đoán thì các vị trí phải cho cùng số.
- **Chỉ cột có tên** (DB dev, 256 lượt trường):

  | | Số lượt trường |
  |---|---|
  | Điền đúng chỗ bộ nhớ tên dòng bỏ trống | 18 |
  | ↳ trong đó Vision cũng không đoán IN/OUT (5 job keno) | 10 |
  | Trùng với bộ nhớ tên dòng | 14 |
  | Sai | 0 |

  Màn khác có vị trí học được: `CURRENT RECORD` (3 mẫu), `COUNTER` (4 mẫu), nhưng không lấp thêm chỗ trống nào.
- **Cả cột không tên** (dev): không lấp thêm chỗ trống nào, nhưng **sai 6 lượt** ở những chỗ bộ nhớ tên dòng đúng (Meters / BILL TOTALBILL). Đúng rủi ro đã biết: không bật cho cột không tên.
- **DB eval**: 0 lợi ích. DB này có 5 review keno (5 ảnh khác nhau) nhưng Vision đều đọc được nhãn dòng, nên không có chỗ trống để lấp.
- **Độ đa dạng mẫu thực tế** (kiểm lại sau khi đo):
  - Keno ở DB dev: 21 job nhưng chỉ 10 ảnh khác nhau (theo sha256). 18 lượt "điền đúng" chỉ đến từ **3 ảnh**: `15f33456` gửi 3 lần, `786d7e37`, `e8556c71`.
  - Tên cột Vision đặt cho cùng một màn keno thay đổi giữa các lần đọc: khi thì `CASH AMOUNT/DAILY/MASTER/PERIOD/QUANTITY`, khi thì chỉ `MASTER/PERIOD`. Vị trí (MASTER, 1/2) vẫn đúng ở cả hai kiểu, vì cột MASTER luôn có mặt.
  - **Góc chụp: chưa kiểm**. DB không có thông tin góc chụp, và mình không xem ảnh. Chưa có mẫu nào bị cắt mất dòng đầu cột MASTER. Nếu có, thứ tự 1/2 sẽ trỏ nhầm sang dòng khác. Khi cài cần thêm điều kiện: số dòng trong cột phải bằng số dòng lúc học (keno: 8 dòng MASTER).
- Kết luận: lợi ích **chỉ ở keno**: 5 job trống → đúng (photo_3121 ×3, 3310 lần đầu, 6825/2583). Khi cài, khóa bộ nhớ theo template (`seed:keno`), không theo `screen_title`: Vision chép tiêu đề lệch (`terminal`, `terminal a`, `termin header partially cut off…`).

### Phần 6: cài bộ nhớ vị trí cho keno (ADR-031)

- Học trong `learn_spec` (khóa `vision_spec[f].pos`): giao các vị trí (cột có tên, thứ tự) từ dòng có nhãn, đếm `n`, ghi tập số dòng của cột ở mọi mẫu xác nhận.
- Dùng trong nhánh Vision của template (`apply_position_memory`): chỉ điền trường Vision không trả được số; cần `n ≥ 2`, số dòng cột đã gặp, các vị trí đồng thuận. Nhánh này giờ luôn đọc mọi dòng (+1 lần gọi Vision).
- Lần đo đầu lưu số dòng của mẫu mới nhất nên từ chối nhầm Q1CVR9: mẫu NM5926 trước đó có MASTER 7 dòng, vì Vision gộp giờ và ngày. Đã đổi sang tập số dòng đã gặp.
- Mô phỏng theo thời gian bằng code thật (script `posmem_real.py` trong scratchpad) trên 10 job `seed:keno` ở DB dev:

  | | Số trường |
  |---|---|
  | Vision đã đọc (không đụng tới) | 12 |
  | Điền theo vị trí, đúng | 8 (FQ2YW6, 8P3BSY, B0WE53, Q1CVR9) |
  | Điền theo vị trí, sai | 0 |
  | Còn trống | 0 |

  DB eval không có job `seed:keno`.
- Kiểm chứng: pytest 222 passed; ruff, format, mypy sạch. Chưa chạy trên server thật.

### Phần 7: replay hai lượt toàn bộ nhóm ảnh với ADR-031 (2026-12-08)

`eval/replay.py` giờ mô phỏng nhánh Vision của template (keno):
- Dùng lại số Vision đọc trực tiếp ở lần chạy đầu, nếu lần đầu cũng chạy đúng template đó.
- Áp bộ nhớ vị trí với bản đọc mọi dòng đã lưu.

Mỗi DB chạy hai lần, bật và tắt `run.POS_MEMORY`. DB dev lúc chạy có 257 ảnh đã review (thêm 39 so với lần đo trước).

| DB | Lượt 1 đúng cả hai (tắt → bật) | Lượt 2 | Sai im lặng (lượt 1 / lượt 2) | Job đổi kết quả |
|---|---|---|---|---|
| eval (192) | 108 → 108 | 155 → 155 | 18/2 → 18/2 | 0 |
| dev (257) | 157 → **161** | 205 → **209** | 19/2 → 19/2 | 5 (đều keno) |

- Theo nhóm (dev): nhóm `template_vision` (10 job keno) đi từ 5 đúng cả hai, 1 đúng một, 4 trống thành **9 đúng cả hai**, 1 đúng một.
  - 4 job được điền theo vị trí: FQ2YW6 và 8P3BSY (photo_3121), B0WE53 (photo_3310), Q1CVR9 (photo_5485). Cả 4 đúng.
  - Các nhóm `seed`, `learned`, `generic_*`, `shared_labels` không đổi job nào ở cả hai lượt.
- DB eval không có job nào chạy `seed:keno`: 5 ảnh TERMINAL AUDIT ở đó đi nhánh Vision tổng quát, ngoài phạm vi ADR-031. Vì vậy không đổi gì.
- Kết quả học: 4 job trống trước đây là `unlocalized`, giờ là `reinforced`. Điều này khớp với server thật: review keno có số đúng đã cho `reinforced` và template keno đã ở `auto`. Việc này không mở tự duyệt, vì luật ADR-019 cần OCR đồng thuận mà OCR không đọc được số keno.
- Job GAD5Z1 đổi `unlocalized` → `learned+rounding` là do giới hạn của replay khi tắt: bản tắt không gắn `raw` cho số dùng lại. Bản bật khớp server thật (`learned`).
- Giới hạn: không gọi lại Vision, không có ảnh mới. Keno chỉ có 10 job (7 ảnh khác nhau), 4 job được cứu đến từ 3 ảnh. Góc chụp và ảnh cắt dòng đầu cột vẫn chưa được kiểm.

### Phần 8: kiểm kê ảnh `img/` và template (2026-12-08, DB dev, chỉ đọc)

**Ảnh và template:**
- `img/` có 39 ảnh khác nhau thuộc 11 nhóm; 30 ảnh đã gửi lên DB dev.
- DB có 58 template:
  - 6 seed (3 `auto`, 3 `learning`);
  - 52 học: 5 `auto`, 34 `learning` (2 trong số đó chỉ-Vision, 0 mẫu), 13 `disabled`.
  - 19 template học chỉ có 1 mẫu.

**Trùng:** nhiều template cùng trích đúng một ảnh.

| Cặp template | Số ảnh cùng trích đúng |
|---|---|
| seed `red_table` + Q4N6QX | 19 |
| seed `meters` + Y2AV2V | 12 |
| G8GRQY + 9NHBNG (+ EAM7AW) | 10 |
| seed `slot_audit` + NT5VDW | 6 |

- Một nhóm ảnh nằm rải ở nhiều template: firelink 3 template; tycoon, casnio, guanyu và lol mỗi nhóm 2.
- `consolidate-templates` (chạy thử) chỉ đề xuất gộp 7 cặp template học có ít mẫu. Lệnh này không bắt được các cặp seed + template học ở bảng trên.

**Xung đột:** ép mọi template lên từng ảnh đã review thì 58 ảnh có ít nhất một template trích sạch nhưng sai số.
- Phần lớn là template của màn khác. Matcher chỉ chọn nhầm khi vân tay gần nhau; replay lượt 2 chỉ còn 2 ca sai im lặng.
- Các ca đáng lo:
  - Họ màn Meters 19xxx/10356: Y2AV2V và seed `meters` đọc theo cent (1914500 / 1035600). Đây là chỗ thiếu **học đơn vị**.
  - 0HY3Z0 và D1N1MZ trích lệch ô (0 / 19145).
  - Tycoon: C7RD34 và FD3AQC trích sai ngay trên ảnh tycoon.
  - Firelink: HKSREY giữ phần lẻ (8064.61), chỉ lệch cách làm tròn.

### Phần 9: kế hoạch gộp template (mô phỏng trên bản sao DB dev, 2026-12-08)

**Cách đo:** chọn 211 ảnh khác nhau đã review (lấy review cuối). Với mỗi ảnh, chọn template bằng matcher trên kho hiện tại, trích số rồi so với đáp án. Script: `mergesim.py` trong scratchpad.

| Mức | Thay đổi | Đúng cả hai | Sai | Rơi về Vision | Template học hoạt động |
|---|---|---|---|---|---|
| L0 | Hiện trạng | 148 | 12 | 51 | 39 |
| L1 | Gộp học → học (`consolidate-templates` sẵn có, 7 cặp) | 150 | 11 | 50 | 32 |
| L2a | + gộp học → seed, gồm cả `slot_audit` (7 cặp) | 151 | 8 | 52 | 25 |
| L2b | + gộp học → seed, **trừ** `slot_audit` (4 cặp: Y2AV2V → meters, Q4N6QX → red_table, J4REPP → red_numeric, 5XGG3H → lol) | 154 | 10 | 47 | 28 |
| L3 | L2b + tắt template học có rule không còn trích đúng mẫu nào của chính nó (Y4M2PN, XRCXAK) | **155** | **9** | **47** | **26** |

- **L2a làm hỏng 3 ảnh đang đúng.** Gộp NT5VDW, Y4M2PN và P8EMQS vào `slot_audit` khiến các ảnh ZANNP1, YQDG9A, NWSHEC rơi về Vision, vì vân tay cộng thêm làm matcher mơ hồ. Một điều kiện "rule trích đúng mọi mẫu" là chưa đủ; cần thêm điều kiện **không ảnh đã review nào bị tệ đi**.
- **L3 không làm tệ ảnh nào.** Có 7 ảnh được cải thiện:
  - 4 ảnh từ Vision sang đúng: DGBT52, HZHH9J, RF3ZTM, 2TB33E.
  - 3 ảnh từ sai sang đúng: 7KHZJ6, G6KVM5, 0CMPS7.
- **Kế hoạch cài đặt:**
  1. Mở rộng `learning/consolidate.py` cho phép template đích là seed. Điều kiện: độ giống ≥ 0.5, rule seed (kèm lớp đè) trích đúng mọi mẫu tốt của template nguồn.
  2. **Cổng không tệ đi:** thử từng phép gộp trên kho trong bộ nhớ, đo lại mọi ảnh đã review; ảnh nào từ đúng thành sai hoặc rơi về Vision thì bỏ phép gộp đó. Cổng này thay cho việc loại tay `slot_audit`; không có `if` theo nhãn.
  3. Tắt template học có rule không trích đúng mẫu tốt nào của chính nó, ghi `settings.retired`.
  4. CLI `consolidate-templates`: chạy thử in bảng trước/sau. Khi `--apply`: sao lưu DB vào `data/backups/` trước, ghi template cũ của từng mẫu vào `settings.merged_from` để có thể hoàn tác.
  5. Test cho cả ba loại thay đổi và cho cổng không tệ đi.
- **Chưa giải quyết bằng gộp:** 9 ảnh sai còn lại (họ Meters đọc theo cent, tycoon) cần **học đơn vị** và học âm. Template gộp vào seed mất trạng thái `auto`, vì seed `meters` và `red_numeric` đang ở `learning`; hiện chỉ ảnh hưởng chấm chạy bóng.

### Phần 10: cài và áp dọn kho template (ADR-033, 2026-12-08)

- `learning/consolidate.py`:
  - `gated_cleanup`: ba bước gộp học→học, gộp về seed, tắt rule hỏng; lặp tới điểm dừng.
  - Mỗi thay đổi áp thử trong transaction, chấm lại 211 ảnh; làm hỏng ảnh đang đúng thì hoàn tác.
- CLI `consolidate-templates`: chạy thử mặc định; `--apply` sao lưu rồi commit.
- Test `tests/test_consolidate_gated.py`: gộp về seed, cổng chặn, tắt rule hỏng, chạy thử không ghi. Pytest 229 passed; ruff, mypy sạch.
- **Đã áp lên DB dev** (lần chạy đầu 13 thay đổi, lần hai thêm 1 sau khi thêm vòng lặp tới điểm dừng):

  | | Trước | Sau |
  |---|---|---|
  | Đúng | 148 | **156** |
  | Sai | 12 | **8** |
  | Rơi về Vision | 51 | **47** |
  | Template học hoạt động | 39 | **25** |

  Chạy thử lại sau khi áp: 0 thay đổi. Sao lưu trước khi sửa: `data/backups/specsnap-before-consolidate-20261208-164351.db`.
- Lúc áp có một server khác đang chạy ở cổng 8001 (PID 20084), hàng chờ trống. Kho template của server tự nạp lại theo dấu thay đổi.

## Quyết định / phát hiện

Vòng học có **năm lỗ hổng cấu trúc**. Mỗi lỗ hổng làm một review đúng không sinh ra học:

1. **Ô trùng số bị coi là mơ hồ vĩnh viễn**. Đây là nguyên nhân lớn nhất, 45/72 ca.
   - `localize` đòi số đúng khớp đúng một ô.
   - `pair_up` (ADR-025) chỉ nhận hai ô **không nhãn, cùng đơn vị**.
   - `resolve_locations` (ADR-022) chờ một ảnh khác, cùng `screen_group_key`, mà ở đó hai ô khác số. Ảnh đó không bao giờ đến, vì hai lý do:
     - Hai ô là **cùng một đại lượng in hai lần**, nên luôn bằng nhau.
     - `screen_group_key` là hash của tập chữ OCR, và **không trùng ở 0/98 cặp ảnh cùng máy**: chỉ một chữ OCR đọc lệch là khóa khác. Cơ chế ADR-022 gần như không chạy trên ảnh chụp thật.
2. **Học nhận dạng bị khóa chung với học vị trí**. Một review dạy được hai điều độc lập: (a) ảnh thuộc màn hình nào, (b) IN/OUT nằm ở ô nào. Code chỉ học (a) khi (b) thành công.
   - Mẫu `ambiguous`/`unlocalized` không thuộc `GOOD_SAMPLES`, nên vân tay không được thêm vào template. Ảnh sau cùng máy vẫn không khớp.
   - `_learn_vision` bỏ qua `ambiguous`, và bỏ qua nhánh Vision tổng quát không có template (`tid` = None). Vì vậy bộ nhớ dòng Vision (Mức 0) cũng không học.
   - Số review có dòng Vision chứa đúng đáp án ở dòng có tên nhưng bị chặn học: eval 21, dev 25.
3. **Không có học âm và không học đơn vị**.
   - Template bị sửa liên tục vẫn được chọn. 5 template học trong DB eval có ≥ 3 lần `correct`, VD `…JE8QWSWV`: `c.c.ccc`. Trạng thái `relearning` có trong enum nhưng không code nào đặt.
   - Seed `lol` trả 260700 thay vì 2607 trên 4 ảnh. Review `ambiguous`, seed không đổi, nên lượt 2 vẫn trả 260700.
   - Sửa chỉ khác ×100 (cent ↔ đô) bị `classify` xếp `different`. ADR-020 chỉ học làm tròn, chưa học đơn vị.
4. **Matcher không nhận ra ảnh cùng máy**.
   - Độ giống vân tay giữa hai ảnh cùng máy: trung vị khoảng 0.66, và 65/98 cặp dưới ngưỡng 0.7. Ảnh khác máy chỉ 2/643 cặp ≥ 0.7.
   - AUC từng tín hiệu (cùng máy so với khác máy): text 0.95, struct 0.88, rows 0.83, **geom 0.71** (yếu nhất, nhưng trọng số 0.25).
   - Biên 0.08 tính giữa các template. Khi học tách/fork thêm template cùng màn hình, biên càng hẹp, ảnh càng rơi về Vision. Học càng nhiều, matcher càng kém.
5. **Hồi quy chỉ trong một template**. `_regression_ok` kiểm mẫu của template đích, không kiểm ảnh đã duyệt mà template mới sẽ thắng khi match. Hệ quả: sai không cờ tăng ở lượt 2.

Về OCR và Vision:
- OCR đọc sai thật sự ít (VD 5556: 102531 thành 192531). keno đọc 0 chữ số.
- Vision đọc số tốt nhưng không biết thang đo (cent ×100).
- Vision nhận loại màn hình qua đặc trưng mô tả (tiêu đề, nhãn dòng, bố cục, màu) tốt hơn vân tay OCR: 28/28 so với 23/28, đo ở phiên trước.
- Không có quyết định kiến trúc mới, nên không thêm ADR. Các đề xuất cần chủ dự án chọn.

## Kiểm chứng

- Replay hai lượt trên hai DB, mở chỉ đọc, kết quả như bảng trên.
- Phần 2: pytest 207 passed; ruff check, ruff format --check và mypy sạch.
- **Chưa kiểm chứng**:
  - Bản vá giả định chưa có unit test và chưa chạy trên server thật.
  - Lượt 2 dùng lại số Vision đã lưu: ảnh rơi về Vision tổng quát được tính đúng/sai theo lần đầu.
  - Thứ tự hai lượt có học thêm ở lượt 2, nên ảnh sau trong lượt 2 hưởng lợi nhẹ từ review lượt 2 của ảnh trước.

## Tài liệu đã cập nhật

- [x] STATUS.md  - [ ] ROADMAP.md  - [x] CHANGELOG.md  - [x] DECISIONS.md (ADR-029)  - [ ] OPEN_QUESTIONS.md  - [x] API/LABELS

## Việc tiếp theo / bàn giao

Theo thứ tự lợi ích / công sức:

1. **Luật "một đại lượng in nhiều lần"** (mở rộng ADR-025).
   - Số đúng khớp 2 ô, có nhãn hay không, cùng hay khác đơn vị, thì học cả nhóm ô.
   - Mỗi ô giữ đơn vị riêng. Khi trích, các ô lệch nhau thì gắn `pair_disagree`.
   - Chọn ô chính theo nhãn chứa đúng từ IN/OUT, hoặc theo `in_guess`/`out_guess` của Vision.
   - Đo bằng replay hai lượt.
2. **Tách học nhận dạng khỏi học vị trí**.
   - Mọi review (kể cả `ambiguous`/`unlocalized`) đều ghi vào một "cụm màn hình": vân tay, đặc trưng Vision, bộ nhớ dòng Vision.
   - Màn OCR không đọc được số (keno) được một template chỉ-Vision, như ADR-027 đã làm cho seed.
3. **Học âm + học đơn vị**.
   - k lần sửa liên tiếp → `relearning`; template đó không thắng match khi có template khác trích đúng.
   - Sửa chỉ khác ×100 → lớp đè `unit`, giống ADR-020.
4. **Matcher**.
   - Thay biên giữa template bằng láng giềng gần trên các mẫu đã duyệt. Mơ hồ chỉ khi các láng giềng **cho đáp án khác nhau**.
   - Thay `screen_group_key` băm cứng bằng độ giống mờ.
   - Giảm trọng số `geom`. Cân nhắc thêm đặc trưng Vision.
5. **Hồi quy chéo**: trước khi lưu template/phiên bản mới, chạy lại trên các ảnh đã duyệt mà template mới sẽ thắng match.
6. Dùng **replay hai lượt** làm chỉ số chính của vòng học. Mục tiêu: lượt 2 tiến gần số ảnh mà OCR/Vision thực sự có số đúng.
