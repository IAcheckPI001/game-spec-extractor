# Kiến trúc hệ thống

> Cập nhật lần cuối: 2026-12-27 · ADR-045 · Trạng thái: **Thiết kế và khung dịch vụ đã triển khai** (API, hàng chờ SQLite, worker, janitor, `/ui`). Hiện trạng pipeline: [PIPELINE.md §0](PIPELINE.md#0-hiện-trạng-code-pipeline-v1-2026-12-04)

`organizations.settings.learning_enabled` bật học theo tổ chức, mặc định true. Ngưỡng `screen_templates.settings.k/n` dùng chung. API review và đổi ngưỡng dùng `BEGIN IMMEDIATE` trước khi đọc trạng thái để các thao tác kiểm SHA và cập nhật chuỗi diễn ra tuần tự. Worker kiểm lại trạng thái, quy tắc và đợt học khi giữ khóa ghi kết quả. Xem [ADR-036](DECISIONS.md).
> Liên quan: [API.md](API.md) · [PIPELINE.md](PIPELINE.md) · [LABELS.md](LABELS.md) · [DECISIONS.md](DECISIONS.md)
>
> **Lưu trữ theo [ADR-011](DECISIONS.md):** SQLite (file `.db`, WAL) + thư mục ảnh cục bộ; **hoãn Redis, PostgreSQL, MinIO**. Hàng chờ là bảng `extraction_jobs` (bền), worker chạy trong cùng ứng dụng. Chuyển sang PostgreSQL/Redis/S3 khi cần nhiều máy hoặc tải cao (điều kiện ở ADR-011). Các sơ đồ dưới đây: cột `postgres` = SQLite; `redis`/`enqueue`/`pop` = `INSERT status='queued'` và worker claim nguyên tử.

## 1. Tổng quan

```
 Web khách hàng (hàng chờ upload của khách)
        │  HTTPS · Authorization: Bearer sk-live-...
        ▼
 ┌──────────────────────── specsnap-api (FastAPI) ────────────────────────┐
 │ Auth API key → Rate limit → Validate → Idempotency                      │
 │ POST /v1/extractions: lưu ảnh → INSERT job (queued) → enqueue job_id    │
 │                       → 202 {id, status: "queued"}                      │
 │ GET  /v1/extractions/{id}: đọc job + kết quả từ DB                      │
 └───────────────┬────────────────────────────────────────────────────────┘
                 │ Bảng extraction_jobs (hàng chờ bền, SQLite)
                 ▼
 ┌─────────────────────── specsnap-worker (N bản) ────────────────────────┐
 │ Lấy job → tải ảnh → pipeline (PIPELINE.md) → lưu kết quả + ảnh crop     │
 │ → cập nhật job (completed/failed) → gửi webhook (nếu có)               │
 └───────────────┬────────────────────────────────────────────────────────┘
                 ▼
 SQLite (data/specsnap.db, WAL) ── metadata, job, kết quả, API key, profile nhãn, template, mẫu, review, usage
 Thư mục ảnh (data/objects/, qua ObjectStore; S3 sau) ── ảnh gốc, ảnh màn hình đã nắn, ảnh crop IN/OUT
 janitor (tác vụ nền trong ứng dụng) ── dọn ảnh và dữ liệu cũ theo chính sách lưu trữ (ADR-011)
```

### Thành phần

| Service | Vai trò | Scale |
|---|---|---|
| `api` | Nhận request, xác thực, tạo job, trả kết quả | Ngang, stateless |
| `worker` | Chạy pipeline trích xuất (CPU nặng, trong `ProcessPoolExecutor`; GPU tùy chọn cho OCR). **Hiện tại**: `worker_concurrency` (mặc định 2) tác vụ asyncio trong tiến trình API, pipeline chạy bằng `asyncio.to_thread`; engine OCR dùng chung có khóa nên OCR tuần tự | Pool trong ứng dụng; tách tiến trình phải cùng máy/volume |
| `webhook-sender` | Gửi callback có chữ ký, retry bằng tác vụ asyncio riêng khi worker bật | — |
| `janitor` | Dọn ảnh, dữ liệu cũ, job treo quá timeout, sao lưu | 1 tác vụ nền |
| SQLite | Dữ liệu bền vững + hàng chờ job | 1 file, 1 máy |
| Rate limit | Bộ đếm trong bộ nhớ theo tiến trình | — |
| Thư mục ảnh | Lưu ảnh (`ObjectStore` cục bộ) | Volume bền vững |

*(Hoãn: `postgres`, `redis`, `minio`/S3 — xem [ADR-011](DECISIONS.md).)*

## 2. Vòng đời một request

```
Web KH          api                 storage     postgres        redis      worker
  │ POST ─────────►│                    │           │              │          │
  │                │ verify key, limits │           │              │          │
  │                │ check Idempotency-Key ────────►│              │          │
  │                │ put original ─────►│           │              │          │
  │                │ INSERT job(queued) ───────────►│              │          │
  │                │ enqueue(job_id) ──────────────────────────────►│          │
  │◄── 202 {id} ───│                    │           │              │          │
  │                                     │           │              │◄─ pop ───│
  │                                     │◄────────── get original ─────────────│
  │                                     │           │◄─ status=processing ────│
  │                                     │  pipeline (PIPELINE.md)              │
  │                                     │◄────────── put crops ────────────────│
  │                                     │           │◄─ result, completed ────│
  │◄──────────────── webhook (HMAC) ──────────────────────────────────────────│
  │ GET /v1/extractions/{id} (hoặc polling) ──► api ──► postgres               │
```

### Trạng thái job (`status`) — trạng thái **xử lý kỹ thuật**

```
queued ──► processing ──► completed
   │            │
   │            └──► (lỗi hệ thống, còn lượt retry) ──► queued
   │            └──► (hết retry) ──► failed
   └──► canceled (khách hủy khi còn queued)
```

- `attempts` tối đa: 3, backoff 10s / 60s. Timeout mỗi lần: 60s.
- Job ở `processing` quá 5 phút (worker chết) → janitor đưa lại `queued`.

### Quyết định (`decision`) — kết quả **nghiệp vụ**, chỉ có khi `status = completed`

| decision | Nghĩa | `result` trả khách |
|---|---|---|
| `accepted` | Cả IN và OUT đạt ngưỡng tin cậy, mọi kiểm chứng qua | Có giá trị, `source: "auto"` |
| `needs_review` | Đọc được nhưng có trường chưa chắc | `null` cho đến khi có review |
| `rejected` | Ảnh không dùng được / sai màn hình / sai nhãn | `null`, kèm `reject_reasons` |

Sau khi review: `review.status = done`, `result` được điền với `source: "human"`. `decision` gốc giữ nguyên để thống kê.

> Ảnh xấu là `completed + rejected`, **không phải** `failed`. `failed` chỉ dành cho lỗi hệ thống.

## 3. Công nghệ

| Lớp | Lựa chọn | Ghi chú |
|---|---|---|
| Ngôn ngữ | Python 3.12 | |
| API | FastAPI, Pydantic v2, Uvicorn | OpenAPI tự sinh tại `/v1/openapi.json` |
| Queue | Bảng `extraction_jobs` trong SQLite + asyncio worker | Bền qua restart; interface `JobQueue` để sau đổi sang Redis + Arq |
| DB | SQLite (WAL), SQLAlchemy 2 (async, `aiosqlite`), Alembic | Đổi PostgreSQL = đổi chuỗi kết nối (ADR-011) |
| Object storage | Thư mục cục bộ `data/objects/` | Qua interface `ObjectStore`; S3-compatible khi cần |
| Xử lý ảnh | OpenCV, NumPy, Pillow (+ pillow-heif) | |
| OCR | PaddleOCR (nguồn A), Vision LLM qua interface `OcrEngine` (nguồn B) | Xem [PIPELINE.md](PIPELINE.md#bước-6--ocr-đa-nguồn) |
| Cấu hình | pydantic-settings, biến môi trường `SPECSNAP_*` | |
| Quan sát | structlog (JSON), Prometheus metrics, Sentry | |
| Đóng gói | Docker, docker-compose (dev/pilot) | |

## 4. Mô hình dữ liệu (SQLite)

ID dùng ULID có tiền tố kiểu OpenAI: `org_`, `key_`, `ext_`, `rev_`, `tpl_`, `smp_`.

> Ký hiệu kiểu trong các bảng dưới là kiểu **logic**. Trên SQLite ([ADR-011](DECISIONS.md)): `jsonb` → JSON lưu dạng TEXT; `enum` → TEXT + `CHECK`; `text[]` → JSON; `timestamptz` → TEXT ISO 8601 UTC; `vector` → BLOB (tùy chọn). Mọi ghi vào template dùng `BEGIN IMMEDIATE` (một writer, tuần tự).

### `organizations`
| Cột | Kiểu | Ghi chú |
|---|---|---|
| id | text PK | `org_...` |
| name | text | |
| settings | jsonb | retention, cho phép LLM ngoài, quota |
| created_at | timestamptz | |

### `api_keys`
| Cột | Kiểu | Ghi chú |
|---|---|---|
| id | text PK | `key_...` |
| org_id | FK | |
| name | text | Tên gợi nhớ |
| prefix | text, unique | 12 ký tự đầu, VD `sk-live-AbCd` — hiển thị/tra cứu |
| hash | text | HMAC-SHA256(key, `SPECSNAP_KEY_PEPPER`) |
| env | enum `live`/`test` | |
| scopes | text[] | `extractions:write`, `extractions:read`, `reviews:write`, `admin` |
| rate_limit_rpm | int | |
| status | enum `active`/`revoked` | |
| last_used_at, created_at, revoked_at | timestamptz | |

### `label_profiles`
| Cột | Kiểu | Ghi chú |
|---|---|---|
| label | text | VD `keno` |
| version | int | PK (label, version) |
| status | enum `draft`/`active`/`disabled` | Chỉ 1 version `active` / label |
| spec | jsonb | Nội dung YAML đã parse + validate |
| created_at | timestamptz | |

Nguồn gốc: file YAML trong `src/specsnap/labels/` → đồng bộ vào DB khi deploy. Job lưu `label_version` đã dùng để kết quả luôn tái lập được.

Từ [ADR-010](DECISIONS.md), mỗi profile nhãn được nạp thành một **template khởi tạo (seed)** trong `screen_templates` (xem dưới). `label_profiles` giữ vai trò nguồn của các seed viết tay.

### `screen_templates` ([ADR-010](DECISIONS.md))
| Cột | Kiểu | Ghi chú |
|---|---|---|
| id | text PK | `tpl_...` |
| name | text, null | Tên gợi nhớ (VD `keno`; null với loại do hệ thống tự học) |
| origin | enum `seed`/`learned` | `seed`: từ YAML viết tay |
| org_id | FK, null | null = dùng chung mọi org; cột có sẵn để tách sau ([Q-008](OPEN_QUESTIONS.md)) |
| status | enum `learning`/`auto`/`relearning`/`disabled` | Vòng đời theo ADR-010; `disabled` + `settings.merged_into` khi bị gộp (`python -m specsnap.cli consolidate-templates`, ADR-018). `settings.vision_spec`: bộ nhớ Vision theo tên dòng ([ADR-019](DECISIONS.md)). `settings.overrides` (chỉ seed): lớp đè FieldSpec học từ review, hiện chỉ khóa `rounding`; `settings.rounding_evidence`: các cách làm tròn còn khả dĩ theo trường ([ADR-020](DECISIONS.md)) |
| fingerprint | jsonb | Chữ neo/tiêu đề, màu chủ đạo, tỉ lệ khung, chữ ký cấu trúc, hình học tương đối |
| embedding | blob, null | Tùy chọn cho so khớp loại màn hình (tính độ tương đồng trong ứng dụng; không dùng pgvector) |
| settings | jsonb | `k = n`, mặc định 10. `qualified_after` ghi ngưỡng lúc lên `auto`. `decimal_fields` ghi các trường luôn thấy dấu thập phân. `before_0007` lưu lịch sử cũ, không trả qua admin. |
| recent_outcomes | jsonb | Tối đa 50 sự kiện. `correct` khi sửa ngắt chuỗi, `confirm` khi OCR đúng cả cặp trên SHA mới. |
| learning_epoch | integer | Tăng khi ngắt chuỗi, đổi ngưỡng hoặc thay quy tắc qua bộ học. |
| ocr_rule_hash | text, null | SHA-256 của nguồn, phiên bản và quy tắc trường có hiệu lực khi xác nhận. |
| created_at, updated_at | timestamptz | |

### `screen_cards` ([ADR-045](DECISIONS.md))

| Cột | Kiểu | Ghi chú |
|---|---|---|
| id, org_id, slug | text | `slug` duy nhất trong tổ chức. |
| text | text | Mô tả cách nhận màn hình và chỗ đặt IN/OUT; không chứa số. |
| rules | json | Đơn vị, cách làm tròn suy ra cho từng trường. |
| samples | json | Tối đa 10 job đã xác nhận, chỉ dùng kiểm hồi quy. |
| version, created_at, updated_at | | |

### `template_versions`
| Cột | Kiểu | Ghi chú |
|---|---|---|
| template_id | FK | PK (template_id, version) |
| version | int | Tăng mỗi lần học/sửa; job lưu `template_version` đã dùng |
| spec | jsonb | `fields.in`/`fields.out` (FieldSpec như [LABELS.md](LABELS.md#fieldspec), gồm `positional`), `unit`, `rounding` (có thể `unknown`) + bằng chứng làm tròn |
| change_reason | text | Lý do AI/hệ thống đưa ra khi sửa |
| regression | jsonb | Kết quả hồi quy trên các mẫu `confirmed` (số mẫu, pass/fail) |
| created_at | timestamptz | |

### `template_samples`
| Cột | Kiểu | Ghi chú |
|---|---|---|
| id | text PK | `smp_...` |
| template_id | FK, null | null nếu chưa gán template |
| job_id | FK | Ảnh nguồn (có thể đã hết hạn lưu, giữ `text_lines` đã trích) |
| status | enum | `confirmed` / `corrected` / `unlocalized` / `ambiguous` / `conflict` |
| truth | jsonb | `{in, out}` do người dùng xác nhận/gửi — **chỉ dùng để học và làm eval** |
| located | jsonb | Ô khớp trên ảnh (bbox, raw, quy đổi đã dùng) |
| text_lines | jsonb | Kết quả OCR toàn màn hình (đủ để chạy hồi quy mà không cần ảnh gốc) |
| created_at | timestamptz | |

### `extraction_jobs`

Khi cần phân biệt ô trùng số, bộ học dùng `image_sha256` và `org_id` của job để chọn tệp độc lập của cùng tổ chức. Đáp án mới nhất của ảnh đã duyệt nằm trong `extraction_results.final`. Quy tắc được thử lại trên `text_lines` đã lưu của ảnh đó. [ADR-022](DECISIONS.md)

| Cột | Kiểu | Ghi chú |
|---|---|---|
| id | text PK | `ext_...` |
| org_id, api_key_id | FK | |
| label, label_version | | `label` nullable (client không bắt buộc gửi, ADR-010) |
| template_id, template_version | FK, null | Template đã dùng; null với màn hình lạ |
| next_attempt_at | timestamptz, null | Hàng chờ: chưa nhận trước thời điểm này (backoff retry) |
| request_fingerprint | text, null | sha256(ảnh + label + machine_id) để phát hiện `idempotency_conflict` |
| content_type | text | Định dạng ảnh phát hiện bằng magic bytes |
| revision | int | Tăng khi xử lý lại sau khi học |
| confirmation_required, confirmation_reason | bool, enum | Xem [API.md](API.md#extraction) |
| status | enum | `queued/processing/completed/failed/canceled` |
| decision | enum, null | `accepted/needs_review/rejected` |
| attempts | int | |
| idempotency_key | text, null | unique (api_key_id, idempotency_key), hết hạn 24h |
| image_sha256 | text | Phát hiện upload trùng |
| original_object_key | text, null | null sau khi ảnh bị xóa theo retention |
| machine_id | text, null | Chỉ khi khách gửi; không đọc từ ảnh |
| metadata | jsonb | Dữ liệu tự do của khách, trả lại nguyên vẹn |
| webhook_url | text, null | |
| error | jsonb, null | Khi `failed` |
| created_at, started_at, completed_at, expires_at | timestamptz | `expires_at`: hạn xóa ảnh gốc |

### `extraction_results`
| Cột | Kiểu | Ghi chú |
|---|---|---|
| job_id | PK, FK | |
| fields | jsonb | `{in: {...}, out: {...}}` — xem schema `Field` trong [API.md](API.md#field) |
| ocr_prediction | jsonb, null | Bằng chứng OCR lần đầu gồm nguồn, hash quy tắc, đợt học, giá trị và trường có dấu thập phân. Giữ nguyên khi review hoặc xử lý lại. Migration 0007 để trống cho job cũ. |
| checks | jsonb | Danh sách kiểm chứng |
| quality | jsonb | Điểm chất lượng ảnh |
| reject_reasons | text[] | |
| candidates | jsonb | Mọi ứng viên OCR (debug, không trả qua API public) |
| timings_ms | jsonb | Thời gian từng bước |
| artifacts | jsonb | Object key của ảnh nắn, ảnh crop |
| final | jsonb, null | Giá trị cuối khách nên dùng `{in, out, source: "auto"\|"human"}`; điền khi `accepted` hoặc sau review |
| text_lines, profile_source | jsonb / text, null | Dòng OCR cụm chính và profile đã dùng. Ô đọc lần hai có thêm `cell = [tên cột, chỉ số hàng]` trong JSON theo ADR-037. Không tính ô này vào dấu vân tay. Dữ liệu cũ vẫn đọc được |
| screen_group_key | text, null | SHA-256 của tập nhãn chữ OCR chuẩn hóa, có chỉ mục để tìm review cùng nhóm. Migration 0004 bổ sung khóa cho kết quả đã được người dùng duyệt và còn đủ nhãn. |
| vision | jsonb, null | Vision đọc mọi dòng `{screen_title, rows, in_guess, out_guess}` khi chạy bóng ([ADR-019](DECISIONS.md), migration 0003) — học bộ nhớ tên dòng khi có review. Khi số do OCR đọc, cột này (cùng `shadow`) được ghi sau khi job đã `completed` ([ADR-041](DECISIONS.md)) |
| shadow | jsonb, null | Kết quả chấm đồng thuận lúc xử lý (`rules`, `agree`, `would_accept`, `values`, `template_status`) — không đổi `decision`; `python -m specsnap.cli shadow-report` |

### `reviews`
| Cột | Kiểu | Ghi chú |
|---|---|---|
| id | text PK | `rev_...` |
| job_id | FK | |
| kind | enum `confirm`/`correct` | Xác nhận đúng hay sửa số ([API.md §5.5](API.md#55-post-v1extractionsidreview--xác-nhận-hoặc-sửa-giá-trị)) |
| values | jsonb | `{in: 6980, out: 4684}` |
| learning_outcome | text, null | `reinforced`/`learned`/`linked`/`unlocalized`/`ambiguous` (cũ: `conflict`/`recorded`, trước ADR-018) |
| reviewer | text | Do khách gửi |
| note | text | |
| created_at | timestamptz | |

### `usage_events`
Từ migration `0005`, worker mở một dòng duy nhất cho mỗi `job_id` khi bắt đầu xử lý. Dòng này chứa org, key, label, decision, tổng token và `duration_ms` của lượt worker kết thúc gần nhất. Thời gian chờ trong hàng đợi và các lượt trước nằm ngoài số đo này. Tra cứu nội bộ bằng SQLite:

```sql
SELECT used_llm, input_tokens, output_tokens, llm_tokens, usage_status, duration_ms
FROM usage_events WHERE job_id = :job_id;

SELECT call_id, worker_attempt, operation, variant, model, started_at, duration_ms,
       status, input_tokens, output_tokens
FROM vision_calls WHERE job_id = :job_id ORDER BY started_at, call_id;
```

| `usage_status` | Ý nghĩa |
|---|---|
| `complete` | Đủ số liệu đến thời điểm tra cứu. Job chỉ OCR có `used_llm=false` và 0 token. Khi có lần gửi Vision, `used_llm=true` và `llm_tokens` bằng tổng vào + ra nếu đủ dữ liệu. |
| `partial` | Ít nhất một lần gửi đang chờ hoặc thiếu usage. Từng cột vào/ra là tổng đã biết, NULL khi chưa có số nào. `llm_tokens` là NULL. Phản hồi về muộn tự cập nhật tổng. |
| `legacy_unknown` | Dữ liệu trước khi đo. Migration giữ thời gian đã ghi, đặt `used_llm=true` nếu có bằng chứng đã dùng Vision và để NULL khi chưa xác định. Hai cột token vào/ra lịch sử đều NULL. |

### `vision_calls`

Danh sách job trong `/ui` dùng các tổng từ `usage_events`. Khi mở chi tiết, API kiểm tra scope `extractions:read` và tổ chức sở hữu job trước khi trả lịch sử của riêng job đó. [Hợp đồng API](API.md#52-get-v1extractionsid--lấy-kết-quả)

Một dòng cho mỗi lần SDK gửi yêu cầu đọc ảnh hoặc đọc mọi dòng. Retry SDK sinh `call_id` mới trong cùng `worker_attempt`. Retry của worker tăng `worker_attempt`. Trạng thái ban đầu là `pending`, sau đó là mã HTTP (ví dụ `http_200`, `http_503`) hoặc tên lỗi đường truyền (ví dụ `ReadTimeout`). `input_tokens` và `output_tokens` lấy từ đối tượng `usage` trong phản hồi của nhà cung cấp. Thời lượng các lần gửi có thể chồng lấn khi pipeline đọc song song. [ADR-028](DECISIONS.md)

## 5. Lưu trữ ảnh & thời hạn

### Mục đích lưu
1. **Chuyển ảnh từ API sang worker** (bắt buộc) — không đưa ảnh vào hàng chờ (hàng chờ chỉ giữ `job_id`); worker chết vẫn retry được.
2. **Người duyệt xem lại** khi `needs_review`.
3. **Đối soát / khiếu nại** — bằng chứng cho từng giá trị.
4. **Bộ dữ liệu cải thiện độ chính xác** — chỉ khi khách đồng ý ([Q-004](OPEN_QUESTIONS.md)).

### Object key
```
orgs/{org_id}/extractions/{job_id}/original.{ext}
orgs/{org_id}/extractions/{job_id}/screen.png        # màn hình đã cắt & nắn
orgs/{org_id}/extractions/{job_id}/crop_in.png
orgs/{org_id}/extractions/{job_id}/crop_out.png
datasets/{label}/...                                  # bucket riêng, chỉ khi khách đồng ý
```

### Chính sách mặc định (ghi đè được qua `organizations.settings.retention`)

| Trạng thái | Ảnh gốc + screen | Ảnh crop IN/OUT | Kết quả JSON |
|---|---|---|---|
| `accepted` | 7 ngày | 30 ngày | Lâu dài |
| `needs_review` | Đến khi review xong + 30 ngày | như ảnh gốc | Lâu dài |
| `rejected` | 3 ngày | 3 ngày | Lâu dài |
| `failed` | Hết retry + 7 ngày | — | Lâu dài |

Thực thi: `expires_at` trên job + janitor chạy mỗi giờ (+ lifecycle rule S3 làm lưới an toàn 90 ngày).

Phương án thay thế: `retention.mode = "ephemeral"` (xóa ngay khi job kết thúc) hoặc khách gửi `image_url` thay vì file.

### Dọn dữ liệu & sao lưu định kỳ ([ADR-011](DECISIONS.md))

Ngoài việc xóa ảnh, janitor làm sạch cả database (mặc định, cấu hình được):

| Việc | Tần suất | Quy tắc |
|---|---|---|
| Đưa job treo về hàng chờ | Mỗi phút | `processing` quá 5 phút → `queued` |
| Xóa khóa idempotency hết hạn | Mỗi giờ | Quá 24 giờ |
| Xóa `candidates`, `timings_ms`, `text_lines` của job cũ | Hằng ngày | Sau 90 ngày; giữ `fields`, `decision`, `result` |
| Gọn `template_samples` | Hằng tuần | Mỗi template giữ ~50 mẫu `confirmed` gần nhất + mọi mẫu `corrected`/`conflict` + mẫu đại diện cho mỗi quy tắc; xóa `unlocalized` cũ sau 90 ngày. **Không xóa mẫu cần cho hồi quy** (PIPELINE Bước 10) |
| Gọn `template_versions` | Hằng tuần | Giữ bản đang dùng + ~10 bản gần nhất |
| Gộp `usage_events` | Hằng tháng | Gộp theo ngày rồi xóa dòng chi tiết |
| `PRAGMA integrity_check` + `VACUUM` | Hằng tuần, ngoài giờ cao điểm | SQLite không tự thu nhỏ file |
| Sao lưu | Hằng ngày | Lệnh backup của SQLite, giữ 7–30 bản; sao lưu cả `data/objects/` nếu cần giữ ảnh |

Volume chứa `data/specsnap.db` và `data/objects/` phải bền vững (mount volume khi chạy Docker); mất volume = mất toàn bộ template đã học.

## 6. Bảo mật

- API key chỉ hiển thị một lần; DB lưu HMAC; so sánh constant-time; log chỉ ghi `prefix`.
- Ảnh: mã hóa at-rest (SSE), bucket private, truy cập qua presigned URL ≤ 15 phút.
- Upload: giới hạn 15 MB, kiểm tra magic bytes (không tin `Content-Type`), giải mã ảnh trong worker với giới hạn kích thước pixel (chống decompression bomb).
- `image_url`: chỉ `https`, chặn IP nội bộ/metadata (chống SSRF), timeout 10s, giới hạn dung lượng.
- Webhook: ký HMAC-SHA256 bằng secret dùng chung với đầu nhận GoScan, lọc theo tổ chức và khóa live.
- Gửi ảnh ra Vision LLM bên ngoài chỉ khi `organizations.settings.allow_external_llm = true` (áp dụng cả cho đề xuất ở màn hình lạ và phân tích lý do sai sau khi khách sửa số, [ADR-010](DECISIONS.md)).
- Nhà cung cấp Vision chọn ở cấp máy chủ bằng `SPECSNAP_VISION_PROVIDER` (`anthropic` mặc định, hoặc `openai`), luôn bằng API key của tổ chức vận hành; không dùng tài khoản ChatGPT/Codex cá nhân ([ADR-038](DECISIONS.md)). Hai nhà cung cấp dùng chung lời nhắc, kiểm chứng cục bộ và bảng `vision_calls`/`usage_events`.
- Kho template dùng chung chỉ chứa **quy tắc** (fingerprint, FieldSpec), không chứa ảnh; ảnh/`text_lines` của mẫu thuộc org nguồn và theo chính sách lưu ([ADR-009](DECISIONS.md)). `template_samples.truth` không bao giờ được dùng để điền kết quả cho job khác.

## 7. Cấu hình (biến môi trường)

| Biến | Ví dụ | Ghi chú |
|---|---|---|
| `SPECSNAP_DATABASE_URL` | `sqlite+aiosqlite:///data/specsnap.db` | Đổi sang `postgresql+asyncpg://...` khi chuyển PostgreSQL |
| `SPECSNAP_DATA_DIR` | `data` | Chứa `specsnap.db` và `objects/` |
| `SPECSNAP_BACKUP_DIR` / `_BACKUP_KEEP` | `backups` / `14` | Sao lưu hằng ngày |
| `SPECSNAP_REDIS_URL` | *(hoãn, chưa dùng)* | Chỉ khi chuyển sang Redis + Arq |
| `SPECSNAP_STORAGE_ENDPOINT` / `_BUCKET` / `_ACCESS_KEY` / `_SECRET_KEY` | | |
| `SPECSNAP_KEY_PEPPER` | (secret) | HMAC API key |
| `SPECSNAP_MAX_UPLOAD_MB` | `15` | |
| `SPECSNAP_WORKER_CONCURRENCY` | `2` | |
| `SPECSNAP_JOB_TIMEOUT_S` | `60` | |
| `SPECSNAP_VISION_EFFORT` | `low` | `output_config.effort` cho model Anthropic; `default` = không gửi ([ADR-042](DECISIONS.md)) |
| `SPECSNAP_CARD_READER` | `false` | Đọc ảnh không nhãn bằng model kèm thẻ màn hình ([ADR-045](DECISIONS.md)); cần `ALLOW_EXTERNAL_LLM` và `ANTHROPIC_API_KEY` |
| `SPECSNAP_CARD_MODEL` | `claude-opus-5-6` | |
| `SPECSNAP_CARD_TIMEOUT_S` / `_CARD_WRITE_TIMEOUT_S` | `8` / `60` | Lượt đọc / lượt viết thẻ |
| `SPECSNAP_MATCH_SELECT` | `false` | Luồng chỉ-có-ảnh ([ADR-015](DECISIONS.md)) |
| `SPECSNAP_CONFIDENCE_SHADOW` | `false` | Ghi đối chiếu Vision. Template OCR `auto` ngoài mẫu kiểm tra luôn bỏ qua Vision. |
| `SPECSNAP_AUDIT_RATE` | `0.05` | Tỉ lệ lấy mẫu từ ảnh `auto` đủ điều kiện. |
| `SPECSNAP_ENABLE_UI` | `true` | Phục vụ giao diện kiểm thử tĩnh tại `/ui` ([API.md §10](API.md)); tắt ở môi trường production |
| `SPECSNAP_OCR_B_PROVIDER` | `none` / `anthropic` / `openai` | |
| `SPECSNAP_OCR_B_API_KEY` | (secret) | |
| `SPECSNAP_LOG_LEVEL` | `INFO` | |

Mẫu đầy đủ sẽ nằm trong `.env.example` (Giai đoạn 1).

## 8. Triển khai

- **Dev/pilot**: `docker-compose.yml` chỉ một dịch vụ `specsnap` (API + pool worker + janitor trong cùng ứng dụng), mount một volume cho `data/`. Không cần postgres, redis, minio.
- **Production** (một khách, một máy): như pilot, thêm sao lưu hằng ngày ra nơi khác.
- **Mở rộng** (khi đạt điều kiện ở [ADR-011](DECISIONS.md)): chuyển sang PostgreSQL + Redis/Arq + S3, tách `api`/`worker`, autoscale worker theo độ dài queue.
- Migration DB bằng Alembic chạy trước khi khởi động `api`.

## 9. Giám sát

| Metric | Mục đích |
|---|---|
| `specsnap_jobs_total{label,decision}` | Tỷ lệ accepted/review/rejected theo nhãn — tụt bất thường = drift |
| `specsnap_job_duration_seconds{step}` | Thời gian từng bước pipeline |
| `specsnap_queue_depth` | Autoscale worker |
| `specsnap_ocr_b_calls_total`, token | Chi phí LLM |
| `specsnap_webhook_failures_total` | |
| `specsnap_template_status{status}` | Số template theo trạng thái `learning/auto/relearning` |
| `specsnap_template_correction_rate{template}` | Tỉ lệ khách sửa số trên cửa sổ gần nhất — tăng ở template `auto` = drift/học sai, cảnh báo |
| `specsnap_learning_outcome_total{outcome}` | `reinforced/learned/linked/unlocalized/ambiguous` |
| `specsnap_unknown_screen_total` | Tốc độ xuất hiện loại màn hình lạ |

Log JSON có `job_id`, `org_id`, `label` ở mọi dòng.


### Giao dịch kết quả và webhook (ADR-034)

Worker cập nhật kết quả và ghi một dòng vào `webhook_deliveries` trong cùng giao dịch. Lỗi lưu tính vào giới hạn lượt xử lý. Worker chỉ được hoàn tất lượt `processing` có số lần thử trùng với lượt đang giữ. Bộ gửi nhận tối đa bốn dòng đến hạn một lần bằng UPDATE RETURNING, giữ quyền gửi trong timeout + 30 giây. Mỗi dòng có duy nhất một cặp job/sự kiện. Việc ghi kết quả giao kiểm tra số lượt gửi để một phản hồi tới muộn không ghi đè lượt sau. Hết lượt có log ERROR và CLI `python -m specsnap.cli webhooks`. Bảng lưu trạng thái, lịch thử lại, mã HTTP và lỗi gần nhất. Payload được nạp lại khi giao từ cùng truy vấn với GET.
