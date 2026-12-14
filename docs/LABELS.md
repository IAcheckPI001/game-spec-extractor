# Nhãn (labels) — cấu hình, chiến lược định vị, quy trình thêm nhãn

> Cập nhật lần cuối: 2026-12-14 · Profile LoL và Keno v2 theo ADR-037.
> Profile nằm tại `src/specsnap/labels/<label>.yaml`. Liên quan: [PIPELINE.md](PIPELINE.md)
>
> **Từ [ADR-010](DECISIONS.md):** client chỉ gửi ảnh, không cần nhãn. Profile YAML (`keno`, `lol`) trở thành **template khởi tạo (seed)**; các loại màn hình khác do hệ thống **tự học** từ xác nhận/sửa số của người dùng và lưu ở DB (`screen_templates`). Mục 4 dưới đây là quy trình onboard **thủ công** (tùy chọn, dùng cho seed hoặc khi cần chốt quy tắc với khách); luồng mặc định cho loại màn hình mới là học tự động (mục 5).

## 1. Danh mục nhãn

| Nhãn | Màn hình | IN | OUT | Locator | Trạng thái | Ghi chú |
|---|---|---|---|---|---|---|
| `keno` | TERMINAL AUDIT (nhiều màu, font pixel) | `CASH IN`, cột MASTER | `CASHOUT`, cột MASTER | `pixel_column` | `draft` | Làm tròn chưa chốt ([Q-001](OPEN_QUESTIONS.md)) |
| `lol` | MISC CREDIT METER (nền xanh) | `TOTAL BILLS IN $` | `TOTAL HANDPAYS` (cent, truncate) | `row_anchor` | `draft` | |
| *(bảng đỏ)* | Bảng thống kê nền đỏ (`Total Profit`, `Insert Coin`, `Refund Credits`...) | `Insert Coin` *(đề xuất, chưa xác nhận)* | `Refund Credits` *(đề xuất)* | `row_anchor` | chưa tạo | Học tự động; chờ xác nhận ([Q-002](OPEN_QUESTIONS.md)) |
| *(bảng Meters)* | Bảng xanh "Meters" + "Events / History" | `Total In` *(đề xuất)* | `Total Out` *(đề xuất)* | `row_anchor` | chưa tạo | Làm tròn chưa rõ |
| *(bảng Bill)* | Bảng xanh "Bill (TotalBill)" | `Coin in` hoặc `A` *(mơ hồ)* | `ACO` hoặc `B` *(mơ hồ)* | `row_anchor` | chưa tạo | Cần khách xác nhận cặp đúng |
| *(slot audit overlay)* | Menu kiểm toán phủ lên màn hình slot, **không thấy chữ nhãn** | Số đầu sau 3 dòng `%` | Số đầu sau chuỗi `$0.00` | `positional` | chưa tạo | 2 mẫu đã xác nhận: (2250, 824), (13160, 7323) |

Trạng thái nhãn seed: `draft` (đang phát triển/đánh giá) → `active` (dùng thật) → `disabled`. Trạng thái template tự học (`learning` / `auto` / `relearning`): xem mục 5.

### Giá trị mẫu đã xác nhận với khách

| Nhãn | Ảnh | Raw IN | Raw OUT | IN | OUT |
|---|---|---|---|---|---|
| keno | máy 8 | `6980.00` | `4684.10` | 6980 | 4684 |
| keno | máy 9 | `13765.00` | `7089.xx` | 13765 | 7089 |
| lol | máy 11 | `2917` | `200179` | 2917 | 2001 |
| *(slot audit overlay)* | ảnh 1 | `$2,250.00` | `$824.31` | 2250 | 824 |
| *(slot audit overlay)* | ảnh 2 | `$13,160.00` | `$7,323.44` | 13160 | 7323 |

> Hai mẫu *slot audit overlay* do người dùng xác nhận trong phiên thiết kế. Cả hai chỉ có phần lẻ < .50 nên **chưa phân biệt được `truncate` với `round_half_up`** → `rounding: unknown` cho đến khi có mẫu phần lẻ ≥ .50.

## 2. Schema profile

```yaml
label: <string, a-z0-9_, duy nhất>
version: <int, tăng mỗi lần đổi>
status: draft | active | disabled
display_name: <string>
description: <string, mô tả màn hình để người onboard hiểu>

screen:
  title_anchor: [<string>, ...]     # bắt buộc: chữ cố định nhận diện màn hình; cứu ca matcher sát ngưỡng (ADR-027); cũng so với tiêu đề Vision đọc ở màn hình lạ (ADR-040)
  supporting_text: [<string>, ...] # tùy chọn cho pixel_column, cần đủ các cụm và tiêu đề cột khi mất tiêu đề màn hình; so gần đúng, chấp nhận nhầm 1/I, 0/O... (ADR-040)
  dominant_color: <tên màu | null>  # tùy chọn: "blue", "red", ...
  aspect_ratio: <float | null>      # tùy chọn: rộng/cao màn hình

fields:                             # luôn đúng 2 khóa: in, out
  in:  <FieldSpec>
  out: <FieldSpec>

thresholds:
  field_accept: <0..1>              # ngưỡng chấp nhận tự động, hiệu chỉnh theo eval
```

### FieldSpec

| Khóa | Bắt buộc | Mô tả |
|---|---|---|
| `locator` | ✔ | `row_anchor` \| `next_to_label` \| `pixel_column` \| `table_cell` \| `line_order` \| `region` \| `positional` (xem mục 3) |
| `label` | với `next_to_label` | Tên dòng đầy đủ đã học cho trường này. Bỏ khoảng trắng và khác biệt hoa/thường khi đối chiếu. |
| `position` | với `positional` | `{after: [kind...], skip: [kind...], index: n}` trên danh sách ô số theo thứ tự đọc; `kind` ∈ `P` (%), `Z` (tiền = 0), `M` (tiền), `N` (số/`N/A`). `after` = dãy kiểu liên tiếp làm mốc; `skip` = kiểu bị bỏ qua sau mốc; `index` tính từ 0. Template tự học dùng dạng `{kind: K, rank: r}` = ô kiểu K thứ r, kèm chữ ký nới: đoạn Z/P chịu ±1 ô, hai đầu được thêm/bớt ô Z/P, đoạn M/N giữ đúng số lượng ([ADR-026](DECISIONS.md)). `structure_signature` (**bắt buộc**, ADR-012) = regex khớp toàn bộ chuỗi kiểu của mọi ô số, VD `"N{8}"`; sai → `structure_mismatch` (cần duyệt). Ô Z gồm cả `$0.00` bị OCR đọc lệch: `S0.00`, `$O.00`, rác không-ASCII phía trước, đọc ngược `00'05` ([ADR-025](DECISIONS.md)) |
| `column` | | Với `positional`: `main` → chỉ đếm cột số chính, tức nhóm ô chồng nhau theo chiều ngang đông nhất. Bỏ số lẻ ngoài cột như số huy hiệu ở mép. Template tự học ưu tiên dùng ([ADR-025](DECISIONS.md)) |
| `pair` | | Ô cặp ([ADR-025](DECISIONS.md), [ADR-029](DECISIONS.md)): vị trí thứ hai hiển thị cùng một đại lượng. Dùng cùng khóa locator, có thể có `unit` riêng (VD ô cent cạnh ô đô), không có `rounding`. Khi trích, hai ô phải khớp (bên còn phần lẻ cắt/làm tròn ra bên kia cũng tính là khớp); lệch thì gắn `pair_disagree`; một ô không ra số thì dùng ô kia kèm `pair_missing`. Bộ học tự điền khi số khớp đúng hai ô, trừ khi cả hai nhãn đều gọi tên trường hoặc một nhãn gọi tên trường kia |
| `rounding` | ✔ | Thêm giá trị `unknown` cho template tự học (xem dưới) |
| `row_anchor` | với `row_anchor`, `table_cell`, `pixel_column` | Danh sách chữ nhãn dòng chấp nhận (biến thể chính tả) |
| `fallback_suffix`, `preceding_anchor` | tùy chọn cùng nhau | `row_anchor` chỉ thử khi không có ứng viên chuẩn. LoL v2 yêu cầu đuôi `BILLS IN` ngay dưới `TOTAL DROP BOX`, đúng một ô số ở cuối dòng và nhãn đầy đủ khớp ít nhất 0,75. Gắn `weak_row_anchor`. |
| `exclude_rows` | | Nhãn dòng dễ nhầm, phải loại trừ. Dòng bị loại khi khớp cụm loại trừ tốt hơn khớp neo, **hoặc** cùng vượt ngưỡng 0.85 nhưng toàn bộ nhãn dòng giống cụm loại trừ hơn giống neo (VD neo `TOTAL IN`, loại trừ `TOTAL IN COIN` — [ADR-017](DECISIONS.md)). Template tự học tự điền từ các dòng đối thủ |
| `column_header` | với `table_cell`, `pixel_column` | Tiêu đề cột, VD `MASTER` |
| `column_rows`, `row_index` | với `pixel_column` | Số hàng cố định và chỉ số từ 0. Hai trường phải cùng cột và số hàng, ở hai chỉ số khác nhau. Keno v2 dùng 6 hàng, IN ở 0 và OUT ở 1. |
| `line_index` / `expected_lines` | với `line_order` | Dòng thứ mấy (1-based) / tổng số dòng kỳ vọng |
| `region` | với `region` | `[x, y, w, h]` tỉ lệ 0..1 trên màn hình đã nắn |
| `parser` | ✔ | `integer` \| `decimal` \| `money` \| `integer_or_na` |
| `raw_format` | ✔ | Regex khớp toàn bộ chuỗi raw |
| `unit` | ✔ | `dollar` \| `cent` \| `credit` \| `token` \| ... |
| `rounding` | ✔ | `none` \| `truncate` \| `round_half_up` \| `drop_fraction` \| `unknown` (**theo từng trường**; `unknown`: raw có phần lẻ → `rounding_unknown`; `drop_fraction`: bỏ phần lẻ < .50, ≥ .50 → `rounding_unknown`). Trường `unknown`/`TBD`/`drop_fraction` học được từ số người dùng sửa; với seed, kết quả học nằm ở lớp đè `screen_templates.settings.overrides`, YAML không đổi ([ADR-020](DECISIONS.md)) |
| `min` / `max` | | Khoảng hợp lệ của `value` |
| `history` | | `{non_decreasing: true, max_delta: <số>}` — chỉ chạy khi có `machine_id` |

Profile được validate bằng JSON Schema (`src/specsnap/labels/schema.json`, Giai đoạn 2) khi load; sai schema → không khởi động được.

## 3. Chiến lược định vị (locator)

| Locator | Dùng khi | Cách hoạt động | Ví dụ |
|---|---|---|---|
| `row_anchor` | Danh sách "Tên: giá trị", một cột giá trị | Tìm dòng text khớp `row_anchor` → lấy text box bên phải cùng hàng | LoL |
| `next_to_label` | Nhiều cặp nhãn–số trên cùng hàng | Tìm một nhãn duy nhất. Đọc số cùng ô sau nhãn hoặc ô số ngay kế bên phải. Gặp nhãn khác hoặc thiếu số thì dừng. | Các template cùng chọn tên dòng, kể cả trên Bill |
| `pixel_column` | Bảng chữ điểm ảnh có vạch xanh và chữ sáng ngả vàng | Tìm tiêu đề cột duy nhất, đo dải chữ giữa hai vạch, OCR từng ô theo nhiều biến thể. Thiếu tiêu đề chính xác hoặc nhãn dòng đối chiếu thì gắn `column_position` ([ADR-037](DECISIONS.md)). | Keno (cột MASTER) |
| `table_cell` | Bảng nhiều cột có tiêu đề | Như `row_anchor` + lấy ô có tâm x nằm trong cột của `column_header` | Thiết kế tổng quát, chưa cài |
| `line_order` | Màn hình chỉ có số, không có chữ nhãn | Tách dòng trong vùng bảng → lấy dòng thứ `line_index`; bắt buộc đúng `expected_lines` | Bảng đỏ chỉ số (nếu khách cần) |
| `region` | Bố cục cố định tuyệt đối, không có anchor | Cắt vùng tỉ lệ trên màn hình đã nắn | Dự phòng |
| `positional` | Cột số không thấy chữ nhãn (bị che/cắt), nhưng cấu trúc ổn định | Đọc các ô theo thứ tự, lọc theo **chữ ký cấu trúc** (chuỗi kiểu ô `$`/`%`/chữ), lấy ô theo chỉ số tương đối so với mốc cấu trúc; bắt buộc chữ ký cấu trúc khớp, nếu không → `needs_review` | Slot audit overlay |

**Thêm chiến lược mới** khi một nhãn không dùng được các chiến lược trên:
1. Tạo `src/specsnap/pipeline/locators/<name>.py` implement `Locator` ([PIPELINE.md](PIPELINE.md#2-tổng-quan)), đăng ký vào registry.
2. Mở rộng JSON Schema với các khóa cấu hình mới.
3. Unit test + thêm vào bảng trên + ADR nếu là thay đổi đáng kể.

Cấm rẽ nhánh theo tên nhãn trong code ([ADR-004](DECISIONS.md)).

## 4. Quy trình thêm nhãn mới

| # | Bước | Ai | Đầu ra / tiêu chí xong |
|---|---|---|---|
| 1 | Thu thập | Khách hàng | Điền [templates/label-onboarding.md](templates/label-onboarding.md): tên nhãn, mô tả vị trí IN/OUT, đơn vị, làm tròn; **≥ 30–50 ảnh** đa dạng góc/ánh sáng + IN/OUT đúng |
| 2 | Nhập dữ liệu | Đội SpecSnap | `datasets/<label>/images/` + `ground_truth.jsonl` ([định dạng](../datasets/README.md)) |
| 3 | Viết profile | Đội SpecSnap | `src/specsnap/labels/<label>.yaml`, `status: draft`; chọn locator, viết anchor/exclude/regex |
| 4 | Đánh giá | Eval harness | `python -m eval.run --label <label>` → báo cáo |
| 5 | Hiệu chỉnh | Đội SpecSnap | Lặp 3–4 đến khi `accepted_precision ≥ 99.5%`, `coverage ≥ 80%`; đặt `field_accept` |
| 6 | Kích hoạt | Đội SpecSnap | `status: active`, cập nhật bảng mục 1, CHANGELOG, nhật ký phiên |
| 7 | Theo dõi | Tự động | Dashboard tỷ lệ decision theo nhãn; ảnh đã review được bổ sung vào dataset (nếu khách cho phép) |

Đổi profile của nhãn đang `active` → tăng `version`, chạy lại eval, kích hoạt version mới; job cũ giữ `label_version` đã dùng.

## 5. Học loại màn hình mới tự động ([ADR-010](DECISIONS.md))

Luồng mặc định cho loại màn hình chưa có template:

| # | Bước | Ai | Kết quả |
|---|---|---|---|
| 1 | Gửi ảnh (không nhãn) | Người dùng | Màn hình lạ → trả ứng viên, `needs_review`, `confirmation_reason: unknown_screen` |
| 2 | Xác nhận hoặc gửi lại số đúng | Người dùng | Hệ thống định vị ngược trên `text_lines`, tạo template ở trạng thái `learning` |
| 3 | Gửi thêm ảnh cùng loại | Người dùng | Nhận dạng đúng loại, trích theo template; vẫn `confirmation_required` |
| 4 | Đủ ≥ `k`/`n` lần xác nhận đúng liên tiếp | Tự động | Template → `auto`: ảnh đạt ngưỡng được `accepted`, không cần xác nhận; vẫn lấy mẫu kiểm tra 5–10% |
| 5 | Khách sửa số ở trạng thái `auto` hoặc `learning` | Người dùng | Template → `relearning`: AI phân tích lý do, sửa, hồi quy, xử lý lại → `learning` |

Có thể "nâng" một template tự học thành seed viết tay (đặt tên nhãn, chốt quy tắc làm tròn với khách) bằng quy trình mục 4 khi cần.
