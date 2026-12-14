# 2026-12-14 — Codex — Chuỗi OCR 10/10, học lại 3/3 và kiểm thử Vision

> Cập nhật lần cuối: 2026-12-14 bởi Codex

- **Agent**: codex
- **Nhánh / commit**: `deploy` @ `74e531a`, làm tiếp trên thay đổi chưa commit của ADR-035 và quality gate.
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: sửa các lỗi [đã kiểm duyệt](2026-12-14-codex-template-gate-audit.md), kiểm thử lại và gửi ảnh tổng hợp qua tài khoản bằng `gpt-6-luna`.

## Đã làm

- [Pipeline](../../../src/specsnap/pipeline/run.py) lưu bằng chứng OCR trước review, nguồn, hash quy tắc và đợt học. [Bộ học](../../../src/specsnap/learning/service.py) chỉ cộng lượt khi người dùng xác nhận đúng cả IN và OUT của lần trích đầu. Xác nhận trùng SHA, Vision, gắn sang template khác, xử lý lại và dự đoán cũ không góp lượt.
- Sửa sai ngắt chuỗi trước khi tìm cách học, kể cả khi không định vị được. API tuần tự hóa ghi review và đổi ngưỡng. [Worker](../../../src/specsnap/worker/runner.py) kiểm tra lại trạng thái và phiên bản trước khi ghi `accepted`.
- Khi `auto`, bật shadow vẫn chỉ dùng OCR ngoài audit. Chặn sai nhãn, dòng gộp, điểm OCR thấp, nghi thiếu dấu thập phân, chữ nghiêng và `rounding_unknown`. Chặn review ảnh bị loại, đồng bộ UI và mã chói, bảo vệ ảnh cực mỏng.

## Quyết định / phát hiện

Theo [ADR-036](../../DECISIONS.md#adr-036--bằng-chứng-ocr-trước-review-và-chuỗi-xác-nhận-độc-lập), mặc định 10/10. Quản trị viên có thể tăng ngưỡng tới 50/50. Đổi ngưỡng bắt đầu chuỗi mới. Sửa sai ở `auto` hoặc `relearning` bắt đầu lại từ 0/3. Đếm theo thứ tự ghi review, tìm SHA trong toàn bộ kho mẫu dùng chung kể cả `unlocalized`. Sửa số vẫn có thể ngắt chuỗi dù ảnh từng được xác nhận.

Đã sao lưu SQLite tại `data/backups/specsnap-before-0007-20261214.db`. Thử trên bản sao qua `0005 → 0006 → 0007 → 0006 → 0007`, kiểm tra toàn vẹn đạt và `alembic check` không phát hiện thay đổi. Đã nâng DB dev `data/specsnap.db` lên [0007](../../../migrations/versions/0007_ocr_streaks.py) khi không có job chờ hoặc đang chạy. Giữ nguyên 268 job, 314 review, 324 mẫu, 78 phiên bản và 58 template. 27 template tắt giữ nguyên. 25 template đang học và 6 từng tự duyệt về 0/10 vì thiếu bằng chứng OCR gốc. Bộ đếm cũ ở `settings.before_0007`. Không triển khai lên máy chủ khác.

## Kiểm chứng

### 19 job với RapidOCR và 15 lượt Vision qua tài khoản

[JSON từng job, SHA, giá trị, trạng thái, thời gian và token](../../reports/2026-12-14-ocr-vision-usage.json). Dùng FastAPI qua ASGI, hàng chờ, worker, SQLite riêng, upload ảnh PNG tổng hợp nhãn `meters` và review theo đáp án đã biết. Bật `match_select` và `confidence_shadow`. Ép tỉ lệ lấy mẫu bằng 1 ở job audit, bằng 0 ở các job còn lại.

Reader thử nghiệm chuyển ảnh tổng hợp và lời nhắc đọc dòng qua Codex CLI `gpt-6-luna`. Giữ nguyên provider dịch vụ. Không dùng khóa Anthropic hoặc gửi ảnh khách hàng. Lượt thử trước bằng `gpt-5.4-mini` báo tài khoản không hỗ trợ, không có biên nhận token, loại khỏi bảng. Bộ chạy và biên nhận gốc ở `data/phase_check_1214/` ngoài Git.

| Kịch bản | Job | Vision | Token vào | Đã cache trong đầu vào | Token ra | Kết quả |
|---|---:|---:|---:|---:|---:|---|
| Ảnh đen đồng nhất | 1 | 0 | 0 | 0 | 0 | `completed`, `rejected`, không review |
| Học lần đầu | 10 | 10 | 114.605 | 88.320 | 640 | 10 ảnh cần xác nhận. Lượt 9 ở 9/10, xác nhận lượt 10 mới lên `auto` |
| Gửi lại ảnh thứ hai | 1 | 1 | 11.462 | 8.832 | 64 | `duplicate_image`, giữ 2/10. Vẫn dùng Vision khi học |
| Tự duyệt | 1 | 0 | 0 | 0 | 0 | `accepted`, IN 6980, OUT 4690 |
| Mẫu kiểm tra | 1 | 1 | 11.459 | 8.832 | 64 | `needs_review`, `audit_sample`, xác nhận xong vẫn `auto` |
| Sửa làm tròn | 1 | 0 | 0 | 0 | 0 | `rounding_unknown`, sửa OUT 4692.79 thành 4693, học `round_half_up`, về 0/3 |
| Học lại | 3 | 3 | 34.382 | 26.496 | 204 | Lần lượt 1/3, 2/3 rồi quay về `auto` |
| Tự duyệt sau học lại | 1 | 0 | 0 | 0 | 0 | `accepted`, IN 6986, OUT 4697 từ 4696.79 |
| **Tổng** | **19** | **15** | **171.908** | **132.480** | **972** | **19 completed, 16 needs_review, 2 accepted, 1 rejected** |

18 SHA khác nhau. Sự kiện CLI, API, bảng `vision_calls` và tổng `usage_events` khớp **172.880 token** gồm cả ngữ cảnh Codex. Đầu vào chưa cache là 39.428 token. Tổng thời gian Vision 86.205 ms. Không quy đổi thành tiền hay phần trăm hạn mức tài khoản.

Lượt thật phát hiện admin hiển thị 3/10 dù đã lên `auto` đúng ở lượt thứ ba. Đã lưu ngưỡng lúc lên `auto` và chạy lại cả 19 job với RapidOCR và phản hồi Vision đã ghi, không gọi thêm model. Cả 19 khớp SHA, cặp giá trị và quyết định. Kết quả mới **3/3**. JSON giữ cả `admin_at_test` và `admin_after_fix`.

### Hồi quy và dữ liệu lịch sử

| Kiểm tra | Kết quả |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **263/263 đạt** trong 76,33 giây. Có [test chuỗi OCR, SHA, phiên bản, review đồng thời, job đang chạy và chất lượng](../../../tests/test_ocr_streaks.py). |
| Nhóm API, worker và RapidOCR thật | 27 ca đạt trong lượt kiểm tra tập trung. Có ca đối chứng 11 ảnh tổng hợp với Vision giả cố ý trả sai cả hai số. OCR đúng 11/11, 10 ảnh có Vision cần xác nhận và ảnh 11 tự duyệt chỉ OCR. |
| Ruff, mypy và cú pháp JS | `ruff check .`, `ruff format --check .`, `mypy` trên 62 tệp nguồn và `node --check` cho script UI đều đạt. |
| `.venv/Scripts/python.exe -X utf8 eval/replay.py --db data/specsnap.db` | Trước và sau đều đúng cả cặp ở lần trích đầu **149/267**. IN đúng 186, OUT đúng 161. Còn 35 template tự học ở `learning`. Replay đánh giá trích xuất, không đo trực tiếp quyết định `accepted`. |
| Matcher, locator và cổng trên dòng OCR lưu sẵn | Chọn job đầu theo thời gian cho từng SHA có đáp án, tổng 213 SHA. Mô phỏng trạng thái `auto` cũ trong bộ nhớ, tắt audit. Trong 61 ảnh khớp nhóm này, trước sửa đúng **30/31** ảnh qua cổng, sau sửa đúng **30/30**, còn 31 cần xem. Ảnh `red_table` sai IN bị chặn bởi `mixed_row` và `low_ocr_confidence`. Khi giả lập mọi template OCR trong kho ở `auto`, số đúng trong nhóm qua cổng đổi từ 90/91 thành 87/87. |

Kho quy tắc đã học từ ảnh lịch sử. Kết quả 30/30 chưa đo được độ chính xác trên máy mới. Replay dùng dòng OCR sẵn có, bỏ qua chất lượng ảnh gốc. Chưa đo tần suất lấy mẫu tự nhiên 5%, tải lớn hoặc chi phí API Anthropic. Pipeline chưa tự cắt tứ giác màn hình. Trung vị góc chữ trên 15° chỉ hỗ trợ yêu cầu review, chưa đo phối cảnh hay độ nhòe từng vùng.

## Tài liệu đã cập nhật

- [x] STATUS.md, ROADMAP.md, CHANGELOG.md, DECISIONS.md
- [x] ARCHITECTURE.md, API.md, PIPELINE.md, TICH_HOP_API.md, README.md và cấu hình mẫu
- Không đổi schema nhãn hoặc câu hỏi nghiệp vụ trong LABELS.md và OPEN_QUESTIONS.md.

## Việc tiếp theo / bàn giao

Đo độ chính xác và tỉ lệ qua cổng trên tập ảnh máy thực tế chưa dùng để học, tách theo SHA và đợt học. Kiểm chứng các ngưỡng độ tin cậy OCR, nghiêng và chói theo từng loại màn hình. Khi nâng môi trường khác, sao lưu DB rồi chạy Alembic đến `head` trước khi khởi động worker mới.
