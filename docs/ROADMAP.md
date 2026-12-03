# Lộ trình triển khai

> Cập nhật lần cuối: 2026-12-03
> Chi tiết kỹ thuật đã tách sang [ARCHITECTURE.md](ARCHITECTURE.md), [API.md](API.md), [PIPELINE.md](PIPELINE.md), [LABELS.md](LABELS.md). File này chỉ giữ **mục tiêu, tiêu chí, checklist giai đoạn, rủi ro**. Tick checkbox khi hoàn thành và ghi nhật ký phiên.

## 1. Mục tiêu

Dịch vụ API độc lập nhận **ảnh** chụp màn hình máy chơi game (nhãn là tùy chọn), tự nhận dạng loại màn hình, trích xuất **`IN` / `OUT`**, trả kèm độ tin cậy. Người dùng xác nhận hoặc sửa số; hệ thống **học** từ đó để các ảnh cùng loại sau được trích đúng và dần tự duyệt ([ADR-010](DECISIONS.md)). Ưu tiên **không trả sai** hơn là tự động hóa tối đa.

## 2. Tiêu chí thành công

| Chỉ số | Mục tiêu |
|---|---|
| `accepted_precision` (trường được tự động chấp nhận mà đúng) | ≥ 99.5% |
| `coverage` (ảnh được tự động chấp nhận) | ≥ 80% với ảnh chất lượng bình thường, **tính trên các template đang `auto`** (loại màn hình lần đầu gặp không tự `accepted`) |
| `template_correction_rate` (tỉ lệ khách sửa số ở template `auto`) | Theo dõi; tăng bất thường = drift/học sai |
| `reject_recall` (ảnh xấu/sai màn hình bị phát hiện) | ≥ 95% |
| Thời gian xử lý p95 | ≤ 10 s |

## 3. Giai đoạn

### Giai đoạn 0 — Đặc tả & dữ liệu (tuần 1)
- [x] Phân tích ảnh mẫu, chốt phạm vi IN/OUT (ADR-003)
- [x] Chốt quy tắc Keno (MASTER) và LoL (TOTAL HANDPAYS, truncate) (ADR-006, ADR-007)
- [x] Tài liệu kiến trúc, API, pipeline, nhãn; khung nhật ký tiến độ cho agent
- [ ] Trả lời các câu hỏi trong [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)
- [ ] Thu thập ≥ 30–50 ảnh + đáp án cho `keno`, `lol` (mục tiêu dài hạn 100–300/nhãn)
- [ ] Nhận danh sách các nhãn tiếp theo để kiểm tra khung tổng quát
- [x] Đổi hướng thiết kế: đầu vào chỉ ảnh + nhận dạng loại màn hình + học từ xác nhận ([ADR-010](DECISIONS.md)); cập nhật API/PIPELINE/ARCHITECTURE/LABELS
- [ ] Lưu 8 ảnh kiểm thử đợt đầu (keno, lol, bảng đỏ, Meters, Bill, slot audit overlay ×2) + đáp án vào `datasets/` làm bộ kiểm thử loại màn hình (ghi rõ ảnh nào có/không có chữ nhãn)

### Giai đoạn 1 — Khung dịch vụ (tuần 2)
- [x] `pyproject.toml`, ruff, mypy (strict), pytest; `env.example` (đặt tên không dấu chấm đầu vì công cụ agent chặn ghi `.env*`; đổi thành `.env.example` khi tiện)
- [ ] pre-commit
- [ ] `docker-compose.yml` + `Dockerfile`: một dịch vụ `specsnap` + volume `data/` (không postgres/redis/minio — [ADR-011](DECISIONS.md)) — **đã viết, chưa chạy thử** (máy dev không có Docker)
- [x] Models + Alembic migration `0001` trên SQLite (WAL) theo [ARCHITECTURE.md §4](ARCHITECTURE.md#4-mô-hình-dữ-liệu-sqlite); đã kiểm `upgrade`/`check`/`downgrade`
- [x] API key: tạo/thu hồi/xác thực (HMAC), scopes, rate limit; CLI `python -m specsnap.cli create-key`
- [x] `POST/GET /v1/extractions`, list, cancel, review (chỉ lưu; chưa học) với pipeline stub; idempotency; `GET /v1/labels`
- [x] Hàng chờ bền trong bảng `extraction_jobs` (claim nguyên tử) + worker asyncio (pipeline chạy `asyncio.to_thread`): retry, timeout, trạng thái job; interface `JobQueue`
- [ ] Worker dùng `ProcessPoolExecutor` (khi có pipeline thật, Giai đoạn 2)
- [ ] Webhook có chữ ký + retry
- [ ] `GET /v1/extractions/{id}/artifacts/{name}` (cần cơ chế URL tải cho `ObjectStore` cục bộ)
- [ ] `image_url` (kèm chống SSRF)
- [x] Lưu ảnh qua `ObjectStore` (thư mục cục bộ); janitor xóa ảnh theo retention
- [x] Janitor: job treo, idempotency hết hạn, dữ liệu debug cũ, `integrity_check`/`VACUUM`, sao lưu hằng ngày ([ADR-011](DECISIONS.md))
- [ ] Janitor: gọn mẫu/phiên bản template, gộp usage (Giai đoạn 2b, khi có dữ liệu)
- [x] Rate limit trong bộ nhớ; idempotency `UNIQUE` trong SQLite
- [x] Test: 28 test (API, hàng chờ/worker, janitor, storage, bảo mật) với pipeline stub

### Giai đoạn 2 — Pipeline chung v1 (tuần 3–4)
- [ ] Loader + JSON Schema cho profile nhãn; đồng bộ YAML → DB
- [ ] Eval harness (`python -m eval.run`) + báo cáo
- [ ] Bước 1–4: đầu vào, quality gate, cắt & nắn màn hình, xác minh tiêu đề
- [ ] Locator `row_anchor`, `table_cell`, `positional` + registry
- [ ] OCR nguồn A (PaddleOCR, 3 biến thể); parser; normalizer (unit, rounding gồm `unknown`)
- [ ] OCR toàn màn hình → `text_lines` (dùng chung cho nhận dạng loại màn hình, locator, định vị ngược)
- [ ] Baseline eval cho `keno`, `lol`

### Giai đoạn 2b — Nhận dạng loại màn hình & vòng học ([ADR-010](DECISIONS.md))
- [ ] **Spike trước** (1–2 ngày): trên bộ ảnh đợt đầu, kiểm tra (a) dấu vân tay + `match_score` có phân biệt được các loại màn hình, (b) định vị ngược từ số đúng có ổn định; kết quả quyết định có dựng toàn bộ vòng học hay điều chỉnh thiết kế
- [ ] Bảng `screen_templates`, `template_versions`, `template_samples`; nạp `keno`, `lol` thành template seed
- [ ] Nhận dạng loại màn hình (Bước 4) + `match_score`; ngưỡng `match_accept`
- [ ] Màn hình lạ (Bước 4c): heuristic từ khóa; Vision LLM đề xuất khi `allow_external_llm`
- [ ] Endpoint review mở rộng (`confirmed` / `values`) + `learning.outcome`
- [ ] Định vị ngược từ số khách gửi; suy ra `unit`, bằng chứng `rounding`
- [ ] Vòng đời `learning` → `auto` → `relearning` (`n`, `k`, `audit_rate` cấu hình được)
- [ ] Hồi quy không dùng LLM trên mọi mẫu `confirmed`; `conflict` thì không tự cập nhật
- [ ] Phân tích lý do sai bằng Vision LLM + xử lý lại (`revision`, webhook `extraction.reprocessed`)
- [ ] Metrics `template_correction_rate`, `unknown_screen_total`; cảnh báo drift
- [ ] Báo cáo lấy mẫu định kỳ cho người nội bộ xem (chốt cuối chống học sai nhất quán)

### Giai đoạn 3 — Độ tin cậy (tuần 5–6)
- [ ] OCR nguồn B (Vision LLM) dạng cascade, bật/tắt theo org
- [ ] Đủ các check ở [PIPELINE.md Bước 8](PIPELINE.md#bước-8--kiểm-chứng)
- [ ] Chấm tin cậy v1 + chọn `field_accept` theo nhãn từ đường precision–coverage
- [ ] `reject_reasons` hướng dẫn chụp lại
- [ ] (Tùy chọn) check lịch sử khi có `machine_id`

### Giai đoạn 4 — Vận hành (tuần 7)
- [ ] Endpoint review + artifacts; (tùy chọn) UI review nội bộ
- [ ] Metrics Prometheus, dashboard, cảnh báo drift theo nhãn
- [ ] Rà soát bảo mật (SSRF `image_url`, upload, key)
- [ ] Tài liệu tích hợp cho web khách hàng + ví dụ client

### Giai đoạn 5 — Pilot & mở rộng (tuần 8+)
- [ ] Chạy song song với nhập tay của khách, so sánh
- [ ] Kích hoạt `keno`, `lol` (`status: active`)
- [ ] Onboard nhãn mới theo [LABELS.md §4](LABELS.md#4-quy-trình-thêm-nhãn-mới); thêm `line_order`, `region` khi cần
- [ ] Chấm tin cậy v2 (mô hình học + calibration) khi đủ dữ liệu review

## 4. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Đọc sai 1 chữ số (font pixel, lóa LED, moiré) | 2 nguồn OCR so khớp chuỗi raw, nhiều biến thể, quality cục bộ, regex chặt |
| Lấy nhầm dòng/cột tương tự | Anchor + `exclude_rows` + `column_header`; mơ hồ → review |
| Không có công thức chéo để tự kiểm tra | Ngưỡng tin cậy chặt hơn; check lịch sử khi có `machine_id` |
| LLM "bịa" số hợp lý | LLM không bao giờ là nguồn duy nhất |
| Khách gán nhầm nhãn / chụp sai trang | Nhãn chỉ là gợi ý; nếu có gửi mà không khớp loại màn hình → `label_mismatch` |
| Khách xác nhận/sửa sai → học sai → trích sai → xác nhận sai | Số phải khớp ô OCR đọc được; mẫu mới phải giải thích đúng mẫu cũ (hồi quy); lấy mẫu kiểm tra 5–10% ở `auto`; báo cáo lấy mẫu cho người nội bộ. Không chặn được việc khách luôn chọn nhầm cùng một dòng có thật |
| Khớp nhầm hai loại màn hình giống layout | Nhiều tín hiệu cho `match_score`, ngưỡng chặt, không rõ → coi như màn hình lạ |
| `n` nhỏ không chứng minh được precision 99.5% | Lấy mẫu kiểm tra thường xuyên ở `auto`, giám sát `template_correction_rate`, chỉnh `n`/`k` theo số liệu thật |
| OCR nhặt số ngoài màn hình (nhãn dán, QR) | Cắt màn hình trước khi OCR |
| Nhãn mới không vừa chiến lược sẵn có | Kiến trúc plugin locator; nhãn ở `draft` đến khi đạt eval |
| Ít dữ liệu mẫu | Giai đoạn 0 bắt buộc; augmentation (blur, glare, moiré giả lập) |
| Rủi ro dữ liệu khi lưu ảnh | Retention ngắn, mã hóa, presigned URL, cấu hình theo khách |
| SQLite: mất file `.db`/volume = mất template đã học; ghi đồng thời hạn chế; không scale nhiều máy | Volume bền vững, sao lưu hằng ngày, `BEGIN IMMEDIATE` tuần tự cho vòng học, interface `JobQueue`/`ObjectStore` và điều kiện chuyển PostgreSQL/Redis ở [ADR-011](DECISIONS.md) |
