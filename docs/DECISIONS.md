# Nhật ký quyết định (ADR)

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
| ADR-013 | Vision LLM đề xuất IN/OUT cho keno; ảnh được phép gửi ra ngoài; cổng 3 lớp + kiểm chứng cục bộ | Accepted | 2026-12-03 |
| ADR-012 | v1 chưa cắt/nắn màn hình: bảo đảm ADR-005 ở mức locator và cụm chữ | Accepted (tạm thời) | 2026-12-03 |
| ADR-016 | Vòng học v1: định vị ngược, suy ra rule, hồi quy, đếm lên `auto` (chưa tự duyệt) | Accepted (phạm vi v1) | 2026-12-03 |
| ADR-015 | Luồng chỉ-có-ảnh: match chọn profile, màn hình lạ → Vision tổng quát (cờ `SPECSNAP_MATCH_SELECT`) | Proposed (thử nghiệm) | 2026-12-03 |
| ADR-014 | Tô đen tem QR bằng zxing-cpp, đặt sau cờ kiểm thử `SPECSNAP_STICKER_MASK` (mặc định off) | Proposed (thử nghiệm) | 2026-12-03 |

---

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

## ADR-016 — Vòng học v1: định vị ngược, suy ra rule, hồi quy, đếm lên `auto` (chưa tự duyệt)
- **Trạng thái**: Accepted (phạm vi v1) · 2026-12-03 — chủ dự án chọn làm bước này trước; cụ thể hóa [ADR-010](#adr-010--nhận-dạng-loại-màn-hình-từ-ảnh-không-cần-nhãn--học-mẫu-từ-xác-nhận-của-người-dùng) mục 3–4, 6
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
- **Trạng thái**: Accepted · 2026-12-03 (chủ dự án: "các ảnh publish được gửi ra ngoài" → trả lời Q-005 theo hướng cho phép)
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
