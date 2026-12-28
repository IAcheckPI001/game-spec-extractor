# SpecSnap API v1 · Hướng dẫn tích hợp cho backend

Cập nhật lần cuối ngày 28/12/2026.

Một ảnh tương ứng với một công việc xử lý (`job`). Backend gửi ảnh để nhận `id`, dùng `id` để lấy hai số máy đọc, rồi gửi xác nhận hoặc số người dùng đã sửa. Giá trị để ghi vào hệ thống nghiệp vụ sau khi duyệt là **`result.in` và `result.out`**.

## Kết nối

Ví dụ dùng Bash và cURL. Biến `BASE` là địa chỉ SpecSnap nhìn từ backend. Trên host chạy SpecSnap, đặt `BASE=http://127.0.0.1:8000`. Backend ở container riêng hoặc máy khác cần địa chỉ do quản trị viên cung cấp. Quản trị viên cấp API key có ba scope `extractions:write`, `extractions:read`, `reviews:write`. Nạp key vào biến môi trường `SPECSNAP_API_KEY` của backend. Giao diện trình duyệt gọi backend của khách hàng.

Các ví dụ cùng dùng một job minh họa. Phản hồi ở bước 2 và 3 trích các trường cần cho tích hợp. Client nên đọc theo tên trường để tương thích khi API bổ sung thông tin.

## Tra nhanh payload của các API POST

Dấu $\color{red}{\ast}$ đánh dấu **trường bắt buộc** trong kiểu thao tác tương ứng. Tên trường trong JSON hay form được gửi nguyên văn, không kèm dấu sao.

| Endpoint và kiểu body | Bắt buộc | Tùy chọn |
|---|---|---|
| `POST /v1/extractions` · multipart/form-data | `file` $\color{red}{\ast}$ | `label`, `machine_id`, `metadata`, `wait`, `webhook_url` |
| `POST /v1/extractions/{job_id}/review` · JSON, xác nhận | `confirmed` $\color{red}{\ast}$ bằng `true` | `reviewer`, `note`, `cells` |
| Cùng endpoint review · JSON, sửa số | `values` $\color{red}{\ast}$ chứa `in` $\color{red}{\ast}$ và `out` $\color{red}{\ast}$ | `reviewer`, `note`, `cells` |
| `POST /v1/extractions/{job_id}/cancel` | Không có body | Không có |
| `POST /v1/admin/api-keys` · JSON | `name` $\color{red}{\ast}$ (1–200 ký tự) | `env` (mặc định `live`), `scopes` (mặc định gửi ảnh, đọc kết quả, review), `rate_limit_rpm` (mặc định 120) |

**Ngoài payload:** cả bốn endpoint yêu cầu header `Authorization: Bearer <API_KEY>`. Review và cancel yêu cầu `job_id` trong URL. Upload chấp nhận header tùy chọn `Idempotency-Key`. `image_url` chưa được hỗ trợ. SpecSnap dùng URL GoScan cấu hình trên server. Khi upload, dùng cùng Idempotency-Key và metadata.goscan_upload_id cho mọi lần thử của cùng ảnh. Khóa live thuộc tổ chức đã cấu hình nhận thông báo khi job kết thúc. Với khóa test hoặc khi chờ lâu, dùng GET. Xem [chữ ký và quy tắc nhận trùng](API.md#7-webhook).

**Hai cách review:** gửi `{"confirmed":true}` khi máy đã đọc đủ hai số; hoặc gửi `{"values":{"in":6980,"out":4689}}` khi sửa hay điền số thiếu. Hai cách loại trừ nhau. Nếu có `cells`, giá trị là object chỉ tới dòng OCR cho `in` hoặc `out`, ví dụ `{"out":7}`.

## 1. Gửi ảnh

**`POST /v1/extractions`** · `multipart/form-data` · scope `extractions:write`

| Trường form | Giá trị |
|---|---|
| `file` $\color{red}{\ast}$ | Bắt buộc. Nội dung file JPEG, PNG, WebP hoặc HEIC. Giới hạn mặc định 15 MiB. |
| `machine_id` | Tùy chọn. Mã máy trong hệ thống của khách. |
| `label` | Tùy chọn. Gợi ý loại màn hình nếu đã biết. |
| `metadata` | Tùy chọn. Chuỗi chứa một JSON object, tối đa 4 KB. |
| `wait` | Tùy chọn. Số giây chờ, từ 0 đến 30. Mặc định 0. |

```bash
BASE=http://127.0.0.1:8000
curl -sS "$BASE/v1/extractions" \
  -H "Authorization: Bearer $SPECSNAP_API_KEY" \
  -H "Idempotency-Key: M01-20261208-0001" \
  -F "file=@./man-hinh.jpg" \
  -F "machine_id=M01" \
  -F 'metadata={"ca":"sang"}' \
  -F "wait=0"
```

Phản hồi **HTTP 202**:

```json
{
  "id": "ext_01M9ABM7RVJZGQ0P62G2M3CXZ2",
  "object": "extraction",
  "status": "queued",
  "label": null,
  "created_at": "2026-12-08T08:16:53Z"
}
```

Lưu `id` cùng bản ghi nghiệp vụ. Tạo một `Idempotency-Key` riêng cho mỗi lượt upload mới. Nếu timeout khi gửi ảnh, gửi lại cùng key, file, nhãn và mã máy để nhận lại job trong cửa sổ 24 giờ. API có thể trả **200** cùng job chi tiết khi dùng lại key hoặc khi job kết thúc trong thời gian `wait`.

## 2. Lấy kết quả và hiển thị hai số

**`GET /v1/extractions/{id}`** · scope `extractions:read`. Request chỉ cần ID trong URL và header xác thực.

```bash
JOB_ID=ext_01M9ABM7RVJZGQ0P62G2M3CXZ2
curl -sS "$BASE/v1/extractions/$JOB_ID" \
  -H "Authorization: Bearer $SPECSNAP_API_KEY"
```

Phản hồi **HTTP 200**, các trường chính sau khi worker xử lý xong:

```json
{
  "id": "ext_01M9ABM7RVJZGQ0P62G2M3CXZ2",
  "status": "completed",
  "decision": "needs_review",
  "screen": {"confirmation_required": true, "template_status": "learning"},
  "fields": {
    "in": {"raw": "6980.00", "value": 6980, "status": "needs_review"},
    "out": {"raw": "4684.10", "value": 4684, "status": "needs_review"}
  },
  "review": {"status": "pending", "values": null},
  "result": null
}
```

| Kết quả | Backend thực hiện |
|---|---|
| `status = queued` hoặc `processing` | Chờ khoảng 2 giây rồi gọi lại GET cùng ID. |
| `status = completed`, `screen.confirmation_required = true` | Hiển thị ảnh cùng `fields.in.value` và `fields.out.value`. Nếu một giá trị là `null`, để ô trống cho người dùng nhập. Số 0 là giá trị hợp lệ. |
| `decision = accepted`, `review.status = not_required` | Đọc `result.in` và `result.out` với `source = auto`. Vẫn cho phép người dùng sửa khi phát hiện sai. |
| `decision = rejected` | Xem `reject_reasons`, ví dụ `too_blurry` hoặc `too_much_glare`. Yêu cầu ảnh mới. Gửi review cho ảnh bị loại trả 409 `invalid_state`. |
| `status = failed` hoặc `canceled` | Dừng polling. Với job lỗi, đọc `error`. |
| `review.status = done` | Đọc hai số đã chốt từ `result`. |

Ảnh gốc có thể lấy bằng `GET /v1/extractions/{id}/artifacts/original` với cùng header. API trả nội dung ảnh trực tiếp. `410 artifact_expired` nghĩa là ảnh đã hết thời hạn lưu.

Hai số và quyết định đã đầy đủ ngay khi `completed`. Lượt đối chiếu nội bộ có thể còn chạy: `usage.usage_status = "partial"` với token `null` là bình thường (kể cả trong webhook). Cần số token thì GET lại job sau khoảng một phút.

## Luồng thẻ màn hình: ảnh không kèm `label`

Khi máy chủ bật luồng thẻ, ảnh **không gửi `label`** được model đọc kèm thẻ của từng loại màn hình. GoScan chỉ cần: gửi ảnh, hiển thị hai số, để người dùng xác nhận hoặc sửa. Không cần nút chọn loại máy, chế độ auto hay tiến độ học.

- Đọc số ở `fields.in.value`, `fields.out.value`. `result` là `null` cho tới khi có review.
- `decision` là `needs_review`, `screen.confirmation_required = true`. Hệ thống không tự duyệt ([ADR-048](DECISIONS.md)). Ảnh hỏng vẫn trả `rejected` như bảng ở mục 2.
- Người dùng xác nhận hay không là do GoScan quyết. **Nên bắt buộc** khi `screen.confirmation_reason = "unknown_screen"` (màn hình chưa có thẻ, đơn vị có thể sai), khi `retake` khác `null`, hoặc khi một số là `null`.
- Thẻ chỉ được tạo và cập nhật từ review, nên vẫn gửi review mỗi khi người dùng xác nhận hoặc sửa.
- Trường `retake`: `required = true` (có số trống) thì hiện `message` và yêu cầu chụp lại bằng một `POST /v1/extractions` mới; `required = false` thì hiện `message`, nhắc kiểm số. Xem [API.md](API.md#trường-retake-adr-046).
- Kết quả thường có sau 1–2 giây: hỏi lại GET mỗi 0,5 giây hoặc dùng webhook.

Mục [Cấu hình học](#cấu-hình-học-cho-quản-trị-viên) bên dưới chỉ áp dụng cho luồng OCR cũ (ảnh có `label`, hoặc máy chủ tắt luồng thẻ).

## 3. Xác nhận hoặc sửa IN/OUT

**`POST /v1/extractions/{id}/review`** · `application/json` · scope `reviews:write`. Gửi sau khi job có `status = completed`. Mỗi hành động của người dùng chọn một trong hai payload dưới đây.

### Người dùng xác nhận đúng cả hai số

```bash
curl -sS "$BASE/v1/extractions/$JOB_ID/review" \
  -H "Authorization: Bearer $SPECSNAP_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"confirmed":true,"reviewer":"nv.an"}'
```

Phản hồi **HTTP 200**, ví dụ khi review củng cố template đang dùng:

```json
{
  "id": "ext_01M9ABM7RVJZGQ0P62G2M3CXZ2",
  "decision": "needs_review",
  "screen": {"confirmation_required": false},
  "review": {"status": "done", "values": {"in": 6980, "out": 4684}, "reviewer": "nv.an"},
  "result": {"in": 6980, "out": 4684, "source": "human"},
  "learning": {"outcome": "reinforced", "template_id": "tpl_demo", "template_status": "learning"}
}
```

### Người dùng sửa OUT thành 4689

Gửi đủ hai số không âm. `reviewer` và `note` là tùy chọn. Dùng payload này cả khi máy đọc thiếu một số.

```bash
curl -sS "$BASE/v1/extractions/$JOB_ID/review" \
  -H "Authorization: Bearer $SPECSNAP_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"values":{"in":6980,"out":4689},"reviewer":"nv.an","note":"Da doi chieu anh goc"}'
```

Phản hồi **HTTP 200**, ví dụ khi OCR chưa tìm được ô chứa số mới:

```json
{
  "id": "ext_01M9ABM7RVJZGQ0P62G2M3CXZ2",
  "screen": {"confirmation_required": false},
  "review": {"status": "done", "values": {"in": 6980, "out": 4689}, "reviewer": "nv.an"},
  "result": {"in": 6980, "out": 4689, "source": "human"},
  "learning": {"outcome": "unlocalized", "template_id": "tpl_demo", "template_status": "learning", "reason": "value_not_read_by_ocr"}
}
```

**Ghi nhận hoàn tất khi `review.status = done`**. `decision` mô tả đánh giá của máy nên có thể vẫn là `needs_review`. `learning.outcome` mô tả việc học từ review. Ví dụ `reinforced` là củng cố template, `learned` là học quy tắc, và `learning_disabled` là tổ chức đang tắt học. Các trường hợp này đều có thể đã lưu thành công số người dùng xác nhận.

Nếu mất kết nối sau khi gửi review, **GET lại job và đối chiếu `review.status` cùng `result`** trước khi gửi lại. Xác nhận lặp có thể tạo thêm bản ghi review. Mỗi SHA-256 chỉ góp tối đa một lượt đúng.

## Cấu hình học cho quản trị viên

Hai API dưới đây có trong bản phát hành bổ sung cấu hình learning. Bộ phận vận hành xác nhận phiên bản đã triển khai trước khi cấp quyền sử dụng.

| Thao tác | Request JSON | Phản hồi 200 mẫu |
|---|---|---|
| `PATCH /v1/admin/learning`, scope `admin` | `{"enabled":false}` hoặc `{"enabled":true}` | `{"org_id":"org_demo","enabled":false}` |
| `PUT /v1/admin/templates/{id}/settings`, scope `templates:configure` | `{"k":10,"n":10}` | `{"template_id":"tpl_demo","k":10,"n":10}` |

Công tắc áp dụng theo tổ chức của API key, mặc định bật. Khi tắt, dịch vụ tiếp tục trích số bằng template hiện có và lưu kết quả người dùng duyệt. Bật lại sẽ học từ các review tiếp theo.

Ngưỡng dùng chung theo template, mặc định **10/10**. API chấp nhận hai số nguyên bằng nhau từ 10 đến 50. Đổi ngưỡng bắt đầu chuỗi mới. Đọc `confirmed_correct` và `required_correct` từ `GET /v1/admin/templates` để hiển thị tiến độ.

Trong `learning`, OCR và Vision cùng chạy. Chỉ lần đầu OCR đúng cả hai số được người dùng xác nhận mới tăng chuỗi. SHA-256 đã có mẫu, kết quả Vision, xử lý lại và dự đoán của đợt cũ đều không được tính. Sửa số sẽ ngắt chuỗi.

Trong `auto`, hệ thống chạy OCR. Ảnh không đạt trả `low_confidence`. Mặc định 5% ảnh đủ điều kiện được chọn làm `audit_sample`, có Vision và cần xác nhận. Khi người dùng sửa số của template `auto`, Vision chạy lại ở `relearning`. Sau 3 lần đúng liên tiếp trên 3 ảnh mới, template quay về `auto`.

## Xử lý lỗi

| HTTP | Cách xử lý |
|---|---|
| 400 | Đọc `error.code`, `error.param` và `error.message`. Kiểm tra file, form hoặc hai giá trị review. |
| 401 / 403 | Kiểm tra Bearer token hoặc scope của key. |
| 404 | Kiểm tra job ID và tổ chức của key. |
| 409 | `invalid_state`: kiểm tra trạng thái job. `idempotency_conflict`: một khóa upload đã dùng cho nội dung khác. |
| 413 / 429 | Giảm kích thước ảnh khi gặp 413. Với 429, chờ số giây trong header `Retry-After`. |

Ví dụ khi thiếu header xác thực:

```json
{"error":{"type":"authentication_error","code":"invalid_api_key","message":"Thiếu hoặc sai header Authorization: Bearer <key>","param":null}}
```

Lưu header `X-Request-Id` và `job_id` để đối soát khi báo lỗi cho đội vận hành.
