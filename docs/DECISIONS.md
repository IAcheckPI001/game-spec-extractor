# Nhật ký quyết định (ADR)

> Cập nhật lần cuối: 2026-12-28 · ADR-048

> Append-only: không sửa nội dung ADR đã `Accepted`; muốn thay đổi → tạo ADR mới với `Thay thế: ADR-xxx` và đổi trạng thái ADR cũ thành `Superseded`.
> Mẫu: [templates/adr.md](templates/adr.md)

| ID | Tiêu đề | Trạng thái | Ngày |
|---|---|---|---|
| ADR-001 | API bất đồng bộ với queue + webhook/polling | Accepted | 2026-12-02 |
| ADR-002 | Xác thực bằng API key kiểu OpenAI | Accepted | 2026-12-02 |
| ADR-003 | Chỉ trích xuất IN/OUT, không dùng công thức nghiệp vụ | Accepted | 2026-12-02 |
| ADR-004 | Pipeline chung, khác biệt theo nhãn nằm trong profile YAML + registry locator | Accepted | 2026-12-02 |
| ADR-005 | Không trích xuất dữ liệu ngoài màn hình máy | Accepted | 2026-12-02 |
| ADR-006 | Vị trí IN/OUT của Keno và LoL | Accepted | 2026-12-02 |
| ADR-007 | Làm tròn theo từng trường; truncate chỉ cho LoL | Accepted | 2026-12-02 |
| ADR-008 | Đa nguồn OCR; Vision LLM không bao giờ là nguồn duy nhất | Proposed | 2026-12-02 |
| ADR-009 | Chính sách lưu ảnh mặc định | Proposed | 2026-12-02 |
| ADR-010 | Nhận dạng loại màn hình từ ảnh (không cần nhãn) + học mẫu từ xác nhận của người dùng | Accepted | 2026-12-03 |
| ADR-011 | Lưu trữ bằng SQLite + thư mục cục bộ; hoãn Redis và PostgreSQL; chính sách dọn dữ liệu | Accepted | 2026-12-03 |
| ADR-013 | Vision LLM đề xuất IN/OUT cho keno; ảnh được phép gửi ra ngoài; cổng 3 lớp + kiểm chứng cục bộ | Thay một phần bởi ADR-037 | 2026-12-03 |
| ADR-012 | v1 chưa cắt/nắn màn hình: bảo đảm ADR-005 ở mức locator và cụm chữ | Accepted (tạm thời) | 2026-12-03 |
| ADR-016 | Vòng học v1: định vị ngược, suy ra rule, hồi quy, đếm lên `auto` (chưa tự duyệt) | Accepted, phần xác nhận lại được thay bằng ADR-022 | 2026-12-03 |
| ADR-015 | Luồng chỉ-có-ảnh: match chọn profile, màn hình lạ → Vision tổng quát (cờ `SPECSNAP_MATCH_SELECT`) | Proposed (thử nghiệm) | 2026-12-03 |
| ADR-014 | Tô đen tem QR bằng zxing-cpp, đặt sau cờ kiểm thử `SPECSNAP_STICKER_MASK` (mặc định off) | Proposed (thử nghiệm) | 2026-12-03 |
| ADR-017 | Gỡ mơ hồ khi học, khớp trọn nhãn và tự sinh `exclude_rows` | Phần chọn ô trên UI được thay bằng ADR-022 | 2026-12-04 |
| ADR-018 | Template nhớ nhiều dấu vân tay; sửa số mà template sẵn có trích đúng → gắn mẫu (`linked`); tách template từ seed / khi xung đột; gộp gần trùng | Accepted | 2026-12-04 |
| ADR-019 | Chấm tin cậy v1: tự duyệt khi OCR template và Vision đồng thuận (template `auto`); chạy bóng trước khi bật | Accepted (chạy bóng); phần tự duyệt thay bằng ADR-035 | 2026-12-04 |
| ADR-020 | Học cách làm tròn theo template từ số người dùng sửa (`drop_fraction`, hồi quy chặt); seed dùng lớp đè trong DB | Accepted | 2026-12-04 |
| ADR-021 | Dùng cặp nhãn đã học chung khi matcher báo mơ hồ | Accepted | 2026-12-07 |
| ADR-022 | Một lần review bằng IN/OUT, bộ học tự phân biệt ô bằng các ảnh đã duyệt | Accepted | 2026-12-07 |
| ADR-023 | Chọn 120 ảnh đối chứng trong cùng nhóm màn hình | Accepted | 2026-12-07 |
| ADR-024 | Mức 0: ảnh lạ dò các dòng Vision trong bộ nhớ dòng của mọi template | Accepted | 2026-12-07 |
| ADR-025 | Luật cặp ô cho màn hình in lặp số không nhãn; cột chính cho positional; đối thủ đồng thuận | Accepted | 2026-12-07 |
| ADR-026 | Positional tự học: hạng trong cùng kiểu ô + chữ ký cấu trúc nới cho ô 0/% | Accepted | 2026-12-07 |
| ADR-027 | Tiêu đề màn hình của seed cứu ca matcher bỏ cuộc sát ngưỡng | Thay một phần bởi ADR-037 | 2026-12-07 |
| ADR-028 | Ghi token Vision theo từng lần gửi và cộng dồn theo job | Accepted | 2026-12-07 |
| ADR-029 | Luật đa ô: một đại lượng in ở hai dòng có nhãn hoặc khác đơn vị được học làm cặp ô | Accepted | 2026-12-07 |
| ADR-030 | Tách học nhận dạng màn hình khỏi học vị trí ô: template chỉ-Vision khi OCR không học được rule | Accepted | 2026-12-07 |
| ADR-031 | Bộ nhớ vị trí trong cột cho nhánh Vision của template (keno) khi Vision không đọc được nhãn dòng | Accepted | 2026-12-07 |
| ADR-032 | Cấu hình học khi dịch vụ đang chạy | Thay một phần bởi ADR-036 | 2026-12-08 |
| ADR-033 | Dọn kho template có cổng "không tệ đi": gộp học→học, gộp về seed, tắt rule hỏng | Accepted | 2026-12-08 |
| ADR-034 | Webhook GoScan qua SQLite outbox, giới hạn tổ chức và khóa live | Accepted | 2026-12-10 |
| ADR-035 | Hai pha theo template: `learning` có Vision, `auto` chỉ OCR và tự duyệt; 10/10 lên `auto`, sửa → `relearning` 3/3 | Thay một phần bởi ADR-036 | 2026-12-14 |
| ADR-036 | Chỉ đếm OCR của lần trích đầu, kiểm SHA và vô hiệu hóa dự đoán cũ | Accepted | 2026-12-14 |
| ADR-037 | Khôi phục nhãn LoL và đọc hai ô Keno bằng OCR cục bộ | Accepted | 2026-12-14 |
| ADR-038 | Chọn nhà cung cấp Vision theo cấu hình: Anthropic (mặc định) hoặc OpenAI bằng API key | Accepted | 2026-12-14 |
| ADR-039 | Mức 0 chỉ dùng bộ nhớ dòng của template giống màn hình (điểm ≥ 0,4) | Accepted | 2026-12-14 |
| ADR-040 | Nhận dạng màn hình khi OCR đọc kém: chữ phụ gần đúng và tiêu đề do Vision đọc | Accepted | 2026-12-14 |
| ADR-041 | Số do OCR đọc được trả ngay; Vision đối chiếu ghi bổ sung sau khi job đã `completed` | Accepted | 2026-12-24 |
| ADR-042 | Mức suy luận Vision Anthropic cấu hình được, mặc định `low` | Accepted | 2026-12-24 |
| ADR-043 | Matcher mơ hồ: dùng template đọc sạch theo chữ nhãn khi không template nào đọc ra số khác | Accepted | 2026-12-26 |
| ADR-044 | Khử nghiêng trước khi ghép nhãn với số | Accepted | 2026-12-27 |
| ADR-045 | Đọc ảnh bằng một lượt model kèm thẻ màn hình học từ xác nhận (tắt mặc định) | Accepted | 2026-12-27 |
| ADR-046 | Báo chụp lại khi ảnh khiến model không đọc được số | Accepted | 2026-12-27 |
| ADR-047 | Luồng thẻ gửi ảnh cho model không che tem QR; che theo cờ `SPECSNAP_STICKER_MASK` | Accepted | 2026-12-27 |
| ADR-048 | Luồng thẻ đang bật thì ảnh không nhãn không bao giờ tự duyệt | Accepted | 2026-12-28 |

---

## ADR-048 — Luồng thẻ đang bật thì ảnh không nhãn không bao giờ tự duyệt

- **Trạng thái**: Accepted (2026-12-28)
- **Bối cảnh**: với luồng thẻ ([ADR-045](#adr-045--đọc-ảnh-bằng-một-lượt-model-kèm-thẻ-màn-hình-học-từ-xác-nhận)), bước đếm xác nhận để lên `auto` không còn ý nghĩa với người dùng. Chỉ còn đường dự phòng (model lỗi hoặc quá hạn) có thể trả `accepted` qua template `auto`.
- **Quyết định**: khi luồng thẻ đang bật và ảnh không kèm `label`, kết quả không bao giờ là `accepted`, kể cả ở đường dự phòng OCR. Ảnh có `label` giữ cách cũ. Client tự quyết có bắt người dùng xác nhận hay không.
- **Hệ quả**: client chỉ còn một kiểu xử lý. Ảnh dự phòng mà template `auto` đọc được cũng chờ xác nhận. Không xoá code `auto`.

## ADR-047 — Luồng thẻ gửi ảnh cho model mà không che tem QR

- **Ngày**: 2026-12-27 · **Trạng thái**: Accepted (người dùng quyết định)
- **Điều chỉnh**: phần gửi ảnh cho model của [ADR-045](#adr-045--đọc-ảnh-bằng-một-lượt-model-kèm-thẻ-màn-hình-học-từ-xác-nhận) và cách thực thi [ADR-005](#adr-005--không-trích-xuất-dữ-liệu-ngoài-màn-hình)
- **Bối cảnh**: soát 160 ảnh mẫu thấy bộ dò tem chỉ che được 57 ảnh; nhiều tem QR nhìn rõ vẫn đi kèm ảnh.
- **Quyết định**: luồng thẻ chỉ tô đen tem khi `SPECSNAP_STICKER_MASK=on` (mặc định `off`, [ADR-014](#adr-014--tô-đen-tem-qr-mã--số-máy-trước-ocrvision-sau-cờ-kiểm-thử)). Bật lại khi khách hàng yêu cầu che.
- **Hệ quả**: mã QR và số máy trên tem được gửi cho Anthropic cùng ảnh. Vẫn chỉ trích `IN`/`OUT` trên màn hình, không đọc hay lưu nội dung tem. Trước khi khách cần che phải cải thiện bộ dò: `on` hiện còn sót nhiều tem.

## ADR-046 — Báo chụp lại khi ảnh khiến model không đọc được số

- **Trạng thái**: Accepted · 2026-12-27
- **Bối cảnh**: Trong mô phỏng 222 ảnh, cả 5 ca bỏ trống ở màn hình MASTER/PERIOD là ảnh ngang dưới 600 px, nhòe; model từ chối đoán. Người dùng không biết vì sao trống nên không chụp lại.
- **Quyết định**: Lượt đọc thẻ trả thêm `in_sure`, `out_sure` và `problem` khi có số bị null hoặc không chắc (trường không chắc giữ giá trị, gắn `uncertain_digits`). Extraction có thêm trường `retake` (`required`, `reasons`, `message`), chỉ khác null khi lý do thuộc về ảnh: `blurry`, `too_small`, `glare`, `bad_angle`, `cut_off`, `covered`, `not_meter_screen` (kèm `low_resolution` khi cạnh ngắn < 900 px). `value_not_shown` và `unsure_layout` chỉ ghi vào `reasons`: chụp lại không giúp.
- **Phương án đã loại**: Từ chối (`rejected`) ảnh nhỏ ngay từ đầu: nhiều ảnh nhỏ vẫn đọc đúng.
- **Cách dùng** (người dùng chốt 2026-12-27): `retake.required = true` chỉ khi có số bị trống; có đủ số mà không chắc thì `required = false` và chỉ nhắc kiểm.
- **Số đo** (222 ảnh, một lượt chạy, thẻ học từ chính bộ này nên lạc quan): 154 đúng không cảnh báo, 59 đúng nhưng bị cảnh báo, 4 bỏ trống, 5 sai đều có cảnh báo, 0 sai không cảnh báo; p50 1,43 s, p95 6,2 s (gồm chuẩn bị ảnh cục bộ; đuôi chậm do tìm tem QR trên ảnh 16 MP). Điểm nhòe Laplacian không tách được ảnh đọc sai; cả 9 ảnh sai/trống có cạnh ngắn < 600 px nhưng 149/213 ảnh đúng cũng vậy, nên không chặn đầu vào theo hai chỉ số này.
- **Hệ quả**: Khoảng 31% ảnh của bộ đo mang cảnh báo, trong đó 4 ảnh (khoảng 2%) bị yêu cầu chụp lại. Số sai mà model tự tin vẫn có thể xảy ra ngoài bộ đo; vẫn cần khách xác nhận. Luồng OCR cũ luôn trả `retake = null`.

## ADR-045 — Đọc ảnh bằng một lượt model kèm thẻ màn hình học từ xác nhận

- **Trạng thái**: Accepted · 2026-12-27 · công tắc `SPECSNAP_CARD_READER` mặc định tắt
- **Bối cảnh**: Khách phản ánh sai và chậm. Phát lại dữ liệu: OCR đọc được cả hai số ở 82–87% bản ghi nhưng chỉ lấy đúng 57–60%; khoảng 41% ảnh phải chờ Vision. Mô phỏng vòng học trên 222 ảnh đã có đáp án, bắt đầu không có thẻ, `claude-opus-5-6` đúng cả hai 214 ảnh (OCR hiện tại 121), p50 1,28 s, p95 1,62 s, 10 thẻ.
- **Quyết định**:
  - Ảnh không kèm `label`, khi công tắc bật và cổng ADR-013 mở: che QR, thu cạnh dài còn 1600 px, gọi `claude-opus-5-6` một lượt kèm mọi thẻ của tổ chức. Đường này chỉ dùng Anthropic, độc lập với `SPECSNAP_VISION_PROVIDER`.
  - Kết quả luôn `needs_review`. Model lỗi hoặc quá `SPECSNAP_CARD_TIMEOUT_S` thì chạy luồng OCR như cũ.
  - Đơn vị và cách làm tròn do code suy ra từ số đã xác nhận so với chuỗi model đọc; chưa đủ bằng chứng thì giữ phần lẻ và gắn `rounding_unknown`.
  - Đọc sai hoặc gặp màn hình mới: viết hoặc sửa thẻ chạy nền sau review. Thẻ chứa số đã xác nhận bị bỏ. Thẻ sửa phải đọc đúng tối đa 3 ảnh đã xác nhận trước đó mới được lưu.
  - Thẻ riêng theo tổ chức (bảng `screen_cards`); `learning_enabled = false` tắt cả việc học thẻ.
- **Phương án đã loại**: Chỉ vá tiếp luồng OCR (trần thấp hơn ở màn hình lạ). Haiku/Sonnet (25/37 và 30/37 so với 37/37 trên bộ ảnh khó). Cho tự duyệt từ riêng Vision (trái ràng buộc ở AGENTS.md §5).
- **Hệ quả**: Ảnh rời máy chủ ở mọi lượt đọc. Khoảng 0,006 USD mỗi ảnh, thêm chi phí viết thẻ. Chưa có OCR đối chiếu nên chưa ảnh nào tự duyệt. Luồng này không chạy OCR nên template OCR không học thêm khi công tắc bật. Việc viết thẻ chạy trong tiến trình API, mất nếu tiến trình dừng giữa chừng. Số đo đến từ khoảng 10 loại màn hình, nhiều ảnh chụp lại cùng máy; chưa đo trên màn hình khách mới.

## ADR-044 — Khử nghiêng trước khi ghép nhãn với số

- **Trạng thái**: Accepted · 2026-12-27
- **Bối cảnh**: Ảnh chụp nghiêng làm cột số lệch khoảng nửa hàng so với cột nhãn, `row_anchor` ghép nhầm số của hàng bên cạnh (VD số lượt chơi thành OUT, IN = OUT).
- **Quyết định**: `row_anchor` trượt tọa độ khung chữ theo trung vị độ nghiêng của các dòng dài rồi mới gom hàng. Nghiêng dưới khoảng 1° hoặc dưới 3 dòng dài thì giữ nguyên. Khung trả về vẫn là khung gốc; không OCR lại, không đổi ảnh.
- **Phương án đã loại**: Xoay hoặc nắn phối cảnh ảnh rồi OCR lại: tốn thêm thời gian, chưa đo.
- **Hệ quả**: Phát lại DB dev (284 bản ghi): đúng cả hai 164 → 171, trường sai không cờ 3 → 1. DB eval (192): 105 → 109, 4 → 2. Mỗi bộ có một trường OUT xấu đi (`photo_2370`, một template khác được chọn). 160 ảnh mới (chưa có đáp án): 8 ảnh đổi kết quả, 7 ảnh thành đúng theo đánh giá bằng mắt, 1 ảnh được IN nhưng mất OUT. Số ảnh chờ Vision không đổi. Chỉ sửa độ nghiêng chung, chưa sửa méo phối cảnh. `positional` và bộ học chưa dùng.

## ADR-043 — Template theo chữ nhãn gỡ ca matcher mơ hồ

- **Trạng thái**: Accepted · 2026-12-26 · Bổ sung ADR-025
- **Bối cảnh**: Phát lại 222 ảnh đã review: 17 ảnh có sẵn template trích đúng nhưng rơi về Vision tổng quát, 14 do matcher mơ hồ. `rivals_agree` đòi mọi đối thủ trích sạch, nên một template không đọc được gì cũng phủ quyết cả nhóm.
- **Quyết định**: Sau `rivals_agree`, thử thêm một luật.
  1. Chọn đối thủ điểm cao nhất có điểm ≥ ngưỡng nhận, cả IN và OUT dùng `row_anchor`, và trích sạch.
  2. Template theo chữ nhãn đọc ra số khác ở bất kỳ trường nào (kể cả có cờ) → bỏ.
  3. Template chỉ theo vị trí không bao giờ được chọn. Trích sạch ra số khác → bỏ.
  4. Template không đọc được số → không có ý kiến.
  5. Trường gắn `anchored_rival`, luôn cần người xác nhận.
- **Phương án đã loại**: Chọn mọi đối thủ trích sạch duy nhất. Đúng thêm 11 ảnh nhưng trường sai không cờ tăng 3 → 11, phần lớn do rule theo vị trí.
- **Hệ quả**: 222 ảnh: đúng cả hai 113 → 119, trường sai không cờ 3 → 3. DB eval 192 ảnh: 99 → 105, 4 → 4. Không ảnh nào xấu đi. Hai bộ trùng nhau 181 ảnh và luật được rút ra từ bộ đầu, nên cần đo thêm trên ảnh mới. Ảnh đi đường này không còn đề xuất của Vision tổng quát.

## ADR-042 — Mức suy luận của Vision Anthropic

- **Trạng thái**: Accepted · 2026-12-24
- **Bối cảnh**: Không gửi `effort` thì model tự dùng mức mặc định (Haiku 5.5: `medium`), tốn token suy nghĩ và thời gian. Đo 20 ảnh, lần đọc mọi dòng, Haiku 5.5: p50 4,92 s → 2,90 s, p90 7,63 s → 4,40 s ở `low`; đọc đủ IN/OUT 20/20 và đoán đúng 11/20 ở cả hai.
- **Quyết định**: Thêm `SPECSNAP_VISION_EFFORT` = `low` (mặc định) | `medium` | `high` | `default` (không gửi tham số). Chỉ áp dụng cho Anthropic.
- **Hệ quả**: Mặc định `low` áp dụng cả cho `claude-sonnet-5-5` (model mặc định), chưa đo. Lần đọc riêng IN/OUT cũng chưa đo. Model không nhận `effort` (Haiku 4.5) phải đặt `default`.

---

## ADR-041 — Trả kết quả trước, đối chiếu Vision chạy sau

- **Trạng thái**: Accepted · 2026-12-24
- **Thay thế**: — (đổi thời điểm của lượt đọc mọi dòng trong ADR-019, ADR-035, ADR-036; không đổi điều kiện gọi Vision)
- **Bối cảnh**: Với template OCR đang học (hoặc mẫu kiểm tra), Vision đọc mọi dòng chỉ để đối chiếu và dạy bộ nhớ dòng, không đổi IN/OUT hay `decision`, nhưng job vẫn chờ nó. Đo trên DB dev từ 10/12: phần ngoài OCR của đường `seed:*` trung vị 8,2 s, p90 25 s (9 job).
- **Quyết định**:
  - Khi số của cả ảnh do OCR/locator trích, worker lưu kết quả và chuyển job sang `completed` mà không chờ Vision. Khi lượt đọc xong, worker ghi bổ sung `extraction_results.vision`, `shadow` và check `confidence_shadow` trong một transaction `BEGIN IMMEDIATE`.
  - Review gửi trước lúc đó vẫn được nhận. Khi Vision về, worker dạy bù bộ nhớ dòng bằng đáp án của review mới nhất, chỉ khi review đó đã thêm mẫu (ảnh trùng SHA không học lại).
  - Đường lấy số từ Vision (Vision tổng quát, template chỉ có Vision, nhận dạng theo tiêu đề Vision) vẫn chờ như cũ.
  - Khi worker dừng, nó chờ các lượt đối chiếu đang chạy.
- **Phương án đã cân nhắc**:
  - Bỏ lượt đọc mọi dòng ở pha học: nhanh và rẻ hơn nhưng mất dữ liệu dạy bộ nhớ dòng và số liệu đối chiếu.
  - Đưa thành job riêng trong hàng chờ: không mất khi tiến trình chết, nhưng cần bảng hoặc loại job mới.
  - Hoãn webhook tới khi có đối chiếu: người nhận webhook sẽ không được lợi về tốc độ.
- **Hệ quả**:
  - Kết quả trả sớm hơn đúng bằng thời gian chờ Vision còn lại sau OCR; IN/OUT, `status`, `decision` không đổi.
  - Ngay khi `completed`, `checks` chưa có `confidence_shadow`, `usage.usage_status` có thể là `partial` và token `null` (webhook gửi ngay cũng vậy). Client tính token phải đọc lại job sau.
  - `learning.vision` vắng trong phản hồi review nếu review đến trước Vision.
  - Tiến trình chết giữa chừng thì mất bản đối chiếu của job đó (kết quả và đáp án vẫn còn).
  - Worker nhận job kế tiếp trong khi lượt Vision trước còn chạy, nên số lượt gọi đồng thời có thể tăng, chưa có giới hạn riêng.
  - Code: `pipeline/run.py` (`defer_rows`), `pipeline/stub.py` (`PendingShadow`), `worker/runner.py`, `learning/service.py` (`attach_vision_rows`). Test: `tests/test_deferred_vision.py`.

## ADR-040 — Nhận dạng màn hình khi OCR đọc kém: chữ phụ gần đúng và tiêu đề Vision

- **Trạng thái**: Accepted · 2026-12-14
- **Thay thế**: — (mở rộng ADR-027, ADR-037)
- **Bối cảnh**: Ảnh Keno chụp nguyên khung (font điểm ảnh) không được nhận dạng: điểm matcher 0,57–0,66, tiêu đề OCR `TERNINAL`, chữ phụ `LE1SURE`/`TIOKET` không khớp chính xác `LEISURE`/`TICKET`. Ảnh rơi về Vision tổng quát, đọc lệch dòng/cột MASTER–PERIOD–BILL; 6/6 job thử ngày 2026-12-14 sai và review `unlocalized`. Trong khi đó lượt đọc mọi dòng của nhánh tổng quát đã trả về `screen_title` (`TERMINAL`, `TERMINAL A`, `TERMIN…`).
- **Quyết định**:
  1. **Chữ phụ OCR gần đúng**: so `supporting_text` sau khi đổi ký tự OCR hay nhầm (`1→I`, `0→O`, `5→S`, `8→B`) và cho mỗi đoạn cùng độ dài độ giống ≥ 0,8. Đủ mọi chữ phụ + tiêu đề cột duy nhất là bằng chứng riêng của template, không cần template đó đứng thứ hai trong matcher.
  2. **Tiêu đề Vision**: ở nhánh màn hình lạ, đọc mọi dòng song song với hai lần đọc tổng quát. Nếu `screen_title` khớp `title_anchor` của đúng một seed (độ giống ≥ `ANCHOR_MIN`, hoặc từ đầu ≥ 6 chữ cái là phần đầu tiêu đề neo) và chữ đó không nằm trong tiêu đề neo của seed khác → dùng seed đó (lời nhắc, quy tắc, lớp đè), gắn `title_anchor` + `vision_title`. Kết quả đọc tổng quát bị bỏ.
  3. Cả hai chỉ phân loại màn hình; số vẫn do đường của seed đọc, luôn `needs_review` (cổng `auto` không nhận `title_anchor`).
- **Phương án đã cân nhắc**:
  - Đặc trưng hình ảnh (màu, bố cục, vector ảnh): mạnh hơn với font khó nhưng cần ảnh đã cắt màn hình và dữ liệu có đáp án; để sau.
  - Đọc tiêu đề Vision trước rồi mới đọc tổng quát: không phí lượt đọc nhưng cộng dồn thời gian; OpenAI có lúc > 20 s mỗi lượt.
  - Hạ ngưỡng matcher: kéo nhầm các màn hình khác loại.
- **Hệ quả**:
  - 46 SHA từng rơi về Vision tổng quát có đáp án: 12 ảnh Keno nay vào `seed:keno` (8 nhờ chữ phụ OCR, 4 nhờ tiêu đề Vision); không ảnh khác loại nào bị kéo nhầm. Ca `METER (partially cut off)` (LoL bị cắt tiêu đề) được giữ ở nhánh tổng quát nhờ luật mơ hồ.
  - Chữ phụ gần đúng khớp 11/219 SHA đã review, đều là Keno.
  - Khi chuyển seed theo tiêu đề Vision, hai lượt đọc tổng quát đã chạy vẫn tốn token.
  - `eval/replay.py` (không gọi Vision): đúng cả cặp 152/277 không đổi; trường sai 86 → 74; trường trống tăng 16 vì replay không gọi Vision với lời nhắc Keno. Độ chính xác thật của đường Keno trên ảnh gốc cần đo bằng Vision.
  - Code: `pipeline/run.py` (`marker_present`, `title_anchor_rescue`, `vision_title_profile`, nhánh màn hình lạ). Test: `tests/test_screen_hints.py`.

## ADR-039 — Mức 0 chỉ dùng bộ nhớ dòng của template giống màn hình

- **Trạng thái**: Accepted · 2026-12-14
- **Thay thế**: — (bổ sung ADR-024)
- **Bối cảnh**: Mức 0 (ADR-024) dò các dòng Vision trong bộ nhớ tên dòng của **mọi** template. Job RSTZNZ (Keno chưa nhận dạng được): Vision đề xuất đúng IN 7380.00, nhưng bộ nhớ `CASH IN` của `seed:meters` thay bằng 0. Đo trên DB dev, 19 trường từng bị bộ nhớ dòng thay số: hai ca sai đến từ template có điểm giống màn hình 0,37 (`seed:meters`) và 0,35 (`seed:keno`); các ca đúng phần lớn ≥ 0,47, một ca đúng ở 0,35.
- **Quyết định**:
  - Trước Mức 0, tính điểm giống màn hình (thang của matcher) giữa ảnh và từng template có bộ nhớ dòng: seed/learned lấy điểm matcher, template chỉ-Vision so với dấu vân tay của chính nó (`TemplateInfo.fingerprint`).
  - Chỉ template có điểm ≥ `ROW_MEMORY_MIN_SIM = 0,4` được góp bộ nhớ. Không đo được điểm thì không góp. Check `vision_row_memory` ghi số template bị bỏ.
- **Phương án đã cân nhắc**:
  - Không bao giờ thay đề xuất Vision có định dạng hợp lệ: chặn cả ca đúng (bộ nhớ quy đổi cent/đô la của ADR-024).
  - Ngưỡng tương đối so với template đứng đầu: chặn các ca đúng có điểm 0,48–0,62 khi ảnh khớp mạnh một template khác.
- **Hệ quả**:
  - Phát lại Mức 0 trên 33 job Vision tổng quát đã lưu: trường đúng 34/66 → 36/66, không trường nào tệ đi (RSTZNZ IN 0 → 7380.00; Q7KTJ1 IN → 7390.00; H24TC0 OUT 4584 → 4884.10).
  - `eval/replay.py` không đổi số (dữ liệu cũ phần lớn thiếu bản đọc mọi dòng).
  - Ngưỡng 0,4 đặt trên 19 trường; cần đo lại khi có thêm ảnh lạ.
  - Code: `pipeline/run.py` (`memory_similarity`, `apply_row_memory`), `pipeline/learned.py`, `learning/service.py`, `eval/replay.py`. Test: `tests/test_row_memory.py`.

## ADR-038 — Chọn nhà cung cấp Vision theo cấu hình (Anthropic hoặc OpenAI)

- **Trạng thái**: Accepted · 2026-12-14
- **Thay thế**: — (mở rộng ADR-013, giữ nguyên cổng 3 lớp)
- **Bối cảnh**: Vision chỉ gọi được Claude qua `SPECSNAP_ANTHROPIC_API_KEY`. Người vận hành muốn dùng key OpenAI nếu có. Các phép đo ngày 2026-12-14 dùng tài khoản ChatGPT cá nhân qua Codex CLI trong script ngoài Git; cách này không hợp cho dịch vụ (điều khoản gói cá nhân, dữ liệu khách hàng, phiên đăng nhập trên máy chủ, token lẫn ngữ cảnh agent).
- **Quyết định**:
  - Thêm `SPECSNAP_VISION_PROVIDER` = `anthropic` (mặc định) | `openai`. Mỗi lúc một máy chủ dùng một nhà cung cấp.
  - OpenAI dùng **API key** (`SPECSNAP_OPENAI_API_KEY`), Responses API, model bắt buộc khai báo (`SPECSNAP_OPENAI_VISION_MODEL`; thiếu thì dịch vụ không khởi động), tùy chọn `SPECSNAP_OPENAI_BASE_URL` cho endpoint tương thích. Không hỗ trợ đăng nhập tài khoản ChatGPT/Codex cá nhân.
  - Cổng gửi ảnh giữ nguyên: công tắc tổng `allow_external_llm` + key của nhà cung cấp đang chọn + tổ chức không tắt.
  - Hai reader dùng chung lời nhắc, cách chuẩn bị ảnh, kiểm chứng cục bộ và cách ghi usage theo từng lần gửi HTTP (ADR-028). Usage OpenAI đọc `input_tokens`/`output_tokens` (hoặc `prompt_tokens`/`completion_tokens` với endpoint tương thích Chat Completions).
  - OpenAI được cấp ngân sách token đầu ra gấp 4 lần Anthropic vì model suy luận tính cả token suy nghĩ.
- **Phương án đã cân nhắc**:
  - Dùng tài khoản ChatGPT/Codex cá nhân qua CLI: không cần key nhưng không đúng mục đích gói cá nhân, chậm, phụ thuộc phiên đăng nhập.
  - Chọn nhà cung cấp theo từng tổ chức: linh hoạt hơn nhưng cần lưu nhiều key và chính sách dữ liệu riêng; để sau khi có nhu cầu thật.
  - Gọi song song cả hai nhà cung cấp để đối chiếu: gấp đôi chi phí; để sau.
- **Hệ quả**:
  - Thêm extra `openai` trong `pyproject.toml`; Dockerfile hiện `pip install .` không kèm extra nào, nên bản Docker chưa có Vision lẫn OCR.
  - Kết quả và độ chính xác giữa hai nhà cung cấp chưa đo; token hai bên không so trực tiếp được.
  - Code: `pipeline/vision.py`, `pipeline/vision_http.py`, `core/config.py`, `worker/runner.py`. Test: `tests/test_vision_openai.py`.

## ADR-037 — Nhận dạng khi tiêu đề bị cắt và đọc cột có chữ dạng điểm ảnh

- **Trạng thái**: Accepted · 2026-12-14
- **Thay thế**: Một phần ADR-013 về đường đọc mặc định của Keno và ADR-027 về điều kiện dùng tiêu đề khi matcher chưa chọn được loại.
- **Bối cảnh**: Trong [13 ảnh đối chứng](progress/log/2026-12-14-codex-real-image-eval.md), LoL mất một IN vì sai tiền tố nhãn và một ảnh đi nhánh tổng quát do hai template gần điểm. Với ba ảnh Keno, OCR toàn ảnh bỏ sót chữ số nhỏ, còn Vision không đề xuất đúng trọn cặp.
- **Quyết định**: Giữ ngưỡng chung. Cho phép profile khai báo hậu tố và nhãn dòng ngay trên để tìm lại một ô số duy nhất. Khi matcher chưa chọn được loại, xét cả tiêu đề tách đôi và tổ hợp dấu hiệu của profile. Chỉ dùng ứng viên khác vị trí đầu nếu mơ hồ, chênh dưới 0,08, tiêu đề duy nhất và trích sạch cả cặp.
- **Đọc cột**: Với `pixel_column`, xác định tiêu đề, hai đường phân cột và dải sáu hàng. Đọc lại hai ô đã chỉ định bằng RapidOCR. Cần ít nhất ba lần đọc trùng chuỗi đúng định dạng, mỗi lần ≥ 0,70 và có lần ≥ 0,80. Bỏ cả cặp nếu có phương án khác hợp lệ lặp lại hoặc đạt ≥ 0,90. Không lưu ảnh ô. Nếu thiếu cặp ở pha học, dùng nhánh Vision cũ. Ở `auto`, giữ lại để duyệt.
- **Phương án đã cân nhắc**: Hạ ngưỡng toàn cục dễ ghép nhầm dòng ở các nhãn khác. Lấy số Vision làm kết quả OCR làm sai điều kiện chuỗi ở ADR-036.
- **Hệ quả**: Lưu thêm dấu ô trong `text_lines`, loại chúng khi tính dấu vân tay. `weak_row_anchor`, `column_position` và `title_anchor` đều chặn tự duyệt. Khi không đủ bằng chứng chữ độc lập, số chỉ dùng để người xem kiểm tra. Giữ nguyên chuẩn hóa và quy tắc làm tròn hiện có. Replay lịch sử không thể tái tạo OCR ô từ dữ liệu chỉ có chữ.

---

## ADR-036 — Bằng chứng OCR trước review và chuỗi xác nhận độc lập

- **Trạng thái**: Accepted · 2026-12-14
- **Thay thế**: Phần ngưỡng và lịch sử trong ADR-032, cách tính chuỗi, chạy bóng và giới hạn tự duyệt của ADR-035.
- **Bối cảnh**: [Kiểm duyệt ngày 14/12](progress/log/2026-12-14-codex-template-gate-audit.md) phát hiện đề xuất Vision, review cũ và một số lần sửa không định vị được có thể làm sai tiến độ. Dữ liệu 5/5 cũ chưa lưu bằng chứng từ lần trích ban đầu.
- **Quyết định**: Lưu riêng kết quả OCR trước review của hai ô khác nhau, nguồn, phiên bản, hash của quy tắc đang áp dụng và đợt học. Chỉ tăng chuỗi khi người dùng xác nhận đúng cả cặp trên SHA-256 chưa có mẫu trong kho, theo thứ tự ghi review. Bỏ qua xác nhận trùng, đề xuất Vision, kết quả gắn sang template khác và kết quả xử lý lại. Mặc định cần 10/10. Quản trị viên có thể tăng lên tối đa 50/50. Đổi ngưỡng đặt lại chuỗi.
- **Sửa số**. Ngắt chuỗi trước khi thử học, kể cả khi không định vị được ô. Trong `auto` hoặc `relearning`, bắt đầu lại từ 0/3. Để khôi phục `auto`, cần ba dự đoán đúng liên tiếp trên ảnh mới sau lần sửa gần nhất. Kết quả cũ vẫn nhận review cho chính ảnh đó. Worker kiểm tra lại trạng thái trước khi ghi kết quả tự duyệt.
- **Chọn nhánh**. Ảnh hỏng kết thúc bằng `completed` và `rejected`, từ chối review. Với template OCR, chạy Vision khi học hoặc khi lấy mẫu kiểm tra. Ở `auto`, yêu cầu khớp loại trực tiếp, đúng hai ô, đủ độ tin cậy OCR và không có cờ nghi vấn. Tạm dùng ngưỡng 0,92 nếu profile chưa đặt, trung vị góc chữ trên 15° từ ít nhất ba dòng để yêu cầu review. Cũng yêu cầu review nếu dòng gộp nhiều nhãn hoặc thiếu dấu thập phân vốn luôn xuất hiện trong chuỗi đã xác nhận.
- **Phương án đã cân nhắc**: Đếm lại lịch sử từ `fields` đã bị thay đổi sau review dễ dùng chính đáp án làm bằng chứng. Giữ trạng thái 5/5 cũng cho phép bỏ qua ngưỡng mới.
- **Hệ quả**: Migration 0007 đưa template còn hoạt động về `learning`, lưu bộ đếm cũ trong `settings.before_0007`, giữ mẫu, phiên bản và quy tắc đã học. Cần thêm lượt Vision để xác nhận lại. Hạ schema không tự khôi phục trạng thái tự duyệt cũ. Phải đánh giá lại cổng trên ảnh thực tế chưa dùng để học.

---

## ADR-035 — Hai pha theo template: `learning` có Vision, `auto` chỉ OCR và tự duyệt

- **Trạng thái**: Accepted · 2026-12-14 · Thay một phần bởi ADR-036
- **Thay thế**: phần tự duyệt của ADR-019 (đồng thuận OCR + Vision). Phần chạy bóng của ADR-019 giữ nguyên. Ngưỡng mặc định 5/5 của ADR-016/ADR-032 đổi thành 10/10.
- **Bối cảnh**:
  - Pipeline v1 luôn trả `needs_review`; trạng thái `auto` chưa có tác dụng.
  - Người dùng muốn Vision chỉ tốn chi phí khi một mẫu màn hình còn đang học. Khi mẫu đã được xác nhận đủ, chỉ cần OCR.
  - Môi trường triển khai luôn có key Vision và `allow_external_llm` bật.
  - Đo trên DB dev (213 ảnh khác nhau đã review): ảnh dùng template OCR, OCR đọc đủ IN/OUT, không có cờ locator/định dạng/Vision/khớp mơ hồ và không có `rounding_unknown` chiếm 126/213 (59%). Trong số đó 124/126 (98,4%) đúng với số người dùng xác nhận.
- **Quyết định**:
  1. **`learning` / `relearning`**: OCR trích theo template như cũ. Nếu có Vision, đọc thêm mọi dòng bằng Vision (`read_rows`) và chấm đồng thuận như chạy bóng ADR-019. Kết quả luôn `needs_review`, `confirmation_reason = learning`. Seed chưa có bản ghi DB được coi là `learning`.
  2. **Chỉ lần xác nhận mà quy tắc OCR trích đúng mới được tính.** Một `confirm` chỉ được đếm khi cả IN và OUT đang hiển thị do OCR đọc (không có lý do `vision_proposed`) và template có rule OCR. Xác nhận số do Vision đề xuất ghi `confirm_vision`, không được tính vào k.
  3. **Ảnh trùng không được đếm.** Ảnh có cùng SHA-256 với một mẫu tốt đã có của template vẫn được lưu mẫu nhưng không ghi vào `recent_outcomes`.
  4. **Lên `auto`**: `learning` cần k/n = **10/10** (mặc định mới). `relearning` cần **3/3** (`settings.relearn_k` / `relearn_n`).
  5. **Người dùng sửa số khi template đang `auto` hoặc `relearning`**: học từ lần sửa như cũ, template chuyển sang `relearning` (không về `learning`). Template đang `learning` vẫn ở `learning`.
  6. **`auto`**: không gọi Vision. Ảnh được `accepted` khi đủ cả các điều kiện tối thiểu:
     - template OCR khớp trực tiếp (theo `label`, hoặc matcher chọn thẳng; không qua `title_anchor` / `rivals_agree` / `shared_labels`);
     - OCR đọc được cả IN và OUT ở hai ô khác nhau;
     - không có cờ nào trên trường, kể cả `rounding_unknown` (`clean_extraction` không cho phép lý do nào).

     Khi đó `fields.*.status = accepted`, `result = {in, out, source: "auto"}`, không cần xác nhận. Không đạt → `needs_review`, `confirmation_reason = low_confidence`.
  7. **Mẫu kiểm tra ngẫu nhiên**: tỉ lệ `SPECSNAP_AUDIT_RATE` (mặc định 0.05) ảnh lẽ ra `accepted` được giữ ở `needs_review`, `confirmation_reason = audit_sample`, và có thêm Vision đọc mọi dòng để đối chiếu.
- **Phương án đã cân nhắc**:
  - Sửa khi `auto` thì ở lại `auto` sau khi học: quy tắc mới chưa được kiểm chứng trên ảnh mới mà đã tự duyệt.
  - Sửa khi `auto` thì về `learning` 10/10: an toàn nhưng chậm; chọn `relearning` 3/3 làm trung gian.
  - Tự duyệt khi OCR + Vision đồng thuận (ADR-019): vẫn tốn Vision cho mọi ảnh.
- **Hệ quả**:
  - Ràng buộc nghiệp vụ giữ nguyên: số `accepted` luôn do OCR đọc; loại màn hình lần đầu gặp không thể `accepted` (phải qua 10 lần xác nhận OCR đúng).
  - Còn 2 ca sai lọt bộ kiểm tra trên dữ liệu dev (dòng OCR gộp hai nhãn ở `red_table`; OCR mất dấu thập phân ở một template học). Cần thêm kiểm tra dòng nhiều nhãn và độ lớn so với mẫu cũ.
  - Template đang có trong DB giữ `settings.n/k` đã lưu (5/5); muốn áp 10/10 cần đặt lại qua `PUT /v1/admin/templates/{id}/settings`. Template đã `auto` từ trước sẽ tự duyệt ngay sau khi triển khai.
  - Code: `pipeline/run.py` (cổng `auto`, Vision khi học, mẫu kiểm tra), `learning/service.py` (đếm, `relearning`), `core/config.py`, `worker/runner.py`. Tài liệu: API.md, PIPELINE.md §0.

## ADR-034 — Webhook GoScan qua SQLite outbox

Job kết thúc và thông báo được ghi chung một giao dịch để phục hồi sau khi tiến trình dừng. Một URL, secret và tổ chức đích được cấu hình tại server. Chỉ nhận job live của tổ chức này. GoScan xử lý trùng theo job và sự kiện. Payload phản ánh trạng thái job lúc gửi nên có thể chứa review đến sau. Tổng số lần gửi mặc định là sáu. [Hợp đồng API](API.md#7-webhook)

## ADR-033 — Dọn kho template có cổng "không tệ đi"

- **Trạng thái**: Accepted · 2026-12-08. Mở rộng công cụ gộp của ADR-018.
- **Bối cảnh**:
  - Kiểm kê DB dev ngày 2026-12-08: 39 template học đang hoạt động, 19 template chỉ có 1 mẫu.
  - Nhiều cặp seed + template học cùng trích đúng một ảnh: `red_table` + Q4N6QX ở 19 ảnh, `meters` + Y2AV2V ở 12 ảnh. Template học tách khỏi seed (ADR-018) vẫn ở lại sau khi lớp đè làm tròn của seed (ADR-020) đã đủ để seed trích đúng.
  - `consolidate-templates` cũ chỉ gộp template học vào template học, và không kiểm ảnh nào bị ảnh hưởng.
- **Quyết định**: lệnh `consolidate-templates` (`learning.consolidate.gated_cleanup`) làm ba bước, lặp tới khi không còn thay đổi:
  1. Gộp template học vào template học (điều kiện như ADR-018).
  2. **Gộp template học về seed** khi dấu vân tay giống ≥ 0.5 và rule seed (kèm lớp đè) trích đúng mọi mẫu tốt của template học.
  3. **Tắt template học có rule hỏng**: không còn trích đúng mẫu tốt nào của chính nó. Ghi `settings.retired`.
- **Cổng "không tệ đi"**:
  - Mỗi thay đổi được áp thử trong transaction, rồi chấm lại mọi ảnh khác nhau đã review bằng matcher và rule thật.
  - Có ảnh đang đúng chuyển sang sai hoặc rơi về Vision → hoàn tác riêng thay đổi đó.
  - Cổng thay cho mọi luật theo nhãn. Ví dụ: gộp NT5VDW về `slot_audit` làm matcher mơ hồ với firelink, cổng tự chặn.
- **An toàn**:
  - Mặc định chỉ chạy thử (rollback).
  - Với `--apply`: sao lưu SQLite vào `data/backups/specsnap-before-consolidate-*.db` trước khi commit.
  - Template nguồn giữ `settings.merged_into` và `settings.merged_samples`, nên có thể hoàn tác bằng tay.
- **Hệ quả** (DB dev, áp ngày 2026-12-08, 211 ảnh khác nhau đã review):
  - Đúng cả hai 148 → **156**; sai 12 → **8**; rơi về Vision 51 → **47**. Không ảnh nào tệ đi.
  - Template học đang hoạt động 39 → **25**:
    - 8 phép gộp học→học;
    - 4 phép gộp về seed: Y2AV2V → `meters`, Q4N6QX → `red_table`, J4REPP → `red_numeric`, 5XGG3H → `lol`;
    - tắt 2 template: Y4M2PN, XRCXAK.
  - Cổng chặn các phép gộp về `slot_audit`.
  - Sao lưu trước khi sửa: `specsnap-before-consolidate-20261208-164351.db`.
  - Template gộp về seed mất trạng thái `auto` của mình khi seed đang `learning`; hiện chỉ ảnh hưởng chấm chạy bóng.
  - Chưa giải quyết: 8 ảnh sai còn lại (họ Meters đọc theo cent, tycoon) cần học đơn vị và học âm.
  - Code: `learning/consolidate.py`, `cli.py`. Test: `tests/test_consolidate_gated.py`.

## ADR-032 — Cấu hình học khi dịch vụ đang chạy

- **Trạng thái**: Accepted · 2026-12-08 · Thay một phần bởi ADR-036
- **Bối cảnh**: khách hàng cần tạm dừng học nhưng vẫn duyệt được IN/OUT. Ngưỡng xác nhận nằm trong template dùng chung giữa các tổ chức theo ADR-010.
- **Quyết định**: scope `admin` đặt công tắc của tổ chức sở hữu key. Cấu hình thiếu được hiểu là bật. Khi tắt, review vẫn lưu đáp án, bỏ qua học OCR/Vision và bỏ khóa nhóm dùng đối chiếu đáp án hiện tại. Review mới sau khi bật được học theo quy trình bình thường. Scope riêng `templates:configure` cấp qua CLI cho phép chỉnh ngưỡng dùng chung, với cửa sổ tối đa 50 lượt theo lịch sử đang lưu. Thay đổi ngưỡng có hiệu lực ở lượt củng cố kế tiếp.
- **Phương án đã cân nhắc**: ngưỡng riêng theo khách hàng cần tách lịch sử và trạng thái template. Cấp quyền chỉnh ngưỡng chung cho mọi admin tổ chức sẽ cho phép một khách đổi chính sách của khách khác.
- **Hệ quả**: tận dụng hai cột JSON hiện có, giữ mặc định 5/5 và dữ liệu cũ. Tự duyệt thật vẫn theo tiêu chí ADR-019. Replay giữ đáp án để đánh giá nhưng bỏ bước học với review đánh dấu tắt.

## ADR-031 — Bộ nhớ vị trí trong cột cho nhánh Vision của template

- **Trạng thái**: Accepted · 2026-12-07. Bổ sung ADR-019 (bộ nhớ dòng Vision) và ADR-027 (keno qua `seed:keno`).
- **Bối cảnh**:
  - Ở keno, OCR không đọc được số, nên IN/OUT chỉ đến từ Vision (2 lần đọc trực tiếp).
  - Trên 10 job `seed:keno` ở DB dev, 4 job (3 ảnh khác nhau) trả **trống**. Vision đọc đúng mọi số trong cột MASTER nhưng không đọc được nhãn dòng: label null, `MASTER line 1`, `row 1`. Bộ nhớ tên dòng cũng không tìm được dòng.
  - Ở mọi mẫu có nhãn, IN là số thứ 1 và OUT là số thứ 2 của cột MASTER (và PERIOD).
- **Quyết định**:
  1. **Học** (`vision_rows.learn_spec`, khóa `vision_spec[f].pos`):
     - Chỉ học từ dòng **có nhãn**, thuộc **cột có tên**, ra đúng số người dùng xác nhận (theo đơn vị/làm tròn).
     - Giữ **giao các vị trí** (cột, thứ tự trong cột) qua các mẫu. Keno: `CASH IN` có ở cả MASTER lẫn PERIOD, nên vị trí là {MASTER #1, PERIOD #1}.
     - Ghi lại số dòng của từng cột ở các mẫu xác nhận, và đếm `n` mẫu.
     - Mâu thuẫn với vị trí cũ thì học lại từ mẫu mới (`n = 1`).
  2. **Dùng** (`run.apply_position_memory`), chỉ ở nhánh Vision của template (profile chỉ có locator Vision, vd `seed:keno`):
     - Nhánh này luôn đọc mọi dòng bằng Vision song song với 2 lần đọc trực tiếp (+1 lần gọi Vision mỗi ảnh). Nhờ vậy review luôn có dữ liệu để dạy vị trí.
     - Chỉ điền trường mà Vision **không trả được số nào**. Không bao giờ thay số Vision đã đọc.
     - Chỉ điền khi `n ≥ 2`, mỗi cột có số dòng **đã gặp ở mẫu xác nhận**, và mọi vị trí cho cùng một giá trị.
  3. Kết quả luôn `needs_review`, gắn `vision_position_memory` và check cùng tên.
- **Ràng buộc giữ nguyên**:
  - Không suy ra số: giá trị là chuỗi Vision đọc được, chỉ quy đổi theo cách đã học.
  - Vision không bao giờ là nguồn duy nhất cho `accepted`.
  - Không bật cho cột không tên: mô phỏng trên DB dev cho thấy làm vậy gây 6 lượt trường sai (Meters / BILL TOTALBILL).
- **Phương án đã cân nhắc**:
  - *Seed dùng bộ nhớ tên dòng*: đo trên keno không có lợi. Khi Vision đọc được nhãn thì đã đúng sẵn (ADR-027 + ADR-020).
  - *Bật cho mọi nhánh Vision và cột không tên*: không lấp thêm chỗ trống nào, lại gây sai.
  - *Chỉ nhận đúng số dòng của mẫu mới nhất*: từ chối nhầm ảnh 8 dòng sau một mẫu Vision gộp giờ + ngày (7 dòng).
- **Hệ quả**:
  - Mô phỏng theo thời gian bằng code thật trên 10 job `seed:keno` ở DB dev: 4 job trống (3 ảnh) được điền **8/8 trường đúng, sai 0**. DB eval không có job `seed:keno` nào.
  - Replay hai lượt toàn bộ ảnh, bật so với tắt: dev (257 ảnh) lượt 1 157 → 161, lượt 2 205 → 209. Chỉ 4 job keno đổi; các nhóm khác và số sai im lặng không đổi. Eval (192) không đổi.
  - **Rủi ro còn lại**: ảnh cắt mất dòng đầu cột có cùng số dòng với một mẫu đã gặp (vd 7) sẽ trỏ nhầm sang dòng kế. Vì vậy kết quả luôn cần xác nhận. Chưa có mẫu như vậy, và góc chụp chưa được kiểm.
  - Số Vision đọc sai (vd 5472: 4584.10 thay vì 4884.10) không được cứu, vì keno không có nguồn thứ hai.
  - Code: `pipeline/vision_rows.py` (`column_positions`, `_learn_position`, `predict_position`), `pipeline/run.py` (`apply_position_memory`, cờ `POS_MEMORY`). Test: `tests/test_position_memory.py`.

## ADR-030 — Tách học nhận dạng màn hình khỏi học vị trí ô: template chỉ-Vision

- **Trạng thái**: Accepted · 2026-12-07. Bổ sung ADR-019 (bộ nhớ dòng Vision) và ADR-024 (Mức 0).
- **Bối cảnh**:
  - Một review dạy hai điều độc lập: (a) ảnh thuộc màn hình nào, (b) IN/OUT nằm ở ô OCR nào.
  - Trước đây (a) chỉ được học khi (b) thành công. Review `unlocalized` (OCR không đọc ra số, VD keno; hoặc OCR đọc lệch một chữ số) hay `ambiguous` trên nhánh Vision tổng quát không gắn template nào, nên `_learn_vision` bỏ qua.
  - Kết quả: không có bộ nhớ dòng Vision, Mức 0 không có gì để dò, và ảnh sau cùng màn hình lặp lại lỗi.
  - Kiểm duyệt ngày 2026-12-07 đếm được review có dòng Vision chứa đúng đáp án ở dòng có tên nhưng không được học: eval 21, dev 25 ([nhật ký](progress/log/2026-12-07-claude-learning-loop-audit.md)).
- **Quyết định**:
  1. **Template chỉ-Vision**. Điều kiện: review không học được rule OCR (`unlocalized`/`ambiguous`), job không gắn template nào, và Vision đọc đúng **cả hai** số ở dòng có tên (`learn_spec` = `learned`). Khi đó bộ học tạo template học với `settings.vision_only = true`, gồm vân tay và `vision_spec`, **không có phiên bản / rule OCR**.
  2. **Không tạo trùng**. Mọi template chỉ-Vision "nhận" ảnh (bộ nhớ tìm thấy dòng cho ít nhất một trường) được cập nhật bằng `learn_spec`: thu hẹp, hoặc học lại nếu dự đoán sai. Nhờ vậy hai bộ nhớ không cãi nhau ở ảnh sau (`memory_conflict`). Không template nào nhận thì tạo mới. Job được gắn `template_id` của template đó.
  3. Template chỉ-Vision **không vào matcher**. Template này chỉ góp bộ nhớ dòng vào `TemplateStore.info` dưới khóa `vision:<id>`, để Mức 0 dò ở nhánh Vision tổng quát.
  4. Review `ambiguous` trên template sẵn có giờ cũng học bộ nhớ dòng Vision, nhưng **không bao giờ xóa bộ nhớ cũ** (`reset` → bỏ qua, trả `kept`), vì template đó có thể do matcher chọn nhầm.
- **Ràng buộc giữ nguyên**:
  - Vision không bao giờ là nguồn duy nhất cho `accepted`: Mức 0 luôn `needs_review`, và nhánh Vision tổng quát không có `would_accept`.
  - Bộ nhớ chỉ ghi dòng mà Vision thật sự đọc ra đúng số, không ghi số người dùng.
  - Cách làm tròn chỉ chốt khi các mẫu đủ phân biệt. Một mẫu 4884.10 → 4884 chưa phân biệt cắt với làm tròn, nên ảnh có phần lẻ ≥ .50 vẫn chưa được đề xuất.
- **Phương án đã cân nhắc**:
  - *Đưa template chỉ-Vision vào matcher*: cần một nhánh pipeline mới (profile Vision theo template). Để sau, khi đã sửa matcher.
  - *Học vào template matcher chọn kể cả khi `reset`*: có thể ghi đè bộ nhớ đúng của màn hình khác.
- **Hệ quả**:
  - Replay hai lượt cho **kết quả không đổi** so với ADR-029 ở cả hai DB: eval 108/155, dev 126/171 trên cùng 218 ảnh. Không ảnh nào đổi đúng/sai.
  - Chỉ 3 template chỉ-Vision được tạo; 3 lần `kept` chặn việc xóa bộ nhớ.
  - Lý do lợi ích bằng 0 trên dữ liệu cũ:
    - 20/34 review `unlocalized` ở dev là ảnh cũ chưa có bản đọc mọi dòng của Vision, nên không có gì để học. Luồng thật hiện luôn đọc mọi dòng ở nhánh tổng quát (ADR-024).
    - Màn keno đi qua `seed:keno` (ADR-027), mà nhánh Vision của seed chưa dùng bộ nhớ dòng đã học.
    - Ca monster mà template chỉ-Vision sửa được thì đã đúng sẵn nhờ ADR-029.
  - Giữ thay đổi vì nó an toàn và có test, nhưng **chưa có bằng chứng lợi ích**. Cần đo trên ảnh mới qua server thật.
  - Code: `learning.service._learn_vision`, `_learn_vision_only`, `_vision_only_rows`, `load_templates`. Test: `tests/test_vision_only.py`.

## ADR-029 — Luật đa ô: một đại lượng in ở hai dòng có nhãn hoặc khác đơn vị

- **Trạng thái**: Accepted · 2026-12-07. Mở rộng ADR-025; giữ nguyên ADR-022 cho hai đại lượng khác nhau chỉ trùng số.
- **Bối cảnh**:
  - Replay hai lượt cho thấy chỉ 120/192 ảnh (DB eval) trích đúng khi đưa lại **chính ảnh đã có đáp án** ([nhật ký](progress/log/2026-12-07-claude-learning-loop-audit.md)).
  - 45/72 ca còn sai có cùng một nguyên nhân: số đúng nằm ở hai dòng có nhãn của cùng một đại lượng. VD `TOTAL OUT` = `TOTAL DROP POINTS`; `TOTAL DROP BOX` (cent) = `BILLS IN` (đô).
  - Review luôn ra `ambiguous`, vì hai lý do:
    - ADR-025 chỉ ghép ô không nhãn, cùng đơn vị;
    - ảnh phân biệt mà ADR-022 chờ không bao giờ đến, vì hai ô luôn bằng nhau.
  - Hệ quả là không học rule, không thêm vân tay, không học bộ nhớ Vision.
- **Quyết định**:
  1. `pair_up(loc, lines, field)`: khi số khớp đúng hai ô có cùng giá trị sau quy đổi và cùng cách khớp làm tròn, bộ học ghép thành cặp, kể cả khi ô có nhãn hoặc khác đơn vị. Vẫn giữ `ambiguous` khi:
     - cả hai nhãn đều gọi tên trường (`OUT PAID` / `OUT OTHER`), hoặc
     - một nhãn gọi tên trường kia (`IN OTHER` khi tìm OUT).
     Đây là hai đại lượng khác nhau chỉ trùng số; ADR-022 xử lý như cũ.
  2. Nhãn "gọi tên trường" khi có từ `IN`/`OUT` đứng riêng, hoặc dính sau một từ ≥ 3 chữ (`TOTALOUT`, `BILLSIN`). `COIN`, `POINTS`, `WIN` không tính.
  3. Ô chính theo thứ tự ưu tiên: ô có nhãn gọi tên trường → ô có nhãn → ô đứng trước.
  4. Ô cặp lưu **đơn vị riêng** trong `pair.unit`. Định dạng và cách làm tròn vẫn theo ô chính. Template cũ không có `pair.unit` thì dùng đơn vị ô chính.
  5. Khi trích, hai ô được coi là khớp nếu bằng nhau, hoặc bên còn phần lẻ cắt/làm tròn ra đúng bên kia. Lệch thì gắn `pair_disagree`; mất một ô thì gắn `pair_missing`, như ADR-025.
- **Phương án đã cân nhắc**:
  - *Chờ ảnh phân biệt (ADR-022)*: không bao giờ đến với cùng một đại lượng. Ngoài ra `screen_group_key` không trùng ở 0/98 cặp ảnh cùng máy.
  - *Ghép mọi cặp có nhãn, không xét tên trường*: học nhầm `IN OTHER` làm bản in lại của OUT (test `conflicting_pair`).
  - *Chọn đại một ô*: sai im lặng khi hai ô thật sự khác đại lượng. Với cặp ô, ảnh sau lệch số sẽ hiện thành `pair_disagree`, và review của ảnh đó chính là ảnh phân biệt.
- **Hệ quả**:
  - Replay hai lượt (bộ đệm Vision), đúng cả hai trên lượt 1 và lượt 2 (lượt 2 là ảnh đã có đáp án):

    | DB | Lượt 1 | Lượt 2 | Sai không cờ (lượt 1 / lượt 2) | `ambiguous` (lượt 1) |
    |---|---|---|---|---|
    | eval, 192 ảnh | 94 → 108 | 120 → 155 | 6 → 5 / 10 → 1 | 50 → 5 |
    | dev, 218 ảnh | 111 → 126 | 137 → 171 | 4 → 3 / 8 → 1 | 54 → 7 |

  - Template học đang dùng tăng 14 → 31 ở cả hai DB, vì nhiều review giờ sinh rule. Cần gộp template và sửa matcher sau đó.
  - So với bản thử ghép mọi cặp (eval 113/162), luật tên trường giữ lại khoảng 5 ảnh mơ hồ để đổi lấy không học nhầm `IN OTHER`/`OUT OTHER`.
  - Code: `learning.localize.names_field`, `pair_up`; `service._learn_ocr`; `derive.pair_location`; `run.extract_fields`, `_same_quantity`. Test: `tests/test_multi_cell.py`; cập nhật `tests/test_disambiguation.py` (OUT của màn RECORD giờ học thẳng).

## ADR-028 — Ghi token Vision theo từng lần gửi và cộng dồn theo job

- **Trạng thái** Accepted · 2026-12-07.
- **Bối cảnh** Một job có thể đọc nhiều biến thể song song, đọc mọi dòng, gặp retry ở SDK hoặc ở worker, và nhận phản hồi sau hạn chót.
- **Quyết định** Ghi mỗi lần gửi ở HTTP client của SDK. Gắn job và lượt worker vào từng reader. Ghi chi tiết và cập nhật tổng trong cùng transaction SQLite. Khi thiếu usage, giữ tổng đã biết theo từng chiều và đánh dấu `partial`.
- **Phương án đã cân nhắc** Chỉ lấy usage trong `Worker._complete` sẽ bỏ qua các lượt lỗi và phản hồi về muộn.
- **Hệ quả** Có thể tra chi phí theo số token đã đo và thời gian của lượt worker gần nhất. Các job lịch sử mang trạng thái `legacy_unknown`. [Schema và truy vấn](ARCHITECTURE.md#usage_events)

## ADR-027 — Tiêu đề màn hình của seed cứu ca matcher bỏ cuộc sát ngưỡng

- **Trạng thái**: Thay một phần bởi ADR-037 · 2026-12-07. Bổ sung ADR-015 và ADR-018.
- **Bối cảnh**: Màn TERMINAL AUDIT (keno, font điểm ảnh): OCR không đọc ra chữ số nào, chỉ đọc nhãn và tiêu đề (`TERHINAL AUDIT`). Matcher xếp seed `keno` đứng đầu nhưng điểm 0.53–0.68 < 0.7, nên ảnh rơi về Vision tổng quát. Không có template nên review luôn `unlocalized`, không học được gì (kể cả bộ nhớ dòng Vision và cách làm tròn). Người dùng sửa OUT (bỏ phần lẻ) lần nào cũng gặp lại lỗi cũ: 10 review trên DB dev và eval. `screen.title_anchor` có trong mọi profile seed nhưng chưa code nào dùng.
- **Quyết định**:
  1. Khi matcher bỏ cuộc (dưới ngưỡng hoặc mơ hồ), xét **ứng viên đứng đầu**. Nếu đó là seed, điểm ≥ `TITLE_FLOOR` (0.5), và một dòng OCR khớp mờ **trên cả dòng** (≥ `ANCHOR_MIN` 0.85) với một `title_anchor` của seed đó → dùng seed. Trường gắn `title_anchor`, kèm check `title_anchor`.
  2. Không cứu nếu một ứng viên seed khác (điểm ≥ 0.5) cũng có tiêu đề trên ảnh, nếu seed không dùng được (chưa có locator, hoặc chỉ có Vision mà cổng đóng).
  3. Template tự học không có tiêu đề nên không áp dụng. Kết quả vẫn `needs_review`.
  4. Từ đó, review trên seed chỉ có Vision (keno) đi đường học cách làm tròn của seed (ADR-020), không cần OCR định vị ô.
- **Phương án đã cân nhắc**:
  - *Hạ ngưỡng matcher*: ảnh hưởng mọi loại màn hình; khác loại có thể lên 0.65.
  - *Khớp tiêu đề theo chuỗi con*: `Meters`/`MISC CREDIT METER` dễ khớp nhầm chữ trên màn khác. Chọn khớp cả dòng.
  - *Tạo template "chỉ Vision" từ ảnh lạ `unlocalized`*: lớn hơn, cần thiết kế riêng; để sau.
- **Hệ quả**:
  - Chạy pipeline thật (Vision thật) trên photo_5549/5550/5551: cả ba nhận `seed:keno` qua tiêu đề, IN đúng; OUT đúng chữ số nhưng còn phần lẻ (`rounding: TBD`, Q-001) cho tới khi review đầu tiên học cách làm tròn.
  - Replay DB eval 192 ảnh: đúng cả hai 89 → 94; DB dev 207 ảnh: 103 → 109; sai không cờ không đổi (6 và 4). Phần lớn lợi ích đến từ màn Meters (tiêu đề `Meters`) và một ảnh lol.
  - Replay không mô phỏng được seed chỉ có Vision (keno hiện là "none" trong replay) — số keno phải đo trên luồng thật.

---

## ADR-026 — Positional tự học: hạng trong cùng kiểu ô + chữ ký cấu trúc nới cho ô 0/%

- **Trạng thái**: Accepted · 2026-12-07. Bổ sung ADR-012 và ADR-025.
- **Bối cảnh**: Template positional tự học lưu chữ ký là chuỗi kiểu ô **chính xác** của một ảnh mẫu. Giữa các ảnh cùng màn hình (firelink), OCR hay đọc thừa/sót ô `$0.00`, ô `%`, hoặc chụp rộng hơn mẫu nên thêm ô 0 ở đầu cột. Kết quả: gần như mọi trường học positional mang `structure_mismatch` (46 trường trên replay DB eval), kể cả khi trích đúng.
- **Quyết định**:
  1. Bộ học lưu vị trí dạng `{kind: K, rank: r}`: ô kiểu K thứ r (đếm từ 0) trong danh sách ô số, thay vì chỉ số tuyệt đối. Ô 0/% thừa hoặc thiếu không làm lệch hạng của ô tiền.
  2. Chữ ký cấu trúc học (`loose_signature`): mỗi đoạn Z/P liên tiếp dài n chịu `n±1` (tối thiểu 1); đoạn Z/P ở hai đầu được phép biến mất, và hai đầu chuỗi cho phép thêm ô Z/P. Đoạn M/N **giữ đúng số lượng**: ô tiền thừa/thiếu (thứ làm lệch hạng) vẫn ra `structure_mismatch`.
  3. Seed và template cũ (`after`/`skip`/`index`) không đổi cách chạy.
- **Phương án đã cân nhắc**:
  - *Căn chỉnh chuỗi (SequenceMatcher) giữa chuỗi lớp ô của mẫu và của ảnh, M và N gộp một lớp*: đo replay làm sai không cờ 6 → 16, vì màn toàn ô số căn chỉnh không mang thông tin. Thêm điều kiện "có mốc hai phía" thì giảm còn 7 nhưng đúng cả hai 88 → 86. Bỏ.
  - *Gộp M và N trong chữ ký* (chịu mất `$`): ô 0 đọc thành số không `$` (N) sẽ được đếm như ô tiền và làm lệch hạng âm thầm. Không làm.
  - *Bỏ hẳn chữ ký*: vi phạm ADR-012.
- **Hệ quả**:
  - Replay DB eval 192 ảnh (bộ đệm Vision), so với ADR-025: đúng cả hai 88 → 89; sai không cờ 6 → 6; trường học mang `structure_mismatch` 46 → 42; trường học đúng và sạch 30 → 35.
  - Replay DB dev 163 ảnh: đúng cả hai 69 → 70; sai không cờ 4 → 4.
  - Một ảnh xấu đi (dan-1796373553517: OUT rỗng, có cờ), do thứ tự học tạo template khác.
  - Phần lớn `structure_mismatch` còn lại là ảnh mất ô tiền đầu cột (ảnh cắt) hoặc M/N lẫn nhau — cố ý vẫn gắn cờ.

---

## ADR-025 — Luật cặp ô cho màn hình in lặp số không nhãn; cột chính cho positional; đối thủ đồng thuận

- **Trạng thái**: Accepted · 2026-12-07. Bổ sung ADR-012, ADR-018 và ADR-022.
- **Bối cảnh**: Màn Accounting (firelink) là một cột khoảng 25 ô số, không có chữ nhãn. IN được in hai lần (ô thứ 8 và thứ 10), OUT cũng hai lần (ô thứ 17 và thứ 24). Hai ô luôn bằng nhau, nên ADR-022 không bao giờ tách được: mọi review firelink ngày 07/12 kết thúc `ambiguous` và không học được gì. Thêm vào đó, locator positional đếm mọi ô số trên ảnh nên bị lệch bởi hai thứ:
  - số huy hiệu lẻ ở mép phải (`24`, `25`, `28`);
  - `$0.00` bị OCR đọc lệch (`S0.00`, `$O.00`, `吉典S0.00`, đọc ngược thành `00'05`, `00'0S`, `00.OS`).
  
  Hầu như ảnh firelink nào cũng bị `structure_mismatch`.
- **Quyết định**:
  1. **Cặp ô khi học.** Ở một trường, số khách gửi có thể khớp ĐÚNG HAI ô. Nếu hai ô đó cùng giá trị, cùng đơn vị, cùng cách làm tròn, và **cả hai không có chữ nhãn dòng**, thì bộ học coi đó là cặp ô (`pair_up`). Ô đứng trước là ô chính, ô sau là ô cặp; FieldSpec lưu ô cặp trong khóa `pair`. Ô cặp chỉ mang vị trí, còn khi trích thì đơn vị và cách làm tròn luôn theo ô chính. Hai ô có nhãn khác nhau (VD `OUT PAID 50` và `OUT OTHER 50`) chỉ trùng số, nên vẫn `ambiguous` như cũ.
  2. **Cặp ô khi trích.** Đọc cả hai ô:
     - khớp → không gắn cờ;
     - lệch → giữ ô chính, gắn `pair_disagree`;
     - một ô không ra số → dùng ô còn lại (vẫn là ô OCR đọc thật theo template), gắn `pair_missing`.
     
     Không bao giờ chọn hộ giữa hai số lệch nhau. Cả hai cờ đều làm trích xuất không còn "sạch".
  3. **`$0.00` đọc lệch vẫn là ô Z.** `kind_of` nhận các dạng: `O` thay `0`, rác không-ASCII phía trước, và đọc ngược. `10.00`, `50.00`, `$0.10` không đổi kiểu.
  4. **Cột chính.** Positional có thêm tùy chọn `column: main`: chỉ đếm nhóm ô chồng nhau theo chiều ngang đông nhất. Bộ học ưu tiên spec cột chính và chỉ rơi về cách đếm toàn ảnh nếu spec cột chính không tái lập được. Seed giữ nguyên, vì thêm `column: main` cho `slot_audit` không cải thiện gì trên replay.
  5. **Đối thủ đồng thuận.** Khi matcher báo mơ hồ, nếu mọi template đối thủ (điểm ≥ ngưỡng nhận) đều trích sạch và ra cùng IN/OUT, thì dùng template đứng đầu. Trường gắn `rivals_agree`, kèm check `rivals_agree`. Chỉ một đối thủ lệch, có cờ hoặc không trích được → giữ đường cũ.
- **Phương án đã cân nhắc**:
  - *Chọn đại ô đầu tiên khi hai ô bằng nhau*: có thể học nhầm một ô chỉ trùng số. Luật cặp đòi hai ô không nhãn và kiểm lại ở mọi ảnh sau, nên học nhầm sẽ lộ ra thành `pair_disagree` thay vì sai im lặng.
  - *Coi cặp khớp là đủ để bỏ `structure_mismatch`*: không làm. Hai ô cùng lệch chỉ số có thể cùng rơi vào ô `$0.00` và vẫn "khớp" ở số 0.
  - *Viết riêng luật cho firelink*: vi phạm ADR-004. Luật cặp, cột chính và đối thủ đồng thuận đều chung cho mọi loại màn hình.
- **Hệ quả**:
  - Replay DB eval 192 ảnh, với bộ đệm Vision:
    - đúng cả hai 84 → 88;
    - trường sai mà không có cờ nào 7 → 6;
    - review `ambiguous` 66 → 52.
  - Replay DB dev 163 ảnh:
    - đúng cả hai 62 → 69;
    - sai không cờ 5 → 4.
  - Riêng nhóm firelink:
    - eval đúng cả hai 4/11 → 6/11;
    - dev 3/12 → 8/12;
    - không còn review firelink nào `ambiguous`.
  - Còn tồn tại:
    - Số template học tăng (eval: 12 → 18 template còn dùng). Một màn hình vẫn có thể sinh vài template, vì chữ ký cấu trúc học từ một ảnh là chuỗi chính xác. Trước đây seed `slot_audit` khớp đúng 5 ảnh firelink, nay thì không:
      - 3 ảnh: matcher mơ hồ giữa seed và template mới, các đối thủ lại không trích sạch, nên ảnh rơi về Vision.
      - 2 ảnh: khớp một template học từ biến thể "Master Accounting" và trích sai, nhưng có gắn cờ.
    - Ô cặp lệch chỉ số vẫn gắn `structure_mismatch` (có cờ, không im lặng).
  - Replay có thêm chỉ số "sai không cờ" để tách sai thật sự im lặng khỏi sai đã gắn cờ.
  - [Nhật ký](progress/log/2026-12-07-claude-real-flow-eval.md)

---

## ADR-024 — Mức 0: ảnh lạ dò các dòng Vision trong bộ nhớ dòng của mọi template

- **Trạng thái**: Accepted · 2026-12-07. Bổ sung ADR-015 và ADR-019.
- **Bối cảnh**: Đợt chạy thật 39 ảnh ngày 07/12 có 18 ảnh không nhận ra loại màn hình, nên rơi về Vision tổng quát. Chỉ 3/18 ảnh đúng cả hai trường: Vision trả số cent chưa chia 100, chọn nhầm dòng TOTAL DROP BOX, hoặc giữ phần lẻ. Trong khi đó, bộ nhớ dòng của các template (`vision_spec`, ADR-019) đã biết tên dòng, đơn vị và cách làm tròn, nhưng chỉ được dùng khi matcher đã chọn template. Ngoài ra, khi một trường nhớ hai dòng hiện cùng số ở đơn vị khác nhau (lol: DROP BOX 356200 cent và BILLS IN 3562 đô la), `predict` báo `row_ambiguous` dù hai dòng cho cùng giá trị sau quy đổi.
- **Quyết định**:
  1. `predict` chỉ giữ giá trị mà mọi dòng đã nhớ cùng cho ra theo các cách quy đổi đã học. Dòng hiển thị đúng giá trị đó được báo làm `raw`. Các dòng không cho cùng một giá trị → vẫn `row_ambiguous`.
  2. Ở nhánh Vision tổng quát, pipeline luôn đọc mọi dòng (kể cả khi tắt chạy bóng) rồi dò từng trường trong bộ nhớ dòng của **mọi** template (`predict_any`):
     - Các template cùng cho một giá trị → thay đề xuất Vision tổng quát. `reasons` chứa `vision_row_memory`, kèm `ocr_corroborated` hoặc `ocr_not_corroborated`.
     - Các template lệch nhau → giữ đề xuất cũ, gắn `vision_memory_conflict`.
     - Thêm check `vision_row_memory` ghi số template có bộ nhớ và kết quả dò từng trường.
  3. Kết quả vẫn `needs_review`. Không gắn template cho job. Không tính là nguồn thứ hai của chấm tin cậy.
- **Phương án đã cân nhắc**:
  - *Đưa thẻ template vào prompt Vision (Mức 1–2)*: hiệu quả hơn với màn hình không có tên dòng, nhưng tốn token và cần thiết kế prompt. Làm sau.
  - *Dùng kết quả dò để chọn template*: không chọn. Bộ nhớ dòng của template học có thể lẫn nhiều loại màn hình; ví dụ ảnh baccarat khớp bộ nhớ của template sea_dragon.
- **Hệ quả**:
  - Đo trên chính các dòng Vision của đợt chạy, với bộ nhớ của DB trước đợt chạy: ảnh rơi về Vision đúng cả hai 3/18 → 9/18, không trường nào sai.
  - Replay 192 ảnh (DB eval, dựng lại template từ đầu): đúng cả hai 79 → 84, thêm 6 trường đúng, không trường nào xấu đi.
  - Khi tắt chạy bóng, nhánh Vision tổng quát tốn thêm một lần gọi đọc mọi dòng.
  - Không giúp được màn hình chưa có bộ nhớ dòng (keno), màn hình không có tên dòng (firelink), hay loại màn hình mới.
  - Hằng `run.ROW_MEMORY` cho phép replay tắt Mức 0 để so sánh.
  - [Nhật ký](progress/log/2026-12-07-claude-real-flow-eval.md)

## ADR-001 — API bất đồng bộ với queue + webhook/polling
- **Trạng thái**: Accepted · 2026-12-02 (phần hạ tầng "Redis queue" được [ADR-011](#adr-011--lưu-trữ-bằng-sqlite--thư-mục-cục-bộ-hoãn-redis-và-postgresql-chính-sách-dọn-dữ-liệu) thay tạm thời bằng hàng chờ trong SQLite; mô hình bất đồng bộ 202 + webhook/polling giữ nguyên)
- **Bối cảnh**: Web khách hàng có hàng chờ upload; xử lý ảnh mất vài giây, có thể gọi LLM.
- **Quyết định**: `POST /v1/extractions` trả `202` + `id` ngay; worker xử lý qua Redis queue; kết quả qua webhook có chữ ký hoặc polling. Có `wait` cho gọi đồng bộ ngắn.
- **Hệ quả**: Phải lưu ảnh tạm cho worker (→ ADR-009); cần idempotency, retry, janitor cho job treo.

## ADR-002 — Xác thực bằng API key kiểu OpenAI
- **Trạng thái**: Accepted · 2026-12-02
- **Quyết định**: `Authorization: Bearer sk-live-...` / `sk-test-...`; lưu HMAC + prefix; scopes; rate limit theo key.
- **Hệ quả**: Key chỉ hiển thị một lần; cần endpoint admin quản lý key.

## ADR-003 — Chỉ trích xuất IN/OUT, không dùng công thức nghiệp vụ
- **Trạng thái**: Accepted · 2026-12-02 (khách hàng xác nhận)
- **Bối cảnh**: v0.1 đề xuất trích nhiều trường và dùng công thức `Total Profit = Insert Coin + ... ` để tự kiểm tra.
- **Quyết định**: Mỗi nhãn chỉ trích 2 trường `in`, `out`; vị trí khác nhau theo nhãn; không kiểm chứng bằng công thức.
- **Hệ quả**: Mất "checksum" miễn phí → độ tin cậy dựa vào đa nguồn OCR, anchor, định dạng, quality cục bộ, lịch sử.

## ADR-004 — Pipeline chung, cấu hình theo nhãn
- **Trạng thái**: Accepted · 2026-12-02
- **Bối cảnh**: Keno/LoL chỉ là mẫu; sẽ có nhiều nhãn với cách trích xuất khác nhau.
- **Quyết định**: Mọi khác biệt (anchor, cột, định dạng, đơn vị, làm tròn, ngưỡng) nằm trong `src/specsnap/labels/<label>.yaml` có version. Cách tìm ô giá trị là plugin `Locator` đăng ký trong registry. Cấm `if label == ...` trong pipeline.
- **Hệ quả**: Thêm nhãn phần lớn không cần sửa code; cần JSON Schema cho profile và eval theo nhãn.

## ADR-005 — Không trích xuất dữ liệu ngoài màn hình
- **Trạng thái**: Accepted · 2026-12-02 (khách hàng xác nhận)
- **Quyết định**: Không đọc mã QR, nhãn dán số máy hay bất kỳ thứ gì ngoài màn hình. Pipeline cắt & nắn màn hình trước khi OCR. `machine_id` chỉ đến từ request của khách.
- **Hệ quả**: Check lịch sử chỉ chạy khi khách gửi `machine_id`.

## ADR-006 — Vị trí IN/OUT của Keno và LoL
- **Trạng thái**: Accepted · 2026-12-02 (khách hàng xác nhận)
- **Quyết định**:
  - Keno: IN = dòng `CASH IN`, OUT = dòng `CASHOUT`, cột **MASTER**.
  - LoL: IN = `TOTAL BILLS IN $` (dollar), OUT = `TOTAL HANDPAYS` (cent).

## ADR-007 — Làm tròn theo từng trường; truncate chỉ cho LoL
- **Trạng thái**: Accepted · 2026-12-02 (khách hàng xác nhận)
- **Quyết định**: `rounding` khai báo theo trường trong profile. LoL dùng `truncate` (200179 cent → 2001.79 → 2001). Quy tắc này **không** mặc định cho nhãn khác. Keno: chờ [Q-001](OPEN_QUESTIONS.md).
- **Bổ sung 2026-12-04 ([ADR-020](#adr-020--học-cách-làm-tròn-theo-template-từ-số-người-dùng-sửa-lớp-đè-cho-seed-trong-db))**: trường `unknown`/`TBD` học cách làm tròn từ số người dùng sửa theo từng loại màn hình; giá trị YAML đã chốt không tự đổi.

## ADR-008 — Đa nguồn OCR; Vision LLM không là nguồn duy nhất
- **Trạng thái**: Proposed · 2026-12-02 (phụ thuộc [Q-005](OPEN_QUESTIONS.md))
- **Quyết định đề xuất**: Nguồn A PaddleOCR (cục bộ, nhiều biến thể); nguồn B Vision LLM gọi dạng cascade, chỉ khi org cho phép. Giá trị chỉ do LLM đọc bị giới hạn confidence ≤ 0.70.
- **Phương án nếu không được dùng LLM ngoài**: nguồn B là OCR cục bộ thứ hai (VD model nhận dạng chữ số tự huấn luyện).

## ADR-009 — Chính sách lưu ảnh mặc định
- **Trạng thái**: Proposed · 2026-12-02 (phụ thuộc [Q-004](OPEN_QUESTIONS.md))
- **Quyết định đề xuất**: accepted 7 ngày (crop 30 ngày); needs_review đến khi duyệt + 30 ngày; rejected 3 ngày; cấu hình được theo org; có chế độ `ephemeral` và `image_url`. Chi tiết: [ARCHITECTURE.md §5](ARCHITECTURE.md#5-lưu-trữ-ảnh--thời-hạn).

## ADR-010 — Nhận dạng loại màn hình từ ảnh (không cần nhãn) + học mẫu từ xác nhận của người dùng
- **Trạng thái**: Accepted · 2026-12-03 (chủ dự án chốt trong phiên thiết kế)
- **Thay thế**: — (mở rộng [ADR-004](#adr-004--pipeline-chung-cấu-hình-theo-nhãn), không thay thế; lệnh cấm `if label == ...` vẫn giữ)
- **Bối cảnh**: Các ảnh kiểm thử cho thấy (a) người dùng chỉ gửi ảnh, không gửi nhãn hay mô tả; (b) nhiều loại màn hình mới sẽ liên tục xuất hiện (bảng đỏ `Insert Coin`/`Refund Credits`, bảng `Meters` với `Total In`/`Total Out`, bảng xanh `Bill`, ...); (c) có ảnh **không thấy chữ nhãn dòng** (menu kiểm toán phủ lên màn hình slot, cột nhãn bị che), chỉ xác định được IN/OUT theo vị trí và cấu trúc cột số. Việc viết profile YAML thủ công cho từng nhãn không theo kịp, và đầu vào "nhãn bắt buộc" không còn đúng với cách khách dùng.
- **Quyết định**:
  1. **Đầu vào chỉ cần ảnh.** `label` trở thành tùy chọn (chỉ là gợi ý). Pipeline OCR toàn màn hình rồi **nhận dạng loại màn hình** bằng cách so khớp với kho *template*.
  2. **Template** = quy tắc trích IN/OUT cho một loại màn hình: dấu vân tay (chữ neo/tiêu đề, màu chủ đạo, tỉ lệ khung, "chữ ký cấu trúc" của các ô) + FieldSpec cho `in`/`out` (thêm locator `positional` theo vị trí/cấu trúc) + `unit` + `rounding`. Lưu ở DB; `keno.yaml` và `lol.yaml` là template khởi tạo (seed) viết tay.
  3. **Vòng đời theo từng template**, không cần người duyệt nội bộ:
     - `learning`: mọi kết quả trả kèm `confirmation_required: true`, `decision = needs_review`. Khách xác nhận đúng hoặc gửi lại số đúng.
     - `auto`: khi trong `n` lần gần nhất có ≥ `k` lần khách xác nhận đúng (không sửa). Mặc định `n = 5`, `k = 5`, cấu hình được. Từ đây ảnh đạt ngưỡng tin cậy và các check được `accepted`, không cần xác nhận.
     - Vẫn **lấy mẫu ngẫu nhiên 5–10%** ảnh ở trạng thái `auto` để hỏi xác nhận, và cảnh báo khi tỉ lệ sửa tăng.
     - `relearning`: khi khách sửa số ở bất kỳ lần nào → AI phân tích lý do, sửa template, kiểm tra hồi quy, rồi quay về `learning` (gửi kết quả mới để khách xác nhận lại).
  4. **Học từ số khách gửi.** Số khách gửi là đáp án của mẫu đó. Hệ thống định vị ngược: tìm ô mà OCR đọc được khớp số đó (xét cả quy đổi cent→dollar, `truncate`, `round`) để suy ra quy tắc. Chỉ học khi số khớp **đúng một** ô (hoặc nhóm ô tương đương) mà OCR thực sự đọc được; nếu không → lưu mẫu ở trạng thái `unlocalized`, không tạo/cập nhật template.
  5. **Vision LLM** (chỉ khi `organizations.settings.allow_external_llm = true`, theo [Q-005](OPEN_QUESTIONS.md)) có hai việc: (a) đề xuất ứng viên IN/OUT ở **màn hình lạ** (kết quả luôn `needs_review`); (b) sau khi khách sửa số, **phân tích lý do sai và đề xuất sửa template**. LLM **không** xác nhận hay thay thế số của khách. Đề xuất sửa chỉ được áp dụng nếu **kiểm tra hồi quy không dùng LLM** qua: template mới phải trích đúng toàn bộ mẫu đã xác nhận trước đó của loại màn hình này; mâu thuẫn → cảnh báo, không tự cập nhật.
  6. **Làm tròn suy ra từ bằng chứng** (ADR-007 giữ nguyên cho LoL). Template mới có `rounding: unknown` cho đến khi có mẫu phân biệt được (VD phần lẻ ≥ .50). Khi `unknown` và `raw` có phần lẻ → trường `needs_review`. Không mặc định `truncate` cho template khác.
  7. **Kho template dùng chung giữa các org** (chỉ chia sẻ quy tắc, không chia sẻ ảnh, ảnh theo [ADR-009](#adr-009--chính-sách-lưu-ảnh-mặc-định)); bảng có cột `org_id` để tách sau nếu cần ([Q-008](OPEN_QUESTIONS.md)).
- **Giữ nguyên (không đổi)**: chỉ trích `IN`/`OUT` ([ADR-003](#adr-003--chỉ-trích-xuất-inout-không-dùng-công-thức-nghiệp-vụ)); không đọc ngoài màn hình ([ADR-005](#adr-005--không-trích-xuất-dữ-liệu-ngoài-màn-hình)); không tự suy ra con số, chỉ chọn giữa ứng viên OCR đọc được; Vision LLM không bao giờ là nguồn duy nhất cho giá trị `accepted`; số do khách gửi **chỉ để học**, không bao giờ dùng để điền kết quả cho ảnh khác.
- **Phương án đã cân nhắc**:
  - *Người nội bộ duyệt template trước khi `active`*: an toàn hơn nhưng không mở rộng được và chủ dự án không muốn có người duyệt → thay bằng tỉ lệ xác nhận + lấy mẫu kiểm tra + hồi quy tự động.
  - *Huấn luyện lại mô hình phân loại/OCR từ phản hồi*: cần nhiều dữ liệu, tốn kém → để sau, khi đủ mẫu.
  - *Giữ `label` bắt buộc*: không phù hợp cách khách dùng.
- **Hệ quả / rủi ro**:
  - Loại màn hình lần đầu gặp **không bao giờ tự `accepted`** → chỉ số `coverage` tính trên các template đang `auto`.
  - Độ chính xác 99.5% **không chứng minh được bằng n nhỏ** (5/5 chưa đủ) → bắt buộc có lấy mẫu kiểm tra và giám sát tỉ lệ sửa.
  - Vòng lặp "khách xác nhận sai → học sai → trích sai → khách xác nhận sai" được chặn bởi: số phải khớp ô OCR đọc được; mẫu mới phải giải thích đúng các mẫu cũ; lấy mẫu kiểm tra. **Không chặn được** trường hợp khách luôn chọn nhầm cùng một dòng có thật trên màn hình → cần báo cáo lấy mẫu định kỳ để người nội bộ xem (không nằm trong luồng duyệt chính).
  - Khớp nhầm giữa hai màn hình giống layout nhưng khác ý nghĩa → dùng nhiều tín hiệu, ngưỡng khớp chặt, không chắc → `needs_review`.
  - Tài liệu phải sửa: [API.md](API.md), [PIPELINE.md](PIPELINE.md), [ARCHITECTURE.md](ARCHITECTURE.md), [LABELS.md](LABELS.md), [ROADMAP.md](ROADMAP.md), [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

## ADR-011 — Lưu trữ bằng SQLite + thư mục cục bộ; hoãn Redis và PostgreSQL; chính sách dọn dữ liệu
- **Trạng thái**: Accepted · 2026-12-03 (chủ dự án chọn hướng SQLite và hoãn Redis)
- **Thay thế**: một phần [ADR-001](#adr-001--api-bất-đồng-bộ-với-queue--webhookpolling) (chỉ chi tiết hạ tầng Redis queue); các lựa chọn PostgreSQL/MinIO/Redis trong [ARCHITECTURE.md](ARCHITECTURE.md) cũ
- **Bối cảnh**: Giai đoạn đầu chỉ có một khách, một máy chủ, lưu lượng thấp. Vận hành thêm server PostgreSQL, Redis, MinIO là gánh nặng chưa cần thiết. Vòng học ([ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng)) vẫn cần lưu trạng thái bền vững.
- **Quyết định**:
  1. **Database**: SQLite (một file `data/specsnap.db`), chế độ `WAL`, qua SQLAlchemy 2 (async, `aiosqlite`) + Alembic. Không cài server database.
  2. **Hàng chờ**: không dùng Redis. Bảng `extraction_jobs` là hàng chờ **bền**: tạo job = `INSERT status='queued'`; worker nhận việc bằng `UPDATE ... SET status='processing' WHERE id = (SELECT ... queued ...)` nguyên tử. Job còn nguyên sau khi tiến trình khởi động lại.
  3. **Tiến trình**: một dịch vụ `specsnap` chạy API và pool worker trong cùng ứng dụng (pipeline CPU nặng chạy trong `ProcessPoolExecutor`). Có thể tách worker thành tiến trình riêng nhưng **phải cùng máy và cùng volume**.
  4. **Rate limit**: đếm trong bộ nhớ theo từng tiến trình (mất khi khởi động lại), chấp nhận được ở quy mô hiện tại. **Idempotency** lưu trong SQLite (`UNIQUE (api_key_id, idempotency_key)`).
  5. **Ảnh**: thư mục cục bộ (`data/objects/`) qua interface `ObjectStore`; bỏ MinIO. Cần mount volume bền vững khi chạy Docker.
  6. **Ghi tuần tự cho vòng học**: SQLite chỉ cho một writer; mọi cập nhật template dùng `BEGIN IMMEDIATE`, mỗi lần một template, để bộ đếm xác nhận không bị hỏng khi hai xác nhận đến cùng lúc.
  7. **Tác vụ nền định kỳ (janitor)** chạy trong ứng dụng (asyncio), thay cron của Arq. Chính sách dọn dữ liệu và sao lưu: xem bảng bên dưới.
  8. **Giữ đường lui**: truy cập qua interface `JobQueue` và `ObjectStore`, DB qua SQLAlchemy (đổi chuỗi kết nối). Chuyển sang PostgreSQL + Redis + S3 khi gặp một trong: cần nhiều máy/nhiều worker độc lập, hơn một khách với lưu lượng cao, hàng chờ cần retry bền ngoài tiến trình, hoặc ghi đồng thời trở thành nút thắt (độ trễ ghi p95 > 1 s).
- **Chính sách dọn dữ liệu và sao lưu** (cấu hình được, mặc định):

  | Việc | Tần suất | Quy tắc |
  |---|---|---|
  | Dọn ảnh hết hạn | Mỗi giờ | Theo `expires_at` ([ARCHITECTURE.md §5](ARCHITECTURE.md#5-lưu-trữ-ảnh--thời-hạn)) |
  | Đưa job treo về hàng chờ | Mỗi phút | `processing` quá 5 phút → `queued` |
  | Xóa khóa idempotency hết hạn | Mỗi giờ | Quá 24 giờ |
  | Xóa `candidates`, `timings_ms`, `text_lines` của job cũ | Hằng ngày | Sau 90 ngày; giữ `fields`, `decision`, `result` |
  | Gọn `template_samples` | Hằng tuần | Mỗi template giữ ~50 mẫu `confirmed` gần nhất + mọi mẫu `corrected`/`conflict` + mẫu đại diện cho mỗi quy tắc; xóa `unlocalized` cũ sau 90 ngày. **Không xóa mẫu cần cho hồi quy** |
  | Gọn `template_versions` | Hằng tuần | Giữ bản đang dùng + ~10 bản gần nhất |
  | Gộp `usage_events` | Hằng tháng | Gộp theo ngày rồi xóa dòng chi tiết |
  | `PRAGMA integrity_check` + `VACUUM` | Hằng tuần, ngoài giờ cao điểm | SQLite không tự thu nhỏ file |
  | Sao lưu `.db` | Hằng ngày | Lệnh backup của SQLite (không copy khi đang ghi); giữ 7–30 bản gần nhất; sao lưu cả `data/objects/` nếu cần giữ ảnh |

- **Phương án đã cân nhắc**: PostgreSQL + Redis + MinIO (đúng thiết kế ban đầu, nhưng vận hành nặng với một khách); chỉ dùng file thuần JSON (khó truy vấn, dễ ghi chồng khi có nhiều tác vụ) — chỉ dùng cho spike.
- **Hệ quả / rủi ro**:
  - Không scale ngang nhiều máy. File `.db` và `data/objects/` phải nằm trên volume bền vững và có sao lưu, nếu không mất toàn bộ template đã học.
  - Ghi đồng thời bị giới hạn; hàng chờ nhúng không phù hợp tải cao hoặc worker tách máy.
  - Rate limit trong bộ nhớ không chính xác khi chạy nhiều tiến trình.
  - Kiểu dữ liệu đổi: `jsonb` → JSON (TEXT), `enum` → TEXT + CHECK, `text[]` → JSON, `timestamptz` → TEXT ISO 8601 UTC. Bỏ cột `embedding` kiểu `vector` (không có pgvector); so khớp loại màn hình dùng dấu vân tay, nếu cần embedding thì lưu BLOB và tính độ tương đồng trong ứng dụng.
  - Tài liệu phải sửa: [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md), [AGENTS.md](../AGENTS.md) mục 7.

## ADR-023 — Chọn 120 ảnh đối chứng trong cùng nhóm màn hình

- **Trạng thái** Accepted ngày 2026-12-07. Thay thế thứ tự giới hạn lịch sử của ADR-022.
- **Bối cảnh** Các màn hình có thể xuất hiện xen kẽ. Một ảnh A đã duyệt có thể nằm ngoài 120 lượt upload gần nhất của tổ chức.
- **Quyết định** Mỗi review có ít nhất hai nhãn chữ OCR được lập chỉ mục theo tập nhãn chuẩn hóa. Khi cần phân biệt ô, bộ học chọn cùng tổ chức và cùng khóa nhóm, xét từ mới đến cũ theo thời điểm upload. Chỉ ảnh có bố cục đạt ngưỡng và SHA-256 độc lập mới được tính vào giới hạn 120. Mỗi tệp đóng góp tối đa một lần.
- **Hệ quả** Dữ liệu review cũ được bổ sung khóa nhóm khi nâng SQLite lên phiên bản 0004. Khi OCR làm mất hoặc đổi nhãn, ảnh có thể thuộc nhóm khác. [Replay A1–A3](progress/log/2026-12-07-codex-interleaved-screen-history.md)

## ADR-022 — Một lần review bằng IN/OUT

- **Trạng thái** Accepted ngày 2026-12-07. Thay thế phần chọn ô của ADR-017 và phần yêu cầu xác nhận lại cùng đáp án của ADR-016.
- **Quyết định** Review hợp lệ kết thúc thao tác của người dùng. Khi sửa số hoặc xác nhận ảnh lạ, hệ thống kiểm tra các cách định vị và quy đổi trên chính các ô OCR. Khi nhiều ô còn phù hợp, hệ thống tự tìm bằng chứng ở các ảnh đã duyệt cùng org. Client v1 từng gửi `cells` vẫn được hỗ trợ.
- **Bằng chứng** Xét tối đa 120 kết quả đã duyệt gần nhất theo thứ tự upload, loại ảnh có cùng SHA-256, mỗi tệp đóng góp một lần. Ảnh đối chứng phải có cùng tập nhãn chữ OCR (ít nhất hai nhãn) và điểm tương đồng bố cục đạt ngưỡng 0,70. Chỉ loại giả thuyết khi định vị được một số trái đáp án. Cần một cách định vị cho mỗi trường và ít nhất một ảnh độc lập ủng hộ cả cặp. Hai ô trên ảnh hiện tại phải khác nhau. Khi gắn vào template đã có, các template đủ điều kiện phải cùng trỏ đến một cặp ô và hiểu cùng đơn vị.
- **Khi chưa đủ bằng chứng** Đáp án của ảnh hiện tại được lưu. `ambiguous` biểu thị trạng thái học. Ảnh sau vẫn cần review khi các ô luôn có cùng số, thiếu chữ nhãn hoặc OCR đọc hụt. Nếu xử lý lại cùng ảnh bằng template mới tái tạo chính xác cả hai số, review vẫn hoàn tất.
- **Đo kiểm** Replay chấm lần trích đầu trước khi cung cấp đáp án của ảnh, rồi gửi đúng một review bằng IN/OUT. Bộ nhớ Vision cho loại màn hình chưa có template OCR là đề xuất riêng đang thử trên dữ liệu lưu. [Số liệu và giới hạn](progress/log/2026-12-07-codex-numeric-review-learning.md)

## ADR-021 — Dùng cặp nhãn đã học chung khi matcher báo mơ hồ

- **Trạng thái** Accepted ngày 2026-12-07. Bổ sung ADR-015 và ADR-019.
- **Bối cảnh** Trên bảng nhiều cột, các template có thể nhớ cùng tên dòng qua review nhưng nhớ vị trí ô số khác nhau.
- **Quyết định** Khi matcher trả `ambiguous`, xét toàn bộ ứng viên cách điểm tốt nhất dưới 0,08. Cần ít nhất hai ứng viên, tất cả đạt ngưỡng 0,70 và có bộ nhớ Vision chọn duy nhất cùng nhãn cho từng trường. Chỉ dùng khóa dòng không phụ thuộc tiêu đề cột hay thứ tự xuất hiện. Hai nhãn phải khác nhau.
- **Định vị và chuẩn hóa** Locator `next_to_label` tìm trọn nhãn đúng một lần, lấy số OCR liền sau trên cùng hàng. Chỉ trả cặp khi có hai ô riêng, các ứng viên thống nhất đơn vị và mọi cách làm tròn còn khả dĩ cho ra cùng giá trị trên ảnh hiện tại.
- **Hệ quả** Kết quả mang nguồn `shared_labels` và cần review. Việc gắn ảnh vào một template cụ thể vẫn qua vòng học sau review. Khi thiếu bằng chứng, pipeline dùng nhánh dự phòng hiện hành. Giảm ngưỡng cách biệt để chọn đại một template có thể đưa OUT sang cột kế bên.

## ADR-020 — Học cách làm tròn theo template từ số người dùng sửa; lớp đè cho seed trong DB
- **Trạng thái**: Accepted · 2026-12-04 — chủ dự án yêu cầu "làm việc 1 và 2, seed dùng lớp đè trong DB"
- **Liên quan**: [ADR-007](#adr-007--làm-tròn-theo-từng-trường-truncate-chỉ-cho-lol) (làm tròn theo trường), [ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng) mục 6, [ADR-018](#adr-018--template-nhiều-dấu-vân-tay-gắn-mẫu-vào-template-sẵn-có-tách-template-khi-seed-sai-hoặc-xung-đột), Q-001, Q-010.
- **Bối cảnh**:
  - VD màn hình Meters: máy trả `OUT = 11921.95`, người dùng sửa `11921`.
  - Trước đây, "sửa" mà chỉ khác cách làm tròn bị coi là **xác nhận** (`agrees` chấp nhận sai khác làm tròn, để chống vòng lặp). Vì vậy rule không bao giờ học cách làm tròn, và ảnh sau vẫn trả số lẻ.
  - Seed `rounding: unknown` (meters, slot_audit) chỉ có thể sửa bằng tay vào YAML.
  - Mẫu đầu có phần lẻ < .50 (`4684.10 → 4684`) cho rule `unknown`, nên ảnh sau vẫn giữ số lẻ.
- **Quyết định**:
  1. **Phân loại review sửa** theo từng trường, so với chuỗi máy đọc (`raw`, sau quy đổi đơn vị):
     - `exact`: cả hai trường đều đúng số máy trả → xác nhận (`reinforced`).
     - `rounding_only`: cùng chuỗi chữ số, chỉ khác cách làm tròn → **học cách làm tròn** (không định vị lại, không tạo template).
     - `different`: luồng sửa bình thường (ADR-016/017/018).
  2. **Bằng chứng** của một mẫu = tập cách làm tròn (`none` / `truncate` / `round_half_up`) biến giá trị máy đọc thành số người dùng. Số nguyên không mang thông tin. Lấy **giao** qua:
     - mẫu tốt cũ của template (chạy lại locator trên `text_lines`);
     - bằng chứng đã tích lũy (`settings.rounding_evidence`, cộng thêm ở mỗi lần xác nhận);
     - ảnh hiện tại.
     Kết luận:
     - `{truncate}` / `{round_half_up}` / `{none}` → chốt cách đó;
     - `{truncate, round_half_up}` → **`drop_fraction`** (chế độ mới: phần lẻ < .50 thì bỏ, ≥ .50 thì giữ số lẻ + `rounding_unknown` cho tới khi có bằng chứng);
     - rỗng → mâu thuẫn.
     Định vị ngược khi học template mới cũng ra `drop_fraction` thay cho `unknown` khi cả hai cách cùng khớp.
  3. **Chỉ đổi khi chưa chốt**:
     - `unknown`/`TBD` → cách mới; `drop_fraction` → thu hẹp về `truncate`/`round_half_up`.
     - Đã chốt chặt hơn bằng chứng → giữ nguyên.
     - Trái với cách đã chốt (YAML do khách xác nhận, hoặc rule học trước) → `rounding_conflict`: ghi mẫu `conflict`, **không** sửa rule (có thể người dùng gõ nhầm; người nội bộ xem).
  4. **Hồi quy chặt**: mọi mẫu tốt mà rule cũ trích đúng phải ra **đúng** số (không nới "đúng sau khi làm tròn") ở trường đổi cách làm tròn. Không đạt → `rounding_conflict` (`reason = rounding_regression`).
  5. **Nơi ghi**:
     - Template học → phiên bản mới (`change_reason` "rounding learned ...", `regression.strict`).
     - **Seed → lớp đè `screen_templates.settings.overrides`** (`{"out": {"rounding": "truncate"}}`). YAML không đổi. Pipeline, kho template (`known_templates`, `TemplateInfo.overrides`) và replay áp lớp đè lên profile seed. Chỉ cho đè khóa `rounding` (`OVERRIDABLE`).
  6. Sau khi học: template `auto` → `learning`; job được xử lý lại như ADR-016 (`learned`, `reason = rounding:<trường>=<cách>`). Gửi lại cùng số → `exact` → `reinforced` (không lặp).
  7. Dữ liệu cũ: `python -m specsnap.cli relearn-rounding [--apply]` tính lại từ mẫu tốt có sẵn (mặc định chạy thử; báo mâu thuẫn với YAML).
  8. Chạy bóng (ADR-019): số OCR còn `rounding_unknown` không tính đồng thuận A/B.
- **Bất biến giữ nguyên**: không tạo số — chỉ chọn cách làm tròn cho chuỗi máy đã đọc (ADR-003/010). Số người dùng không điền vào ảnh khác.
- **Căng thẳng với ADR-007 / Q-010**:
  - ADR-007 nói `truncate` chỉ cho LoL. Đáp án người dùng ở meters / slot_audit / màn hình học lại bỏ phần lẻ.
  - ADR này để **dữ liệu từng loại màn hình** quyết định thay vì đặt mặc định toàn cục. YAML đã chốt (vd `red_numeric: none`) không tự đổi; mâu thuẫn được báo qua `relearn-rounding` / `rounding_conflict`.
  - Dry-run trên DB dev 2026-12-04: `red_numeric` (YAML `none`) có 7 mẫu người dùng đều bỏ phần lẻ → cần khách xác nhận (Q-010).
- **Hệ quả**: thêm outcome `rounding_conflict`, `rounding_pending` (API.md §5.5); giá trị `rounding` thêm `drop_fraction`; khóa `settings.overrides`, `settings.rounding_evidence`.

## ADR-019 — Chấm tin cậy v1: tự duyệt khi OCR template và Vision đồng thuận; chạy bóng trước khi bật
- **Trạng thái**: Accepted (chạy bóng; **chưa** bật `accepted` thật) · 2026-12-04 — chủ dự án yêu cầu "viết ADR chấm tin cậy và cài chế độ chạy bóng" sau spike ([nhật ký](progress/log/2026-12-04-claude-vision-first-spike.md))
- **Liên quan**: [ADR-008](#adr-008--đa-nguồn-ocr-vision-llm-không-là-nguồn-duy-nhất) (đa nguồn, LLM không là nguồn duy nhất), [ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng) (vòng đời `learning`/`auto`), ADR-013 (cổng gửi ảnh), [ADR-016](#adr-016--vòng-học-v1-định-vị-ngược-suy-ra-rule-hồi-quy-đếm-lên-auto-chưa-tự-duyệt).
- **Bối cảnh**:
  - Pipeline v1 chưa chấm tin cậy nên không ảnh nào được `accepted`, kể cả khi template đã `auto`.
  - Replay 102 ảnh: template OCR trả sai mà không báo 11 ca. Không có cách phân biệt kết quả đúng với kết quả sai.
  - Spike: Vision đọc mọi dòng (một lượt gọi / ảnh) và nhớ IN/OUT theo tên dòng học từ review. Khi chỉ cho qua lúc hai nguồn độc lập ra cùng giá trị: 36/102 ảnh đạt, **sai 0**, và cả 8 ca template OCR trả số sai đều bị chặn. Đối chứng: chỉ dùng Vision (không có token OCR xác nhận) sai 6/14.
- **Quyết định**:
  1. **Vision đọc mọi dòng** (`VisionRows`): mọi số trên màn hình kèm tên dòng/cột, và đoán thẳng IN/OUT. Một lượt gọi / ảnh, chạy song song với OCR, chỉ khi cổng ADR-013 mở. Lưu ở `extraction_results.vision`.
  2. **Bộ nhớ Vision theo tên dòng** (`screen_templates.settings.vision_spec`): với mỗi trường lưu (tên dòng, cột, thứ tự trùng tên) và các cách quy đổi (dollar/cent × giữ / cắt / làm tròn phần lẻ) cho ra đúng số người dùng xác nhận/sửa.
     - Mỗi mẫu mới thu hẹp lại; mâu thuẫn → giữ theo mẫu mới nhất (`reset`).
     - Dòng không có tên (ảnh cắt mất nhãn) không dùng làm mốc.
     - Học trên template mà job thuộc về sau review (`reinforced`/`linked`/`learned`), **kể cả `unlocalized`** (OCR không đọc ra số, vd LCD). Đây là nới ADR-010 cho riêng phía Vision: chỉ cải thiện gợi ý, vì tự duyệt vẫn cần OCR xác nhận (mục 3).
     - Chỉ ghi dòng mà Vision thật sự đọc ra đúng số; không bao giờ ghi số người dùng.
  3. **Luật đồng thuận** (áp cho cả ảnh, IN và OUT cùng một luật, giá trị khác 0):
     - **A**: OCR template = Vision theo tên dòng đã học.
     - **B**: OCR template = Vision đoán thẳng (một cách quy đổi bất kỳ ra đúng số OCR).
     - **S**: Vision theo tên dòng + có token OCR mang đúng chuỗi chữ số đó.
     - Giá trị đồng thuận: A/B → số OCR template; chỉ S → số Vision (chuỗi OCR cũng đọc được).
     - Không có luật nào chỉ dựa trên Vision. Số 0 không tính là bằng chứng.
  4. **Tự duyệt (khi bật)** = template `auto` **và** đạt A, B hoặc S. Còn lại `needs_review`. Màn hình lần đầu gặp và màn hình lạ không bao giờ tự duyệt.
  5. **Chạy bóng trước** (`SPECSNAP_CONFIDENCE_SHADOW=true`):
     - Pipeline chấm như trên và ghi `extraction_results.shadow` + check `confidence_shadow` ("lẽ ra tự duyệt"), nhưng **`decision` không đổi** (vẫn `needs_review`).
     - Vision lỗi hoặc quá hạn → chỉ ghi lại, job không hỏng.
     - `python -m specsnap.cli shadow-report` so ca đồng thuận với số người dùng review: số ca, số sai, cận trên tỉ lệ sai 95%.
  6. **Điều kiện bật thật** (ADR sau, chủ dự án duyệt): cận trên tỉ lệ sai 95% của nhóm đồng thuận ≤ 0,5% (0 lỗi trong khoảng 600 ca, tính gộp mọi loại màn hình). Sau khi bật: lấy mẫu kiểm tra 5–10% ca tự duyệt (`audit_rate`). Có thể bật sớm từng phần nếu chủ dự án chấp nhận rủi ro cao hơn.
- **Phương án đã cân nhắc**:
  - *Thay lõi OCR bằng Vision theo tên dòng*: replay đúng 36 so với 46 của pipeline hiện tại, thất bại ở ảnh cắt mất nhãn. **Bỏ**, Vision chỉ là nguồn thứ hai.
  - *Vision đoán thẳng IN/OUT làm nguồn chính*: chỉ 23/102 đúng giá trị (sai đơn vị/làm tròn).
  - *Công thức trọng số (PIPELINE Bước 9 thiết kế cũ)*: chưa có dữ liệu để hiệu chỉnh. Luật đồng thuận rời rạc dễ kiểm chứng hơn.
- **Hệ quả / rủi ro**:
  - Replay code thật (`eval/replay.py --vision-cache`, Vision cache của spike):
    - đồng thuận 31/102 ảnh, **sai 0** (cận trên 95% khoảng 9,7%);
    - lẽ ra tự duyệt (template `auto`) 9, sai 0;
    - theo luật: A 20, B 26, S 23.
    Hai bộ lọc "dòng không tên" và "số 0" được thêm sau khi replay tìm ra 1 ca sai (`$0.00` thứ n trên ảnh cắt mất nhãn). Chúng chỉnh trên chính bộ dữ liệu này, nên chưa phải bằng chứng độc lập.
  - Chi phí: thêm khoảng 1 lượt Vision / ảnh (khoảng 770 token vào, 500 ra) khi bật chạy bóng. Ảnh màn hình lạ gọi Vision 2 lần (đọc IN/OUT tổng quát + đọc mọi dòng).
  - Ảnh gửi ra ngoài nhiều hơn; vẫn theo cổng ADR-013.
  - Màn hình LCD mà OCR không đọc ra số không bao giờ đạt đồng thuận (trần coverage) cho tới khi có nguồn thứ hai tại chỗ.
  - Đổi nguồn thứ hai (vd engine OCR khác thay Vision) → phải chạy bóng lại để kiểm chứng.
  - Migration `0003` (`extraction_results.vision`, `.shadow`).

## ADR-018 — Template nhiều dấu vân tay, gắn mẫu vào template sẵn có, tách template khi seed sai hoặc xung đột
- **Trạng thái**: Accepted · 2026-12-04 — chủ dự án chọn "replay + P1" sau đợt test 102 ảnh ([nhật ký](progress/log/2026-12-04-claude-test-run-100-audit.md))
- **Điều chỉnh**: [ADR-016](#adr-016--vòng-học-v1-định-vị-ngược-suy-ra-rule-hồi-quy-đếm-lên-auto-chưa-tự-duyệt) mục 4 (`conflict`), 5 (`recorded`), 6 (mỗi template một dấu vân tay). Không đổi [ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng): seed YAML vẫn không tự sửa, số khách chỉ để học.
- **Bối cảnh**: Đợt test 102 ảnh: 53 ảnh không khớp template nào; 29 template học cho khoảng chục loại màn hình (22 template chỉ có 1 mẫu, chưa từng được dùng lại); ảnh bị seed nhận nhầm thì sửa số chỉ `recorded`, không học được gì; khớp nhầm template học thì sửa số ra `conflict`. Dựng bộ replay (`eval/replay.py`) phát lại đúng 102 ảnh trên code thật để đo; baseline replay khớp lần chạy thật (41 so với 42 ảnh đúng cả hai, cùng sinh 29 template).
- **Quyết định**:
  1. **Nhiều dấu vân tay / template.** Kho so khớp của template = dấu vân tay lúc tạo + của tối đa 15 mẫu tốt mới nhất. Mẫu tốt = `confirmed`, hoặc `corrected` mà rule hiện tại của template trích đúng đáp án. Mẫu sửa mà rule không giải thích (vd seed bị nhận nhầm) **không** được cộng, để không kéo màn hình khác loại về template đó. Seed cũng được cộng dấu vân tay từ mẫu tốt (`TemplateStore.seed_fingerprints`). Worker cache kho, nạp lại khi số template / phiên bản / **mẫu** đổi.
  2. **Gắn mẫu (`learning.outcome = linked`).** Khi người dùng sửa số (hoặc xác nhận số Vision ở màn hình lạ), trước khi học rule mới: nếu một template SẴN CÓ khác (learned đang dùng hoặc seed có locator OCR) trích **sạch** (đủ IN/OUT, không cờ locator/định dạng, hai ô khác nhau) và **đúng từng số** (không nhận "đúng sau khi làm tròn"), độ giống ≥ 0.40, trùng ô người dùng đã chọn nếu có → ghi mẫu `confirmed` cho template đó, xử lý lại job theo template đó. Không tạo template trùng.
  3. **Tách template từ seed (thay `recorded`).** Sửa số trên job dùng seed mà định vị + suy rule được → tạo template học riêng (`learned`, `reason = forked_from_seed:<nhãn>`); seed giữ nguyên, chỉ ghi `correct` vào bộ đếm của seed.
  4. **Tách khi xung đột (thay `conflict`).** Rule mới trên template học đã dùng trượt hồi quy → ghi mẫu `conflict` cho template cũ (không sửa nó) và học template riêng cho ảnh này (`reason = split_after_conflict:<id>`).
  5. **Gộp gần trùng khi học.** Trước khi tạo template mới: template học có độ giống ≥ 0.6 mà rule mới vẫn trích đúng mọi mẫu tốt của nó → thêm phiên bản cho template đó (`reason = merged_into_similar`).
  6. **Gộp template trùng đã có**: `python -m specsnap.cli consolidate-templates` (mặc định chỉ in kế hoạch; `--apply` để làm). B gộp vào A khi giống ≥ 0.5 và rule của A trích đúng mọi mẫu tốt của B; B → `disabled` + `settings.merged_into`, mẫu chuyển sang A.
- **Phương án đã cân nhắc**:
  - *Thử rule của top-k template khi không khớp chắc / template khớp trích không sạch*: đã cài và đo trên replay — 11 ca chọn bằng thử rule chỉ 1 ca đúng; sai im lặng 9 → 24 (rule `positional`/`row_anchor` của màn hình khác vẫn trích ra số "sạch"; seed khác đơn vị trả ×100). **Bỏ.**
  - *Gắn mẫu khi chỉ "đúng sau làm tròn"*: làm mất thông tin làm tròn (seed `meters` trả `21996.60`, khách ghi 21996) — replay 43 so với 46 ảnh đúng. Chỉ gắn khi đúng từng số.
  - *Hạ ngưỡng `match`*: không giải quyết được gốc (chỉ ~5/41 ảnh rơi về Vision có sẵn template trích đúng).
- **Hệ quả / rủi ro**:
  - Replay 102 ảnh (không gọi Vision; ảnh rơi về Vision dùng lại kết quả Vision lần đầu): đúng cả hai 41 → **46**; đúng nếu bỏ qua làm tròn 51 → **56**; trường đúng 107 → 115/204; template học 29 → **20**; số review 137 → 129; **sai im lặng từ template 9 → 11** (seed `red_numeric` được cộng dấu vân tay từ mẫu xác nhận nên hút thêm một màn hình khác; một template `positional` áp nhầm). Mọi kết quả vẫn `needs_review`.
  - Trần nhận dạng thấp: trong 41 ảnh rơi về Vision chỉ ~5 ảnh có template sẵn trích đúng; điểm nghẽn còn lại là rule không tổng quát (`positional` gãy khi khung cắt khác), OCR không đọc số, đơn vị/làm tròn ở màn hình lạ.
  - Dấu vân tay cộng từ mẫu `confirmed` làm template "rộng" hơn → có thể hút màn hình khác loại; cần chấm tin cậy trước khi cho `accepted`.
  - Kết quả học `recorded`/`conflict` không còn sinh ra (review cũ vẫn có thể mang các giá trị này).
  - Tài liệu phải sửa: [API.md](API.md) §5.5, §9; [PIPELINE.md](PIPELINE.md) §0, Bước 10; [ARCHITECTURE.md](ARCHITECTURE.md) (learning_outcome, CLI).

## ADR-017 — Gỡ mơ hồ khi học: chọn ô khi cần, ưu tiên khớp trọn nhãn, tự sinh `exclude_rows`
- **Trạng thái**: Accepted · 2026-12-04 — chủ dự án chọn làm trước (sau khi thử ảnh "RECORD > CURRENT DATA")
- **Mở rộng**: [ADR-016](#adr-016--vòng-học-v1-định-vị-ngược-suy-ra-rule-hồi-quy-đếm-lên-auto-chưa-tự-duyệt) mục 2–3; không thay thế [ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng)
- **Bối cảnh**: Màn hình "RECORD > CURRENT DATA" có `TOTAL IN 1906500`, `TOTAL IN COIN 19065`, `TOTAL OUT 1035600`, `TOTAL OUT COIN 0`, `TOTAL DROP POINTS 1035600`. Khách sửa IN = 19065, OUT = 10356 (= dòng TOTAL ÷ 100). Vòng học v1 không học được: (a) mỗi số khớp hai ô (đọc thẳng / ÷100, hoặc hai dòng cùng số) → `ambiguous`; (b) neo `TOTAL IN` khớp chuỗi con của `TOTAL IN COIN` cùng điểm 1.0 → `ambiguous_row`, `derive_field` bỏ cuộc; (c) `exclude_rows` chỉ loại khi điểm loại trừ **lớn hơn hẳn** điểm neo, nên hai dòng ngang 1.0 không gỡ được kể cả với profile viết tay. Cùng lỗi làm `lol`, `slot_audit` không học được (ADR-016). Hướng chính vẫn là: người dùng chỉ upload rồi xác nhận/sửa số; không thêm thao tác cho ảnh bình thường.
- **Quyết định**:
  1. **Chọn ô chỉ khi mơ hồ.** `POST /review` nhận thêm `cells` tùy chọn: `{"in": <chỉ số dòng>, "out": <chỉ số dòng>}`, chỉ số trỏ vào `text_lines` đã lưu của job (mỗi trường có thể gửi hoặc không). Khi số khớp nhiều ô, `learning.outcome = ambiguous` trả kèm `learning.candidates` (mỗi trường: danh sách `{line, text, row, unit, bbox}`); `GET /v1/extractions/{id}` không đổi. Client (UI) cho người dùng bấm một ô rồi gửi lại review kèm `cells`. Ảnh không mơ hồ: không hỏi gì thêm.
  2. **Kiểm ô đã chọn, không tin mù.** Chỉ số phải trỏ vào một dòng có thật của `text_lines`, và số người dùng gửi phải khớp chữ OCR đọc trong ô đó theo đúng **một** cách hiểu (đơn vị dollar/cent, làm tròn). Sai → `400 invalid_param` (`param = cells.in|cells.out`), không ghi review. Đơn vị và bằng chứng làm tròn suy ra từ ô đã chọn. Vẫn giữ ADR-010: không tạo số, số khách gửi chỉ để học.
  3. **`row_anchor` ưu tiên khớp trọn nhãn.** Ngoài điểm khớp chuỗi con, tính độ khớp trên **toàn bộ** nhãn dòng (`full`). Hai dòng cùng vượt ngưỡng neo: dòng có `full ≥ 0.85` và hơn dòng kia ≥ 0.10 thắng, không gắn `ambiguous_row` (VD neo `TOTAL IN`: dòng `TOTAL IN` full 1.0 thắng `TOTAL IN COIN` full 0.78). Còn lại giữ hành vi cũ (giá trị khác nhau → `ambiguous_row`).
  4. **`exclude_rows` gỡ được khi ngang điểm.** Dòng bị loại khi điểm khớp loại trừ > điểm neo (như cũ) **hoặc** khớp loại trừ ≥ ngưỡng neo và khớp trọn nhãn với cụm loại trừ cao hơn khớp trọn nhãn với neo.
  5. **Tự sinh `exclude_rows` khi học.** Sau khi chọn neo, các dòng khác cũng vượt ngưỡng neo (đối thủ) được đưa vào `exclude_rows` bằng chính nhãn của chúng; rule chỉ nhận nếu locator chạy lại trên mẫu trả đúng ô đã chọn và không có cờ (như ADR-016 mục 3).
- **Phương án đã cân nhắc**:
  - *Gom giả thuyết qua nhiều mẫu `ambiguous`*: không cần thao tác thêm nhưng chỉ gỡ được khi các ô có số khác nhau ở mẫu sau; với cùng một máy (hai ảnh RECORD cùng số) không bao giờ gỡ được. Để sau, bổ sung cho mục 1.
  - *Luôn bắt người dùng chọn ô*: chắc chắn nhất nhưng trái hướng "chỉ upload + xác nhận".
  - *Để Vision LLM chọn ô*: vi phạm tinh thần "LLM không xác nhận/ thay số của khách" và phụ thuộc Q-005.
- **Hệ quả / rủi ro**:
  - Người dùng chọn nhầm ô mà số vẫn khớp (VD chọn `TOTAL IN COIN` 19065 thay vì `TOTAL IN` ÷100) → học rule khác ý khách nhưng vẫn trích đúng số ở ảnh sau nếu hai dòng luôn bằng nhau; nếu không, hồi quy và lấy mẫu kiểm tra phát hiện. UI phải hiện rõ tên dòng của ô được chọn.
  - Mục 3–4 đổi hành vi locator cho cả template seed: dòng khớp trọn nhãn sai có thể thắng một dòng khớp một phần đúng (trước đây bị gắn `ambiguous_row`). Phải chạy eval có nhãn trước/sau; số liệu ghi ở nhật ký phiên 2026-12-04.
  - `cells` dùng chỉ số dòng của `text_lines` lưu trong DB; janitor xóa `text_lines` sau 90 ngày ([ADR-011](#adr-011--lưu-trữ-bằng-sqlite--thư-mục-cục-bộ-hoãn-redis-và-postgresql-chính-sách-dọn-dữ-liệu)) → review job cũ hơn không chọn ô được (`unlocalized`, `no_text_lines`).
  - Tài liệu phải sửa: [API.md](API.md) §5.5 và §9, [PIPELINE.md](PIPELINE.md) Bước 5 và 10, [LABELS.md](LABELS.md) (luật `exclude_rows`).

## ADR-016 — Vòng học v1: định vị ngược, suy ra rule, hồi quy, đếm lên `auto` (chưa tự duyệt)
- **Trạng thái**: Accepted (phạm vi v1; mục 4 `conflict`, mục 5 `recorded`, mục 6 một dấu vân tay được điều chỉnh bởi ADR-018) · 2026-12-03 — chủ dự án chọn làm bước này trước; cụ thể hóa [ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng) mục 3–4, 6
- **Quyết định**:
  1. Pipeline lưu `text_lines` (cụm chính) và `profile_source` (`seed:<nhãn>` | `learned:<id>:<v>` | `generic`) vào `extraction_results` (migration 0002) để học sau.
  2. `POST /review` gọi `learning.service.learn_from_review`. Số khách gửi phải khớp **đúng một** (ô, đơn vị dollar/cent) trong `text_lines` (`learning/localize.py`); không khớp → `unlocalized`; nhiều khả năng → `ambiguous`; hai trường cùng một ô → `ambiguous`. Làm tròn chỉ suy ra khi có bằng chứng (phần lẻ ≥ .50), còn lại `unknown`.
  3. Rule suy ra (`learning/derive.py`): `row_anchor` nếu có chữ nhãn bên trái, không thì `positional` kèm `structure_signature` bắt buộc; chỉ nhận nếu locator thật chạy lại trên chính mẫu trả đúng ô đó.
  4. Màn hình lạ + review hợp lệ → tạo `ScreenTemplate(origin=learned, status=learning)` + `TemplateVersion` 1. Sửa số trên template đã học → rule mới phải trích đúng **mọi** mẫu confirmed/corrected trước (không LLM), qua → version +1 và về `learning`; trượt → `conflict`, không cập nhật.
  5. Xác nhận đúng trên template (seed hoặc học) → `reinforced`, đẩy `recent_outcomes`; trong `n` lần gần nhất có ≥ `k` lần `confirm` (mặc định 5/5) → `learning → auto`. Template seed (YAML) không tự sửa: sửa số → `recorded`.
  6. `match` (khi `SPECSNAP_MATCH_SELECT` bật) dùng cả dấu vân tay template học (`worker` nạp bản mới nhất), nguồn `learned:*`; kết quả vẫn `needs_review`.
- **Chưa làm / rủi ro**: `auto` chưa làm job `accepted` (chờ chấm tin cậy); chưa lấy mẫu kiểm tra, chưa xử lý lại ảnh; chưa `BEGIN IMMEDIATE` ([ADR-011](#adr-011--lưu-trữ-bằng-sqlite--thư-mục-cục-bộ-hoãn-redis-và-postgresql-chính-sách-dọn-dữ-liệu) mục 6) nên hai review đồng thời có thể làm sai bộ đếm; fingerprint của template học chỉ từ mẫu đầu; không học được khi OCR không đọc số (keno) hoặc số trùng nhiều ô (slot_audit, lol hiện `ambiguous`).
- **Đo trên ảnh thật** (`eval/spike/learn_probe.py`, 24 ảnh): học được 5/12 ảnh có đủ đáp án (red_table); keno `none` (OCR không đọc digit), lol/slot_audit `ambiguous`; áp rule học từ ảnh này sang ảnh cùng loại: 8 đúng, 12 có cờ/không đọc, **0 sai im lặng**.

## ADR-015 — Luồng chỉ-có-ảnh: `match` chọn profile, màn hình lạ → Vision tổng quát (cờ kiểm thử)
- **Trạng thái**: Proposed (thử nghiệm) · 2026-12-03 — chủ dự án: đầu vào chỉ là ảnh; làm 3 phần (match chọn profile, Vision dự phòng, eval bỏ oracle)
- **Cụ thể hóa**: Bước 4/4c của [ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng)
- **Quyết định**:
  1. `SPECSNAP_MATCH_SELECT` (mặc định **false**). Bật: job không có profile từ nhãn → OCR → `match` (ngưỡng 0,7, biên 0,08). Khớp và template có profile dùng được → chạy locator/Vision của profile đó, mỗi trường gắn `screen_auto_matched`.
  2. Không khớp (hoặc khớp nhưng không có profile/locator) → nếu cổng Vision mở: Vision tổng quát (`pipeline/generic_vision.py`, 2 lần đọc + lớp B), mỗi trường gắn `screen_unknown`; cổng đóng → bản giả + `vision_gate`.
  3. Luôn `needs_review`, không bao giờ `accepted` (ADR-010: màn hình lạ không tự duyệt).
  4. Eval mặc định chạy chỉ-có-ảnh (không oracle); `--with-label`, `--vision`, `--mask`, `--dir`, `--no-select`.
- **Hệ quả / rủi ro**: Số đo nhận dạng 24/24 là **leave-in** (dấu vân tay seed dựng từ chính 24 ảnh) → không phản ánh ảnh mới; cần ảnh ngoài mẫu. Vision tổng quát có thể nhầm cột/hàng ở màn hình chưa thấy.

## ADR-014 — Tô đen tem QR (mã + số máy) trước OCR/Vision, sau cờ kiểm thử
- **Trạng thái**: Proposed (thử nghiệm) · 2026-12-03 — chủ dự án: tích hợp ở trạng thái cờ kiểm thử; chỉ xác nhận (Accepted, đổi mặc định) khi đo hiệu quả cao trên nhiều mẫu ảnh
- **Cụ thể hóa**: cách thực thi [ADR-005](#adr-005--không-trích-xuất-dữ-liệu-ngoài-màn-hình) bằng "tô đen ngược" thay vì cắt màn hình ([ADR-012](#adr-012--v1-chưa-cắtnắn-màn-hình-bảo-đảm-không-đọc-ngoài-màn-hình-ở-mức-locator-và-cụm-chữ))
- **Bối cảnh**: Spike 24 ảnh (`eval/spike/sticker_spike.py`): OpenCV QRCodeDetector báo nhầm vào vùng giá trị (3 lần), dò "mảng trắng" khoanh nhầm chính các chữ số keno; chỉ zxing-cpp dò 7/24 ảnh (keno 4, lol 3) và không lấn ô đáp án.
- **Quyết định**:
  1. `SPECSNAP_STICKER_MASK` = `off` (mặc định) | `shadow` (dò và ghi `checks[sticker_mask]`, không đổi ảnh) | `on` (tô đen vùng QR + dải số máy kề bên trước OCR, fingerprint và Vision).
  2. Chỉ dùng mã QR làm mốc; không dùng heuristic "mảng trắng"/"chữ lẻ gần mép". QR chiếm > 5% diện tích ảnh bị bỏ qua. Không có zxing-cpp hoặc không thấy QR → ảnh giữ nguyên.
  3. Điều kiện xác nhận: chạy `shadow`/`on` trên nhiều ảnh thật hơn; yêu cầu 0 lần che trúng ô đáp án và kết quả không xấu đi so với `off`.
- **Hệ quả / rủi ro**: Chỉ phủ ảnh còn thấy QR (7/24 mẫu hiện có); tem bị cắt khỏi khung hoặc không có QR vẫn dựa vào ADR-012. Khung số máy là ước lượng (nới 1× bề rộng QR sang hai bên). Đối chiếu `off` vs `on` trên 24 ảnh: giá trị/trạng thái không đổi (3 ảnh lol bị che).

## ADR-013 — Vision LLM đề xuất IN/OUT cho nhãn mà OCR cục bộ không đọc được (keno); ảnh được phép gửi ra ngoài
- **Trạng thái**: Thay một phần bởi ADR-037 · 2026-12-03 (chủ dự án: "các ảnh publish được gửi ra ngoài" → trả lời Q-005 theo hướng cho phép)
- **Cụ thể hóa**: nguồn OCR B (ADR-008, Proposed) và Bước 4c của [ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng)
- **Bối cảnh**: OCR cục bộ (RapidOCR) không đọc được số font điểm ảnh của keno; Vision LLM đọc được.
- **Quyết định**:
  1. Profile có khối `vision` (prompt + các biến thể ảnh) được trích bằng Claude qua Messages API **chỉ khi** profile chưa có locator cục bộ chạy được. Mặc định `claude-sonnet-5-5` (`SPECSNAP_VISION_MODEL`).
  2. **Cổng gửi ảnh ra ngoài** — đủ cả ba: `SPECSNAP_ALLOW_EXTERNAL_LLM=true` (mặc định **false**), có `SPECSNAP_ANTHROPIC_API_KEY`, và `organizations.settings.allow_external_llm` không phải `false` (mặc định true). Thiếu một điều kiện → không gọi, trả bản giả kèm check `vision_gate`.
  3. **Lớp B kiểm chứng cục bộ**: mỗi trường đọc 2 lần độc lập (ảnh gốc + ảnh tăng tương phản); phải khớp `raw_format`; hai lần đọc phải đồng thuận (không → `vision_disagree`); đối chiếu OCR cục bộ nếu có (`ocr_corroborated` / `ocr_not_corroborated`). LLM trả `null` khi không chắc (`vision_null`).
  4. Kết quả luôn `needs_review`, trường có `reasons: ["vision_proposed", ...]`, `confidence` 0 (chưa chấm). Vision LLM **không bao giờ là nguồn duy nhất cho `accepted`** (giữ ADR-010). Lỗi mạng/API được chứa trong trường `unreadable` + `vision_unavailable`, không làm hỏng job.
  5. Dài hạn: dùng số đã được người dùng xác nhận để huấn luyện bộ đọc cục bộ cho keno và giảm gọi LLM; lấy mẫu giám sát.
- **Hệ quả / rủi ro**: Ảnh khách rời máy chủ (cần ghi trong chính sách dữ liệu của khách); chi phí và độ trễ mỗi ảnh (2 lần gọi); LLM có thể đọc sai hoặc nhầm cột/hàng — hai lần đọc đồng thuận **không** chứng minh đúng (cùng một mô hình có thể sai giống nhau), nên người dùng xác nhận vẫn bắt buộc; chưa chạy thử với API thật (chưa có key trong môi trường dev).

## ADR-012 — v1 chưa cắt/nắn màn hình: bảo đảm "không đọc ngoài màn hình" ở mức locator và cụm chữ
- **Trạng thái**: Accepted · 2026-12-03 (theo đề xuất C + A của agent, chủ dự án đồng ý) — tạm thời, hiệu lực đến khi có bộ cắt màn hình
- **Điều chỉnh**: cách thực thi [ADR-005](#adr-005--không-trích-xuất-dữ-liệu-ngoài-màn-hình) ở v1 (ràng buộc nghiệp vụ không đổi)
- **Bối cảnh**: Thử dò khung màn hình bằng mặt nạ độ sáng, biên Canny (kèm ràng buộc chứa chữ OCR) và QR detector đều thất bại trên 12 ảnh mẫu (màn hình bị mép ảnh cắt, viền LED sáng, overlay chỉ phủ một phần); khung dò sai có thể cắt mất chính chữ cần đọc.
- **Quyết định**:
  1. Pipeline v1 chạy OCR trên ảnh gốc; mọi trường gắn lý do `screen_not_cropped` và v1 không tự `accepted` nên chưa có rủi ro đọc nhầm đi thẳng vào kết quả tự duyệt.
  2. Chữ lẻ ở xa cụm chính (cụm ≤ 3 dòng và < 25% ký tự cụm lớn nhất) bị loại trước locator (`textlines.main_cluster`). Không chọn "một cụm duy nhất" vì màn hình thật có nhiều khối chữ (đã thấy ở LoL).
  3. Locator `positional` **bắt buộc** có `structure_signature` (regex trên chuỗi kiểu ô); lệch → `structure_mismatch` → `needs_review`. `row_anchor` chỉ nhận dòng khớp chữ nhãn.
  4. Cắt/nắn màn hình thật (detector học máy ≥ 300 ảnh gán khung, hoặc client gửi 4 góc) là điều kiện **trước khi cho phép `accepted` tự động** ở nhãn không có chữ nhãn dòng.
- **Hệ quả / rủi ro**: Vẫn đọc pixel ngoài màn hình; nhận dạng loại màn hình ([ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng)) chịu nhiễu cảnh nền/góc chụp; ảnh nghiêng nhiều đọc kém hơn. Mẫu kiểm chứng rất nhỏ.
