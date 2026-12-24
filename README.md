# SpecSnap

Dịch vụ API nhận **ảnh** chụp màn hình máy chơi game, tự nhận dạng loại màn hình và trích xuất **hai giá trị `IN` và `OUT`**. Mỗi kết quả kèm độ tin cậy và một quyết định: `accepted`, `needs_review` hoặc `rejected`.

Người dùng xác nhận hoặc sửa số. Hệ thống học từ đó để lần sau cùng loại màn hình được trích đúng hơn. Xác thực bằng API key kiểu OpenAI: `Authorization: Bearer sk-live-...`.

> Cập nhật lần cuối ngày 14/12/2026. Giai đoạn 2/2b có kiểm tra chất lượng ảnh, RapidOCR, Vision và vòng học. Template OCR mặc định cần 10 lần đúng liên tiếp trên các SHA khác nhau để tự duyệt, sau khi sửa cần 3 lần đúng để khôi phục. Xem [trạng thái dự án](docs/progress/STATUS.md).

## Nguyên tắc cần biết

- Chỉ trích xuất `IN` và `OUT`, chỉ từ vùng màn hình máy (không đọc QR, nhãn dán, viền).
- Hệ thống không tự suy ra con số. Không chắc thì trả `needs_review`.
- Số bạn xác nhận hoặc sửa chỉ dùng để học và làm đáp án đánh giá, không điền vào ảnh khác.
- Gửi `label` là tùy chọn. Không gửi thì hệ thống tự nhận dạng.

## Yêu cầu

- Python 3.12
- Windows, Linux hoặc macOS. Hướng dẫn dưới đây dùng PowerShell trên Windows.
- Docker và uv không bắt buộc. Bản Docker chưa được chạy thử.

## Cài đặt và khởi chạy

**1. Tạo môi trường và cài thư viện**

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

**2. Tạo file cấu hình**

```powershell
Copy-Item env.example .env
```

Sửa `.env`. Ít nhất hãy đổi `SPECSNAP_KEY_PEPPER` thành một chuỗi ngẫu nhiên dài. Đổi giá trị này thì mọi API key cũ mất hiệu lực. Các biến chính:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `SPECSNAP_DATA_DIR` | `data` | Thư mục chứa `specsnap.db` và `objects/` |
| `SPECSNAP_KEY_PEPPER` | (phải đổi) | Bí mật dùng băm API key |
| `SPECSNAP_MAX_UPLOAD_MB` | `15` | Dung lượng ảnh tối đa |
| `SPECSNAP_WORKER_CONCURRENCY` | `2` | Số job xử lý song song |
| `SPECSNAP_JOB_TIMEOUT_S` | `60` | Thời gian tối đa mỗi job. Nên đặt từ 90 trở lên khi bật Vision |
| `SPECSNAP_RUN_WORKER` / `SPECSNAP_RUN_JANITOR` | `true` | Đặt `false` để chạy worker hoặc janitor tách riêng |
| `SPECSNAP_MATCH_SELECT` | `false` | `true` cho phép gửi ảnh không có nhãn và chạy pipeline thật |
| `SPECSNAP_ALLOW_EXTERNAL_LLM` | `false` | Bật Vision LLM (ảnh sẽ rời máy chủ), cần key của nhà cung cấp đang chọn |
| `SPECSNAP_VISION_PROVIDER` | `anthropic` | `anthropic` (dùng `SPECSNAP_ANTHROPIC_API_KEY`, `SPECSNAP_VISION_MODEL`) hoặc `openai` (dùng `SPECSNAP_OPENAI_API_KEY`, bắt buộc `SPECSNAP_OPENAI_VISION_MODEL`, tùy chọn `SPECSNAP_OPENAI_BASE_URL`; cài extra `[openai]`). [ADR-038](docs/DECISIONS.md) |
| `SPECSNAP_VISION_EFFORT` | `low` | Mức suy luận của model Anthropic: `low`, `medium`, `high`, hoặc `default` (không gửi tham số, dùng cho model không nhận `effort` như Haiku 4.5). [ADR-042](docs/DECISIONS.md) |
| `SPECSNAP_STICKER_MASK` | `off` | Tô đen tem QR: `off`, `shadow`, `on` |
| `SPECSNAP_CONFIDENCE_SHADOW` | `false` | Ghi đối chiếu Vision, bỏ qua ảnh `auto` ngoài mẫu kiểm tra |
| `SPECSNAP_AUDIT_RATE` | `0.05` | Tỉ lệ ảnh `auto` đủ điều kiện chuyển sang kiểm tra có Vision |

Danh sách đầy đủ nằm trong [env.example](env.example).

**3. Tạo cơ sở dữ liệu (SQLite)**

```powershell
.venv\Scripts\alembic.exe upgrade head
```

Chạy lại lệnh này mỗi khi cập nhật code có thêm migration.

**4. Tạo API key**

```powershell
.venv\Scripts\python.exe -m specsnap.cli create-key --name dev --env test
```

Key chỉ hiện **một lần**, hãy lưu lại. Dùng `--env live` cho môi trường thật, `--org` để chọn tổ chức, `--rate` để giới hạn số request mỗi phút.

**5. Chạy dịch vụ**

```powershell
.venv\Scripts\python.exe -m uvicorn specsnap.main:app --host 127.0.0.1 --port 8001
```

| Địa chỉ | Nội dung |
|---|---|
| `http://127.0.0.1:8001/ui` | Giao diện kiểm thử |
| `http://127.0.0.1:8001/docs` | Swagger |

API, worker và janitor chạy cùng một tiến trình theo mặc định.

## Sử dụng

### Dùng giao diện kiểm thử

Mở `/ui`, nhập API key, tải ảnh lên và xem kết quả. Với kết quả `needs_review`, bạn xác nhận hoặc nhập lại hai số `IN` và `OUT`.

### Gọi API

Gửi ảnh để trích xuất:

```powershell
curl.exe http://127.0.0.1:8001/v1/extractions `
  -H "Authorization: Bearer $env:SPECSNAP_API_KEY" `
  -H "Idempotency-Key: upload-001" `
  -F file=@keno_001.jpg `
  -F machine_id=M-008 `
  -F wait=20
```

- `file` hoặc `image_url`: ảnh JPEG, PNG, WebP hoặc HEIC, tối đa 15 MB.
- `label`: tùy chọn. Nếu gửi mà không khớp màn hình, API trả lỗi `label_mismatch`.
- `wait`: số giây tối đa (0–30) chờ kết quả đồng bộ.
- `Idempotency-Key`: gửi lại cùng key trong 24 giờ thì nhận lại đúng job cũ.

Các endpoint chính:

| Endpoint | Chức năng |
|---|---|
| `POST /v1/extractions` | Tạo job trích xuất |
| `GET /v1/extractions/{id}` | Xem kết quả |
| `GET /v1/extractions` | Liệt kê, lọc theo `status`, `decision`, `label`, `review_status`, `machine_id` |
| `POST /v1/extractions/{id}/cancel` | Hủy job đang `queued` |
| `POST /v1/extractions/{id}/review` | Xác nhận hoặc sửa giá trị (kênh để hệ thống học) |
| `GET /v1/extractions/{id}/artifacts/{name}` | Lấy tệp đính kèm của job |

Xác nhận kết quả đúng:

```json
{ "confirmed": true, "reviewer": "nv.an" }
```

Sửa số:

```json
{ "values": { "in": 6980, "out": 4684 }, "reviewer": "nv.an" }
```

Gửi `confirmed` hoặc `values` một lần để hoàn tất review. Khi nhiều ô khớp số đã duyệt, hệ thống tự đối chiếu các ảnh tương tự để học vị trí. [Hợp đồng review](docs/API.md)

### Giới hạn và lỗi

- Mỗi response có header `X-Request-Id`, hãy ghi lại khi báo lỗi.
- Vượt giới hạn tốc độ thì nhận `429 rate_limit_exceeded` kèm `Retry-After`.

## Lệnh quản trị (CLI)

```powershell
.venv\Scripts\python.exe -m specsnap.cli --help
```

| Lệnh | Chức năng |
|---|---|
| `create-key` | Tạo API key |
| `shadow-report` | Báo cáo bằng chứng chấm tin cậy chạy bóng |
| (lệnh gộp template) | Mặc định chỉ in kế hoạch, thêm `--apply` để thực hiện, `--min-sim` chỉnh độ giống tối thiểu |

## Phát triển

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check .
.venv\Scripts\ruff.exe format --check .
.venv\Scripts\mypy.exe
```

Không chạy `ruff format` lên file `.md`, vì từng làm hỏng khối code trong tài liệu.

Quy ước: định danh code và commit bằng tiếng Anh, tài liệu trong `docs/` bằng tiếng Việt, commit theo Conventional Commits. Không commit `datasets/`, `.env`, API key hay ảnh debug.

## Cấu trúc thư mục

```
SpecSnap/
├─ AGENTS.md / CLAUDE.md     Hướng dẫn cho AI agent
├─ CHANGELOG.md
├─ docs/                     Tài liệu và tiến độ (progress/)
├─ migrations/               Alembic
├─ src/specsnap/
│  ├─ api/  core/  db/  queue/  storage/  worker/  ui/
│  ├─ pipeline/              OCR, locator, Vision
│  ├─ learning/              Vòng học từ xác nhận của người dùng
│  └─ labels/                Profile nhãn YAML (seed)
├─ eval/                     Harness đánh giá độ chính xác
├─ tests/
└─ datasets/                 Ảnh khách hàng (không commit)
```

## Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [docs/README.md](docs/README.md) | Mục lục và quy tắc cập nhật tài liệu |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Kiến trúc, dữ liệu, lưu trữ, cấu hình |
| [docs/API.md](docs/API.md) | Đặc tả API |
| [docs/PIPELINE.md](docs/PIPELINE.md) | Luồng xử lý và chấm tin cậy |
| [docs/LABELS.md](docs/LABELS.md) | Cấu hình nhãn |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Lộ trình |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Các quyết định đã chốt (ADR) |
| [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md) | Câu hỏi còn mở |
| [CHANGELOG.md](CHANGELOG.md) | Thay đổi theo phiên bản |

AI agent (Claude, Codex, ...) đọc [AGENTS.md](AGENTS.md) trước khi làm việc.
