# 2026-12-27 — claude — Đọc ảnh bằng model kèm thẻ màn hình

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit
- **Giai đoạn ROADMAP**: Giai đoạn 2/2b
- **Yêu cầu**: Người dùng muốn nhanh và đúng hơn; sau khi xem số đo, yêu cầu đưa luồng Opus và thẻ học vào code, chưa commit.

## Đã làm
- `pipeline/card_reader.py`, `learning/cards.py`, bảng `screen_cards` (migration 0008), cấu hình `SPECSNAP_CARD_*`, nối vào `run.py`, `worker/runner.py`, `POST /review`.
- `tests/test_card_reader.py` (10 test); trường `retake` ở `api/serialize.py`, `api/responses.py`.

## Quyết định / phát hiện
- 5 ca bỏ trống trong mô phỏng đều là ảnh ngang dưới 600 px, nhòe. Thêm trường `retake` ([ADR-046](../../DECISIONS.md)).
- [ADR-045](../../DECISIONS.md). Tắt mặc định, luôn `needs_review`.
- Cấu hình `.env` trên máy dev đang chọn `vision_provider=openai` mà không có key, nên luồng Vision cũ đang tắt. Đường thẻ dùng riêng key Anthropic. Không sửa `.env`.

### Nguồn gốc ảnh nhỏ (chỉ đọc dữ liệu, không sửa code)
- Server lưu nguyên ảnh tải lên. Đường thẻ tự thu cạnh dài về 1200 px trước khi gửi model (`MAX_SIDE`), nên ảnh 1200×1600 đi thành 900×1200; chưa đo ảnh hưởng.
- 141 ảnh PNG cỡ lẻ trong DB dev là ảnh dán từ clipboard vào `/ui` (tên `dan-*.png`) ngày 03–04/12. 7 trong 9 ảnh sai/trống của lượt đo 222 ảnh thuộc nhóm này, nên số đo về ảnh nhỏ không đại diện cho ảnh khách tải lên.
- 160 ảnh mẫu: JPEG chất lượng 80, không EXIF, đúng hai cỡ 480×640 (70) và 1200×1600 (90): đã bị một công cụ trước SpecSnap thu nhỏ và nén lại; không xác định được công cụ từ file.

### Cỡ ảnh gửi model: 1200 → 1600
- `MAX_SIDE` nâng lên 1600. Đo 64 ảnh có cạnh dài trên 1200 px, hai lượt, gọi xen kẽ: 1200 và 1600 đều đúng 128/128; đúng nhưng bị cảnh báo 22 → 16; p50 1,94 → 2,11 s; p95 5,08 → 5,33 s; chậm nhất 7,68 → 8,2 s (thời gian gồm cả chuẩn bị ảnh, không phải riêng lượt gọi model).
- Ảnh lớn chậm do tìm tem QR trên ảnh gốc: 3492×4656 mất 3,5–6 s cục bộ (1200×1600: dưới 0,1 s). Thu về 1600 trước khi tìm còn trung bình 0,46 s; 12 ảnh lớn đều không phát hiện tem ở cả hai cách nên chưa chứng minh được là không bỏ sót tem. Chưa sửa. Hạn `SPECSNAP_CARD_TIMEOUT_S` chỉ áp cho lượt gọi model.

### Tăng tốc (đo từng bước qua app thật, mỗi ảnh một lượt)
- `stickers.detect` không phóng ảnh quá 4800 px; ảnh cạnh dài ≤ 1600 dò như cũ. Upload đánh thức worker qua `app.state.job_added`.
- Ảnh 3492×4656: tổng 4,9–5,4 → 2,4–2,5 s (chuẩn bị ảnh 2,7–3,0 → 0,4 s). Ảnh nhỏ/vừa 1,7–2,9 s, chủ yếu là model (1,5–2,8 s). Chờ worker 0,06–0,43 → 0–0,01 s.
- Đã loại cách thu nhỏ rồi mới dò: QR 80 px trên ảnh 3492×4656 còn 0/6 (dò cỡ gốc 6/6).
- **Sót tem có từ trước**: một ảnh thật 3492×4656 có tem "11" + QR nhìn thấy, dò cả ảnh không ra (cả code cũ), cắt vùng quanh tem thì ra. Ảnh đó đã được gửi model mà không che (ADR-005) trong các lượt đo. Đã sửa, xem dòng dưới.
- Dò theo ô 1600 px chồng 35% ở cỡ gốc khi ảnh lớn hơn 1600 px và dò cả ảnh không ra: tem trên được che trọn. 12 ảnh lớn: dò tem trung bình 0,81 s, chậm nhất 0,94 s; tổng 2,7–3,1 s (trước khi thêm ô 2,4–2,5 s). Ô 600 px không bắt được tem này.
- 366 ảnh ≤ 1600 px: dò hiện tại thấy tem ở 101; 265 ảnh còn lại dò thêm theo ô 700 px không ra thêm tem nào. Tem không đọc được ở cả hai cách thì chưa đếm bằng mắt.
- `tests/test_fast_path.py` (5 test); `pytest` 325 đạt.

### 160 ảnh mẫu qua luồng mới
- Đọc đủ hai số 153, trống 7 (đều 480×640, đều bị yêu cầu chụp lại), nhắc kiểm 26, không khớp thẻ 19; p50 1,85 s, p95 2,91 s. Chưa có đáp án. Bảng: `datasets/mau-anh-ket-qua-luong-moi.csv`.
- **Che tem không đạt** (ADR-005): bộ dò chỉ che được 57/160 ảnh; soát ảnh thu nhỏ 103 ảnh còn lại thấy nhiều ảnh có tem QR rõ (ví dụ `photo_6948`, `photo_7019`, `photo_7025`, `photo_7393`), đã gửi model mà không che. Sau đó người dùng quyết định bỏ che ở luồng thẻ (ADR-047). Nhận định trước đó rằng ảnh ≤ 1600 px không sót tem là sai (phép đó chỉ so hai cách dò bằng máy).

### Soát bằng mắt 160 ảnh
- Claude soát trên ảnh thu nhỏ có ghi sẵn số model đọc (không độc lập, chưa phải đáp án của khách). Khớp thẻ 141 ảnh: 140 đúng cả hai số, 1 trống OUT (`photo_7226`), 0 sai.
- Không khớp thẻ 19 ảnh (màn hình ba dòng `$`, nhiều ảnh bị cắt mất nhãn dòng): 11 đúng, 6 trống, **2 sai OUT mà không bị cảnh báo** (`photo_7023`, `photo_7228`: lấy dòng hiệu thay vì dòng handpays).
- `ruff`, `mypy`, `pytest` 326 đạt sau khi thêm ADR-047.

### Thử học từ một lần sửa (19 ảnh màn hình ba dòng `$`)
- Xác nhận `photo_7023` (IN 3750, OUT 523), viết thẻ 7,2 s, đọc lại 19 ảnh: 19 đúng phần nguyên (đối chiếu số đọc bằng mắt), 0 trống, 1,2–1,6 s mỗi ảnh. Trước khi có thẻ: 11 đúng, 6 trống, 2 sai. Không ghi vào DB thật.
- Quy tắc làm tròn học được là `drop_fraction` (mẫu `.13` không phân biệt cắt với làm tròn), nên 11 OUT có phần lẻ ≥ .50 vẫn giữ xu. Dữ liệu xác nhận cũ: 23 trường hợp cắt phần lẻ, 0 làm tròn lên.

### Chạy thử trên localhost
- `data/specsnap.db` đã nâng lên 0008 (bản trước đó: `data/specsnap.truoc-the.db`), nạp 11 thẻ kèm quy tắc đơn vị/làm tròn suy từ đáp án xác nhận của bộ 222. Dữ liệu demo lưu ở `datasets/demo-2026-12-27/`. Cấu hình launch `specsnap-cards` (cổng 8001).
- **Đính chính lượt 160 ảnh**: thẻ dùng thử lúc đó không có quy tắc đơn vị, nên 36 ảnh `blue-meter-handpays-billsin` (OUT) và 5 ảnh `fish-3p-total-coinrate` (IN, OUT) ra số theo màn hình, lớn gấp 100 lần so với cách khách xác nhận (cent). Nhận định "0 sai" chỉ đúng về đọc chữ số. Với thẻ trong DB, `photo_6953` OUT 235206 → 2352.

## Kiểm chứng
- `pytest`: 320 đạt.
- Thêm `in_sure`/`out_sure`, đo lại 222 ảnh qua code (4 luồng song song): sai không cảnh báo 0, sai có cảnh báo 5, trống 4, đúng bị cảnh báo 59, đúng không cảnh báo 154; p50 1,43 s, p95 6,2 s, 4 lượt trên 8 s (đuôi chậm là do bước chuẩn bị ảnh cục bộ, xem mục ảnh lớn).
- Gọi model thật (Opus 5.6, 7 ảnh, thẻ từ mô phỏng): 5 ảnh ngang dưới 600 px đều trống và có `retake` (`blurry`, `low_resolution`); 2 ảnh đọc đúng, `retake = null`; 1,17–1,59 s mỗi lượt đọc.
- `ruff check`, `ruff format --check`, `mypy` đạt.
- `alembic upgrade head` và `alembic check` trên bản sao DB dev: đạt.
- Mô phỏng vòng học (script tạm, chưa phải code này) trên 222 ảnh: đúng cả hai 214 (OCR 121), p50 1,28 s, p95 1,62 s, 10 thẻ, khoảng 1,5 USD.
- Chạy thật luồng trong code trên thư mục dữ liệu tạm, 8 ảnh thuộc hai loại màn hình: cả 8 đọc đúng số; lượt gọi model 1,3–2,2 s; viết thẻ 5,5–6,2 s (2 lần). Ảnh đầu tiên mất 5,2 s từ lúc tải lên, các ảnh sau 1,5–2,6 s.
- **Chưa** kiểm chứng: màn hình của khách mới, ảnh chụp chéo tách riêng, tải đồng thời, việc kiểm hồi quy thẻ với model thật.
- Eval harness cũ (`eval/`) không đi qua đường thẻ nên không có số trước/sau từ harness.

## Tài liệu đã cập nhật
- [x] STATUS.md  - [ ] ROADMAP.md (chưa có mục tương ứng)  - [x] CHANGELOG.md  - [x] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] ARCHITECTURE/API/PIPELINE

## Việc tiếp theo / bàn giao
- Trước khi bật: `alembic upgrade head`, `SPECSNAP_CARD_READER=true`, `SPECSNAP_ALLOW_EXTERNAL_LLM=true`; cần khách đồng ý gửi ảnh ra ngoài.
- OCR chạy song song đối chiếu và điều kiện tự duyệt (cần ADR riêng).
- Đo trên 160 ảnh mẫu mới bằng thẻ đã học.
- Xem và xóa thẻ sai qua API quản trị (chưa có).

## Triển khai lên server (2026-12-27)

- Sao lưu DB (`/data/backups/truoc-the-*.db`), gắn tag image cũ `specsnap-specsnap:truoc-the`, giữ bản `compose.yaml.truoc-the`.
- Mã từ `26ca0a7` lên `402ad98`, build lại, migration 0007 → 0008, healthz đạt, nạp 11 thẻ.
- Bật `SPECSNAP_CARD_READER` và `SPECSNAP_ALLOW_EXTERNAL_LLM` trong `compose.yaml`; không đọc hay sửa `production.env`.
- Đọc thử 1 ảnh demo trong container bằng bộ đọc thẻ của app: đúng IN/OUT, đúng thẻ, 1,21 s. Chưa thử đường API/worker trên server.

## Bỏ tự duyệt ở luồng thẻ (2026-12-28)

- ADR-048: đường dự phòng OCR của luồng thẻ không còn trả `accepted`; thêm mục cho GoScan trong `TICH_HOP_API.md`.
