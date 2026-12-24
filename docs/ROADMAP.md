# Lộ trình triển khai

> Cập nhật lần cuối: 2026-12-24 · Trả kết quả không chờ Vision đối chiếu (ADR-041).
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
- [x] Lưu 12 ảnh kiểm thử (6 loại màn hình: keno ×3, lol ×2, bảng đỏ ×3, Meters, Bill, slot audit ×2) + đáp án vào `datasets/<loại>/` (ghi `status` và `labels_visible` từng ảnh). Mới 5/12 ảnh có đáp án khách đã xác nhận; còn lại `derived`/`proposed`/`ambiguous` (chờ [Q-010](OPEN_QUESTIONS.md)). Cần xin file gốc độ phân giải đầy đủ từ khách

### Giai đoạn 1 — Khung dịch vụ (tuần 2)
- [x] Schema Responses của 15 thao tác trong Swagger, gồm mã lỗi và ảnh nhị phân.
- [x] `pyproject.toml`, ruff, mypy (strict), pytest; `env.example` (đặt tên không dấu chấm đầu vì công cụ agent chặn ghi `.env*`; đổi thành `.env.example` khi tiện)
- [ ] pre-commit
- [ ] `docker-compose.yml` + `Dockerfile`: một dịch vụ `specsnap` + volume `data/` (không postgres/redis/minio — [ADR-011](DECISIONS.md)) — **đã viết, chưa chạy thử** (máy dev không có Docker)
- [x] Models + Alembic migration `0001` trên SQLite (WAL) theo [ARCHITECTURE.md §4](ARCHITECTURE.md#4-mô-hình-dữ-liệu-sqlite); đã kiểm `upgrade`/`check`/`downgrade`
- [x] API key: tạo/thu hồi/xác thực (HMAC), scopes, rate limit; CLI `python -m specsnap.cli create-key`
- [x] `POST/GET /v1/extractions`, list, cancel, review (chỉ lưu; chưa học) với pipeline stub; idempotency; `GET /v1/labels`
- [x] Hàng chờ bền trong bảng `extraction_jobs` (claim nguyên tử) + worker asyncio (pipeline chạy `asyncio.to_thread`): retry, timeout, trạng thái job; interface `JobQueue`
- [ ] Worker dùng `ProcessPoolExecutor` (khi có pipeline thật, Giai đoạn 2)
- [x] Webhook GoScan có chữ ký và thử lại qua SQLite (kiểm thử local)
- [x] `GET /v1/extractions/{id}/artifacts/original` (trả thẳng ảnh, không presigned URL)
- [ ] Artifacts `screen`, `crop_in`, `crop_out` (chờ pipeline cắt màn hình, Giai đoạn 2)
- [ ] `image_url` (kèm chống SSRF)
- [x] Lưu ảnh qua `ObjectStore` (thư mục cục bộ); janitor xóa ảnh theo retention
- [x] Janitor: job treo, idempotency hết hạn, dữ liệu debug cũ, `integrity_check`/`VACUUM`, sao lưu hằng ngày ([ADR-011](DECISIONS.md))
- [ ] Janitor: gọn mẫu/phiên bản template, gộp usage (Giai đoạn 2b, khi có dữ liệu)
- [x] Ghi token vào/ra cho từng lần gọi Vision, cộng dồn qua các lượt thử và tra cùng thời gian xử lý theo job. [Kiểm thử retry, timeout và migration 0005](progress/log/2026-12-07-codex-vision-usage-metering.md)
- [x] Rate limit trong bộ nhớ; idempotency `UNIQUE` trong SQLite
- [x] Test: 28 test (API, hàng chờ/worker, janitor, storage, bảo mật) với pipeline stub

### Giai đoạn 2 — Pipeline chung v1 (tuần 3–4)
- [ ] Loader + JSON Schema cho profile nhãn; đồng bộ YAML → DB
- [ ] Eval harness (`python eval/run.py`) + báo cáo — v0 xong (chấm in/out theo ground truth, chỉ nhãn có locator); chưa có báo cáo precision–coverage
  - [x] [Đánh giá khả năng trích IN/OUT](progress/log/2026-12-07-codex-image-extraction-assessment.md) trên 24 ảnh seed và replay 102 ảnh đã review, gồm kết quả chạy bóng và giới hạn của hai bộ mẫu.
  - [x] [Đối chiếu Sonnet và rule OCR trên Bill](progress/log/2026-12-07-codex-bill-vision-learning.md) bằng một ảnh mới và bộ nhớ từ các lượt sửa trong DB dev.
  - [x] [Dùng lại cặp nhãn đã học, đo OUT trước/sau](progress/log/2026-12-07-codex-shared-label-replay.md) trên replay theo thời gian và ảnh Bill ở lượt đầu.
- [ ] Bước 1–4: đầu vào, quality gate ✅ (blur/glare, ngưỡng rộng; chưa có moire), cắt & nắn màn hình ⚠️ (có `crop_screen` nắn theo 4 góc; **chưa có bộ dò tứ giác** — mặt nạ độ sáng và biên Canny đều thất bại trên 12 ảnh, cần detector học máy hoặc người dùng chỉ góc), xác minh tiêu đề
- [ ] Locator `row_anchor` ✅ (hàng theo y, khớp mờ ≥0.85, `exclude_rows`, `ambiguous_row`) + registry ✅; `positional` ✅ (`after`/`skip`/`index` theo kiểu ô P/Z/M/N + `structure_signature`; dòng "Nhãn:giá trị" cùng một ô OCR cũng được); Keno dùng `pixel_column` theo ADR-037. Còn `table_cell` tổng quát
- [ ] OCR nguồn A (PaddleOCR, 3 biến thể); parser; normalizer — normalizer ✅ (unit cent, rounding `truncate`/`round_half_up`/`unknown`, regex `raw_format`, Decimal); OCR tạm dùng RapidOCR 1 biến thể (extra `[ocr]`)
- [x] OCR toàn ảnh → `text_lines` (`pipeline/ocr.py`; chưa cắt/nắn màn hình nên chưa phải "toàn màn hình")
- [x] [So sánh trước và sau cho Keno, LoL](progress/log/2026-12-14-codex-lol-keno-ocr.md) trên 3 ảnh Keno, 5 ảnh LoL và 5 ảnh loại khác, gồm token từng ảnh.

### Giai đoạn 2b — Nhận dạng loại màn hình & vòng học ([ADR-010](DECISIONS.md))
- [x] **Spike trước** (xong 2026-12-03, mã ở `eval/spike/`, chi tiết ở [nhật ký phiên](progress/log/2026-12-03-claude-screen-type-learning-design.md)): (b) định vị ngược ổn định trên 5/6 loại, cần xử lý ô trùng giá trị; **keno (font điểm ảnh) OCR không đọc được số** → cần bộ nhận dạng chữ số riêng; (a) dấu vân tay chữ+cấu trúc **chưa tách được** cùng/khác loại → cần cắt/nắn màn hình + đặc trưng hình học/ảnh rồi spike lại. Thiết kế vòng học giữ nguyên, nhưng làm Giai đoạn 2 trước
- [x] Keno qua Vision LLM khi học mà OCR thiếu cặp ([ADR-013 và ADR-037](DECISIONS.md)). Đã đo bằng reader thử nghiệm `gpt-6-luna`. Chưa đo bản này bằng Anthropic.
- [ ] Bộ nhận dạng chữ số cho keno (khớp glyph hoặc CNN nhỏ) — dài hạn, huấn luyện từ số đã xác nhận để giảm gọi LLM
- [ ] Spike lặp lại nhận dạng loại màn hình trên ảnh đã cắt/nắn, với ≥3 ảnh `confirmed` mỗi loại
- [x] Bảng `screen_templates`, `template_versions`, `template_samples` (đã có từ migration 0001); template seed tạo lười khi có review đầu tiên ([ADR-016](DECISIONS.md)); `GET /v1/admin/templates`
- [ ] Nhận dạng loại màn hình (Bước 4) + `match_score`; ngưỡng `match_accept` — v0 xong: `pipeline/fingerprint.py` (trigram chữ, chuỗi kiểu ô, histogram cột x chuẩn hóa theo cụm chữ) + `pipeline/match.py` (4 tín hiệu, bỏ tín hiệu không có thông tin, `ambiguous`/`below_threshold` → lạ). Leave-one-out 12 ảnh ở ngưỡng 0.7: 6 đúng, 0 nhầm, 6 lạ (3 hợp lý). **Chưa nối vào pipeline**, chưa lưu vào DB; keno thấp vì OCR không đọc số
- [ ] Màn hình lạ (Bước 4c): heuristic từ khóa; Vision LLM đề xuất khi `allow_external_llm`
- [x] Endpoint review mở rộng (`confirmed` / `values`) + `learning.outcome` (ADR-016)
- [x] Định vị ngược từ số khách gửi; suy ra `unit` (dollar/cent), bằng chứng `rounding`
- [x] Khớp trọn nhãn và tự sinh `exclude_rows` theo ADR-017. API vẫn hỗ trợ `cells` của client cũ. Luồng review hiện hành theo ADR-022.
- [x] Template nhiều dấu vân tay, gắn mẫu vào template sẵn có (`linked`), tách template từ seed / khi xung đột, gộp gần trùng, CLI `consolidate-templates` ([ADR-018](DECISIONS.md), 2026-12-04); bộ replay `eval/replay.py` (phát lại đợt test đã review, đo trước/sau)
- [x] Gỡ `ambiguous` qua nhiều ảnh đã duyệt bằng IN/OUT, giữ một lượt xác nhận và đo replay theo luồng người dùng. [ADR-022](DECISIONS.md)
- [x] Tìm lịch sử theo nhóm màn hình trước khi giới hạn 120 ảnh. Replay với 121 ảnh B giữa A1 và A2 xác minh A3 trích đúng cả hai số trước review. [ADR-023](DECISIONS.md)
- [ ] Thử bộ nhớ tên dòng Vision cho nhóm ảnh chưa có template OCR. Đo gợi ý trước review trên ảnh từ máy/phiên chụp khác, rồi thử OCR lại vùng chứa số để kiểm chứng. [Kết quả thử nghiệm cục bộ](progress/log/2026-12-07-codex-numeric-review-learning.md)
- [ ] Rule tổng quát hơn `positional` (gãy khi khung cắt khác — điểm nghẽn chính sau ADR-018 theo replay)
- [x] API cấu hình ngưỡng k/n của template và công tắc học theo tổ chức, kèm [hướng dẫn tích hợp](TICH_HOP_API.md).
- [x] Vòng đời `learning` → `auto` → `relearning` (ADR-035): `auto` chỉ OCR và tự duyệt khi trích sạch, lấy mẫu kiểm tra 5%, `relearning` 3/3. Còn: báo cáo `template_correction_rate`, kiểm tra dòng nhiều nhãn và độ lớn so với mẫu cũ.
- [x] [Kiểm duyệt ADR-035 và quality gate](progress/log/2026-12-14-codex-template-gate-audit.md) trên API, worker, RapidOCR và dữ liệu dev. Đã tái hiện các trường hợp tự duyệt sớm.
- [x] Bảo đảm chuỗi 10/10 và 3/3 chỉ tính dự đoán trước review của đúng phiên bản OCR, mỗi SHA một lần. Xử lý cả sửa số không định vị được, review muộn và job đang chạy khi template bị hạ.
- [x] Rà lịch sử, nâng DB dev lên 0007, đồng bộ cờ Vision và hướng dẫn tích hợp. [Kiểm thử 19 job, 15 lượt Vision và 213 SHA cũ](progress/log/2026-12-14-codex-ocr-streak-fixes.md).
- [x] [Đo OCR, mô phỏng tự duyệt và đối chiếu usage trên 13 ảnh thật đã lọc](progress/log/2026-12-14-codex-real-image-eval.md) với `gpt-6-luna`, bỏ dấu vân tay seed, không học từ tập kiểm thử.
- [x] Khôi phục nhãn LoL, đọc lại ô MASTER bằng RapidOCR, từ chối tự duyệt nếu thiếu bằng chứng chữ hoặc phải dựa vào tiêu đề để chọn template ([ADR-037](DECISIONS.md)).
- [ ] Đo sai số tự duyệt thực tế khi có template đạt ngưỡng, dùng ảnh chưa từng tham gia xây dựng seed. Kiểm tra các ngưỡng về ảnh nghiêng, nhiều nhãn, độ tin cậy và dấu thập phân.
- [x] Hồi quy không dùng LLM trên mọi mẫu confirmed/corrected; trượt thì không sửa template cũ (từ ADR-018: học template riêng)
- [ ] Phân tích lý do sai bằng Vision LLM + xử lý lại — **xử lý lại cùng ảnh đã xong** (`revision + 1`, ADR-016); còn: phân tích bằng Vision, webhook `extraction.reprocessed`, xử lý lại job khác cùng loại
- [ ] Metrics `template_correction_rate`, `unknown_screen_total`; cảnh báo drift
- [ ] Báo cáo lấy mẫu định kỳ cho người nội bộ xem (chốt cuối chống học sai nhất quán)

### Giai đoạn 3 — Độ tin cậy (tuần 5–6)
- [ ] OCR nguồn B (Vision LLM) dạng cascade, bật/tắt theo org
- [ ] Đủ các check ở [PIPELINE.md Bước 8](PIPELINE.md#bước-8--kiểm-chứng)
- [x] Học cách làm tròn theo template từ số người dùng sửa (`drop_fraction`, hồi quy chặt, seed dùng lớp đè trong DB, CLI `relearn-rounding`) ([ADR-020](DECISIONS.md), 2026-12-04)
- [ ] Chấm tin cậy v1 + chọn `field_accept` theo nhãn từ đường precision–coverage
  - [x] Luật đồng thuận OCR template + Vision (A/B/S), Vision đọc mọi dòng + bộ nhớ theo tên dòng, **chạy bóng** (`SPECSNAP_CONFIDENCE_SHADOW`), `shadow-report`, replay `--vision-cache` ([ADR-019](DECISIONS.md), 2026-12-04)
  - [x] Không chờ Vision đối chiếu khi số do OCR đọc: trả kết quả trước, ghi bổ sung sau ([ADR-041](DECISIONS.md), 2026-12-24)
  - [ ] Tích lũy bằng chứng chạy bóng tới cận trên tỉ lệ sai 95% ≤ 0,5% (~600 ca đồng thuận không sai), rồi ADR bật `accepted` thật + `audit_rate`
- [ ] `reject_reasons` hướng dẫn chụp lại
- [ ] (Tùy chọn) check lịch sử khi có `machine_id`

### Giai đoạn 4 — Vận hành (tuần 7)
- [x] UI kiểm thử/review nội bộ tại `/ui` (v1, [API.md §9](API.md))
- [ ] Artifacts còn lại (`screen`, `crop_*`) cho UI review
- [ ] Metrics Prometheus, dashboard, cảnh báo drift theo nhãn
- [ ] Rà soát bảo mật (SSRF `image_url`, upload, key)
- [x] [Tài liệu tích hợp cho backend khách hàng](TICH_HOP_API.md) với ví dụ cURL và bảng tra trường bắt buộc của từng POST.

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
