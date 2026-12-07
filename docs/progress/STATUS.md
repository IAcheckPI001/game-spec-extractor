# Trạng thái dự án

> Cập nhật lần cuối: 2026-12-07 bởi claude (đánh giá luồng thật 39 ảnh khách ngày 07/12)
> File này **ghi đè** — luôn phản ánh hiện tại. Lịch sử nằm trong [log/](log/).

## Giai đoạn hiện tại

**Giai đoạn 1 — Khung dịch vụ** (phần lớn xong): API + hàng chờ bền (SQLite) + worker + janitor + `/ui`; 152 test. Còn: webhook, `image_url`, pre-commit, kiểm chứng Docker.

**Giai đoạn 2/2b — đang làm**: pipeline v1 chạy thật (RapidOCR toàn ảnh, `row_anchor`/`positional`, nhận dạng loại màn hình, Vision LLM sau cổng, vòng học v1) nhưng **chưa cắt màn hình, chưa chấm tin cậy → luôn `needs_review`**. Hiện trạng từng bước: [PIPELINE.md §0](../PIPELINE.md#0-hiện-trạng-code-pipeline-v1-2026-12-04). Thiết kế theo [ADR-010](../DECISIONS.md) và [ADR-011](../DECISIONS.md).

## Đang làm

| Task | Agent / người | Bắt đầu | Ghi chú |
|---|---|---|---|
| — | — | — | — |

## Tiếp theo (theo thứ tự ưu tiên)

Với vòng học, ưu tiên kiểm chứng bộ nhớ tên dòng Vision ở các nhóm chưa có template OCR, sau đó thử đọc lại vùng số bằng OCR cục bộ. Phép thử theo trình tự ảnh gợi ý đúng 4/20 ca `unlocalized`. [Kết quả chi tiết](log/2026-12-07-codex-numeric-review-learning.md)

1. Hoàn tất Giai đoạn 1: kiểm chứng `docker compose up` trên máy có Docker; webhook có chữ ký + retry; pre-commit; (tùy) artifacts, `image_url` — [ROADMAP §3](../ROADMAP.md#giai-đoạn-1--khung-dịch-vụ-tuần-2)
2. ~~Lưu ảnh kiểm thử~~ — hiện có 24 ảnh trong 6 thư mục, 5 ảnh có đáp án `confirmed` (xem [datasets/README.md](../../datasets/README.md)). Xin khách xác nhận đáp án còn mở và cung cấp file gốc.
3. ~~Spike Giai đoạn 2b~~ — xong: định vị ngược khả thi (trừ keno: OCR không đọc được font điểm ảnh); nhận dạng loại bằng chữ+cấu trúc chưa đủ. Làm **Giai đoạn 2** (cắt/nắn màn hình, OCR, locator) trước, rồi spike lại nhận dạng loại — [ROADMAP 2b](../ROADMAP.md), [nhật ký](log/2026-12-03-claude-screen-type-learning-design.md)
4. Giai đoạn 2 (đang làm, lát cắt đầu xong): pipeline v1 chạy thật cho `lol`. `positional` + profile bảng đỏ/Meters/slot_audit xong. Còn: cắt/nắn màn hình + quality gate, `table_cell` + bộ đọc số keno, nhận dạng loại màn hình
   - Cờ thử nghiệm `SPECSNAP_STICKER_MASK` (off/shadow/on, mặc định off) tô đen tem QR — [ADR-014](../DECISIONS.md); chờ số liệu nhiều ảnh để xác nhận.
   - Luồng chỉ-có-ảnh sau cờ `SPECSNAP_MATCH_SELECT` (match chọn profile, lạ → Vision tổng quát) — [ADR-015](../DECISIONS.md); Vision keno đã chạy thật (8/12 trường đúng, 0 sai im lặng); cần ảnh ngoài mẫu để đo `match` thật.
   - Vòng học v1 xong (bước 2): định vị ngược + rule + hồi quy + đếm `learning → auto` — [ADR-016](../DECISIONS.md). Từ 2026-12-07, review chỉ bằng IN/OUT và bộ học tự đối chiếu ảnh khi số trùng ([ADR-022](../DECISIONS.md)). ADR-017 cung cấp khớp trọn nhãn và tự sinh `exclude_rows`; màn hình "RECORD > CURRENT DATA" học được và ảnh mới cùng loại tự trích đúng. Kiểm duyệt đợt test 102 ảnh xong ([nhật ký](log/2026-12-04-claude-test-run-100-audit.md)). ADR-018 xong ([nhật ký](log/2026-12-04-claude-template-store-replay.md)): nhiều dấu vân tay, `linked`, tách seed / xung đột, gộp gần trùng; replay 102 ảnh: đúng cả hai 41 → 46, template 29 → 20, sai im lặng 9 → 11. Đã chạy `consolidate-templates --apply` trên `data/specsnap.db` (chủ dự án cho phép): 12/29 template học gộp → còn 18 template học đang dùng (2 `auto`, 16 `learning`); bản sao trước khi gộp ở `data/backups/specsnap-before-consolidate-2026-12-04.db`. **Chờ chủ dự án**: xác nhận quy tắc làm tròn (đáp án bỏ phần lẻ ở cả loại không phải LoL — lệch ADR-007). Spike "Vision đọc trước, OCR kiểm chứng" xong ([nhật ký](log/2026-12-04-claude-vision-first-spike.md)): Vision đọc ra đáp án 90/102 ảnh; phát lại theo tên dòng đúng 36 (hiện tại 46) nhưng **28 ảnh đủ điều kiện tự duyệt, sai 0** → đo đồng thuận OCR template + Vision trên replay: **36/102 ảnh đạt, sai 0** (cả 8 ca template trả sai đều bị chặn) → **ADR-019 xong** ([nhật ký](log/2026-12-04-claude-confidence-shadow.md)): chấm tin cậy v1 chạy bóng (`SPECSNAP_CONFIDENCE_SHADOW=true` + cổng Vision mở), migration 0003 đã áp vào `data/specsnap.db`; replay code thật: đồng thuận 31/102, sai 0. Đã ghi nhận 49 ca chạy bóng được review trong DB dev ngày 2026-12-07. Tiếp tục đo trên ảnh mới theo ADR-019. **ADR-020 xong** ([nhật ký](log/2026-12-04-claude-rounding-learning.md)): sửa chỉ khác làm tròn → học `rounding` (seed qua lớp đè DB), `drop_fraction`, hồi quy chặt; đã chạy `relearn-rounding --apply` trên `data/specsnap.db` (chủ dự án cho phép; bản sao `data/backups/specsnap-before-relearn-rounding-2026-12-04.db`): 2 template học + seed `meters`, `slot_audit` → OUT `truncate`; `red_numeric` mâu thuẫn YAML (`none` vs người dùng bỏ phần lẻ), giữ nguyên. **Chờ chủ dự án**: xác nhận làm tròn của `red_numeric` (Q-010). Kiểm duyệt toàn bộ 139 job đã test ([nhật ký](log/2026-12-04-claude-test-db-audit.md)): lần đầu đúng cả hai 57/139, không cải thiện theo thời gian; 22/27 template học là `positional` dễ vỡ vì `row_anchor` lấy ô phải cùng của hàng (màn hình nhiều cột như Bill) → đề xuất `row_anchor` "số kế sau nhãn" (Bill thử: OUT 2 → 11/18). Đã sửa 2 review LoL MISC xác nhận OUT là số cent thô (chủ dự án chốt OUT = 3893 theo ADR-006): tắt `tpl_01M906EDY9…`, màn này về seed `lol` (bản sao `data/backups/specsnap-before-lol-fix-2026-12-04.db`). Tiếp theo (đo bằng `eval/replay.py`): P2 đơn vị/làm tròn ở màn hình lạ, rule tổng quát hơn `positional`, P3 OCR (cắt màn hình, engine thứ hai), chấm tin cậy.
   - Giao diện kiểm thử `/ui` xong (2026-12-03): upload, bảng IN/OUT sửa tại chỗ, zoom + khung ô, lọc, phân trang, Xác nhận/Chỉnh sửa — [API.md §9](../API.md), [nhật ký](log/2026-12-03-claude-test-ui.md). Chạy luồng thật cần `SPECSNAP_MATCH_SELECT=true`. Còn: `bbox` đang là pixel `[x0,y0,x1,y1]` trên ảnh gốc (lệch hợp đồng tỉ lệ trong API.md) — chốt khi làm cắt màn hình.
5. ~~Sửa điểm nghẽn worker~~ — xong 2026-12-04 ([nhật ký](log/2026-12-04-claude-sync-pipeline-docs.md)): hạn chót hợp tác, Vision đọc song song, cache template tự học. Còn mở: đo thông lượng OCR khi `worker_concurrency > 1` (khóa engine chung) trước khi quyết định tách engine/tiến trình
6. (Song song, phía khách) thu thập ảnh + đáp án cho `keno`, `lol`

## Bị chặn / chờ

| Việc | Chờ gì | Tham chiếu |
|---|---|---|
| Kích hoạt nhãn `keno` | Quy tắc phần thập phân | [Q-001](../OPEN_QUESTIONS.md) |
| Nguồn OCR B (Vision LLM) | Khách cho phép gửi ảnh ra ngoài | [Q-005](../OPEN_QUESTIONS.md) |
| Eval có ý nghĩa | Bộ ảnh + đáp án (≥ 30–50/nhãn) | ROADMAP Giai đoạn 0 |
| Chốt IN/OUT cho bảng Bill, bảng đỏ, Meters; làm tròn các loại mới | Khách xác nhận | [Q-010](../OPEN_QUESTIONS.md) |
| Vision LLM đề xuất ở màn hình lạ / phân tích lý do sai | Q-005 (cho phép gửi ảnh ra ngoài) | [Q-005](../OPEN_QUESTIONS.md), [ADR-010](../DECISIONS.md) |
| Giá trị `n`, `k`, `audit_rate`; template dùng chung org | Số liệu pilot / khách | [Q-009](../OPEN_QUESTIONS.md), [Q-008](../OPEN_QUESTIONS.md) |

## Số liệu eval mới nhất

Ngày 2026-12-07 chạy luồng thật trên 39 ảnh khách mới (`img/**`), trên DB eval tách riêng `data/eval-20261207/specsnap.db`. Mỗi ảnh được xác nhận/sửa trên `/ui` trước khi upload ảnh kế tiếp.
- Lần đầu đúng cả hai: 19/39. Sau khi học và xử lý lại: 23/39. Tự duyệt giả lập 4/39, sai 0.
- Template OCR đúng 14/19 ảnh; Vision tổng quát chỉ đúng 3/18.
- 18 ảnh rơi về Vision dù loại màn hình đã có template, do matcher mơ hồ hoặc dưới ngưỡng. Đây là nút thắt số 1.
- Trong 20 ca phải sửa, chỉ 4 ca học được (`linked`). 16 ca còn lại `ambiguous`/`unlocalized` nên sẽ lặp lỗi: firelink ×5, keno ×5, lol ×5, monster 5544.

[Chi tiết theo nhóm, đánh giá Vision và việc tiếp theo](log/2026-12-07-claude-real-flow-eval.md)

**Mức 0** đã cài ([ADR-024](../DECISIONS.md)): ảnh lạ dò các dòng Vision trong bộ nhớ dòng của mọi template, và `predict` gộp các dòng cùng giá trị sau quy đổi.
- Trên 18 ảnh rơi về Vision của đợt chạy: đúng cả hai 3/18 → 9/18, sai 0.
- Replay 192 ảnh: đúng cả hai 79 → 84, không trường nào xấu đi.
- Chưa chạy lại trên server thật; chưa commit.
- Tiếp theo: thẻ template trong prompt Vision (Mức 1–2), luật cặp ô cho firelink, bộ đọc số keno.

Kiểm duyệt nhóm Accounting đến 10:12:32 ngày 07/12. Cả 6 lượt trên 4 tệp đều chưa trả đúng cặp ở lần đầu. Trên photo_5461, hai trường có cờ `structure_mismatch` nhưng trả 0. Thử nghiệm giữ nhiều vị trí đồng thuận, học từ các ảnh trước trong ngày, gợi ý đúng 3/3 tệp mới tiếp theo. [Chi tiết và giới hạn](log/2026-12-07-codex-accounting-review-audit.md)

Replay A1 → 121 ảnh B → A2 → A3 trên dòng OCR mô phỏng. Trước thay đổi, A2 vẫn mơ hồ, A3 trống. Sau thay đổi, A2 học được và A3 trả đúng IN 357, OUT 82 trước review. DB dev đã lên migration 0004. [Nhật ký](log/2026-12-07-codex-interleaved-screen-history.md)

Review trên `/ui` chỉ cần xác nhận IN/OUT một lần. Khi trùng số, bộ học có thể phân biệt ô bằng đáp án của các ảnh khác cùng bố cục. Replay chỉ dùng hai số đúng cả cặp 59/153 trước và sau. Ưu tiên tiếp theo cho ca OCR hụt là đo bộ nhớ tên dòng Vision tạm thời theo nhóm ảnh chưa có template. [ADR-022 và phép thử](log/2026-12-07-codex-numeric-review-learning.md)

Ngày 2026-12-07, [ADR-021 và replay trước/sau](log/2026-12-07-codex-shared-label-replay.md) cho OUT đúng lần đầu trên Bill 7/22 → 10/22 (tính mỗi SHA-256 lần đầu là 6/21 → 9/21). Trên 153 job, OUT đúng 72 → 77. Ảnh Bill mới trả 4612/4403 bằng OCR cục bộ. Tiếp theo, phân tích riêng 9 OUT còn sai và 3 OUT còn trống trên replay Bill, rồi kiểm tra bằng ảnh từ máy khác.

Kiểm tra trực tiếp DB dev ngày 2026-12-07 ghi nhận 49 job có kết quả chạy bóng đã review. Có 10 ca đồng thuận, sai 1 do phần lẻ của Meters, và 3 ca đủ điều kiện tự duyệt giả lập, sai 0. Trên ảnh Bill vừa kiểm tra, OCR đọc được cả hai số. Hai template đứng đầu đã học cùng cặp nhãn Vision nhưng dùng hai vị trí OUT khác nhau. Bước tiếp theo là thử định vị theo nhãn trên ảnh Bill ngoài mẫu. [Phép thử và đối chiếu 13 job Bill](log/2026-12-07-codex-bill-vision-learning.md)

Ngày 2026-12-07, chạy lại luồng chỉ gửi ảnh với Vision tắt. Matcher nhận đúng loại trên 24/24 ảnh có mặt trong kho seed. Replay 102 ảnh đã review cho kết quả lần đầu đúng IN 65/102, OUT 51/102, cả hai 46/102. Có 31 ảnh đồng thuận OCR–Vision, trong đó 9 ảnh đủ điều kiện tự duyệt chạy bóng, sai quan sát được 0. Bước đo tiếp theo là kiểm tra cách chọn số kế sau nhãn trên ảnh Bill từ máy hoặc phiên chụp khác. [Phương pháp và giới hạn](log/2026-12-07-codex-image-extraction-assessment.md)

| Nhãn | Ngày | accepted_precision | coverage | field_accuracy | Ghi chú |
|---|---|---|---|---|---|
| lol | 2026-12-03 | n/a (v1 chưa tự `accepted`) | 0 | 4/4 (2 ảnh) | `eval/run.py`; chưa cắt màn hình, mẫu quá nhỏ |
| red_table, red_numeric, meters, slot_audit | 2026-12-03 | n/a | 0 | 10/10 giá trị có đáp án (6 ảnh) | profile chọn theo ground truth (oracle); 2 giá trị chờ quy tắc làm tròn; đáp án phần lớn chỉ "đề xuất" |
