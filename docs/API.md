# Đặc tả API — v1

> Cập nhật lần cuối: 2026-12-03 · Trạng thái: **Thiết kế** (chưa triển khai)
> Mọi thay đổi endpoint/schema/mã lỗi phải sửa file này **trong cùng commit** với code.
> Từ [ADR-010](DECISIONS.md): client chỉ cần gửi **ảnh**; hệ thống tự nhận dạng loại màn hình và học từ xác nhận của người dùng (mục 5.5).

## 1. Quy ước chung

- Base URL: `https://<host>/v1`
- Định dạng: JSON (UTF-8); upload ảnh dùng `multipart/form-data`.
- Thời gian: ISO 8601 UTC, VD `2026-12-02T08:00:00Z`.
- ID có tiền tố: `ext_` (extraction), `rev_` (review), `key_` (API key), `org_`.
- Mọi object có trường `object` cho biết loại (`"extraction"`, `"list"`, `"label"`, ...), giống OpenAI.
- Mỗi response có header `X-Request-Id`; nên ghi lại khi báo lỗi.

## 2. Xác thực

```
Authorization: Bearer sk-live-AbCd...
```

- Key `sk-live-*`: môi trường thật. Key `sk-test-*`: được dùng nhãn `draft`, không tính phí, có thể bị giới hạn chặt hơn.
- Key chỉ hiển thị **một lần** khi tạo. Mất key → thu hồi và tạo key mới.
- Scopes: `extractions:write`, `extractions:read`, `reviews:write`, `admin`.

## 3. Giới hạn tốc độ

Header trả về mọi request:
```
X-RateLimit-Limit-Requests: 120
X-RateLimit-Remaining-Requests: 118
X-RateLimit-Reset-Requests: 12s
```
Vượt giới hạn → `429 rate_limit_exceeded` + `Retry-After`.

## 4. Idempotency

`POST /v1/extractions` nhận header `Idempotency-Key: <chuỗi do client tạo, ≤ 255 ký tự>`. Gửi lại cùng key trong 24h → trả lại đúng job đã tạo (không tạo job mới). Cùng key nhưng nội dung khác → `409 idempotency_conflict`.

## 5. Endpoint

### 5.1. `POST /v1/extractions` — tạo job trích xuất

Scope: `extractions:write`

**Request** (`multipart/form-data`):

| Trường | Bắt buộc | Mô tả |
|---|---|---|
| `file` | Một trong `file`/`image_url` | Ảnh JPEG/PNG/WebP/HEIC, ≤ 15 MB |
| `image_url` | | URL `https` ảnh (thay cho `file`) |
| `label` | | **Tùy chọn** — gợi ý nhãn, VD `keno`. Không gửi: hệ thống tự nhận dạng loại màn hình ([ADR-010](DECISIONS.md)). Có gửi mà không khớp màn hình → `label_mismatch` |
| `machine_id` | | Mã máy do web khách hàng quản lý (dịch vụ không đọc từ ảnh) |
| `metadata` | | JSON string ≤ 4 KB, trả lại nguyên vẹn |
| `webhook_url` | | Ghi đè webhook mặc định của tổ chức |
| `wait` | | Số giây tối đa (0–30) chờ kết quả đồng bộ; mặc định `0` |

**Response** `202 Accepted` (hoặc `200 OK` nếu `wait` và đã xong kịp):
```json
{
  "id": "ext_01JF3K8Q2V6Y7M5N3P4R",
  "object": "extraction",
  "status": "queued",
  "label": null,                  // echo gợi ý nếu có gửi
  "created_at": "2026-12-02T08:00:00Z"
}
```

Ví dụ (chỉ ảnh):
```bash
curl https://<host>/v1/extractions \
  -H "Authorization: Bearer $SPECSNAP_API_KEY" \
  -H "Idempotency-Key: upload-7f3a" \
  -F file=@keno_001.jpg \
  -F machine_id=M-008
```

### 5.2. `GET /v1/extractions/{id}` — lấy kết quả

Scope: `extractions:read`. Trả object [`Extraction`](#extraction).

### 5.3. `GET /v1/extractions` — liệt kê

Scope: `extractions:read`. Query: `status`, `decision`, `label`, `machine_id`, `created_after`, `created_before`, `limit` (≤ 100, mặc định 20), `after` (cursor).

```json
{ "object": "list", "data": [ { "...Extraction" } ], "has_more": true, "next_cursor": "ext_..." }
```

### 5.4. `POST /v1/extractions/{id}/cancel`

Chỉ khi `status = queued`. Trả `Extraction` với `status: "canceled"`.

### 5.5. `POST /v1/extractions/{id}/review` — xác nhận hoặc sửa giá trị

Scope: `reviews:write`. Dùng khi `confirmation_required = true` hoặc để sửa sai bất kỳ job nào (kể cả `accepted`). Đây là kênh để hệ thống **học** ([ADR-010](DECISIONS.md)).

Xác nhận kết quả hệ thống trả là đúng:
```json
{ "confirmed": true, "reviewer": "nv.an" }
```
Sửa lại số đúng (người dùng chỉ cần gửi hai số):
```json
{ "values": { "in": 6980, "out": 4684 }, "reviewer": "nv.an", "note": "OUT bị lóa, đọc lại bằng mắt" }
```
Chỉ được gửi một trong `confirmed: true` hoặc `values`.

Response: `Extraction` đã cập nhật (`result.source = "human"`, `review.status = "done"`) kèm `learning`:

| `learning.outcome` | Nghĩa |
|---|---|
| `reinforced` | Xác nhận đúng, mẫu được củng cố (tính vào `n` lần) |
| `learned` | Số sửa được định vị trên ảnh, hệ thống đã tạo/cập nhật template |
| `unlocalized` | Số gửi **không khớp ô nào OCR đọc được** (có thể gõ nhầm) → lưu số làm kết quả của job nhưng **không dùng để học** |
| `conflict` | Quy tắc mới mâu thuẫn với các mẫu đã xác nhận trước đó → không tự cập nhật, cần người nội bộ xem |
| `ambiguous` | Số gửi khớp **nhiều** ô/cách hiểu (VD cùng số ở hai cột, hoặc vừa dollar vừa cent) → không học, mẫu lưu trạng thái `ambiguous` |
| `recorded` | Job dùng template seed (YAML): mẫu và bộ đếm được ghi nhưng template seed không tự sửa |

`learning` còn có `template_id`, `template_status`, `reason` (khi không học: `no_text_lines`, `value_not_read_by_ocr`, `value_matches_several_cells`, `cannot_derive_rule`, `regression_failed`, `seed_template_not_auto_edited`) và `template_version` (khi `learned`).

> **Trạng thái cài đặt (v1)**: đã có định vị ngược, suy ra rule (`row_anchor`/`positional`, dollar/cent), kiểm tra hồi quy, đếm `learning → auto`. **Chưa có**: xử lý lại ảnh sau `learned` (`revision + 1`, webhook `extraction.reprocessed`), lấy mẫu kiểm tra 5–10% ở `auto`, và `auto` **chưa** làm job được `accepted` (cần chấm tin cậy). `GET /v1/admin/templates` đã có; `/samples` và `/settings` chưa.

Khi `learned`: hệ thống để AI phân tích lý do sai, sửa template, kiểm tra hồi quy rồi **xử lý lại cùng ảnh** (`revision` + 1). Kết quả mới được gửi qua webhook `extraction.reprocessed` với `confirmation_required: true` để người dùng xác nhận lại.

### 5.6. `GET /v1/extractions/{id}/artifacts/{name}`

`name` ∈ `original`, `screen`, `crop_in`, `crop_out`. Trả `302` tới presigned URL (≤ 15 phút). `410 artifact_expired` nếu đã xóa theo chính sách lưu trữ.

### 5.7. `GET /v1/labels` · `GET /v1/labels/{label}`

Danh sách nhãn đang `active` (key test thấy cả `draft`). Với [ADR-010](DECISIONS.md), nhãn là template khởi tạo (seed); các loại màn hình do hệ thống tự học xem ở `GET /v1/admin/templates`.
```json
{
  "object": "label",
  "label": "lol",
  "version": 1,
  "status": "active",
  "display_name": "LoL — Misc Credit Meter",
  "fields": ["in", "out"]
}
```

### 5.8. Admin (scope `admin`)

| Endpoint | Mô tả |
|---|---|
| `POST /v1/admin/api-keys` | Tạo key: `{name, env, scopes, rate_limit_rpm}` → trả `key` **một lần** |
| `GET /v1/admin/api-keys` | Liệt kê (chỉ `prefix`) |
| `DELETE /v1/admin/api-keys/{id}` | Thu hồi |
| `GET /v1/admin/templates` | Liệt kê template màn hình: `status` (`learning`/`auto`/`relearning`), `confirmed_correct`/`window`, tỉ lệ sửa, `rounding` đang suy ra |
| `GET /v1/admin/templates/{id}/samples` | Mẫu đã xác nhận của template (kèm `unlocalized`, `conflict`) |
| `PUT /v1/admin/templates/{id}/settings` | Chỉnh `n`, `k`, tỉ lệ lấy mẫu kiểm tra (`audit_rate`), tắt `auto` thủ công |
| `PUT /v1/admin/labels/{label}` | Tải profile mới (YAML/JSON) → tạo version mới ở `draft` |
| `POST /v1/admin/labels/{label}/versions/{v}/activate` | Kích hoạt version |

## 6. Schema

### Extraction
```json
{
  "id": "ext_01JF3K8Q2V6Y7M5N3P4R",
  "object": "extraction",
  "status": "completed",                 // queued | processing | completed | failed | canceled
  "decision": "accepted",                // accepted | needs_review | rejected | null
  "label": "keno",                       // gợi ý của client, hoặc tên template khởi tạo; null nếu loại màn hình do hệ thống tự học
  "revision": 1,                         // tăng khi xử lý lại sau khi học (mục 5.5)
  "screen": {
    "template_id": "tpl_01JF...",        // null nếu màn hình lạ
    "template_version": 3,
    "template_status": "learning",       // learning | auto | relearning | null
    "match_score": 0.93,                 // 0..1, độ khớp loại màn hình
    "confirmation_required": true,       // true → client nên hiện nút xác nhận/sửa
    "confirmation_reason": "learning"    // learning | audit_sample | low_confidence | unknown_screen
  },
  "machine_id": "M-008",                 // echo từ request, null nếu không gửi
  "metadata": {},
  "result": {                            // giá trị cuối cùng khách nên dùng; null nếu chưa có
    "in": 6980,
    "out": 4684,
    "source": "auto"                     // auto | human
  },
  "fields": {
    "in":  { "...Field" },
    "out": { "...Field" }
  },
  "quality": { "score": 0.81, "blur": 0.90, "glare": 0.12, "moire": 0.20, "issues": [] },
  "checks": [ { "...Check" } ],
  "reject_reasons": [],                  // xem bảng mục 8
  "review": { "status": "not_required", "values": null, "reviewer": null, "reviewed_at": null },
  "error": null,                         // { "code", "message" } khi failed
  "created_at": "2026-12-02T08:00:00Z",
  "completed_at": "2026-12-02T08:00:04Z",
  "artifacts_expire_at": "2026-12-09T08:00:04Z"
}
```

`review.status`: `not_required` | `pending` | `done`.

### Field
```json
{
  "value": 4684,                  // sau chuẩn hóa; null nếu không đọc được
  "raw": "4684.10",               // chuỗi đọc trên màn hình
  "unit": "dollar",
  "confidence": 0.96,             // 0..1, đã hiệu chỉnh
  "status": "accepted",           // accepted | needs_review | unreadable
  "source_row": "CASHOUT",        // anchor đã khớp; null nếu định vị theo vị trí (không có chữ nhãn)
  "bbox": [0.62, 0.41, 0.12, 0.04], // [x, y, w, h] tỉ lệ 0..1 trên màn hình đã nắn, để UI khoanh ô
  "rounding": "truncate",         // none | truncate | round_half_up | unknown
  "reasons": []                   // VD ["ocr_sources_disagree: 4684.10 vs 4664.10", "rounding_unknown"]
}
```

Màn hình lạ (`screen.template_id = null`): `fields.*.status = "needs_review"` và `reasons` chứa `unknown_screen`; giá trị chỉ là **đề xuất ứng viên** (heuristic từ khóa, có thể kèm Vision LLM nếu org cho phép) — luôn cần người dùng xác nhận.

### Check
```json
{ "check": "row_anchor_out", "passed": true, "detail": "matched 'CASHOUT' (score 0.97)" }
```
Danh sách check: xem [PIPELINE.md — Bước 8](PIPELINE.md#bước-8--kiểm-chứng).

## 7. Webhook

Gửi `POST` tới `webhook_url` khi job đổi sang `completed`, `failed` hoặc khi review xong.

```
Content-Type: application/json
SpecSnap-Event: extraction.completed        # extraction.completed | extraction.failed | extraction.reviewed | extraction.reprocessed
SpecSnap-Signature: t=1733126404,v1=<hex HMAC-SHA256(secret, "{t}.{body}")>
```
Body: `{ "event": "extraction.completed", "data": { ...Extraction } }`

- Client xác thực chữ ký, từ chối nếu `t` lệch > 5 phút.
- Client trả `2xx` trong 10s. Nếu không: retry sau 10s, 1m, 5m, 30m, 2h (5 lần).
- Có thể nhận trùng → xử lý idempotent theo `data.id` + `event`.

## 8. Mã lỗi & lý do từ chối

### Lỗi HTTP (`{ "error": { "type", "code", "message", "param" } }`)

| HTTP | type | code | Khi nào |
|---|---|---|---|
| 400 | `invalid_request_error` | `missing_param`, `invalid_param` | Thiếu/sai tham số |
| 400 | `invalid_request_error` | `unknown_label` | Chỉ khi client **có gửi** `label` mà nhãn không tồn tại hoặc không active |
| 400 | `invalid_request_error` | `unsupported_image` | Không phải ảnh hợp lệ |
| 401 | `authentication_error` | `invalid_api_key` | Key sai/thu hồi |
| 403 | `permission_error` | `insufficient_scope` | Thiếu scope |
| 404 | `invalid_request_error` | `not_found` | |
| 409 | `invalid_request_error` | `idempotency_conflict`, `invalid_state` | |
| 410 | `invalid_request_error` | `artifact_expired` | Ảnh đã bị xóa theo retention |
| 413 | `invalid_request_error` | `file_too_large` | |
| 429 | `rate_limit_error` | `rate_limit_exceeded`, `quota_exceeded` | |
| 500/503 | `api_error` | `internal_error`, `overloaded` | |

### `reject_reasons` (job `completed` + `rejected`) — hướng dẫn người chụp lại

| Mã | Gợi ý hiển thị cho người dùng cuối |
|---|---|
| `screen_not_found` | Không thấy màn hình máy — chụp chính diện, đủ khung màn hình |
| `label_mismatch` | Chỉ khi client gửi `label`: màn hình không khớp nhãn đã chọn — kiểm tra nhãn hoặc trang đang mở |
| `too_blurry` | Ảnh bị nhòe — giữ máy chắc tay, lấy nét lại |
| `glare` | Bị lóa/chói — đổi góc chụp, tránh đèn chiếu thẳng |
| `too_small` | Chữ quá nhỏ — chụp gần hơn |
| `field_not_found` | Không tìm thấy dòng IN/OUT — đảm bảo dòng không bị che/cắt; nên chụp cả cột chữ nhãn bên trái |
| `low_resolution` | Độ phân giải thấp |

## 9. Phiên bản API

- Thay đổi **tương thích** (thêm trường, thêm endpoint, thêm mã lỗi): giữ `/v1`, ghi CHANGELOG.
- Thay đổi **phá vỡ**: `/v2`, giữ `/v1` song song tối thiểu 6 tháng.
- Client phải bỏ qua trường không biết.
