# Đặc tả API — v1

> Cập nhật lần cuối: 2026-12-10 · Đã đối chiếu Responses của Swagger với API v1. Hướng dẫn khách hàng: [Gửi ảnh, lấy kết quả và xác nhận IN/OUT](TICH_HOP_API.md). Bản hiện tại có API extraction, labels, quản lý key, cấu hình học và giao diện kiểm thử. Trạng thái pipeline ở [PIPELINE.md §0](PIPELINE.md#0-hiện-trạng-code-pipeline-v1-2026-12-04).
> Mọi thay đổi endpoint/schema/mã lỗi phải sửa file này **trong cùng commit** với code.
> Từ [ADR-010](DECISIONS.md): client chỉ cần gửi **ảnh**; hệ thống tự nhận dạng loại màn hình và học từ xác nhận của người dùng (mục 5.5).

Trong `/docs`, mở một thao tác rồi chọn **Responses → Example Value** để xem ví dụ, hoặc **Schema** để xem kiểu và trường bắt buộc của từng mã HTTP. Với upload, `202` trả biên nhận và `200` trả toàn bộ extraction. Khi review thành công, response có thêm `learning`. Khi tải artifact, `200` trả trực tiếp dữ liệu ảnh. Lỗi kiểm tra tham số của API dùng HTTP `400` với các trường `error.type`, `code`, `message` và `param`. Schema máy đọc nằm tại `/v1/openapi.json`.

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
- Scopes: `extractions:write`, `extractions:read`, `reviews:write`, `admin`, `templates:configure`. Quyền cuối dành cho quản trị viên hệ thống thay đổi template dùng chung. Cấp qua CLI trên server.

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

Bảng [các trường bắt buộc và tùy chọn của từng POST](TICH_HOP_API.md#tra-nhanh-payload-của-các-api-post) phân biệt body với header và tham số đường dẫn. Schema review mô tả hai lựa chọn xác nhận hoặc sửa bằng `oneOf`.

### 5.1. `POST /v1/extractions` — tạo job trích xuất

Trong Swagger, **Request body** là form gửi ảnh. **Responses → 202** là biên nhận JSON chứa `id`, `object`, `status`, `label` và `created_at`. Dùng `id` cho bước tra cứu kết quả ở §5.2.

Scope: `extractions:write`

**Request** (`multipart/form-data`):

| Trường | Bắt buộc | Mô tả |
|---|---|---|
| `file` | Một trong `file`/`image_url` | Ảnh JPEG/PNG/WebP/HEIC, ≤ 15 MB |
| `image_url` | | URL `https` ảnh (thay cho `file`) |
| `label` | | **Tùy chọn** — gợi ý nhãn, VD `keno`. Không gửi: hệ thống tự nhận dạng loại màn hình ([ADR-010](DECISIONS.md)). Có gửi mà không khớp màn hình → `label_mismatch` |
| `machine_id` | | Mã máy do web khách hàng quản lý (dịch vụ không đọc từ ảnh) |
| `metadata` | | JSON string ≤ 4 KB, trả lại nguyên vẹn |
| `webhook_url` | | Tiếp nhận để tương thích. Server cấu hình địa chỉ GoScan. |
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

Thêm `?include_vision_calls=true` để lấy `vision_calls`. Mỗi phần tử là một lần gửi thực tế đến Vision, sắp theo `started_at` rồi `call_id`. Lỗi, lần thử lại và lần còn chờ đều có dòng riêng. `worker_attempt` bắt đầu từ 1 và giữ nguyên qua các lần SDK tự gửi lại trong cùng lượt worker. Mảng rỗng khi chưa có bản ghi. Mặc định và trong kết quả liệt kê, trường này được lược bỏ.

```json
{
  "call_id": "vc_01JF...",
  "worker_attempt": 1,
  "operation": "read",
  "variant": "original",
  "model": "claude-sonnet-5-5",
  "started_at": "2026-12-07T08:30:10.254Z",
  "status": "ReadTimeout",
  "input_tokens": null,
  "output_tokens": null,
  "duration_ms": 20001
}
```

### 5.3. `GET /v1/extractions` — liệt kê

Scope: `extractions:read`. Query: `status`, `decision`, `label`, `review_status`, `machine_id`, `created_after`, `created_before`, `limit` (≤ 100, mặc định 20), `after` (cursor) **hoặc** `offset` (≥ 0). Gửi cả `after` và `offset` → `400 invalid_param`.

- `label`: lọc theo **nhãn hiệu lực** — nhãn client gửi, hoặc nếu không gửi thì tên template seed mà pipeline đã chọn (`result.profile_source = seed:<nhãn>`). `label=other` = chưa nhận dạng được nhãn nào (không có nhãn gợi ý, không khớp template seed; gồm cả màn hình do hệ thống tự học và màn hình lạ).
- `review_status`: `pending` (cần người xác nhận, chưa có review) · `done` (đã có review của người) · `not_required` (không cần và chưa có review, VD tự duyệt hoặc bị từ chối).
- `total`: tổng số job khớp bộ lọc (không tính `after`/`offset`/`limit`), để UI vẽ số trang.

```json
{ "object": "list", "data": [ { "...Extraction" } ], "has_more": true, "next_cursor": "ext_...", "total": 168 }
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

Một lần gửi review hợp lệ hoàn tất việc kiểm tra của người dùng. API v1 vẫn nhận `cells` tùy chọn của tích hợp cũ. UI gửi `confirmed` hoặc `values` và bộ học tự đối chiếu các vị trí khả dĩ qua nhiều ảnh đã duyệt. [ADR-022](DECISIONS.md)
```json
{ "values": { "in": 19065, "out": 10356 }, "cells": { "in": 3, "out": 5 } }
```
- `cells.<in|out>` = `learning.candidates.<in|out>[].line` (chỉ số dòng trong `text_lines` đã lưu của job). Gửi một hoặc cả hai khóa.
- Server kiểm: dòng có thật, IN và OUT không cùng một ô, số gửi khớp chữ OCR trong ô đó theo đúng một cách hiểu (đọc thẳng / ÷100, có xét làm tròn). Sai → `400 invalid_param`, `param` = `cells.in` | `cells.out` | `cells`; **không ghi review**.
- Ô hợp lệ → hệ thống chỉ định vị trong ô đó, suy ra đơn vị và rule như bình thường (`learned` / `linked` / ...).

Response: `Extraction` đã cập nhật (`result.source = "human"`, `review.status = "done"`) kèm `learning`:

| `learning.outcome` | Nghĩa |
|---|---|
| `reinforced` | Xác nhận đúng, mẫu được củng cố (tính vào `n` lần) |
| `learning_disabled` | Review đã lưu kết quả cuối của người dùng. Tổ chức tạm dừng học nên lượt này được bỏ qua ở bộ học OCR, Vision, bộ đếm và lịch sử đối chiếu. |
| `learned` | Số sửa được định vị trên ảnh, hệ thống đã tạo/cập nhật template. `reason` cho biết trường hợp đặc biệt ([ADR-018](DECISIONS.md)): `forked_from_seed:<nhãn>` (job dùng seed: tách template học riêng, seed không đổi), `split_after_conflict:<template_id>` (rule mới mâu thuẫn mẫu cũ của template đã dùng: học template riêng, template cũ giữ nguyên + mẫu `conflict`), `merged_into_similar` (thêm phiên bản cho template học gần giống thay vì tạo mới), `rounding:<trường>=<cách>` (sửa chỉ khác cách làm tròn, VD `11921.95 → 11921`: template học thêm phiên bản, seed ghi lớp đè `settings.overrides`; không tạo template — [ADR-020](DECISIONS.md)) |
| `linked` | Một template **sẵn có** trích đúng từng số người dùng gửi (màn hình đã biết nhưng không được nhận ra): mẫu được gắn vào template đó (cộng dấu vân tay), job xử lý lại theo template đó; không tạo template mới ([ADR-018](DECISIONS.md)) |
| `rounding_conflict` | Số sửa chỉ khác **cách làm tròn** nhưng trái cách template đã chốt (YAML / rule học trước) hoặc trượt hồi quy chặt → không sửa rule, mẫu `conflict` ([ADR-020](DECISIONS.md)); `reason = rounding:<trường>` hoặc `rounding_regression` |
| `rounding_pending` | Số sửa chỉ khác cách làm tròn nhưng chưa đủ bằng chứng để đổi rule → ghi mẫu `corrected` + bằng chứng ([ADR-020](DECISIONS.md)) |
| `unlocalized` | Thiếu dòng OCR, thiếu ít nhất một số khớp đáp án hoặc chưa sinh được quy tắc định vị. Review lưu đáp án của ảnh. Nếu có dữ liệu Vision theo dòng và template đích, bộ nhớ Vision vẫn có thể học riêng. |
| `conflict` | *(Không còn sinh ra từ ADR-018 — nay là `learned` + `split_after_conflict`; review cũ có thể mang giá trị này)* |
| `ambiguous` | Nhiều ô hoặc đơn vị còn khớp đáp án, hoặc hai trường cùng trỏ một ô. Review đã hoàn tất. Bộ học chờ ảnh đã duyệt giúp phân biệt. |
| `recorded` | *(Không còn sinh ra từ ADR-018 — nay là `learned` + `forked_from_seed`; review cũ có thể mang giá trị này)* |

`learning` có `template_id`, `template_status`, `template_version` và `reason` khi áp dụng. Với `unlocalized`, lý do là `no_text_lines`, `value_not_read_by_ocr` hoặc `cannot_derive_rule`. Với `ambiguous`, lý do là `awaiting_distinguishing_example`. Khi ảnh đã duyệt trước đó giúp học được quy tắc, `learning.evidence = "prior_reviews"`. Khi có lần đọc mọi dòng và template đích, `learning.vision` có thể là `learned`, `narrowed`, `reset`, `partial` hoặc `unreadable`. [ADR-019](DECISIONS.md)

Một số giá trị khác của `learning.vision` ([ADR-030](DECISIONS.md)):
- `kept`: review `ambiguous` mâu thuẫn bộ nhớ đã có, nên bộ nhớ được giữ nguyên.
- `vision_only:learned`, `vision_only:narrowed` hoặc `vision_only:reset`: job không gắn template và OCR không học được rule, nên bộ học tạo hoặc cập nhật template chỉ-Vision. Template này chỉ góp bộ nhớ dòng cho nhánh Vision tổng quát.

`learning.candidates` (chỉ khi `ambiguous`), mỗi trường mơ hồ một danh sách:
```json
{ "in": [ { "line": 3, "text": "1906500", "row": "TOTAL IN", "units": ["cent"], "bbox": [410, 92, 520, 112] },
          { "line": 9, "text": "19065", "row": "TOTAL IN COIN", "units": ["dollar"], "bbox": [430, 205, 500, 225] } ] }
```
`units`: cách hiểu khớp số đã gửi (`dollar` = đọc thẳng, `cent` = ÷100). `bbox`: như `Field.bbox` (v1 là pixel `[x0,y0,x1,y1]` trên ảnh gốc). Hai trường cùng khớp một ô → cả hai đều có danh sách.

> Sau `learned` hoặc `linked`, hệ thống có thể áp quy tắc mới lên `text_lines` của chính job. Khi cả hai số tái tạo đúng đáp án, `revision` tăng một, `fields` và check `reprocessed` ghi nhận lần xử lý lại, `learning.reprocessed = true`. Review vẫn hoàn tất với `screen.confirmation_required = false`. [ADR-022](DECISIONS.md)
>
> **Trạng thái cài đặt (v1)**: đã có định vị ngược, suy ra rule, kiểm tra hồi quy, đếm `learning → auto` và chỉnh ngưỡng k/n. Chấm tin cậy chạy bóng theo [ADR-019](DECISIONS.md). Lấy mẫu kiểm tra, duyệt thật và endpoint danh sách samples còn nằm trong lộ trình.


### 5.6. `GET /v1/extractions/{id}/artifacts/{name}`

`name` ∈ `original`, `screen`, `crop_in`, `crop_out`. Trả `302` tới presigned URL (≤ 15 phút). `410 artifact_expired` nếu đã xóa theo chính sách lưu trữ.

> **Trạng thái cài đặt (v1)**: chỉ có `original`. Kho ảnh cục bộ không có presigned URL nên endpoint **trả thẳng nội dung ảnh** (`200`, `Content-Type` của ảnh, `Cache-Control: private, max-age=300`) thay vì `302`. Cần `Authorization: Bearer` như mọi endpoint, vì vậy trình duyệt phải `fetch` kèm header rồi tạo blob URL (không dùng `<img src>` trực tiếp). `screen`/`crop_in`/`crop_out` → `404 not_found` cho đến khi pipeline cắt màn hình (Giai đoạn 2). Job khác tổ chức → `404`; ảnh đã bị janitor xóa → `410 artifact_expired`.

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

### 5.8. Quản trị

| Endpoint | Mô tả |
|---|---|
| `POST /v1/admin/api-keys` | Tạo key: `{name, env, scopes, rate_limit_rpm}` → trả `key` **một lần** |
| `GET /v1/admin/api-keys` | Liệt kê (chỉ `prefix`) |
| `DELETE /v1/admin/api-keys/{id}` | Thu hồi |
| `GET /v1/admin/templates` | Liệt kê template màn hình: `status` (`learning`/`auto`/`relearning`), `confirmed_correct`/`window`, tỉ lệ sửa, `rounding` đang suy ra |
| `GET /v1/admin/templates/{id}/samples` | Mẫu đã xác nhận của template (kèm `unlocalized`, `conflict`) |
| `PUT /v1/admin/templates/{id}/settings` | Scope `templates:configure`. Gửi đủ hai số nguyên `{"k":3,"n":5}`, trả 200 `{"template_id":"tpl_demo","k":3,"n":5}`. |
| `PATCH /v1/admin/learning` | Scope `admin`. Gửi `{"enabled":false}` hoặc `{"enabled":true}`, trả 200 `{"org_id":"org_demo","enabled":false}` tương ứng. Tổ chức lấy từ key. |
| `PUT /v1/admin/labels/{label}` | Tải profile mới (YAML/JSON) → tạo version mới ở `draft` |
| `POST /v1/admin/labels/{label}/versions/{v}/activate` | Kích hoạt version |

Hai API cấu hình chỉ nhận đúng các trường và kiểu JSON ở §5.8. Ràng buộc `1 ≤ k ≤ n ≤ 50`. Một thay đổi ngưỡng chỉ xét lên `auto` từ lần củng cố hợp lệ kế tiếp, dùng lịch sử sẵn có. Một tổ chức mới mặc định bật học. Tắt học vẫn lưu review và giữ template phục vụ ảnh tiếp theo. Bật lại áp dụng cho review tiếp theo. Thay đổi hiệu lực khi ghi thành công. Cả hai API trả 400 khi sai payload, 401 khi key không hợp lệ, 403 khi thiếu quyền. ID template không tồn tại trả 404. Các scope quản trị dùng `admin` trừ API ngưỡng dùng `templates:configure`. API tạo key qua HTTP trả 403 nếu yêu cầu cấp scope đặc biệt này. Ví dụ lệnh CLI cho người vận hành:

```bash
python -m specsnap.cli create-key --name template-operator --env live --scopes admin,templates:configure
```

## 6. Schema

### Extraction
```json
{
  "id": "ext_01JF3K8Q2V6Y7M5N3P4R",
  "object": "extraction",
  "status": "completed",                 // queued | processing | completed | failed | canceled
  "decision": "accepted",                // accepted | needs_review | rejected | null
  "label": "keno",                       // gợi ý của client, hoặc tên template seed pipeline đã chọn (nhãn hiệu lực); null nếu loại màn hình do hệ thống tự học/lạ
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
  "quality": { "blur": 152.4, "glare": 0.12 }, // {} khi chưa đo chất lượng ảnh
  "checks": [ { "...Check" } ],
  "usage": { "used_llm": true, "input_tokens": 300, "output_tokens": 30, "duration_ms": 7021, "usage_status": "complete" },
  "reject_reasons": [],                  // xem bảng mục 8
  "review": { "status": "not_required", "values": null, "reviewer": null, "reviewed_at": null },
  "error": null,                         // { "code", "message" } khi failed; code: job_timeout | image_missing | <tên exception>; cũng có khi job đang queued chờ thử lại
  "created_at": "2026-12-02T08:00:00Z",
  "completed_at": "2026-12-02T08:00:04Z",
  "artifacts_expire_at": "2026-12-09T08:00:04Z"
}
```

`review.status`: `not_required` | `pending` | `done`.

`usage` có mặt trong object Extraction đầy đủ, bao gồm các phần tử của danh sách. Giá trị là `null` khi job chưa có bản ghi thống kê. `used_llm` có thể là `true`, `false` hoặc `null` (chưa xác định). Hai tổng token tính qua mọi lượt worker. `duration_ms` đo lượt worker vừa kết thúc, có thể là `null` khi chưa có lượt kết thúc. Khi `usage_status=partial`, mỗi chiều token chỉ cộng số đã nhận, để `null` nếu chưa có số nào. Với `legacy_unknown`, token lịch sử chưa được đo, vẫn trả cờ gọi Vision khi có bằng chứng. [Schema SQLite](ARCHITECTURE.md#usage_events)

### Field
```json
{
  "value": 4684,                  // sau chuẩn hóa; null nếu không đọc được
  "raw": "4684.10",               // chuỗi đọc trên màn hình
  "unit": "dollar",
  "confidence": 0.96,             // 0..1, đã hiệu chỉnh
  "status": "accepted",           // accepted | needs_review | unreadable
  "source_row": "CASHOUT",        // anchor đã khớp; null nếu định vị theo vị trí (không có chữ nhãn)
  "bbox": [0.62, 0.41, 0.12, 0.04], // [x, y, w, h] tỉ lệ 0..1 trên màn hình đã nắn, để UI khoanh ô (xem lưu ý v1 bên dưới)
  "rounding": "truncate",         // none | truncate | round_half_up | drop_fraction | unknown
  "reasons": []                   // VD ["ocr_sources_disagree: 4684.10 vs 4664.10", "rounding_unknown"]
}
```

> **Lệch giữa tài liệu và code (v1, đã ghi nhận)**: pipeline chưa cắt/nắn màn hình, nên `bbox` hiện là `[x0, y0, x1, y1]` **pixel trên ảnh gốc** (toạ độ hộp OCR), không phải `[x, y, w, h]` tỉ lệ. `bbox = null` khi giá trị không đến từ locator OCR: bản giả, màn hình lạ qua Vision LLM (`reasons` chứa `vision_proposed`), hoặc trường `unreadable`. Client phải chấp nhận cả hai trường hợp: nếu mọi phần tử `≤ 1` coi là `[x, y, w, h]` tỉ lệ (hợp đồng đích), ngược lại coi là `[x0, y0, x1, y1]` pixel và chia cho kích thước ảnh gốc. UI `/ui` làm đúng như vậy. Khi pipeline cắt màn hình, `bbox` sẽ chuyển sang hợp đồng đích và mục này được bỏ.

Màn hình lạ (`screen.template_id = null`): `fields.*.status = "needs_review"` và `reasons` chứa `unknown_screen`; giá trị chỉ là **đề xuất ứng viên** (heuristic từ khóa, có thể kèm Vision LLM nếu org cho phép) — luôn cần người dùng xác nhận.

### Check
```json
{ "check": "row_anchor_out", "passed": true, "detail": "matched 'CASHOUT' (score 0.97)" }
```
Danh sách check: xem [PIPELINE.md — Bước 8](PIPELINE.md#bước-8--kiểm-chứng).

## 7. Webhook

SpecSnap gửi POST đến một URL cấu hình phía server khi job của tổ chức GoScan dùng khóa live đã hoàn tất hoặc thất bại hẳn. Các lượt OCR đang thử lại, thao tác cancel và review không tạo sự kiện.

```http
Content-Type: application/json
SpecSnap-Event: extraction.completed
SpecSnap-Signature: t=<unix>,v1=<hex>
```

Body JSON gồm `event` (`extraction.completed` hoặc `extraction.failed`) và `data` là Extraction đầy đủ như GET tại thời điểm gửi. Dùng `data.id` và `data.metadata.goscan_upload_id` để ghép upload. Client xác minh HMAC-SHA256 trên timestamp ASCII + dấu chấm + byte body gốc bằng phép so sánh thời gian hằng, từ chối khi timestamp lệch quá 300 giây. Sau khi lưu bền vững theo cặp `(data.id, event)`, trả 2xx trong 10 giây. Nếu nhận trùng thì trả lại 2xx. Các lần gửi lại có thể thấy dữ liệu review mới hơn.

Timeout, lỗi mạng, redirect và mã ngoài 2xx dẫn đến thử lại sau 10 giây, 1 phút, 5 phút, 30 phút và 2 giờ. Khi hết lượt, đối soát bằng GET và CLI `webhooks`. Cấu hình và hướng dẫn vận hành ở [kế hoạch GoScan](KE_HOACH_WEBHOOK_GOSCAN.md).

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

## 9. Giao diện kiểm thử `/ui`

Trang tĩnh nội bộ (`src/specsnap/ui/index.html`, bật/tắt bằng `SPECSNAP_ENABLE_UI`, mặc định bật) để thử luồng trích xuất end-to-end. Chỉ dùng API công khai ở trên; người dùng dán API key (cần scope `extractions:read`, `extractions:write`, `reviews:write`) và key được giữ trong `localStorage` của trình duyệt. Hoặc mở `/ui#key=sk-...` (key được cất rồi xóa khỏi URL).

**Cách UI dùng API (để tích hợp đúng)**

| Việc | Gọi | Lưu ý |
|---|---|---|
| Upload | `POST /v1/extractions` (`file` + `metadata={"filename":..}`), `wait=0` | Tối đa 2 request song song (= `worker_concurrency`); `Idempotency-Key` ngẫu nhiên mỗi lần gửi; `429` → chờ `Retry-After` rồi thử lại. UI **không** gửi `label`/`machine_id`: luồng chỉ-có-ảnh |
| Danh sách + poll | `GET /v1/extractions?limit=20&offset=..` | Poll **một** request danh sách mỗi 2 giây khi trang hiện tại còn job `queued`/`processing` (không poll từng job → không chạm rate limit 120/phút) |
| Chi tiết job | `GET /v1/extractions/{id}?include_vision_calls=true` | Mỗi dòng trong danh sách hiện cờ Vision, token vào/ra và thời gian worker. **Chi tiết job** mở được cả khi job lỗi hoặc ảnh đã hết hạn. Chỉ tải lịch sử của job đang mở. Tự cập nhật khi job đang chạy hoặc còn lần gửi chờ phản hồi, có nút tải lại. |
| Bộ lọc nhãn | `GET /v1/labels` + `label=<nhãn>` / `label=other` | Danh sách nhãn lấy động từ `/v1/labels` |
| Bộ lọc trạng thái | Cần xác nhận → `review_status=pending` · Đã tự duyệt → `decision=accepted&review_status=not_required` · Đã xác nhận → `review_status=done` · Bị từ chối → `decision=rejected` | |
| Ảnh | `GET /v1/extractions/{id}/artifacts/original` | Tải qua `fetch` có Bearer → blob URL, lazy theo vùng nhìn thấy |
| Xác nhận / sửa | `POST /v1/extractions/{id}/review` | Xem quy tắc bên dưới |

**Quy tắc gửi review (khớp code `review_extraction`)**
- `{"confirmed": true}` **chỉ** dùng khi số trên ô bằng đúng giá trị **máy đọc** (`fields.in/out.value`, cả hai khác `null`). Server lấy giá trị từ `fields`, không phải `result`; nên sau khi người dùng đã sửa một lần (`result.source = "human"`), bấm xác nhận lại số khác `fields` phải gửi `values`.
- Mọi trường hợp còn lại (đổi số, ô `null`, màn hình lạ, ảnh bị từ chối) → `{"values": {"in": n, "out": n}}`, **cả hai khóa**, số không âm.
- Trạng thái "đã duyệt" của UI = `review.status = "done"` **hoặc** (`decision = "accepted"` và `screen.confirmation_required = false`). Hiện pipeline v1 chưa tự `accepted` nên mọi dòng ban đầu đều "Cần kiểm tra".
- `learning.outcome` được hiển thị cho người dùng (xem bảng §5.5); `linked` → "Đã nhận ra loại màn hình đã học", `learned` kèm `reason` tách seed / tách khi xung đột / gộp hiện thêm một câu giải thích.
- Với `ambiguous` hoặc `unlocalized`, UI báo đã lưu đáp án. Người dùng có thể chuyển sang ảnh kế tiếp ngay.

**API phát sinh cho giao diện này** (đều tương thích `/v1`)

| Thay đổi | Lý do |
|---|---|
| `GET /v1/extractions/{id}/artifacts/original` (§5.6) | Có ảnh để xem, phóng to và đối chiếu số |
| `GET /v1/extractions`: thêm `offset`, trường `total` | Phân trang theo số trang 1…n (cursor `after` chỉ đi tiến, không có tổng) |
| `GET /v1/extractions`: thêm `review_status` | Lọc cần xác nhận / đã tự duyệt / đã xác nhận (trước chỉ có `decision`) |
| `GET /v1/extractions`: `label` theo nhãn hiệu lực, thêm `label=other` | Luồng chỉ-có-ảnh không có `job.label`; nhãn nằm ở `profile_source` |
| `Extraction.label` = nhãn hiệu lực | Khớp mô tả trong schema (gợi ý client **hoặc** template seed) |
| `learning.evidence = "prior_reviews"` (ADR-022) | Hệ thống học được từ các ảnh độc lập đã duyệt. `cells` và `learning.candidates` của ADR-017 tương thích với client cũ. |
| `POST /review`: `learning.outcome = linked`; `reason` khi `learned`; bỏ `recorded`/`conflict` (ADR-018) | Gắn mẫu vào template sẵn có thay vì học template trùng; tách template khi seed sai / khớp nhầm |
| `checks[confidence_shadow]`; `learning.vision` (ADR-019, khi `SPECSNAP_CONFIDENCE_SHADOW=true`) | Chấm tin cậy chạy bóng: ghi "lẽ ra tự duyệt", decision không đổi |
| `checks[shared_labels]`, `fields.*.reasons` chứa `shared_labels` | Matcher mơ hồ nhưng các template cùng chọn cặp nhãn đã học. Hai giá trị đến từ ô OCR trên ảnh hiện tại và vẫn cần xác nhận. |
| `checks[vision_position_memory]`, `fields.*.reasons` chứa `vision_position_memory` (ADR-031) | Màn chỉ đọc bằng Vision (vd keno): Vision không trả được số cho trường này nên số được lấy theo vị trí trong cột đã học từ review (vd số thứ 1 của cột MASTER), quy đổi theo cách đã học, `bbox = null`. Chỉ điền trường còn trống, không thay số Vision đã đọc. Luôn cần xác nhận. |
| `checks[vision_row_memory]`, `fields.*.reasons` chứa `vision_row_memory` hoặc `vision_memory_conflict` (ADR-024) | Ảnh lạ: các dòng Vision đọc được dò trong bộ nhớ dòng của mọi template. Các template cùng cho một giá trị → đề xuất dùng đơn vị/làm tròn đã học, `unit`/`rounding` theo cách quy đổi đó, `bbox = null`. Lệch nhau → giữ đề xuất Vision tổng quát kèm `vision_memory_conflict`. Luôn cần xác nhận. |
| `fields.*.reasons` chứa `pair_disagree` hoặc `pair_missing` (ADR-025, ADR-029) | Template học cặp ô cho màn hình in cùng một đại lượng ở hai ô (lặp không nhãn, hoặc hai dòng có nhãn / khác đơn vị). Hai ô lệch nhau → giữ ô chính, gắn `pair_disagree`. Một ô không ra số → dùng ô còn lại, gắn `pair_missing`. |
| `checks[title_anchor]`, `fields.*.reasons` chứa `title_anchor` (ADR-027) | Matcher không chắc loại màn hình, nhưng OCR đọc được tiêu đề của seed đứng đầu nên dùng seed đó. Kết quả vẫn cần xác nhận. |
| `checks[rivals_agree]`, `fields.*.reasons` chứa `rivals_agree` (ADR-025) | Matcher mơ hồ nhưng mọi template đối thủ trích sạch, cùng IN/OUT. Kết quả dùng template đứng đầu và vẫn cần xác nhận. |

**Điều kiện để thấy luồng thật**: không có `label`, pipeline chỉ chạy thật khi `SPECSNAP_MATCH_SELECT=true` (ADR-015); thiếu cờ này mọi ảnh rơi về pipeline giả (ô IN/OUT trống, người dùng tự nhập). Ảnh lạ chỉ qua Vision LLM khi `SPECSNAP_ALLOW_EXTERNAL_LLM=true` và có `anthropic_api_key` (ADR-013): **ảnh rời khỏi máy chủ**, chỉ bật khi được phép (Q-005). Khuyến nghị tạo key riêng cho UI với `--rate 600`.

**Hạn chế đã biết**: ảnh HEIC trình duyệt không hiển thị (UI báo, vẫn sửa số được); ảnh hết hạn lưu (`410`) hiện thông báo thay ảnh; chưa có `image_url`.

## 10. Phiên bản API

- Thay đổi **tương thích** (thêm trường, thêm endpoint, thêm mã lỗi): giữ `/v1`, ghi CHANGELOG.
- Thay đổi **phá vỡ**: `/v2`, giữ `/v1` song song tối thiểu 6 tháng.
- Client phải bỏ qua trường không biết.
