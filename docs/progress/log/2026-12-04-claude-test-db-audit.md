# 2026-12-04 — claude — Kiểm duyệt toàn bộ job đã kiểm thử trên DB dev

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit
- **Yêu cầu**: "kiểm duyệt qua các mẫu ảnh đã kiểm thử và những lượt cần review". Trước đó chủ dự án báo màn hình "Bill (TotalBill)" trích đúng IN nhưng OUT hay sai hoặc trống, dù đã sửa và xác nhận.
- **Cách làm**: đọc `data/specsnap.db` ở chế độ chỉ đọc, không sửa DB.
  - Số máy trả **lần đầu** lấy từ check `reprocessed` ("trước đó …"); nếu job không có check này thì lấy `fields` hiện tại.
  - Đáp án = `values` của review cuối (với xác nhận thì là số máy trả).
  - Script để ở scratchpad (`audit.py`, `audit2.py`, `bill3.py`), không commit.

## Tổng quan
- **139 job**, tất cả `completed` và **đã review hết** (không còn job chờ duyệt).
- **Lần đầu đúng cả hai: 57/139 (41%).**

  | Trường | Đúng | Rỗng | Sai đơn vị (gấp 100) | Chỉ lệch làm tròn | Sai |
  |---|---|---|---|---|---|
  | IN | 93 | 23 | 12 | — | 11 |
  | OUT | 61 | 24 | 15 | 16 | 23 |

- **Không thấy cải thiện theo thời gian.** Số job đúng cả hai trong mỗi nhóm 20 job, theo thứ tự: 7, 13, 9, 9, 4, 6, 9 (nhóm cuối 9/19). Vòng học chưa hội tụ.
- **Theo nguồn của lần trả đầu:**

  | Nguồn | Đúng cả hai |
  |---|---|
  | seed `red_table` | 13/14 |
  | seed `red_numeric` | 6/10 |
  | seed `slot_audit` | 4/7 |
  | template học | 30/82 |
  | Vision tổng quát (`generic`) | 4/24 |

- **Template đang dùng: 27 template học** (25 `learning`, 2 `auto`).
  - **22/27 dùng `positional` cho cả IN lẫn OUT.** Chỉ 4 template dùng `row_anchor` cho cả hai.

## Phát hiện chính (xếp theo tác động)
1. **`row_anchor` luôn lấy ô số ngoài cùng bên phải của hàng**
   - Màn hình nhiều cột (Bill: `ACO 4378 | Ticket out 0 | B 15578`) nên rule theo nhãn lấy nhầm cột, trượt hồi quy, và học lùi về `positional`.
   - `positional` kèm `structure_signature` = chuỗi kiểu của **toàn bộ** ô số. OCR mỗi ảnh đọc thiếu hoặc thừa ô, nên vị trí lệch: OUT rơi vào ô `0` hoặc rỗng.
   - Gặp ở: Bill (19 ảnh, OUT đúng lần đầu 6), "Master Accounting" (`$…`, `88.27%`; khoảng 25 ảnh, rải ra khoảng 9 template, phần lớn lần đầu ra `out=0`), bảng "COIN RATE / TOTAL" (khoảng 9 template).
   - Đo thử trên 18 ảnh Bill với cách "số ngay sau nhãn, trước nhãn kế":

     | Cách | IN đúng | OUT đúng |
     |---|---|---|
     | Hiện tại (ô phải cùng) | 1/18 | 2/18 |
     | Số ngay sau nhãn | **15/18** | **11/18** |

     OUT còn hụt khi OCR không đọc ra chữ `ACO` (nhãn 3 ký tự, bị lóa) hoặc ảnh nghiêng làm gộp hàng.
2. **Sửa → phiên bản mới → ảnh sau vẫn sai** (vòng lặp)
   - Hồi quy chỉ so giá trị, không xét cờ `structure_mismatch`. Vì vậy mỗi lần sửa lại thêm một phiên bản với chữ ký khớp đúng ảnh đó (VD `tpl_01M8ZGC56Q…` lên v4), còn ảnh kế tiếp lại trượt.
   - Cùng một màn hình bị chia ra nhiều template (Bill 4, COIN RATE khoảng 9, Master Accounting khoảng 9), nên không template nào gom đủ mẫu để lên `auto`.
3. **Sai đơn vị (gấp 100) ở lần đầu: 15 ảnh**, chủ yếu bảng "COIN RATE / TOTAL" (`1914500` → `19145`) và LoL handpays.
   - Vision tổng quát trả nguyên số cent.
   - Template học cho màn hình này lại bị tách nhiều bản (do lỗi 1), nên ảnh mới thường không khớp template đã biết đơn vị.
   - Ảnh `TNANW941` còn trả `out=0.3385`: rule lấy nhầm ô phần trăm `33.85`.
4. **Seed `red_numeric` nhận nhầm** 4 ảnh khác loại (Bill, COIN RATE) và trả số sai mà không báo: `in=0` hoặc rỗng, `out=65000`.
5. **Chỉ lệch làm tròn: 16 trường OUT.** Phần lớn ở luồng Vision tổng quát và Meters. Phần template đã xử lý bằng ADR-020, đã áp `relearn-rounding` lên DB.

## Các lượt review chưa học được (review cuối)
- **`unlocalized` 18 ảnh.** Đa số là LCD keno/meters (`$… .10`, `.55`, `.70`): OCR không đọc ra chuỗi số đáp án nên không học được rule OCR (đúng thiết kế); bộ nhớ Vision (ADR-019) chỉ học được khi chạy bóng.
  - 3 ảnh Bill/COIN RATE lẽ ra học được: OCR có đọc ra số OUT, nhưng không đọc ra số IN.
- **`ambiguous` 8 ảnh chưa chọn ô.** Đều là ảnh cũ, trước khi `/ui` có bước chọn ô (ADR-017). Số khớp nhiều ô (cùng số ở hai cột, hoặc vừa dollar vừa cent).
- **`conflict` 3 ảnh** (Bill `EZB2MX3F`, Meters `TFG6KVM5`, Master Accounting `1HJWMGY8`) và **`recorded` 2 ảnh** (giá trị cũ, trước ADR-018, trên seed `red_numeric`).
- Không phát hiện review nào có dấu hiệu người dùng gõ nhầm số (đối chiếu chuỗi OCR). Chưa đối chiếu với ảnh gốc.

## Nhóm chạy tốt
- **Theo seed:** `red_table` 13/14.
- **Theo template học:**
  - "InsertCoin / RefundCredits" 11/11;
  - `tpl_01M8ZAMJATY9A2TGP5P0WV3AFP` 6/6;
  - `tpl_01M8ZJRWQP5X8HV9ZV8WJ4REPP` 5/6.

  Điểm chung: nhãn và số nằm cùng một ô (`Nhãn:giá trị`), hoặc bố cục ổn định.

## OCR hụt số: do OCR hay do ảnh? Vision một mình đúng tới đâu?
- **OCR đọc ra đúng chuỗi số đáp án ở 248/278 trường (89%)**; hụt hẳn 21, đọc sai 1–2 chữ số 9. Lỗi chính của hệ thống nằm ở bước chọn ô (lần đầu đúng 41%), không phải ở OCR.
- **Ảnh lưu trong hệ thống đều chỉ khoảng 450×600 px (PNG).**
  - Server không thu nhỏ ảnh (đã kiểm). Ảnh được tải lên đã nhỏ sẵn: nhiều khả năng là ảnh chụp lại màn hình điện thoại / ảnh nén, không phải ảnh gốc từ camera.
  - Màn hình máy chỉ chiếm một phần khung, nên chữ số cao khoảng 5–8 px.
- **Thử OCR lại 19 ảnh lỗi** (phóng 2–3 lần, CLAHE, đảo màu):
  - **6 ảnh cứu được**, chủ yếu Bill bị mờ. Đây là phần do cách chạy OCR, có thể sửa bằng tiền xử lý.
  - **13 ảnh không cứu được**: LCD "TERMINAL AUDIT" (keno), Meters chụp xa, bộ đếm "COUNTER" bị phản chiếu. Đây là phần do ảnh: thông tin đã mất. Đã xem tận mắt 3 ảnh: số gần như không đọc nổi.
- **Vision một mình**: chỉ dùng cache spike (102 ảnh, prompt đọc mọi dòng), so với đáp án người dùng, không xét OCR.
  - Có dòng mang đúng số: 186/204 trường; 90/102 ảnh đủ cả hai trường.
  - Đoán thẳng IN/OUT:
    - đúng y nguyên: 70/204 trường; 23/102 ảnh đúng cả hai;
    - đúng sau quy đổi cent hoặc làm tròn: 67/102 ảnh.
  - Lỗi khi đoán thẳng (theo trường):

    | Loại lỗi | Số trường |
    |---|---|
    | Cần ÷100 (cent) | 56 |
    | Chọn nhầm dòng | 30 |
    | Cần làm tròn | 19 |
    | Không đoán | 19 |
    | **Đọc sai chữ số** | **10 (5%)** |
  - Vision đọc được 18 trường mà OCR hụt. Ngược lại, có 13 trường OCR đúng mà Vision không ra dòng đúng, nên vẫn cần hai nguồn (ADR-008).
- Vài ca Vision lệch đáp án trên ảnh rất nhỏ: Meters `4W723CYX` (6920 so với 8820), `NK0E4RXP`, Attendant `KZT8W0JB`. Nên xem lại ảnh gốc để loại trừ khả năng nhập nhầm.
- 37 job mới nhất chưa có Vision cache (chưa gọi thêm API).

### Bổ sung: 5 ảnh chủ dự án gửi lại (3 ảnh 1280×1280, 2 ảnh khoảng 450 px)
- **LoL MISC CREDIT:**
  - Ảnh nhỏ 445×371: OCR đọc sai chữ số (`380586` thay vì `380500`, `3895` thay vì `3805`). Phóng ×2 thì đọc đúng `3805`.
  - Ảnh lớn 1280: OCR đọc đúng hết.
- **COUNTER, ảnh 1280:** ảnh rõ nhưng OCR vẫn hụt. Font chữ số giãn rộng nên engine tách thành từng chữ số rời (`6`, `8`, `4`). **Nén ngang ảnh còn 0,6** thì đọc đủ `006874` / `000000` / `006340` cùng nhãn COIN / PAYOUT / KEYOUT. Đây là lỗi engine, sửa được bằng tiền xử lý.
- **Master Accounting, ảnh 1280:** OCR đọc đủ nhãn và số (`Total In $796.00`, `Total Out $648.61`), nhưng chưa có template (nhận dạng 0,63, rơi về Vision tổng quát). Màn này mỗi hàng chỉ có một cặp nhãn–số, nên `row_anchor` sẽ học được.
- **COIN RATE (447×588):** OCR đủ; hệ thống trả đúng 19125 / 10356, nhưng rule là `positional`.
- **Cần chủ dự án xác nhận:** job `NJ6TZ1VP` và `YEB24AVB` (LoL MISC) được xác nhận OUT = `389329` / `137114` (số cent thô). [ADR-006](../../DECISIONS.md) quy định OUT LoL = TOTAL HANDPAYS cent, `truncate` → `3893` / `1371`. Template `tpl_01M906EDY9…` vì vậy đã học OUT đơn vị dollar.
- **Đã sửa (chủ dự án chốt "3893 (theo ADR-006)")**:
  - Sao lưu trước khi sửa: `data/backups/specsnap-before-lol-fix-2026-12-04.db`.
  - Tắt template `tpl_01M906EDY9…`: OUT học theo dollar, IN lấy theo hàng DROP BOX. Lý do ghi ở `settings.disabled_reason`.
  - 3 mẫu cũ của 2 job: ghi lại đáp án đúng (3805 / 3893 và 2365 / 1371) và chuyển trạng thái `conflict`, để không còn được dùng làm mẫu học.
  - Review lại 2 job theo đúng luồng API (reviewer `claude-maintenance`):
    - `YEB24AVB` → `linked` vào seed `lol`, xử lý lại ra 2365 / 1371;
    - `NJ6TZ1VP` (ảnh nhỏ) → `ambiguous`: 389329 nằm ở 2 hàng, nên không học.
  - Kiểm tra lại: ảnh 1280 px nhận đúng `seed:lol` (điểm 1.00) và ra 2365 / 1371. Ảnh nhỏ không còn khớp template sai, nay chuyển sang Vision tổng quát.
- Dấu ngày giờ in lên ảnh ("November 30, 2026 8:19 PM") bị OCR đọc thành chữ; vùng này nằm ngoài màn hình máy (ADR-005).

## Đề xuất (chưa làm)
0. Tải **ảnh gốc độ phân giải đầy đủ** từ camera (không chụp lại màn hình, không nén). Cổng chất lượng báo `needs_review` khi cạnh dài < ~1000 px hoặc chữ số quá nhỏ. OCR thêm biến thể phóng to + CLAHE (cứu 6/19 ảnh lỗi).
1. `row_anchor` thêm chế độ "số kế sau nhãn"; khi học, thử chế độ này trước `positional`. Seed hiện có giữ nguyên.
2. Rule dự phòng "số ngay trước nhãn X" khi OCR không đọc được nhãn chính.
3. Hồi quy không nhận rule `positional` báo `structure_mismatch` trên mẫu cũ, và nới chữ ký (chỉ xét vùng quanh ô, không xét toàn màn hình).
4. Sau khi sửa: học lại các template Bill / Master Accounting / COIN RATE từ mẫu đã duyệt, gộp mỗi màn hình về một template, chạy replay và ghi số liệu. Bước này sửa DB, sao lưu trước.
5. Gỡ các ca `ambiguous` cũ bằng cách chọn ô trên `/ui` (người dùng làm).

## Tài liệu đã cập nhật
- [x] STATUS.md  - [ ] ROADMAP.md  - [ ] CHANGELOG.md  - [ ] DECISIONS.md
