# 2026-12-04 — claude — Kiểm duyệt đợt test 100 ảnh

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit (sau `edc3a1e`; ADR-017 cũng chưa commit)
- **Giai đoạn ROADMAP**: Giai đoạn 2/2b
- **Yêu cầu**: Chủ dự án đã test 102 ảnh qua `/ui` (`SPECSNAP_MATCH_SELECT=true`, có Vision), xác nhận/sửa từng ảnh. Kiểm duyệt các ca, xác định điểm nghẽn, đề xuất cải thiện. Chỉ phân tích, **không sửa code, chỉ đọc DB**.

## Cách đo
- Đọc `data/specsnap.db` ở chế độ read-only. Lần trích **đầu** lấy từ `fields` (hoặc từ chi tiết check `reprocessed` "trước đó in=… out=…" nếu job đã được xử lý lại sau khi học). Đáp án = `values` của review cuối.
- "OCR đọc được đáp án" = `localize(text_lines, đáp án)` ≠ `none`.
- Script nằm trong scratchpad của phiên (`audit100.py`, `audit100b.py`), không đưa vào repo.

## Số liệu
- 102 job, tất cả `completed`, tất cả có review; 135 review (73 job review 1 lần, 29 job ≥ 2 lần).
- Lần trích đầu: **đúng cả hai 42**, đúng một 25, sai/lẫn 24, trống cả hai 11. Theo trường: IN đúng 63/102, OUT đúng 46/102.
- Theo nguồn:

| Nguồn | n | Đúng cả hai |
|---|---|---|
| Template học khớp (`matched`) | 26 | 19 |
| Seed khớp | 23 | 16 |
| Không khớp, dưới ngưỡng | 40 | 5 |
| Không khớp, mơ hồ | 13 | 2 |

- Loại lỗi (204 trường): đúng 109; trống 35; **sai đơn vị ×100 21**; **không bỏ phần thập phân 13**; đọc sai 1 chữ số 7; ra `0` 6; số khác 13. Nhánh Vision tổng quát: 20/21 lỗi ×100 và 9/13 lỗi thập phân → Vision đọc đúng chữ số, sai ở **chuẩn hóa**.
- OCR định vị được đáp án: IN unique 51 / ambiguous 35 / none 16; OUT unique 46 / ambiguous 46 / none 10. **17 ảnh** có ít nhất một trường OCR không đọc ra (LCD chấm "1986-99 LEISURE TIME", bộ đếm 7 đoạn "06473", "$6,520.00" đọc nhầm).
- Kết quả học (135 review): reinforced 40, **ambiguous 37**, learned 33, **unlocalized 19**, conflict 4, recorded 2.
- 33 template (4 seed, 29 học). **22 template học chỉ có 1 mẫu và chưa từng được khớp lại**; chỉ 7 template học từng được khớp lại. Có các cặp template giống nhau 0.80–0.89 (vd `…6CZSD1`/`…81ZNC4` 0.86, `…Y4M2PN`/`…BYDPKE` 0.89) nhưng vẫn tách riêng.
- Độ chính xác lần đầu theo từng nhóm 20 ảnh: 7 → 13 → 9 → 9 → 4/20, **không tăng dần** (loại màn hình mới liên tục xuất hiện và template đã học ít được khớp lại).
- Độ trễ: total p50 3.8 s / p90 8.0 s / max 15.5 s; OCR p50 1.5 s.
- `usage_events.used_llm = 0` cho cả 102 job dù 53 job có gọi Vision: không có code nào ghi trường này.

## Điểm nghẽn (xếp theo số ảnh ảnh hưởng)
> **Đính chính (cùng ngày, sau khi đo bằng replay — [nhật ký](2026-12-04-claude-template-store-replay.md))**: mục 1 bị đánh giá quá tay. Trong các ảnh rơi về Vision, chỉ khoảng 5 ảnh là đã có sẵn template trích đúng. Phần lớn còn lại là loại màn hình lần đầu gặp, OCR không đọc được số, hoặc rule `positional` không áp được sang ảnh chụp khung khác.

1. **Nhận dạng loại màn hình**: 53/102 ảnh không khớp template nào (40 dưới ngưỡng, 13 mơ hồ), kể cả các loại đã học (màn hình RECORD: điểm 0.46–0.64 dù đã có template `auto`). Nguyên nhân: mỗi template chỉ có 1 dấu vân tay; ngưỡng 0.7 chỉnh trên 12 ảnh; template trùng chia điểm. Hậu quả dây chuyền: mỗi lần không khớp lại sinh template mới, nên càng trùng.
2. **Chuẩn hóa ở màn hình lạ**: profile Vision tổng quát cố định `unit: dollar, rounding: unknown` nên trả `1914500` (đúng ra 19145, đơn vị cent) và `1798.50` (đáp án 1798). 34/204 trường sai chỉ vì chuẩn hóa.
3. **OCR không đọc được số** trên một số loại màn hình (17 ảnh): không học được (ra `unlocalized`), và cũng không bao giờ `accepted` được vì Vision không được là nguồn duy nhất.
4. **Gánh nặng chọn ô**: 37/135 review ra `ambiguous`, vì cùng một số xuất hiện ở nhiều ô (cột "3 P" = "TOTAL", nhiều dòng cùng giá trị OUT).
5. **Rule học dễ gãy**: nhiều trường dùng `positional`, ăn theo thứ tự ô nên gãy khi khung cắt khác; neo học giữ nguyên lỗi OCR (`TOTSLIN`, `TOTAI OUT`, `OTALIN`, `ACI`); nhãn dính số trong một ô (`InsertCoin:214186token(s)`) không derive được, và seed `red_table` trả `0`. Có 4 ca `conflict` và vài ca template học áp nhầm sang màn hình khác (IN 15792 thay vì 4542).

## Quyết định / phát hiện cần chủ dự án xác nhận
- **Có thể mâu thuẫn với ADR-007**: đáp án người dùng bỏ phần thập phân ở nhiều loại màn hình không phải LoL (slot_audit, terminal 1986-99, Attendant…), ví dụ `4525.49 → 4525`, `417.60 → 417`. ADR-007 hiện ghi `truncate` chỉ áp dụng cho LoL. Đã báo, chưa sửa gì. Nếu đây là quy tắc của khách thì nó trả lời Q-010.

## Đề xuất (chưa làm)
- Bước 0: dựng **bộ replay** từ 102 ảnh đã review (dùng lại `text_lines` đã lưu + đáp án, phát lại theo thứ tự upload, đo tỉ lệ đúng ở lần đầu và số lần phải sửa) để đo mọi thay đổi bên dưới mà không phải chạy lại OCR hay Vision.
- P1: template nhiều dấu vân tay + gộp template trùng + khi không khớp thì **thử rule** của top-k template (chỉ nhận khi rule cho ô hợp lệ, không mơ hồ, và các template ứng viên cho cùng kết quả).
- P2: chốt quy tắc làm tròn với khách; ở màn hình lạ, không trả `value` khi chưa rõ đơn vị (gắn cờ `unit_unknown`, giữ `raw`).
- P3: cắt + phóng màn hình trước OCR (Giai đoạn 2), thử engine/model OCR thứ hai cho LCD/7 đoạn; locator `inline` cho kiểu "nhãn:số" trong cùng một ô.
- P4: gom giả thuyết qua nhiều mẫu khi chọn ô; hợp nhất neo qua các mẫu.
- P5: chấm tin cậy trước khi cho `accepted`; sửa ghi `used_llm`.

## Kiểm chứng
- Chỉ đọc DB; không chạy test (không đổi code).

## Tài liệu đã cập nhật
- [ ] STATUS.md  - [ ] ROADMAP.md  - [ ] CHANGELOG.md  - [ ] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [ ] API/PIPELINE/LABELS

## Việc tiếp theo / bàn giao
- Chờ chủ dự án chọn hướng (đề xuất: Bước 0 + P1 trước) và xác nhận quy tắc làm tròn.
