# Changelog

> Cập nhật lần cuối: 2026-12-26 · ADR-043

Định dạng theo [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), phiên bản theo [SemVer](https://semver.org/). Ghi những thay đổi ảnh hưởng tới **hành vi/hợp đồng của dịch vụ** (API, kết quả trích xuất, nhãn). Tiến độ làm việc hằng ngày ghi ở [docs/progress/log/](docs/progress/log/).

## [Unreleased]

- Luồng thẻ đang bật thì ảnh không kèm nhãn không còn tự `accepted`, kể cả ở đường dự phòng OCR. [ADR-048](docs/DECISIONS.md)
- Kết quả có thêm trường `retake`: báo ảnh nhòe, nhỏ, lóa... khiến không đọc được số để client yêu cầu chụp lại (khi có số trống) hoặc nhắc kiểm số (khi chưa chắc). [ADR-046](docs/DECISIONS.md)

- Nhanh hơn: ảnh gốc 16 MP bớt khoảng 2 s ở bước dò tem (không phóng ảnh quá 4800 px); worker chạy ngay khi có ảnh mới thay vì chờ chu kỳ poll.

- Sửa: tem QR trên ảnh lớn có thể không được che; nay dò thêm theo ô khi dò cả ảnh không thấy.

- Thêm luồng đọc ảnh bằng model kèm thẻ màn hình học từ xác nhận của khách, tắt mặc định (`SPECSNAP_CARD_READER`). Ảnh gửi model không che tem QR trừ khi `SPECSNAP_STICKER_MASK=on` ([ADR-047](docs/DECISIONS.md)). Kết quả luôn cần xác nhận. Cần `alembic upgrade head`. Chuyển thẻ sang máy khác bằng `specsnap.cli load-cards <file.json>`. [ADR-045](docs/DECISIONS.md)

- Ảnh chụp nghiêng: nhãn và số được ghép đúng hàng hơn, không tốn thêm lượt OCR. [ADR-044](docs/DECISIONS.md)

- Khi nhiều template cùng giống màn hình, dùng template đọc sạch theo chữ nhãn nếu không template nào đọc ra số khác, thay vì chuyển sang Vision tổng quát. Kết quả gắn `anchored_rival` và vẫn cần xác nhận. [ADR-043](docs/DECISIONS.md)

- Cấu hình mới `SPECSNAP_VISION_EFFORT`, mặc định `low` (trước đây không gửi, model tự chọn mức mặc định). Model không nhận `effort` phải đặt `default`. [ADR-042](docs/DECISIONS.md)

- Job có số do OCR đọc (template đang học hoặc mẫu kiểm tra) `completed` ngay, không chờ Vision đối chiếu. `checks[confidence_shadow]` và token Vision xuất hiện sau đó; lúc mới `completed` (và trong webhook) `usage.usage_status` có thể là `partial`, token `null`. IN/OUT và `decision` không đổi. [ADR-041](docs/DECISIONS.md)

- LoL v2 khôi phục dòng `TOTAL BILLS IN` khi hỏng tiền tố và xử lý trường hợp hai template gần điểm. Keno v2 đọc hai ô MASTER bằng RapidOCR và có thể dùng Vision khi thiếu cặp lúc học. Các cờ `weak_row_anchor`, `column_position`, `title_anchor` giữ ảnh lại để xác nhận. [ADR-037](docs/DECISIONS.md)

- Sửa chuỗi 10/10 và 3/3 theo [ADR-036](docs/DECISIONS.md). Chỉ tính cặp OCR trước review trên SHA mới. Chặn dự đoán cũ, hạ template khi người dùng sửa sai và bỏ Vision ở `auto` ngoài audit. Migration `0007` đặt lại tiến độ của template đang hoạt động, giữ quy tắc và mẫu.
- API quản trị thêm `required_correct`, yêu cầu `10 ≤ k = n ≤ 50`. Đổi ngưỡng sẽ học lại. Ảnh bị loại dùng check `quality`, mã `too_much_glare` cho ảnh chói, review trả HTTP 409. Ảnh nghiêng, khớp nhãn sai, nhầm dòng, nghi thiếu dấu thập phân hoặc điểm OCR thấp cần kiểm tra thủ công.

- Webhook GoScan có chữ ký cho job live của tổ chức chỉ định, outbox SQLite, CLI theo dõi và migration 0006. Worker xử lý lỗi lưu theo lượt và bảo vệ kết quả khi một lượt cũ kết thúc muộn.

- Swagger hiển thị schema phản hồi thành công và lỗi của từng API, gồm biên nhận upload, kết quả review, phân trang và định dạng ảnh gốc.

### Added
- Vision chọn được nhà cung cấp: `SPECSNAP_VISION_PROVIDER=anthropic` (mặc định) hoặc `openai` với `SPECSNAP_OPENAI_API_KEY`, `SPECSNAP_OPENAI_VISION_MODEL` (bắt buộc), `SPECSNAP_OPENAI_BASE_URL` (tùy chọn). Usage OpenAI được ghi vào `vision_calls`/`usage_events` như Anthropic. Extra mới `[openai]`. [ADR-038](docs/DECISIONS.md)
- `python -m specsnap.cli consolidate-templates` giờ còn gộp template học về seed khi rule seed đã trích đúng mọi mẫu của nó, và tắt template học có rule không còn trích đúng mẫu nào. Mỗi thay đổi chỉ được giữ khi không ảnh đã review nào đang đúng bị hỏng. Mặc định chạy thử; `--apply` sao lưu DB trước khi sửa. [ADR-033](docs/DECISIONS.md)
- Swagger và hướng dẫn tích hợp đánh dấu trường bắt buộc của API POST. OpenAPI mô tả file upload bắt buộc và hai dạng payload review.
- Hai API quản trị đặt ngưỡng k/n cho template dùng chung và bật/tắt học từ review theo tổ chức. Review khi tắt vẫn lưu đủ IN/OUT. [Hướng dẫn tích hợp](docs/TICH_HOP_API.md)
- Màn keno (và mọi màn chỉ đọc bằng Vision của template): khi Vision không trả được IN/OUT vì không đọc được nhãn dòng, số được đề xuất theo vị trí trong cột đã học từ review (vd số thứ 1 / thứ 2 của cột MASTER), quy đổi theo cách làm tròn đã học. Chỉ dùng sau ≥ 2 mẫu có nhãn xác nhận cùng vị trí; đánh dấu `vision_position_memory`; vẫn cần xác nhận. Nhánh này giờ luôn đọc thêm mọi dòng bằng Vision (+1 lần gọi Vision mỗi ảnh). [ADR-031](docs/DECISIONS.md)
- `/ui` hiển thị cờ gọi Vision, token vào/ra và thời gian xử lý của từng job. Mở **Chi tiết job** để xem các lần gửi, gồm retry, timeout và yêu cầu đang chờ. API trả tổng trong `usage`, hỗ trợ `include_vision_calls=true` khi lấy một job. [API](docs/API.md)
- Màn hình mà OCR không đọc được số (VD keno) hoặc không phân định được ô, và không khớp template nào, giờ vẫn được nhớ sau review nếu Vision đọc đúng cả IN và OUT ở dòng có tên. Ảnh sau cùng loại rơi về Vision tổng quát sẽ được đề xuất theo tên dòng, đơn vị và cách làm tròn đã học (`vision_row_memory`), vẫn cần xác nhận. `learning.vision` của review có thêm giá trị `vision_only:learned|narrowed|reset` và `kept`. [ADR-030](docs/DECISIONS.md)
- Màn hình in một đại lượng ở hai dòng có nhãn, có thể khác đơn vị (VD `TOTAL OUT` = `TOTAL DROP POINTS`, `TOTAL DROP BOX` tính cent = `BILLS IN` tính đô), giờ học được sau một lần review thay vì luôn `ambiguous`. Hai dòng cùng gọi tên trường (`OUT PAID` / `OUT OTHER`) vẫn chờ ảnh phân biệt như trước. Khi trích, hai ô lệch nhau → `pair_disagree`. Phản hồi review không còn trả `candidates` cho những trường đã học được theo cách này. [ADR-029](docs/DECISIONS.md)
- Thống kê nội bộ theo job có token Vision vào/ra, `used_llm` và thời gian worker. SQLite lưu từng lần gửi, kể cả retry. Các lần chưa nhận đủ usage và lịch sử trước migration 0005 có trạng thái riêng. [Cách tra cứu](docs/ARCHITECTURE.md#usage_events)
- Khi matcher không chắc loại màn hình nhưng OCR đọc được tiêu đề của seed đứng đầu (VD `TERMINAL AUDIT`, `Meters`), dùng seed đó thay vì Vision tổng quát. Đánh dấu bằng `fields.*.reasons` chứa `title_anchor` và check `title_anchor`. Màn keno (OCR không đọc được số) nhờ vậy học được cách làm tròn sau lần sửa đầu tiên. [ADR-027](docs/DECISIONS.md)
- Template positional tự học chịu được ô `$0.00`/`%` đọc thừa hoặc sót và ô 0 thêm ở đầu/cuối cột: định vị theo hạng trong cùng kiểu ô, chữ ký cấu trúc nới cho đoạn ô 0/%. Ít trường bị `structure_mismatch` hơn; ô tiền thừa/thiếu vẫn bị gắn cờ. [ADR-026](docs/DECISIONS.md)
- Màn hình in lặp cùng một số ở hai ô không nhãn (VD màn Accounting) giờ học được sau một lần review, thay vì luôn `ambiguous`. Khi trích, hai ô phải khớp; lệch thì `fields.*.reasons` chứa `pair_disagree`, một ô không đọc được thì chứa `pair_missing`. Khi matcher báo mơ hồ nhưng mọi template đối thủ trích sạch ra cùng IN/OUT, kết quả dùng template đứng đầu, kèm `rivals_agree` (reason và check). Locator positional bỏ qua số lẻ ngoài cột chính và nhận `$0.00` bị OCR đọc lệch. [ADR-025](docs/DECISIONS.md)
- Ảnh không nhận ra loại màn hình (nhánh Vision tổng quát) được dò trong bộ nhớ dòng của mọi template đã học. Khi các template cùng cho một giá trị, đề xuất dùng tên dòng, đơn vị và cách làm tròn đã học, thay cho đoán chung của Vision. Đánh dấu bằng `fields.*.reasons` chứa `vision_row_memory`, `vision_memory_conflict`, và check `vision_row_memory`. Kết quả vẫn cần xác nhận. [ADR-024](docs/DECISIONS.md)
- Khi nhiều loại màn hình được upload xen kẽ, bộ học có thể dùng lại ảnh đã duyệt từ trước. Giới hạn 120 ảnh đối chứng áp dụng trong cùng nhóm màn hình sau khi lọc bố cục và tệp trùng. [ADR-023](docs/DECISIONS.md)
- Người dùng chỉ cần kiểm tra, sửa và xác nhận IN/OUT một lần. Khi cùng số nằm ở nhiều ô, bộ học tự đối chiếu ảnh đã duyệt để xác định vị trí. Review vẫn hoàn tất trong khi bộ học chờ thêm bằng chứng. [ADR-022](docs/DECISIONS.md)
- Khi các template cạnh tranh đã học cùng một cặp nhãn IN/OUT, luồng chỉ gửi ảnh có thể điền trước cả hai giá trị bằng số OCR ngay sau mỗi nhãn. Kết quả cần người dùng xác nhận ([ADR-021](docs/DECISIONS.md)).
- Tài liệu thiết kế: kiến trúc, đặc tả API v1, pipeline trích xuất, cấu hình nhãn.
- Profile nhãn `keno` v1 và `lol` v1 (`status: draft`).
- Khung ghi nhận tiến độ cho AI agent: `AGENTS.md`, `CLAUDE.md`, `docs/progress/`.
- Thiết kế (ADR-010): nhận dạng loại màn hình từ ảnh, template tự học từ xác nhận/sửa số của người dùng (`learning` → `auto` → `relearning`), locator `positional`, endpoint review hỗ trợ `confirmed`, trường `screen`/`revision`/`learning` trong API, webhook `extraction.reprocessed`, endpoint admin `/v1/admin/templates`.

- Giai đoạn 1: khung dịch vụ chạy được với pipeline giả (luôn `needs_review`): `POST/GET/list/cancel/review /v1/extractions`, `GET /v1/labels`, admin API key, CLI `create-key`, hàng chờ bền trong SQLite, worker (retry/timeout), janitor (dọn dữ liệu, sao lưu), migration Alembic `0001`, `Dockerfile`/`docker-compose.yml` (chưa chạy thử).

- Giao diện kiểm thử `/ui` (tắt bằng `SPECSNAP_ENABLE_UI=false`): upload ảnh, bảng IN/OUT sửa tại chỗ, phóng to ảnh có khung ô, lọc nhãn/trạng thái, phân trang 20 dòng/trang, nút Xác nhận/Chỉnh sửa. Xem [API.md §9](docs/API.md).
- Học khi số khớp nhiều ô (ADR-017): `POST /review` nhận `cells` (ô người dùng chọn); review `ambiguous` trả `learning.candidates`. `/ui` cho chọn ô bằng nút hoặc bấm khung trên ảnh.
- Học (ADR-018): `learning.outcome = linked` — số sửa mà một template sẵn có trích đúng → gắn mẫu vào template đó thay vì học template trùng; `learning.reason` khi `learned`: `forked_from_seed:<nhãn>`, `split_after_conflict:<id>`, `merged_into_similar`. CLI `python -m specsnap.cli consolidate-templates [--apply]` gộp template học trùng. `eval/replay.py` phát lại đợt test đã review.
- API: `GET /v1/extractions/{id}/artifacts/original` (trả thẳng ảnh gốc; `screen`/`crop_*` chưa có); `GET /v1/extractions` thêm `offset`, `total`, `review_status` và `label=other`.

### Changed
- Nhận dạng màn hình khi OCR đọc kém (ADR-040): chữ phụ của profile so gần đúng (chấp nhận `LE1SURE`, `TIOKET`); ở màn hình lạ, tiêu đề do Vision đọc khớp đúng một seed (vd `TERMINAL A` → Keno) thì chuyển sang seed đó, gắn `title_anchor` + `vision_title` và check `vision_title`. Ảnh Keno chụp nguyên khung nay dùng lời nhắc và quy tắc của Keno thay vì Vision tổng quát.
- Màn hình lạ (Vision tổng quát): bộ nhớ dòng (Mức 0) chỉ lấy từ template có điểm giống màn hình ≥ 0,4, nên tên dòng trùng của loại màn hình khác không còn ghi đè đề xuất Vision (vd IN 7380.00 bị thay bằng 0). [ADR-039](docs/DECISIONS.md)
- Vòng đời template OCR (ADR-035): template `auto` chỉ chạy OCR và **tự `accepted`** khi khớp trực tiếp và trích sạch (`result.source = auto`); không đạt → `needs_review` (`low_confidence`); 5% ảnh đạt được giữ lại làm `audit_sample` (`SPECSNAP_AUDIT_RATE`). Template `learning`/`relearning` có thêm Vision đọc mọi dòng, `confirmation_reason = learning`. Ngưỡng mặc định `learning → auto` đổi 5/5 → **10/10**; người dùng sửa khi `auto` → `relearning`, cần 3/3 để quay lại. Chỉ xác nhận số do OCR đọc mới được đếm; ảnh trùng SHA-256 không đếm (`learning.reason = duplicate_image`).
- Quality gate (`blur`/`glare`/giải mã ảnh) chạy **đầu tiên** trong pipeline: ảnh hỏng luôn `rejected` (`too_blurry`, `too_much_glare`, `unreadable_image`), kể cả job trước đây rơi về pipeline giả (không nhãn + tắt `SPECSNAP_MATCH_SELECT`, thiếu OCR, nhãn cần Vision mà cổng đóng). Các job rơi về pipeline giả nay có `quality` thay vì `{}`.
- `Extraction.label` và bộ lọc `label` dùng **nhãn hiệu lực** (nhãn client gửi, hoặc template seed pipeline đã chọn) thay vì chỉ nhãn client gửi.
- Thiết kế lưu trữ (ADR-011): dùng SQLite (WAL) + thư mục ảnh cục bộ, hàng chờ trong bảng job; hoãn Redis, PostgreSQL, MinIO. Thêm chính sách dọn dữ liệu và sao lưu định kỳ.
- Thiết kế API: `label` trong `POST /v1/extractions` chuyển từ **bắt buộc** sang **tùy chọn** (ADR-010). `unknown_label` / `label_mismatch` chỉ xảy ra khi client có gửi `label`.
- Job quá `job_timeout_s` ghi `error.code = "job_timeout"` (trước là `TimeoutError`). Pipeline tự dừng ở bước kế tiếp khi quá hạn thay vì chạy tiếp ngầm sau khi job đã được thử lại.
- Locator `row_anchor`: trong các dòng ngang điểm, dòng khớp trọn nhãn thắng (không còn `ambiguous_row` giữa `TOTAL IN` và `TOTAL IN COIN`); `exclude_rows` loại được dòng khi ngang điểm. Template tự học tự sinh `exclude_rows` (ADR-017).
- Vision LLM: các lần đọc độc lập của một ảnh chạy song song (độ trễ ≈ một lần gọi thay vì cộng dồn).
- Học cách làm tròn (ADR-020): sửa chỉ khác cách làm tròn (VD `11921.95 → 11921`) nay học `rounding` cho template thay vì bị coi là xác nhận — template học thêm phiên bản, seed ghi lớp đè `settings.overrides` (YAML không đổi). Giá trị `rounding` mới `drop_fraction`; template học mới dùng nó khi chưa rõ cắt hay làm tròn (trước là `unknown`, nay `4684.10 → 4684`). Outcome mới `rounding_conflict`, `rounding_pending`. CLI `python -m specsnap.cli relearn-rounding [--apply]`.
- Chấm tin cậy v1 **chạy bóng** (ADR-019, `SPECSNAP_CONFIDENCE_SHADOW`, mặc định tắt): Vision đọc mọi dòng song song với OCR; ghi "lẽ ra tự duyệt" khi OCR template và Vision đồng thuận (check `confidence_shadow`, `extraction_results.shadow`); quyết định không đổi. Review học thêm bộ nhớ Vision theo tên dòng (`learning.vision`). CLI `python -m specsnap.cli shadow-report`. Migration `0003`.
- Nhận dạng loại màn hình: mỗi template so khớp bằng nhiều dấu vân tay (lúc tạo + mẫu đã xác nhận); seed cũng được cộng dấu vân tay từ mẫu tốt (ADR-018).
- Review không còn trả `recorded` (sửa số trên seed → tách template học riêng) và `conflict` (trượt hồi quy → học template riêng, template cũ giữ nguyên).
