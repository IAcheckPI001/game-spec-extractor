# Luồng xử lý trích xuất (pipeline)

> Cập nhật lần cuối: 2026-12-27 · ADR-045 · Trạng thái: **Thiết kế + pipeline v1 đã chạy một phần** (xem §0 Hiện trạng)
> Liên quan: [LABELS.md](LABELS.md) (template/cấu hình theo loại màn hình) · [API.md](API.md#field) (định dạng kết quả) · [ADR-010](DECISIONS.md) (nhận dạng loại màn hình + học mẫu)

## 0. Hiện trạng code (pipeline v1, 2026-12-04)

Review đọc công tắc học của tổ chức trong transaction lưu đáp án. Khi tắt, API trả `learning_disabled`, vẫn chốt `result.source = human` và loại đáp án đó khỏi lịch sử phân biệt ô. Khi bật, bộ học chạy theo ngưỡng k/n của template tại lần củng cố. [Cấu hình](API.md#58-quản-trị)

**Chuỗi OCR theo [ADR-036](DECISIONS.md)**. Lưu bằng chứng độc lập `ocr_prediction` trước review. Cả hai giá trị phải do locator đọc từ hai ô OCR khác nhau, khớp chính xác với số người dùng xác nhận và thuộc cùng quy tắc, phiên bản và đợt học. Tính theo thứ tự review, mỗi SHA-256 có mẫu chỉ được dùng một lần trong kho chung. Đề xuất Vision, kết quả gắn sang quy tắc khác, dự đoán cũ và xử lý lại sau review không góp lượt.

Mặc định 10/10 mới lên `auto`. Khi sửa sai, bộ học ngắt chuỗi ngay cả khi thiếu dòng, nhiều ô trùng, chưa suy ra được quy tắc hoặc chuyển mẫu sang template khác. Template đang `auto` trở về `relearning` từ 0/3. Sửa tiếp đặt lại 0/3. Worker kiểm tra phiên bản và đợt học một lần nữa trước khi lưu `accepted`. Nếu trạng thái đã đổi, job chuyển `needs_review` với cờ `stale_prediction`.

Các mục §1–§6 là **thiết kế đích**. Code hiện tại (`src/specsnap/pipeline/run.py`) mới làm một phần; bảng dưới là nguồn đúng về những gì đang chạy.

| Bước | Thiết kế | Code hiện tại |
|---|---|---|
| Chọn luồng | Chỉ cần ảnh | Có `label` có profile seed → dùng profile đó. Không có `label` → chỉ chạy thật khi `SPECSNAP_MATCH_SELECT=true` ([ADR-015](DECISIONS.md)); còn lại, hoặc thiếu thư viện OCR → **pipeline giả** (`stub.py`) |
| 1 Kiểm tra đầu vào | Như §3 | API kiểm tra magic bytes, dung lượng và tính SHA-256. Phát hiện trùng khi học. Chưa giới hạn số pixel hoặc xoay theo EXIF. |
| 2 Quality gate | blur, glare, moire | Chạy trước OCR và Vision. Lỗi giải mã trả `unreadable_image`, cạnh sau thu nhỏ dưới 2 px trả `low_resolution`, `blur < 5` trả `too_blurry` và `glare > 0.6` trả `too_much_glare`. So sánh trước làm tròn. Có thể có nhiều mã. Job `completed` và `rejected` không cần review. Chưa đo moire. |
| 3 Cắt & nắn màn hình | Dò tứ giác, warp | **Chưa có** bộ dò ([ADR-012](DECISIONS.md)); OCR trên ảnh gốc, gắn `screen_not_cropped`. Tùy chọn tô đen tem QR sau cờ `SPECSNAP_STICKER_MASK` off/shadow/on ([ADR-014](DECISIONS.md)) |
| 4 OCR toàn màn hình | PaddleOCR | **RapidOCR (onnxruntime)**, một lượt trên toàn ảnh; `main_cluster` loại cụm chữ nhỏ ở xa (`pipeline/textlines.py`) |
| 4b Gợi ý khi OCR đọc kém ([ADR-040](DECISIONS.md)) | — | Chữ phụ `supporting_text` so gần đúng (nhầm `1/I`, `0/O`…, độ giống ≥ 0,8) + tiêu đề cột → seed đó, kể cả khi không đứng thứ hai. Màn hình lạ: Vision đọc mọi dòng song song với hai lần đọc tổng quát; `screen_title` khớp `title_anchor` của đúng một seed (và không thuộc tiêu đề seed khác) → chuyển sang seed đó, gắn `vision_title`. Luôn `needs_review` |
| 4 Nhận dạng loại | Nhiều tín hiệu | `pipeline/match.py`: trigram chữ 0.35, chuỗi kiểu ô 0.25, hình học x 0.25, số dòng 0.15; ngưỡng 0.7, cách biệt 0.08. Khi matcher bỏ cuộc, dùng một tiêu đề seed duy nhất (khớp ≥ 0,85 trên một ô hoặc hai ô liền nhau, điểm matcher ≥ 0,5). Với bảng bị cắt tiêu đề, có thể dùng đủ `supporting_text` và tiêu đề cột duy nhất. Nếu seed không đứng đầu, cần `ambiguous`, cách biệt < 0,08 và trích sạch cả cặp. Gắn `title_anchor`, luôn duyệt tay ([ADR-037](DECISIONS.md)). Kho = `labels/fingerprints.json` (seed) + template tự học; mỗi template có **nhiều dấu vân tay**: lúc tạo + tối đa 15 mẫu tốt mới nhất, seed cũng được cộng dấu vân tay từ mẫu tốt ([ADR-018](DECISIONS.md)). Khi matcher báo mơ hồ, mọi ứng viên cạnh tranh phải cùng chọn một cặp nhãn đã học mới thử đọc ô kế nhãn ([ADR-021](DECISIONS.md)). Trước bước đó, nếu mọi đối thủ đều trích sạch và cùng ra IN/OUT thì dùng template đứng đầu, gắn `rivals_agree` ([ADR-025](DECISIONS.md)). Nếu không, dùng đối thủ trích sạch bằng `row_anchor` khi không đối thủ nào đọc ra số khác, gắn `anchored_rival` ([ADR-043](DECISIONS.md)). Có `label` → chỉ chạy **shadow** (ghi `screen_match_shadow`, không ảnh hưởng kết quả) |
| 4d Thẻ màn hình ([ADR-045](DECISIONS.md)) | — | Tắt mặc định. Bật: ảnh không kèm nhãn bỏ qua bước 4–7, `pipeline/card_reader.py` gọi model một lượt kèm thẻ (tem QR chỉ che khi `SPECSNAP_STICKER_MASK=on`, [ADR-047](DECISIONS.md)), luôn `needs_review`; học ở `learning/cards.py`. Lỗi → luồng cũ |
| 4c Màn hình lạ | Heuristic + Vision | Chỉ Vision tổng quát (`pipeline/generic_vision.py`) nếu cổng `allow_external_llm` mở ([ADR-013](DECISIONS.md)); đóng → pipeline giả nhưng vẫn lưu `text_lines` để học. **Mức 0** ([ADR-024](DECISIONS.md)): luôn đọc thêm mọi dòng bằng Vision, dò từng trường trong bộ nhớ dòng của các template giống màn hình (điểm ≥ 0,4, [ADR-039](DECISIONS.md)) (`predict_any`); các template cùng cho một giá trị → thay đề xuất tổng quát (`vision_row_memory`), lệch nhau → giữ đề xuất cũ (`vision_memory_conflict`); check `vision_row_memory`. **Chưa có heuristic từ khóa** |
| 5 Locator | `row_anchor`, `pixel_column`, `positional` | `row_anchor` (thêm cờ `ambiguous_row`, `mixed_row`, số sau dấu `:`; ưu tiên dòng khớp trọn nhãn và `exclude_rows` gỡ được khi ngang điểm — [ADR-017](DECISIONS.md)) và `positional` (bắt buộc `structure_signature`; template tự học định vị theo hạng trong cùng kiểu ô, chữ ký nới cho đoạn ô 0/% — [ADR-026](DECISIONS.md); tùy chọn `column: main` chỉ đếm cột chính; `$0.00` bị OCR đọc lệch vẫn là ô Z). **Cặp ô** (`pair`): trường có ô thứ hai in lặp cùng số; hai ô lệch → `pair_disagree`, thiếu một ô → `pair_missing` ([ADR-025](DECISIONS.md)). `next_to_label` lấy số ngay sau trọn nhãn trên cùng hàng. LoL có thể khôi phục ô sau nhãn bị hỏng đầu nhờ hậu tố và dòng ngay trên, gắn `weak_row_anchor`. `pixel_column` đọc hai ô Keno dưới MASTER. Chỉ có vị trí, thiếu xác nhận độc lập từ chữ trên dòng hoặc tiêu đề cột không khớp chính xác thì gắn `column_position`. Cả hai cờ đều chặn tự duyệt. `row_anchor` khử độ nghiêng chung của dòng chữ trước khi gom hàng ([ADR-044](DECISIONS.md)) |
| 6 OCR đa nguồn | OCR cục bộ và Vision | `pixel_column` đo lưới, phóng to hai ô, thử ba tỷ lệ rộng và hai cực sáng, dịch thêm ±1 pixel với ô cao ≤ 10 pixel. Chỉ lấy chuỗi OCR đồng thuận theo [ADR-037](DECISIONS.md). Có cả hai ô thì áp dụng pha OCR thông thường. Khi thiếu ô ở `auto`, yêu cầu duyệt, không gọi Vision. Khi học mà thiếu ô, dùng Vision `original` + `enhanced` và `read_rows` cho bộ nhớ vị trí ([ADR-031](DECISIONS.md)). Các đề xuất Vision không được tính vào chuỗi. |
| 7 Chuẩn hóa | Như §3 | Đã có (`pipeline/normalize.py`) |
| 8 Kiểm chứng | Bảng §3 | Chỉ một phần: quality, `stray_text_filter`, `screen_match*`, `vision_reads`, `vision_gate`, `sticker_mask`, `confidence_shadow` (ADR-019), `vision_row_memory` (ADR-024), `vision_position_memory` (ADR-031). Chưa có `range_*`, `history_*`, `duplicate_image`, `local_quality_*` |
| 9 Chấm tin cậy | Công thức v1 | Đối chiếu Vision theo [ADR-019](DECISIONS.md), lưu `shadow` và check `confidence_shadow`. Quyết định đề xuất từ shadow chỉ dùng báo cáo. Chờ chọn nhánh trước khi khởi chạy Vision. `SPECSNAP_CONFIDENCE_SHADOW=true` vẫn bỏ qua Vision cho `auto` ngoài audit. |
| 9b Cổng template OCR | [ADR-036](DECISIONS.md) | `learning`, `relearning` và seed chưa có bản ghi chạy OCR cùng Vision đọc mọi dòng, `needs_review` với lý do `learning`. Trong `auto`, trích sạch và khớp trực tiếp thì `accepted` với `result.source = auto`, còn lại `needs_review` với `low_confidence`. Mặc định 5% ảnh đạt chuyển sang `audit_sample`, thêm Vision và yêu cầu xác nhận. |
| 9c Trả kết quả sớm ([ADR-041](DECISIONS.md)) | — | Số do OCR đọc → job `completed` không chờ Vision đọc mọi dòng; `vision`, `shadow`, `confidence_shadow` ghi bổ sung khi lượt đọc xong, review đến trước vẫn được dạy bù. Đường lấy số từ Vision vẫn chờ. |
| 10 Vòng học | Như §3 | Định vị ngược từ IN/OUT, kiểm tra quy tắc trên mẫu đã duyệt, gắn hoặc tạo phiên bản template. Khi nhiều ô khớp, thử quy tắc trên ảnh độc lập đã xác nhận. Còn đúng hai ô không nhãn cùng giá trị thì học thành cặp ô ([ADR-025](DECISIONS.md)). Một lần review kết thúc việc của người dùng. Khi OCR hụt số, khả năng học tên dòng Vision phụ thuộc vào dữ liệu Vision theo dòng và một template đích. Đo bằng `eval/replay.py` theo thứ tự upload, mỗi ảnh chỉ gửi một review bằng số. Xem [ADR-016 đến ADR-022](DECISIONS.md). |

**Điều kiện tự duyệt**. Matcher phải khớp ngay cả khi có `label`. Cần hai ô riêng, đủ IN/OUT, không cờ bất thường, kể cả `rounding_unknown` và `mixed_row`. Kiểm độ tin cậy của dòng OCR theo `thresholds.field_accept` (mặc định 0,92). Nếu trường luôn có dấu thập phân trong các lượt đúng mà nay thiếu dấu, yêu cầu review. Khi có ít nhất ba dòng đo được và góc nghiêng tuyệt đối trung vị trên 15°, gắn `screen_tilted`. Đây là tín hiệu về hướng chữ. Pipeline chưa đo biến dạng phối cảnh hoặc tự cắt tứ giác màn hình.

Chạy trong worker: `asyncio.to_thread` + timeout `job_timeout_s` (60 s), không phải `ProcessPoolExecutor`. Worker truyền hạn chót (`pipeline/deadline.py`) vào pipeline; pipeline kiểm tra trước tô tem, OCR, locator và Vision, quá hạn → `PipelineTimeout` → job lỗi `job_timeout` (còn lượt thì thử lại). Một lệnh OCR/Vision đang chạy dở vẫn phải chờ xong. Kho template (learned + dấu vân tay mẫu) cache trong worker, chỉ nạp lại khi số template / `updated_at` / số phiên bản / số mẫu đổi. OCR dùng một engine chung có khóa toàn cục nên các worker trong cùng tiến trình OCR **tuần tự** — chưa đổi vì onnxruntime đã dùng nhiều lõi cho mỗi lệnh; cần đo trước khi tách engine.

Worker ghi token cho từng lần Vision gửi ảnh gốc, ảnh tăng tương phản và yêu cầu đọc mọi dòng, kể cả retry. Một phản hồi có usage vẫn được tính nếu nội dung trích xuất sai JSON. Khi luồng Vision kết thúc muộn, tổng token của job được cập nhật theo đúng lượt gửi. [Tra token và thời gian trong SQLite](ARCHITECTURE.md#usage_events)

`bbox` hiện là pixel `[x0, y0, x1, y1]` trên ảnh gốc (lệch hợp đồng tỉ lệ trong [API.md](API.md)) — chốt khi có cắt màn hình.

## 1. Nguyên tắc

1. **Pipeline chung, cấu hình theo template.** Mọi bước dưới đây giống nhau cho mọi loại màn hình; điểm khác nhau đọc từ template ([LABELS.md](LABELS.md)). Đầu vào chỉ cần ảnh — loại màn hình được nhận dạng ở Bước 4 ([ADR-010](DECISIONS.md)).
2. **Không tin tuyệt đối OCR/AI.** Mỗi giá trị cần nhiều bằng chứng độc lập; thiếu bằng chứng → `needs_review`.
3. **Không suy ra con số.** Chỉ chọn giữa các ứng viên OCR đã đọc được.
4. **Chỉ đọc trong màn hình máy.** Mọi thứ ngoài màn hình bị loại bỏ trước khi OCR.
5. **Thất bại sớm, rẻ.** Ảnh rõ ràng không dùng được bị `rejected` trước khi tốn chi phí OCR/LLM.
6. **Mọi bước đều để lại dấu vết** (ảnh trung gian, ứng viên, thời gian) để debug và người duyệt xem lại.

## 2. Tổng quan

```
 ảnh gốc
   │
   ▼
 [1] Kiểm tra đầu vào ──────── lỗi ──► 400 (ở API) / rejected
   ▼
 [2] Quality gate toàn ảnh ─── quá tệ ──► rejected (too_blurry, low_resolution)
   ▼
 [3] Cắt & nắn màn hình ────── không thấy ──► rejected (screen_not_found)
   ▼
 [4] OCR toàn màn hình + nhận dạng loại màn hình (so khớp kho template)
   │      ├─ khớp mạnh ──────► template (learning | auto)
   │      ├─ client gửi label mà không khớp ──► rejected (label_mismatch)
   │      └─ không khớp ─────► [4c] màn hình lạ: đề xuất ứng viên (heuristic + Vision LLM nếu org cho phép), luôn needs_review
   ▼
 [5] Locator theo template: tìm ô IN, ô OUT ── không thấy ──► field unreadable
   ▼
 [6] OCR đa nguồn trên từng ô (A → [B nếu cần])
   ▼
 [7] Parse + chuẩn hóa theo template (regex, đơn vị, làm tròn)
   ▼
 [8] Kiểm chứng (checks)
   ▼
 [9] Chấm tin cậy từng trường → decision của ảnh → gắn cờ confirmation_required theo trạng thái template
   ▼
 lưu kết quả + ảnh crop → webhook
   ▼
 [10] (khi người dùng xác nhận/sửa) vòng học: định vị ngược → củng cố/cập nhật template → xử lý lại
```

Interface chính (dự kiến, `src/specsnap/pipeline/`):

```python
class PipelineContext:          # truyền qua các bước
    job_id: str
    profile: LabelProfile
    original: np.ndarray
    screen: np.ndarray | None
    text_lines: list[TextLine]  # kết quả text detection trên màn hình
    cells: dict[str, Cell]      # "in"/"out" -> vùng crop
    candidates: dict[str, list[Candidate]]
    checks: list[CheckResult]
    timings_ms: dict[str, int]

class Locator(Protocol):        # pipeline/locators/
    name: ClassVar[str]         # "row_anchor", "table_cell", ...
    def locate(self, ctx: PipelineContext, field: FieldSpec) -> LocateResult: ...

class OcrEngine(Protocol):      # pipeline/ocr/
    name: ClassVar[str]         # "paddle", "vlm_anthropic", ...
    def read(self, crop: np.ndarray, hint: FieldSpec) -> list[Candidate]: ...
```

## 3. Các bước

### Bước 1 — Kiểm tra đầu vào
- Magic bytes: JPEG/PNG/WebP/HEIC. Dung lượng ≤ 15 MB. Giới hạn số pixel (chống decompression bomb).
- Xoay theo EXIF orientation, chuyển về RGB.
- Cạnh ngắn < 600 px → `rejected: low_resolution`.
- Tính SHA-256 để phát hiện ảnh trùng (chỉ cảnh báo trong `checks`, không chặn).

### Bước 2 — Quality gate toàn ảnh
| Chỉ số | Cách tính | Ghi chú |
|---|---|---|
| `blur` | Variance of Laplacian (chuẩn hóa theo kích thước) | |
| `glare` | Tỷ lệ pixel có V > 250 (HSV) | |
| `moire` | Năng lượng đỉnh tần số cao trong phổ FFT | Chụp màn hình LCD hay bị |

Ngưỡng `rejected` toàn ảnh để **rộng** (chỉ loại ảnh hỏng hẳn). Đánh giá chính xác thực hiện cục bộ ở Bước 6.

### Bước 3 — Cắt & nắn màn hình
- Tìm tứ giác màn hình: biên sáng/contour lớn nhất có 4 góc, ưu tiên vùng có độ tương phản nội dung cao.
- Warp perspective về hình chữ nhật; chuẩn hóa chiều rộng (VD 1600 px).
- Nếu profile có `screen.aspect_ratio` → dùng để kiểm tra và chọn ứng viên tứ giác.
- **Mọi pixel ngoài màn hình bị bỏ** — QR, nhãn dán số máy, viền LED không bao giờ vào OCR.
- Lưu `screen.png`.
- v2: detector học máy (YOLO nhẹ) khi có ≥ 300 ảnh gán khung màn hình.
- **Hiện trạng (ADR-012)**: chưa có bộ dò tứ giác — các heuristic cổ điển thất bại trên ảnh mẫu. v1 bỏ qua bước này, OCR trên ảnh gốc, loại chữ lẻ ở xa cụm chính và gắn `screen_not_cropped`. `crop_screen` (nắn theo 4 góc cho trước) đã có sẵn cho khi client gửi góc hoặc có detector.

### Bước 4 — OCR toàn màn hình & nhận dạng loại màn hình
- Chạy text detection + OCR nhanh trên màn hình → danh sách `text_lines` (box + text + conf), dùng lại cho Bước 5.
- Tính **dấu vân tay** của màn hình: tập chữ neo/tiêu đề đọc được, màu chủ đạo, tỉ lệ khung, **chữ ký cấu trúc** (chuỗi kiểu ô theo thứ tự đọc, VD `$ $ $ $ $ % % % $ ...`), hình học tương đối của các ô.
- So khớp với kho template → `match_score` (0..1) từ nhiều tín hiệu, không dựa một tín hiệu đơn lẻ (tránh khớp nhầm hai màn hình giống layout nhưng khác ý nghĩa).
  - Khớp mạnh (≥ ngưỡng `match_accept`): dùng template đó (`learning` hoặc `auto`).
  - Khớp yếu/không rõ giữa hai template: coi như **không khớp**, không tự chọn.
  - Không khớp → **Bước 4c**.
- Nếu client gửi `label` (gợi ý) và template khớp không phải nhãn đó → `rejected: label_mismatch`.
- Không có `label`: bước này **không bao giờ** `rejected` chỉ vì không nhận dạng được; màn hình lạ đi tiếp qua 4c.

#### Bước 4c — Màn hình lạ
- Đề xuất ứng viên IN/OUT bằng heuristic từ khóa (IN: `In`, `Coin in`, `Cash in`, `Bill in`, `Insert Coin`...; OUT: `Out`, `Cashout`, `Refund`, `Handpays`...) trên các `text_lines`.
- Nếu `organizations.settings.allow_external_llm = true`: gọi Vision LLM đề xuất `in_raw`/`out_raw` + ô tương ứng. LLM trả `null` khi không chắc.
- Chỉ nhận ứng viên mà OCR cục bộ **cũng đọc được** (LLM không là nguồn duy nhất, không suy ra số).
- Kết quả luôn `needs_review`, `screen.confirmation_reason = unknown_screen`, trường có `reasons: ["unknown_screen"]`.

### Bước 5 — Locator: tìm ô IN / OUT
Chạy locator được khai báo cho từng trường trong template. Chi tiết từng chiến lược: [LABELS.md — Chiến lược định vị](LABELS.md#3-chiến-lược-định-vị-locator). Màn hình không có chữ nhãn dòng dùng locator `positional` (theo vị trí/cấu trúc).

Nguyên tắc chung với `row_anchor` / `table_cell`:
1. Tìm dòng có text khớp `row_anchor` (fuzzy, ngưỡng ≥ 0.85) **và không khớp** bất kỳ `exclude_rows` nào tốt hơn.
2. Có nhiều dòng khớp → chọn dòng điểm cao nhất; nếu hai dòng đầu chênh < 0.05 → `needs_review` (`ambiguous_row`). Ngoại lệ ([ADR-017](DECISIONS.md)): trong các dòng ngang điểm, dòng khớp **trọn nhãn** (độ giống toàn bộ nhãn ≥ 0.85 và hơn dòng kia ≥ 0.10) thắng không cờ — VD neo `TOTAL IN` chọn dòng `TOTAL IN`, không lẫn `TOTAL IN COIN`.
3. Lấy ô giá trị cùng hàng (chồng lấn theo trục y ≥ 50%), bên phải anchor; với `table_cell` lấy ô nằm dưới tiêu đề `column_header`.
4. Cắt crop có lề 15%, phóng to ×2–3, lưu `crop_in.png` / `crop_out.png`.

Không tìm thấy → trường `unreadable`, ảnh `rejected: field_not_found` nếu cả hai trường đều không thấy, ngược lại `needs_review`.

### Bước 6 — OCR đa nguồn
| Nguồn | Mô tả | Khi nào chạy |
|---|---|---|
| A — PaddleOCR | Recognition trên crop, chạy trên 3 biến thể tiền xử lý (gốc, CLAHE, threshold Otsu) | Luôn |
| B — Vision LLM | Gửi ảnh màn hình đã nắn + crop; prompt yêu cầu JSON `{"in_raw": ..., "out_raw": ...}`, trả `null` khi không chắc, temperature 0 | Khi A chưa đồng thuận / conf thấp, **hoặc** lấy mẫu ngẫu nhiên 10% để giám sát; chỉ khi org cho phép LLM ngoài |

- Mỗi lần đọc sinh `Candidate {raw, char_confs, engine, variant}`.
- So sánh trên **chuỗi raw đầy đủ** (gồm dấu thập phân), sau khi chuẩn hóa ký tự dễ nhầm theo whitelist của parser (`O→0`, `I/l→1`, `S→5`, `B→8` chỉ khi trường là số).
- Quality cục bộ tại crop: blur, glare, chiều cao ký tự (px) → tín hiệu `local_quality`.

### Bước 7 — Parse & chuẩn hóa
Theo `parser`, `raw_format`, `unit`, `rounding` của trường trong template. Nếu `rounding = unknown` và `raw` có phần lẻ → trường `needs_review` (`rounding_unknown`), không tự chọn cách làm tròn:
- `raw_format` (regex) phải khớp toàn chuỗi. VD Keno `^\d{1,9}\.\d{2}$`.
- Quy đổi đơn vị: `cent` → chia 100.
- Làm tròn: `none` | `truncate` | `round_half_up`. VD LoL OUT `200179` cent → `2001.79` → `truncate` → `2001`.
- `drop_fraction` ([ADR-020](DECISIONS.md)): biết chắc bỏ phần lẻ nhưng chưa rõ hướng → phần lẻ < .50 bỏ; ≥ .50 giữ số lẻ + `rounding_unknown`.
- Seed: profile YAML + lớp đè `screen_templates.settings.overrides` (chỉ khóa `rounding`) học từ review (ADR-020).
- `value` lưu dạng số nguyên khi `rounding ≠ none`, ngược lại dạng decimal (không dùng float).

### Bước 8 — Kiểm chứng
| Check | Ý nghĩa | Thất bại → |
|---|---|---|
| `screen_found` | Tìm được màn hình | `rejected` |
| `screen_matches_label` | Chỉ khi client gửi `label`: loại màn hình khớp nhãn đó | `rejected` |
| `screen_type_matched` | Nhận dạng được loại màn hình với `match_score` ≥ ngưỡng | màn hình lạ → `needs_review` (không `rejected`) |
| `row_anchor_in` / `row_anchor_out` | Khớp đúng nhãn dòng, không mơ hồ | trường `needs_review` |
| `column_header_*` | Ô nằm đúng cột cấu hình (VD MASTER) | trường `needs_review` |
| `format_*` | `raw` khớp `raw_format` | trường `needs_review` |
| `ocr_agree_*` | Các biến thể/nguồn cho cùng chuỗi raw | trường `needs_review` |
| `local_quality_*` | Crop không nhòe/lóa, chữ đủ lớn | trường `needs_review` |
| `range_*` | `value` trong `[min, max]` của profile | trường `needs_review` |
| `history_*` *(tùy chọn)* | Có `machine_id`: không giảm so với lần `accepted` gần nhất, không tăng quá `max_delta` | trường `needs_review` |
| `duplicate_image` | Ảnh trùng hash với job khác | chỉ cảnh báo |

Không có check nào dựa trên công thức liên hệ giữa IN và OUT ([ADR-003](DECISIONS.md)).

### Bước 9 — Chấm tin cậy & quyết định

> **v1 thực tế ([ADR-019](DECISIONS.md))**: thay công thức trọng số dưới đây bằng **luật đồng thuận hai nguồn** (OCR template và Vision ra cùng giá trị khác 0, template `auto`), đang chạy bóng để tích lũy bằng chứng (mục tiêu cận trên tỉ lệ sai 95% ≤ 0,5%). Công thức trọng số giữ làm thiết kế v2 khi đủ dữ liệu hiệu chỉnh.

**Tín hiệu mỗi trường**

| Tín hiệu | Phạm vi | Nguồn |
|---|---|---|
| `ocr_conf_min` | 0..1 | Confidence ký tự yếu nhất của ứng viên thắng |
| `agreement` | 0..1 | Tỷ lệ lượt đọc (A×3 biến thể [+B]) cho cùng raw |
| `anchor_score` | 0..1 | Độ khớp nhãn dòng (và tiêu đề cột) |
| `format_ok` | 0/1 | |
| `local_quality` | 0..1 | |
| `history_ok` | 0/1/null | |

**v1 — luật + trọng số**
```
conf = 0.35*ocr_conf_min + 0.35*agreement + 0.15*anchor_score + 0.15*local_quality
nếu format_ok = 0                  → conf = min(conf, 0.30)
nếu nguồn A và B bất đồng          → conf = min(conf, 0.60)
nếu chỉ có nguồn B (A không đọc)   → conf = min(conf, 0.70)   # LLM không là nguồn duy nhất
nếu anchor mơ hồ                   → conf = min(conf, 0.50)
nếu history_ok = 0                 → conf = min(conf, 0.50)
```

**v2 — học từ dữ liệu**: logistic regression / gradient boosting trên các tín hiệu, hiệu chỉnh (isotonic/Platt) trên tập review thật, để `confidence` = xác suất đúng thực tế.

**Quyết định**
```
field.status = accepted      nếu conf ≥ profile.thresholds.field_accept
             = unreadable    nếu không có ứng viên hợp lệ
             = needs_review  còn lại

decision = rejected      nếu có check mức "rejected" thất bại
         = accepted      nếu in.status = out.status = accepted
         = needs_review  còn lại

template.status = learning / relearning  → ép decision = needs_review, confirmation_required = true
template.status = auto                   → giữ decision tính ở trên;
                                           confirmation_required = true với xác suất audit_rate (5–10%) → reason "audit_sample"
màn hình lạ (không có template)          → needs_review, reason "unknown_screen"
```

`field_accept` chọn **theo từng template** từ đường cong precision–coverage trên eval set, sao cho precision trên `accepted` ≥ 99.5%. Với template do hệ thống tự học (chưa có eval set riêng), dùng ngưỡng mặc định chặt và dựa vào cơ chế xác nhận ở Bước 10.

### Bước 10 — Vòng học từ xác nhận của người dùng ([ADR-010](DECISIONS.md))

Kích hoạt khi người dùng gọi `POST /v1/extractions/{id}/review` ([API.md §5.5](API.md#55-post-v1extractionsidreview--xác-nhận-hoặc-sửa-giá-trị)).

**Xác nhận đúng (`confirmed: true`)** trên job đã có template → ghi mẫu `confirmed`, củng cố template (`outcome: reinforced`). Với ảnh lạ chưa gắn template, hai số được xác nhận đi qua bước gắn mẫu hoặc định vị ngược như khi gửi `values`. Bộ đếm của template dùng cửa sổ `n` lần gần nhất.
- `learning` → `auto` khi ≥ `k` trong `n` lần gần nhất đúng (mặc định `n = k = 5`, cấu hình được).

**Sửa số (`values`)**:
0. **Chỉ khác cách làm tròn ([ADR-020](DECISIONS.md))**: job đã có template và mọi trường hoặc đúng, hoặc cùng chuỗi số máy đọc chỉ khác làm tròn (VD `11921.95 → 11921`) → không định vị lại; lấy giao bằng chứng làm tròn (mẫu tốt cũ + bằng chứng tích lũy + ảnh này), đổi `rounding` của trường chưa chốt, hồi quy chặt, ghi phiên bản mới (template học) hoặc lớp đè (seed), xử lý lại job. Trái cách đã chốt → `rounding_conflict`.
1. **Định vị ngược**: trong `text_lines` tìm ô mà OCR đọc được khớp số khách gửi (thử cả `cent→dollar`, `truncate`, `round_half_up`).
   - Khi cần lịch sử đối chứng, chọn các review cùng tổ chức và cùng khóa nhóm màn hình trước. Theo thứ tự upload từ mới đến cũ, chỉ lấy tối đa 120 tệp độc lập đạt ngưỡng bố cục. Tệp hiện tại được loại theo SHA-256. [ADR-023](DECISIONS.md)
   - Thiếu một trong hai số trong OCR → lưu đáp án và mẫu `unlocalized`. Bộ nhớ tên dòng Vision có thể cập nhật riêng nếu đã có template đích và lần đọc mọi dòng. Màn hình lạ chưa có đích lưu là điểm nghẽn đã đo. [Nhật ký replay](progress/log/2026-12-07-codex-numeric-review-learning.md)
   - Nhiều ô khớp (VD `2250.00` lặp ở hai khối) → giữ tất cả giả thuyết tương đương, chờ mẫu sau để thu hẹp; nếu vẫn mơ hồ thì mẫu ở trạng thái `ambiguous`.
   - Bộ học chạy quy tắc của từng ô ứng viên trên các ảnh khác tệp, cùng org, có cùng tập nhãn OCR và bố cục tương thích. Chỉ học khi mỗi trường còn một cách định vị, một ảnh đã duyệt xác nhận được cả cặp và hai trường nằm ở hai ô riêng trên ảnh hiện tại. Khi hai giả thuyết tiếp tục cho cùng số, review vẫn hoàn tất và mẫu chờ thêm bằng chứng. [ADR-022](DECISIONS.md)
   - Trước khi định vị, nếu một template khác đạt độ giống ≥ 0,40 và trích sạch, đúng từng số, hệ thống có thể gắn mẫu vào template đó (`linked`). Nếu nhiều template cùng đủ điều kiện, chúng phải đồng ý về hai ô và đơn vị trên ảnh hiện tại. [ADR-018 và ADR-022](DECISIONS.md)
2. **Sinh quy tắc**: có chữ nhãn → `row_anchor`/`table_cell`; không có chữ nhãn → `positional` (chỉ số trong cột/dòng + chữ ký cấu trúc). Suy ra `unit` và bằng chứng cho `rounding` (xem [ADR-010 §6](DECISIONS.md)).
3. **Phân tích lý do** (Vision LLM nếu org cho phép): giải thích vì sao template cũ sai (nhầm dòng, đọc sai chữ số, màn hình đổi phiên bản) và đề xuất sửa. LLM **không** thay số của khách.
4. **Kiểm tra hồi quy không dùng LLM**: template mới phải trích đúng *tất cả* mẫu `confirmed` trước đó của loại màn hình này. Pass → áp dụng (`outcome: learned`, tăng `template_version`). Fail → ~~`outcome: conflict`~~ (từ [ADR-018](DECISIONS.md)): ghi mẫu `conflict` cho template cũ (giữ nguyên) và học template riêng cho ảnh này (`learned`, `reason = split_after_conflict`). Job dùng seed → tách template học riêng (`forked_from_seed`). Màn hình lạ mà có template học giống ≥ 0.6 và rule mới đúng mọi mẫu cũ của nó → thêm phiên bản (`merged_into_similar`).
5. Sau khi học hoặc gắn template, hệ thống thử xử lý lại chính ảnh đã duyệt. Khi cả hai số khớp chính xác, job nhận `revision + 1` và giữ `confirmation_required = false`. Webhook còn trong lộ trình. [ADR-022](DECISIONS.md)

**Chốt chống vòng lặp sai** (khách xác nhận sai → học sai → trích sai → xác nhận sai): số phải khớp ô OCR đọc được; mẫu mới phải giải thích đúng các mẫu cũ; lấy mẫu kiểm tra khi `auto`. Không chặn được trường hợp khách luôn chọn nhầm cùng một dòng có thật trên màn hình → báo cáo lấy mẫu định kỳ cho người nội bộ ([ROADMAP](ROADMAP.md)).

Số khách gửi **chỉ dùng để học** và làm đáp án eval; không bao giờ điền vào kết quả của ảnh khác.

## 4. Dấu vết debug

Mỗi job lưu: `screen.png`, `crop_in.png`, `crop_out.png`, toàn bộ `candidates`, `checks`, `timings_ms`. Chạy local có cờ `--debug` xuất thêm ảnh vẽ khung các `text_lines` và anchor đã khớp vào `debug/<job_id>/`.

## 5. Đánh giá (eval harness)

```
python -m eval.run --label keno [--profile-version 2] [--engines paddle,vlm]
python -m eval.run --template tpl_...      # hồi quy trên mọi mẫu đã xác nhận của một template
```
Đầu vào: `datasets/<label>/ground_truth.jsonl`; mỗi mẫu người dùng đã xác nhận/sửa tự được thêm vào tập này (nếu org cho phép lưu ảnh, [Q-004](OPEN_QUESTIONS.md)). Đầu ra `eval/reports/<label>-<timestamp>.md|json`:

| Metric | Định nghĩa |
|---|---|
| `field_accuracy` | % trường có `value` = đáp án (bất kể status) |
| `accepted_precision` | % trường `accepted` đúng — **chỉ số quan trọng nhất** |
| `coverage` | % ảnh có `decision = accepted` |
| `reject_recall` | % ảnh đáp án `rejected` bị dịch vụ reject đúng |
| `p95_latency_ms` | |
| Bảng lỗi | Danh sách ảnh sai kèm raw đọc được, để phân tích |

Mọi thay đổi pipeline/profile phải chạy eval và ghi số liệu trước/sau vào nhật ký phiên.

## 6. Hiệu năng mục tiêu

| Bước | Ngân sách (CPU) |
|---|---|
| 1–3 | ≤ 500 ms |
| 4 (text detection toàn màn hình) | ≤ 2 s |
| 5–7 (nguồn A) | ≤ 1.5 s |
| Nguồn B (khi gọi) | ≤ 5 s |
| **Tổng p95** | **≤ 10 s** |
