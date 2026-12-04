# AGENTS.md — Hướng dẫn cho AI agent (Claude, Codex, ...)

File này là **nguồn hướng dẫn chung** cho mọi AI agent làm việc trên repo. `CLAUDE.md` import file này; Codex đọc trực tiếp file này. Chỉ sửa ở đây, không nhân bản nội dung sang file khác.

## 1. Dự án trong 30 giây

SpecSnap là dịch vụ API (FastAPI + worker queue) nhận **ảnh** chụp màn hình máy chơi game (nhãn là tùy chọn), tự nhận dạng loại màn hình, trích xuất **chỉ 2 giá trị `IN` và `OUT`** theo template của loại màn hình đó, trả kèm độ tin cậy và quyết định `accepted` / `needs_review` / `rejected`. Người dùng xác nhận/sửa số; hệ thống học từ đó để lần sau cùng loại ảnh được trích đúng và dần tự duyệt ([ADR-010](docs/DECISIONS.md)). Xác thực bằng API key kiểu OpenAI.

## 2. Bắt đầu một phiên làm việc

1. Đọc [docs/progress/STATUS.md](docs/progress/STATUS.md) — đang ở giai đoạn nào, ai đang làm gì, việc tiếp theo, điều gì đang bị chặn.
2. Đọc 3 file mới nhất trong [docs/progress/log/](docs/progress/log/) — bối cảnh các phiên trước.
3. Đọc tài liệu liên quan đến việc sắp làm (bảng mục 3).
4. **Nhận việc**: thêm/sửa dòng của task trong bảng "Đang làm" của `STATUS.md` với tên agent + ngày, để agent khác không làm trùng.

## 3. Nguồn sự thật (source of truth)

| Chủ đề | File | Khi nào phải cập nhật |
|---|---|---|
| Kiến trúc, thành phần, mô hình dữ liệu, lưu trữ | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Thêm/đổi service, bảng DB, cấu hình, hạ tầng |
| Hợp đồng API | [docs/API.md](docs/API.md) | **Cùng commit** với mọi thay đổi endpoint/schema/mã lỗi |
| Luồng xử lý ảnh, kiểm chứng, chấm tin cậy | [docs/PIPELINE.md](docs/PIPELINE.md) | Đổi bước pipeline, ngưỡng, tín hiệu tin cậy |
| Schema profile nhãn, chiến lược định vị, danh mục nhãn | [docs/LABELS.md](docs/LABELS.md) | Thêm nhãn, thêm chiến lược, đổi schema YAML |
| Lộ trình & checklist | [docs/ROADMAP.md](docs/ROADMAP.md) | Tick checkbox khi xong việc |
| Quyết định đã chốt | [docs/DECISIONS.md](docs/DECISIONS.md) | Mỗi quyết định kiến trúc/nghiệp vụ mới (ADR) |
| Câu hỏi với khách hàng | [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md) | Thêm câu hỏi mới; khi có câu trả lời → chuyển thành ADR |
| Trạng thái hiện tại | [docs/progress/STATUS.md](docs/progress/STATUS.md) | Đầu & cuối mỗi phiên |
| Nhật ký phiên | `docs/progress/log/` | Cuối mỗi phiên (1 file / phiên) |
| Thay đổi theo phiên bản | [CHANGELOG.md](CHANGELOG.md) | Khi thay đổi hành vi/hợp đồng của sản phẩm |

Nếu code và tài liệu mâu thuẫn: **dừng lại, báo cho người dùng**, không tự đoán bên nào đúng.

## 4. Kết thúc một phiên làm việc (bắt buộc)

1. Tạo nhật ký phiên `docs/progress/log/YYYY-MM-DD-<agent>-<slug>.md` theo [docs/templates/worklog.md](docs/templates/worklog.md).
   - `<agent>`: `claude`, `codex`, `human`, ...; `<slug>`: 2–5 từ tiếng Anh, gạch ngang.
   - Một file / phiên → nhiều agent làm song song không bị conflict.
2. Cập nhật `STATUS.md`: chuyển task xong ra khỏi "Đang làm", cập nhật "Tiếp theo", "Bị chặn", ngày cập nhật.
3. Tick checkbox tương ứng trong `ROADMAP.md`.
4. Nếu thay đổi hành vi sản phẩm → thêm dòng vào mục `[Unreleased]` của `CHANGELOG.md`.
5. Nếu có quyết định mới → thêm ADR vào `DECISIONS.md` (theo [docs/templates/adr.md](docs/templates/adr.md)).
6. Cập nhật dòng `Cập nhật lần cuối` ở đầu các file tài liệu đã sửa.

## 5. Ràng buộc nghiệp vụ — không được vi phạm

- Chỉ trích xuất **`IN` và `OUT`**. Không dùng công thức nghiệp vụ để suy ra/sửa giá trị ([ADR-003](docs/DECISIONS.md)).
- **Không đọc dữ liệu ngoài màn hình máy** (QR, nhãn dán số máy, viền, ...). Pipeline cắt vùng màn hình trước khi OCR ([ADR-005](docs/DECISIONS.md)).
- **Không bao giờ tự suy ra con số**: chỉ chọn giữa các ứng viên mà OCR thực sự đọc được. Không chắc → `needs_review`.
- Vision LLM **không bao giờ là nguồn duy nhất** cho một giá trị được `accepted`.
- Mọi khác biệt giữa các loại màn hình nằm trong **template** (profile YAML seed ở `src/specsnap/labels/` + template tự học ở DB). Cấm viết `if label == "keno"` trong code pipeline — thêm chiến lược mới vào registry thay vì vậy ([ADR-004](docs/DECISIONS.md), [ADR-010](docs/DECISIONS.md)).
- **Số khách gửi khi xác nhận/sửa chỉ dùng để học và làm đáp án eval**, không bao giờ điền vào kết quả của ảnh khác. Chỉ học khi số khớp một ô mà OCR thực sự đọc được; loại màn hình lần đầu gặp không bao giờ tự `accepted` ([ADR-010](docs/DECISIONS.md)).
- Quy tắc làm tròn là **theo trường/nhãn**: `truncate` chỉ áp dụng cho nhãn LoL ([ADR-007](docs/DECISIONS.md)).

## 6. Trạng thái kỹ thuật hiện tại (quan trọng)

Repo đã xong phần lớn **Giai đoạn 1** (khung dịch vụ: `pyproject.toml`, ruff, mypy `--strict`, pytest, Alembic (SQLite), API + hàng chờ + worker + janitor, giao diện kiểm thử `/ui`) và đang làm **Giai đoạn 2/2b**: **pipeline v1** (`src/specsnap/pipeline/run.py`) chạy thật với RapidOCR + locator `row_anchor`/`positional` + nhận dạng loại màn hình + Vision LLM (sau cổng) + vòng học v1 (`src/specsnap/learning/`). Pipeline v1 **chưa cắt màn hình và chưa chấm tin cậy nên luôn trả `needs_review`**; không có `label` thì chỉ chạy thật khi `SPECSNAP_MATCH_SELECT=true`, còn lại rơi về pipeline giả (`pipeline/stub.py`). Bảng hiện trạng từng bước: [PIPELINE.md §0](docs/PIPELINE.md#0-hiện-trạng-code-pipeline-v1-2026-12-04). Chưa có CI, `docker-compose.yml`/`Dockerfile` đã viết nhưng chưa chạy thử. Không có Docker/uv trên máy dev chính; dùng venv:

```
python -m venv .venv && .venv/Scripts/python.exe -m pip install -e ".[dev]"
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/ruff.exe check . && .venv/Scripts/ruff.exe format --check .
.venv/Scripts/mypy.exe
.venv/Scripts/alembic.exe upgrade head            # tạo data/specsnap.db
.venv/Scripts/python.exe -m specsnap.cli create-key --name <tên> --env test
.venv/Scripts/python.exe -m uvicorn specsnap.main:app
```

Lưu ý: không chạy `ruff format` lên file `.md` (đã loại trừ trong `pyproject.toml`; từng làm hỏng khối code trong tài liệu). Tiến độ: [ROADMAP](docs/ROADMAP.md) và [STATUS.md](docs/progress/STATUS.md).

## 7. Quy ước kỹ thuật

- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, **SQLite (WAL) + hàng chờ trong bảng job** (chưa dùng Redis/PostgreSQL/MinIO — [ADR-011](docs/DECISIONS.md)), OpenCV, PaddleOCR. Truy cập hàng chờ và ảnh qua interface `JobQueue`/`ObjectStore` để sau đổi hạ tầng không sửa pipeline.
- Công cụ: `ruff` (lint + format), `mypy --strict` cho `src/`, `pytest`.
- Định danh trong code, tên biến, commit message: **tiếng Anh**. Tài liệu trong `docs/`: **tiếng Việt** (giữ thuật ngữ kỹ thuật tiếng Anh).
- Commit theo Conventional Commits: `feat(api): ...`, `fix(pipeline): ...`, `docs: ...`, `chore: ...`.
- Không commit: `datasets/` (ảnh khách hàng), `.env`, API key, ảnh debug.
- Không push / tạo PR / merge trừ khi người dùng yêu cầu.
- Test: mọi locator/parser/normalizer mới cần unit test; thay đổi pipeline phải chạy eval harness và ghi số liệu vào nhật ký phiên.

## 8. Từ điển nhanh

| Thuật ngữ | Nghĩa |
|---|---|
| Nhãn (label) | Tên gợi nhớ của một loại màn hình máy cố định, VD `keno`, `lol`; client gửi hay không đều được |
| Profile nhãn | File YAML mô tả cách tìm & chuẩn hóa IN/OUT cho nhãn; là template khởi tạo (seed) |
| Template | Quy tắc trích IN/OUT cho một loại màn hình (dấu vân tay + FieldSpec); seed hoặc tự học |
| `learning` / `auto` / `relearning` | Trạng thái template: đang học (cần xác nhận) / tự duyệt / đang học lại sau khi khách sửa |
| Locator | Chiến lược tìm ô giá trị trên màn hình (`row_anchor`, `table_cell`, ...) |
| Anchor | Chữ cố định dùng làm mốc (tên dòng, tiêu đề màn hình, tiêu đề cột) |
| `raw` | Chuỗi đọc nguyên bản trên màn hình, VD `4684.10` |
| `value` | Giá trị sau chuẩn hóa trả cho khách, VD `4684` |
| Decision | `accepted` / `needs_review` / `rejected` của cả ảnh |
