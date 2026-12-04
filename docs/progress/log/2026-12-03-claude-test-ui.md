# 2026-12-03 — claude — Giao diện kiểm thử /ui

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit
- **Giai đoạn ROADMAP**: Giai đoạn 1 (artifacts) + Giai đoạn 4 (UI review nội bộ), làm sớm để thử luồng thật
- **Yêu cầu**: dựng giao diện kiểm thử: khung upload, bảng ảnh / IN / OUT / trạng thái, sửa tại chỗ + xác nhận, phóng to ảnh, lọc nhãn và trạng thái, phân trang 20 dòng; ghi chú API phát sinh; rà luồng API hiện tại để tích hợp đúng.

## Đã làm
- `src/specsnap/ui/index.html` (+ `__init__.py`): trang tĩnh HTML/JS thuần, phục vụ ở `/ui` (`api/app.py`, cờ `SPECSNAP_ENABLE_UI`, `package-data` trong `pyproject.toml`).
- `api/routes/extractions.py`: `GET .../artifacts/original`; list thêm `offset`, `total`, `review_status`, `label=other` (nhãn hiệu lực = `job.label` hoặc `seed:<x>` trong `profile_source`).
- `api/serialize.py`: `Extraction.label` = nhãn hiệu lực (`effective_label`).
- `tests/test_ui_api.py`: 5 test mới (offset/total, review_status, nhãn hiệu lực, artifact 200/404/401/410, `/ui`).
- Tài liệu: `docs/API.md` (§5.3, §5.6, Field.bbox, §9 mới ghi API phát sinh và quy tắc tích hợp), `ARCHITECTURE.md` (biến môi trường), `CHANGELOG.md`, `ROADMAP.md`, `STATUS.md`.

## Quyết định / phát hiện
- **Lệch tài liệu và code — `bbox`**: API.md ghi `[x,y,w,h]` tỉ lệ trên màn hình đã nắn; code (`pipeline/run.py` `extract_fields`) trả `[x0,y0,x1,y1]` **pixel trên ảnh gốc** (chưa cắt màn hình). Không sửa pipeline; UI chấp nhận cả hai (mọi phần tử ≤ 1 → tỉ lệ xywh, ngược lại pixel xyxy chia cho kích thước ảnh) và API.md ghi rõ lệch v1. Đã kiểm bằng mắt: khung OUT của ảnh `lol_m11_001` khớp đúng `200179`.
- **`bbox = null` không phải ngoại lệ**: bản giả, màn hình lạ qua Vision (`vision_fields` tạo trường từ `_empty_field()`), trường `unreadable`. UI vô hiệu nút "Phóng ô IN/OUT", ghi chú "không có khung ô", và ô để trống cho người dùng nhập.
- **`confirmed: true` so với `fields`, không phải `result`**: server lấy giá trị xác nhận từ `fields.*.value` (giá trị máy đọc). Sau khi người dùng đã sửa một lần, xác nhận lại số khác `fields` phải gửi `values`. UI chỉ gửi `confirmed` khi số trên ô == số máy đọc (cả hai khác null).
- **Không có tên file ở server**: UI gửi `metadata={"filename":..}` để hiển thị, server trả lại nguyên vẹn.
- **Nhãn hiệu lực**: luồng chỉ-có-ảnh không đặt `job.label`; nhãn nằm ở `result.profile_source`. Nếu không sửa thì bộ lọc nhãn và cột nhãn luôn trống với ảnh upload từ UI.
- **Rate limit**: poll từng job sẽ vượt 120 req/phút khi upload nhiều ảnh. UI poll bằng **một** request danh sách mỗi 2 giây.
- **Không có `decision = accepted` thật**: pipeline v1 luôn `needs_review`, nên "Đã tự duyệt" hiện rỗng cho đến khi có chấm tin cậy.
- **Ảnh rời máy**: server dev đọc `.env` của dự án và Vision LLM đã chạy với 4 ảnh `datasets/` dùng để thử UI (xem mục Kiểm chứng). Sau đó chạy lại với `SPECSNAP_ALLOW_EXTERNAL_LLM=false`; ảnh tổng hợp thay cho ảnh khách.

## Kiểm chứng
- `pytest -q`: 93 qua (88 cũ + 5 mới). Lần chạy đầu có 1 test cũ (`test_create_and_complete`) hết thời gian chờ 5 giây (job còn `queued`), chạy lại riêng và chạy lại toàn bộ đều qua; nghi flake do tải máy khi nạp OCR, **chưa điều tra nguyên nhân**.
- `ruff check`, `ruff format --check`, `mypy --strict`: sạch.
- Trình duyệt thật (uvicorn + DB tạm, key test): nhập key; tải nhãn động; poll cập nhật dòng không tải lại trang; zoom `Phóng ô OUT` khớp số; xác nhận không đổi → `reinforced`; nhập tay + sửa → `unlocalized` ("Số không khớp ô nào…"); ô trống báo "Nhập số", chữ báo lỗi; Chỉnh sửa → Hủy; 28 ảnh → 2 trang, trang 2 có 6 dòng (26 ảnh); lọc `human`/`lol`/`other`/`review`/`auto` đúng số lượng; upload bằng thả file (2 ảnh + 1 file `.txt` bị từ chối ngay).
- Phát hiện khi kiểm: lớp CSS `ok` trùng giữa nút "Đã duyệt" và ghi chú kết quả học (vẽ thanh xanh thừa) → đã đổi thành `n-ok`/`n-warn`/`n-err`.
- **CHƯA kiểm chứng**: giao diện trên điện thoại / dark mode (chỉ viết CSS, chưa xem); ảnh HEIC thật; số ảnh lớn (>15 MB) và 100+ ảnh lazy-load; `review_status=pending` khi có job `confirmation_required` do audit sample (chưa có trong pipeline).

## Tài liệu đã cập nhật
- [x] STATUS.md  - [x] ROADMAP.md  - [x] CHANGELOG.md  - [ ] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] ARCHITECTURE/API

## Việc tiếp theo / bàn giao
- Quyết `bbox` về hợp đồng tỉ lệ khi làm cắt màn hình (Giai đoạn 2); sau đó bỏ nhánh pixel trong UI và mục lệch trong API.md.
- Thêm artifacts `screen`, `crop_in`, `crop_out` để UI hiện ảnh đã cắt.
- Khi có chấm tin cậy và `auto` thật sự `accepted`, kiểm lại bộ lọc "Đã tự duyệt" và `review_status=pending` cho mẫu kiểm tra.
- Xem xét tắt `/ui` mặc định ở môi trường production (hiện `SPECSNAP_ENABLE_UI=true`).
- Tạo test trình duyệt tự động (Playwright) nếu UI tiếp tục phát triển.
