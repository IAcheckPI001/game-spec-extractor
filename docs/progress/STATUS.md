# Trạng thái dự án

> Cập nhật lần cuối: 2026-12-27 bởi claude · Đọc ảnh bằng model kèm thẻ màn hình (ADR-045), [nhật ký](log/2026-12-27-claude-screen-cards.md).
> File này **ghi đè** — luôn phản ánh hiện tại. Lịch sử nằm trong [log/](log/).

## Giai đoạn hiện tại

[Đối chứng 13 ảnh sau khi sửa LoL và Keno](log/2026-12-14-codex-lol-keno-ocr.md) so với [lần đầu](log/2026-12-14-codex-real-image-eval.md). Trên cùng 5 ảnh đã xác nhận, số cặp OCR đúng tăng từ 3 lên 5. Cả hai lần đều cần review 13/13 ảnh. Cổng `auto` mô phỏng giữ nguyên 4 ảnh qua, đúng 3 cặp xác nhận và 1 cặp suy ra. `gpt-6-luna` giảm từ 21 xuống 13 lượt, 245.668 xuống 154.450 token. Không tạo mẫu học mới.

Swagger trên máy dev đã mô tả response của 15 thao tác, gồm mã HTTP, JSON và ảnh gốc. [Kiểm chứng](log/2026-12-08-codex-swagger-response-contracts.md)

[Bảng tra payload POST](../TICH_HOP_API.md#tra-nhanh-payload-của-các-api-post) và thay đổi OpenAPI đã được kiểm tra local. [Nhật ký](log/2026-12-08-codex-post-payload-fields.md)

[Ví dụ request/response tại commit 2573d45](../reports/api-examples-2573d45.json) bao phủ 12 thao tác nghiệp vụ và `/healthz`.

[Báo cáo HTML](../reports/kien-truc-luong-trich-xuat.html) gồm ba sơ đồ, thuyết minh và số đo kiểm thử. [PDF ba sơ đồ](../reports/so-do-kien-truc-specsnap.pdf) dùng để trình chiếu.

**Giai đoạn 1 — Khung dịch vụ** (phần lớn xong): API + hàng chờ bền (SQLite) + worker + janitor + `/ui`; 152 test. Còn: `image_url`, pre-commit, kiểm chứng Docker.

**Giai đoạn 2/2b — đang làm**. [Đã sửa các lỗi tự duyệt](log/2026-12-14-codex-ocr-streak-fixes.md) theo ADR-036. Chuỗi 10/10 và học lại 3/3 dựa trên OCR lần đầu và SHA mới. 263 test đạt. 19 job ảnh tổng hợp, 15 lượt Vision qua tài khoản và 2 lượt tự duyệt chỉ OCR. [Chi tiết usage](../reports/2026-12-14-ocr-vision-usage.json). DB dev đã lên 0007, 31 template hoạt động bắt đầu từ 0/10.

[Chạy thật uvicorn + worker trên bản sao DB 0007](log/2026-12-14-claude-live-run-check.md): 273 test đạt, 7/7 job hoàn tất, 4 ảnh có quy tắc OCR trích đúng, ảnh mờ bị loại. Mọi template đang `learning` 0/10 nên chưa tự duyệt được. Đường Vision Anthropic thật chưa chạy thử. Toàn bộ thay đổi hôm nay chưa commit.

[Vision chọn được nhà cung cấp](log/2026-12-14-claude-openai-vision-provider.md) theo ADR-038: `SPECSNAP_VISION_PROVIDER=anthropic|openai`, chỉ dùng API key. 277 test đạt; chưa gọi API thật của nhà cung cấp nào.

[Chặn bộ nhớ dòng chéo](log/2026-12-14-claude-row-memory-gate.md) theo ADR-039: phát lại 33 job Vision tổng quát, trường đúng 34 → 36/66. Ảnh Keno chụp nguyên khung vẫn chưa được nhận dạng, đi Vision tổng quát và hay sai; tạm thời gửi `label=keno`.

[Nhận dạng màn hình khi OCR đọc kém](log/2026-12-14-claude-screen-hints.md) theo ADR-040: 12 ảnh Keno từng rơi về Vision tổng quát nay vào `seed:keno`. Chưa đo IN/OUT thật trên đường này (cần Vision).

[Trả kết quả sớm](log/2026-12-24-claude-deferred-vision-rows.md) theo ADR-041: số do OCR đọc thì job `completed` không chờ Vision đối chiếu; bản đối chiếu ghi bổ sung sau. 291 test đạt, chưa đo độ trễ của luồng này với Vision thật. Server đang chạy (nếu có) cần khởi động lại để nạp code.

Thêm `SPECSNAP_VISION_EFFORT` mặc định `low` (ADR-042): Haiku 5.5 đọc mọi dòng p50 4,9 s → 2,9 s trên 20 ảnh, độ đúng không đổi. 300 test đạt. Chưa đo với Sonnet và lần đọc riêng IN/OUT.

[Luồng model + thẻ màn hình](log/2026-12-27-claude-screen-cards.md) theo ADR-045: đã viết, tắt mặc định, 326 test đạt, không che tem gửi model (ADR-047), có trường `retake` báo chụp lại (ADR-046), chạy thật 8 ảnh đúng cả 8, đã commit và đẩy nhánh deploy và triển khai lên server ngày 2026-12-27 (luồng thẻ bật, 11 thẻ đã nạp, đọc thử 1 ảnh demo trên server đúng, 1,2 s; từ 2026-12-28 ảnh không nhãn không tự duyệt, ADR-048). DB trên máy dev đã lên 0008 với 11 thẻ thử. Máy khác trước khi bật: `alembic upgrade head`, `SPECSNAP_CARD_READER=true`, `SPECSNAP_ALLOW_EXTERNAL_LLM=true`. Còn lại: OCR đối chiếu và tự duyệt, đo trên màn hình khách mới.

[Đánh giá 160 ảnh mẫu mới và khử nghiêng](log/2026-12-27-claude-sample-photo-review.md): đúng cả hai trên DB dev 164 → 171 (ADR-044), 309 test đạt, chưa commit. Còn lại: template vị trí của Master Accounting ra `0` và lấy số tem máy làm IN; 69/160 ảnh vẫn chờ Vision.

[Gỡ ca matcher mơ hồ bằng chữ nhãn](log/2026-12-26-claude-anchored-rival.md) theo ADR-043: phát lại 222 ảnh, đúng cả hai 113 → 119, trường sai không cờ giữ 3. 306 test đạt, chưa commit, chưa chạy trên server thật.

## Đang làm

| Task | Agent / người | Bắt đầu | Ghi chú |
|---|---|---|---|
| Hiển thị usage và từng lần gọi Vision trong /ui | codex | 2026-12-07 | API đọc theo quyền sở hữu job, giao diện và kiểm thử. |

## Tiếp theo (theo thứ tự ưu tiên)

[Khảo sát giải pháp OCR/Vision 26/12](log/2026-12-26-claude-ocr-options-survey.md): 86/118 ảnh sai lần đầu là do chọn nhầm ô dù OCR đã đọc đủ hai số (phần lớn ảnh có trước các bản sửa tháng 12). Trên 39 ảnh `img/`, PP-OCRv6 tiny nhanh hơn khoảng 4,5 lần nhưng đọc đủ hai số 30/39, bản đang dùng 33/39. Kết hợp tiny với PP-OCRv4 đọc lại trên 222 ảnh: đúng 113 → 114–120, ảnh sai không cờ 3 → 6, tổng thời gian OCR giảm 9–25%, nên không áp dụng. Chưa đổi code. Phát lại cho thấy 89/222 ảnh không khớp template nào, chỉ đúng 14. Đã xử lý một phần ở ADR-043. Tiếp theo: giảm lỗi `structure_mismatch` ở nhóm template theo vị trí, và thử PP-OCRv4 qua OpenVINO để tăng tốc.

**Ưu tiên đo trên ảnh chưa từng dùng tạo seed sau khi có template đạt 10/10**. Bổ sung ảnh LoL có nhãn hỏng hoặc nhiều dòng gần giống, ảnh Keno bị cắt, nghiêng, mất hàng hay khác phông và đáp án OUT độc lập cho hai ảnh Slot Audit. Đợt 13 ảnh hiện tại là kiểm thử hồi quy.

Hiệu chỉnh ngưỡng chói, mờ, góc chữ và độ tin cậy OCR trên ảnh có đáp án. Chưa có bộ dò tứ giác màn hình. Khi nâng môi trường khác, sao lưu và chạy Alembic tới `head`. [Kiểm duyệt ban đầu](log/2026-12-14-codex-template-gate-audit.md).

Webhook GoScan đã qua nghiệm thu phía SpecSnap trên máy dev. Chờ xác nhận endpoint, org và kiểm tra tích hợp trước khi bật gửi thật. [Báo cáo](log/2026-12-10-codex-goscan-webhook-outbox.md)

Hai API cấu hình vòng học đã qua kiểm thử local và chờ phát hành lên goscan. Khi cập nhật, kiểm tra OpenAPI và cấp quyền cấu hình template cho quản trị viên hệ thống qua CLI. [Nhật ký](log/2026-12-08-codex-learning-settings-api.md) · [Tài liệu gửi khách hàng](../TICH_HOP_API.md)

Đã xử lý [lỗi đếm lặp 5/5](log/2026-12-08-codex-confirmation-threshold.md) bằng kiểm SHA trên kho mẫu và khóa ghi khi review. Bản sao trước migration nằm tại `data/backups/specsnap-before-0007-20261214.db`.

**Kiểm duyệt vòng học (replay hai lượt).** Lượt 2 đưa lại chính các ảnh đã có đáp án, sau khi đã học hết.
- DB eval: chỉ 120/192 ảnh đúng ở lượt 2. DB dev: 137/218.
- Nguyên nhân lớn nhất (45/72 ca eval): cùng một đại lượng được in ở 2 ô có nhãn hoặc khác đơn vị, nên review luôn `ambiguous` và không học gì. Cả vân tay lẫn bộ nhớ Vision cũng bị chặn theo.
- `screen_group_key` không trùng ở 0/98 cặp ảnh cùng máy, nên ADR-022 gần như không chạy.
- **Luật đa ô đã cài, chưa commit** ([ADR-029](../DECISIONS.md)). Replay hai lượt:
  - eval: lượt 1 94 → 108, lượt 2 120 → 155, sai không cờ ở lượt 2 10 → 1, `ambiguous` 50 → 5;
  - dev: lượt 1 111 → 126, lượt 2 137 → 171, sai không cờ ở lượt 2 8 → 1, `ambiguous` 54 → 7;
  - template học 14 → 31 ở cả hai DB, nên cần gộp template.
  - Chưa chạy trên server thật. Server đang chạy cần khởi động lại mới nạp code mới.
- **Template chỉ-Vision đã cài, chưa commit** ([ADR-030](../DECISIONS.md)). Replay không đổi kết quả ảnh nào: dữ liệu cũ phần lớn thiếu bản đọc mọi dòng của Vision, còn keno đi qua `seed:keno`. Cần đo trên ảnh mới qua server thật.
- **Bộ nhớ vị trí trong cột cho keno đã cài, chưa commit** ([ADR-031](../DECISIONS.md)).
  - Mô phỏng theo thời gian trên 10 job `seed:keno` ở DB dev: 4 job trống (3 ảnh) được điền 8/8 trường đúng, sai 0.
  - Replay hai lượt (2026-12-08, replay giờ mô phỏng nhánh Vision của template): dev 257 ảnh, lượt 1 157 → 161, lượt 2 205 → 209; chỉ 4 job keno đổi, sai im lặng không đổi; eval 192 ảnh không đổi (không có job `seed:keno`).
  - Chỉ cột có tên; kết quả luôn `needs_review`.
  - Sau ADR-037, nếu OCR đọc được cả hai ô, pha học gọi một lượt Vision đối chiếu. Nếu OCR thất bại khi học, nhánh dự phòng gọi ba lượt.
  - Chưa kiểm góc chụp; rủi ro còn lại là ảnh cắt mất dòng đầu cột. Cần thử trên server thật với ảnh keno mới.
- **Dọn kho template đã cài và áp lên DB dev** ([ADR-033](../DECISIONS.md), 2026-12-08, chưa commit):
  - 211 ảnh đã review: đúng 148 → 156, sai 12 → 8, Vision 51 → 47.
  - Template học hoạt động 39 → 25.
  - Sao lưu: `data/backups/specsnap-before-consolidate-20261208-164351.db`.
- Tiếp theo theo thứ tự:
  1. Chạy server thật với ảnh keno mới (chụp nghiêng, cắt mép, máy keno khác) để kiểm ADR-029..031.
  2. Học âm + học đơn vị (8 ảnh sai còn lại: họ Meters đọc theo cent, tycoon).
  3. Matcher láng giềng gần.
  4. Hồi quy chéo.

[Chi tiết](log/2026-12-07-claude-learning-loop-audit.md)

Với vòng học, ưu tiên kiểm chứng bộ nhớ tên dòng Vision ở các nhóm chưa có template OCR, sau đó thử đọc lại vùng số bằng OCR cục bộ. Phép thử theo trình tự ảnh gợi ý đúng 4/20 ca `unlocalized`. [Kết quả chi tiết](log/2026-12-07-codex-numeric-review-learning.md)

1. Hoàn tất Giai đoạn 1: kiểm chứng `docker compose up` trên máy có Docker; kiểm tra đầu nhận GoScan; pre-commit; (tùy) artifacts, `image_url` — [ROADMAP §3](../ROADMAP.md#giai-đoạn-1--khung-dịch-vụ-tuần-2)
   - Khi kiểm chứng Docker, build image có extra `ocr` rồi đối chiếu IN/OUT trên một ảnh có đáp án. [Hướng dẫn chuẩn bị server](log/2026-12-08-codex-docker-deployment-advice.md)
2. ~~Lưu ảnh kiểm thử~~ — hiện có 24 ảnh trong 6 thư mục, 5 ảnh có đáp án `confirmed` (xem [datasets/README.md](../../datasets/README.md)). Xin khách xác nhận đáp án còn mở và cung cấp file gốc.
3. ~~Spike Giai đoạn 2b~~ — xong: định vị ngược khả thi (trừ keno: OCR không đọc được font điểm ảnh); nhận dạng loại bằng chữ+cấu trúc chưa đủ. Làm **Giai đoạn 2** (cắt/nắn màn hình, OCR, locator) trước, rồi spike lại nhận dạng loại — [ROADMAP 2b](../ROADMAP.md), [nhật ký](log/2026-12-03-claude-screen-type-learning-design.md)
4. Giai đoạn 2 đã có `row_anchor`, `positional`, `pixel_column` và cổng chất lượng. Tiếp tục cắt và nắn màn hình tự động, đánh giá nhận dạng loại và chất lượng trên ảnh mới.
   - Cờ thử nghiệm `SPECSNAP_STICKER_MASK` (off/shadow/on, mặc định off) tô đen tem QR — [ADR-014](../DECISIONS.md); chờ số liệu nhiều ảnh để xác nhận.
   - Luồng chỉ-có-ảnh sau cờ `SPECSNAP_MATCH_SELECT` (match chọn profile, lạ → Vision tổng quát) — [ADR-015](../DECISIONS.md); Vision keno đã chạy thật (8/12 trường đúng, 0 sai im lặng); cần ảnh ngoài mẫu để đo `match` thật.
   - Vòng học v1 xong (bước 2): định vị ngược + rule + hồi quy + đếm `learning → auto` — [ADR-016](../DECISIONS.md). Từ 2026-12-07, review chỉ bằng IN/OUT và bộ học tự đối chiếu ảnh khi số trùng ([ADR-022](../DECISIONS.md)). ADR-017 cung cấp khớp trọn nhãn và tự sinh `exclude_rows`; màn hình "RECORD > CURRENT DATA" học được và ảnh mới cùng loại tự trích đúng. Kiểm duyệt đợt test 102 ảnh xong ([nhật ký](log/2026-12-04-claude-test-run-100-audit.md)). ADR-018 xong ([nhật ký](log/2026-12-04-claude-template-store-replay.md)): nhiều dấu vân tay, `linked`, tách seed / xung đột, gộp gần trùng; replay 102 ảnh: đúng cả hai 41 → 46, template 29 → 20, sai im lặng 9 → 11. Đã chạy `consolidate-templates --apply` trên `data/specsnap.db` (chủ dự án cho phép): 12/29 template học gộp → còn 18 template học đang dùng (2 `auto`, 16 `learning`); bản sao trước khi gộp ở `data/backups/specsnap-before-consolidate-2026-12-04.db`. **Chờ chủ dự án**: xác nhận quy tắc làm tròn (đáp án bỏ phần lẻ ở cả loại không phải LoL — lệch ADR-007). Spike "Vision đọc trước, OCR kiểm chứng" xong ([nhật ký](log/2026-12-04-claude-vision-first-spike.md)): Vision đọc ra đáp án 90/102 ảnh; phát lại theo tên dòng đúng 36 (hiện tại 46) nhưng **28 ảnh đủ điều kiện tự duyệt, sai 0** → đo đồng thuận OCR template + Vision trên replay: **36/102 ảnh đạt, sai 0** (cả 8 ca template trả sai đều bị chặn) → **ADR-019 xong** ([nhật ký](log/2026-12-04-claude-confidence-shadow.md)): chấm tin cậy v1 chạy bóng (`SPECSNAP_CONFIDENCE_SHADOW=true` + cổng Vision mở), migration 0003 đã áp vào `data/specsnap.db`; replay code thật: đồng thuận 31/102, sai 0. Đã ghi nhận 49 ca chạy bóng được review trong DB dev ngày 2026-12-07. Tiếp tục đo trên ảnh mới theo ADR-019. **ADR-020 xong** ([nhật ký](log/2026-12-04-claude-rounding-learning.md)): sửa chỉ khác làm tròn → học `rounding` (seed qua lớp đè DB), `drop_fraction`, hồi quy chặt; đã chạy `relearn-rounding --apply` trên `data/specsnap.db` (chủ dự án cho phép; bản sao `data/backups/specsnap-before-relearn-rounding-2026-12-04.db`): 2 template học + seed `meters`, `slot_audit` → OUT `truncate`; `red_numeric` mâu thuẫn YAML (`none` vs người dùng bỏ phần lẻ), giữ nguyên. **Chờ chủ dự án**: xác nhận làm tròn của `red_numeric` (Q-010). Kiểm duyệt toàn bộ 139 job đã test ([nhật ký](log/2026-12-04-claude-test-db-audit.md)): lần đầu đúng cả hai 57/139, không cải thiện theo thời gian; 22/27 template học là `positional` dễ vỡ vì `row_anchor` lấy ô phải cùng của hàng (màn hình nhiều cột như Bill) → đề xuất `row_anchor` "số kế sau nhãn" (Bill thử: OUT 2 → 11/18). Đã sửa 2 review LoL MISC xác nhận OUT là số cent thô (chủ dự án chốt OUT = 3893 theo ADR-006): tắt `tpl_01M906EDY9…`, màn này về seed `lol` (bản sao `data/backups/specsnap-before-lol-fix-2026-12-04.db`). Tiếp theo (đo bằng `eval/replay.py`): P2 đơn vị/làm tròn ở màn hình lạ, rule tổng quát hơn `positional`, P3 OCR (cắt màn hình, engine thứ hai), chấm tin cậy.
   - Giao diện kiểm thử `/ui` xong (2026-12-03): upload, bảng IN/OUT sửa tại chỗ, zoom + khung ô, lọc, phân trang, Xác nhận/Chỉnh sửa — [API.md §9](../API.md), [nhật ký](log/2026-12-03-claude-test-ui.md). Chạy luồng thật cần `SPECSNAP_MATCH_SELECT=true`. Còn: `bbox` đang là pixel `[x0,y0,x1,y1]` trên ảnh gốc (lệch hợp đồng tỉ lệ trong API.md) — chốt khi làm cắt màn hình.
5. ~~Sửa điểm nghẽn worker~~ — xong 2026-12-04 ([nhật ký](log/2026-12-04-claude-sync-pipeline-docs.md)): hạn chót hợp tác, Vision đọc song song, cache template tự học. Còn mở: đo thông lượng OCR khi `worker_concurrency > 1` (khóa engine chung) trước khi quyết định tách engine/tiến trình
6. (Song song, phía khách) thu thập ảnh + đáp án cho `keno`, `lol`

## Bị chặn / chờ

| Việc | Chờ gì | Tham chiếu |
|---|---|---|
| Đánh giá tự duyệt trên ảnh mới | 24 ảnh trong datasets từng dùng tạo seed. 13 vùng đã lọc được dùng để sửa và kiểm thử. Cần ảnh mới hoàn toàn và template đủ điều kiện tự duyệt để đo tỷ lệ sai thực tế. | [So sánh 14/12](log/2026-12-14-codex-lol-keno-ocr.md) |
| Kích hoạt ghi token trên dịch vụ dev đang chạy | DB dev đã lên 0005. Theo lựa chọn của người dùng, Uvicorn tiếp tục chạy bản đã nạp và sẽ dùng mã mới ở lần khởi động kế tiếp. | [Kiểm thử và bàn giao](log/2026-12-07-codex-vision-usage-metering.md) |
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
- Đã commit (7539e84). Upload lại 18 ảnh Vision trên server eval: đúng cả hai 9/18, không trường nào sai.

**Luật cặp ô** đã cài, chưa commit ([ADR-025](../DECISIONS.md)). Khi hai ô không nhãn cùng số, bộ học ghép chúng thành cặp. Positional có thêm `column: main` và nhận `$0.00` bị OCR đọc lệch. Khi matcher mơ hồ, các template đối thủ đồng thuận thì dùng được kết quả.
- Replay DB eval 192 ảnh:
  - đúng cả hai 84 → 88;
  - sai không cờ 7 → 6;
  - `ambiguous` 66 → 52.
- Replay DB dev 163 ảnh: đúng cả hai 62 → 69.
- Nhóm firelink:
  - eval 4/11 → 6/11, dev 3/12 → 8/12;
  - không còn review firelink nào `ambiguous`.
- Còn tồn tại:
  - Số template học tăng (eval 12 → 18).
  - 3 ảnh firelink trước khớp seed `slot_audit`, nay rơi về Vision vì matcher mơ hồ.
**Spike Vision nhận dạng màn hình** (88 ảnh):
- Vision không nhận ra tên game: 84/88 ảnh không có tên. Hãng chỉ đọc được khi in trên màn hình (keno: Leisure Time Tech).
- Đặc trưng mô tả màn hình (tiêu đề/menu, nhãn dòng, bố cục, màu) giúp đoán nhóm game theo thứ tự upload:
  - dấu vân tay OCR: 23/28;
  - Vision: 27/28;
  - OCR + Vision: 28/28.
- Đưa đặc trưng Vision vào chọn template khi matcher bỏ cuộc (cờ thử trong replay, 192 ảnh):
  - đúng cả hai 88 → 92 ở ngưỡng tốt nhất; ngưỡng 0.7 lại tụt còn 85;
  - không có sai im lặng mới.
- Nút thắt là template trích sai sau khi đã nhận đúng loại màn hình: trong 65 ảnh vẫn rơi về Vision, chỉ 3 ảnh có sẵn template trích đúng. Chưa đưa vào pipeline. [Chi tiết](log/2026-12-07-claude-real-flow-eval.md)

**Nới chữ ký cấu trúc** đã cài, chưa commit ([ADR-026](../DECISIONS.md)). Positional tự học định vị theo hạng trong cùng kiểu ô; chữ ký chịu ±1 ô 0/% và thêm/bớt ô 0/% ở hai đầu, ô tiền giữ đúng số lượng.
- Replay DB eval: đúng cả hai 88 → 89, sai không cờ 6 → 6, trường học có `structure_mismatch` 46 → 42, trường học đúng và sạch 30 → 35.
- Replay DB dev: đúng cả hai 69 → 70, sai không cờ 4 → 4.
- `structure_mismatch` còn lại: mất ô tiền đầu cột (ảnh cắt) và M/N lẫn nhau, cố ý vẫn gắn cờ.

**Tiêu đề seed cứu matcher** đã cài, chưa commit ([ADR-027](../DECISIONS.md)). Màn TERMINAL AUDIT (keno) trước rơi về Vision tổng quát, review luôn `unlocalized` ("OCR chưa đủ bằng chứng") và lặp lỗi. Nay nhận `seed:keno` nhờ tiêu đề; lần sửa đầu học cách làm tròn OUT.
- Pipeline thật trên photo_5549/5550/5551: cả ba nhận `seed:keno`, IN đúng, OUT đúng chữ số (còn phần lẻ tới khi học làm tròn).
- Replay: eval 89 → 94, dev (207 ảnh) 103 → 109, sai không cờ không đổi. Replay không mô phỏng seed chỉ có Vision.

- Tiếp theo:
  - làm template trích đúng: gộp template trùng màn hình, OCR lại vùng số;
  - thẻ template trong prompt Vision (Mức 1–2);
  - kiểm tra bộ đọc số Keno ADR-037 trên thiết bị khác.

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

[Kiểm duyệt webhook trước commit](log/2026-12-10-codex-deploy-commit-review.md) đã hoàn tất trên nhánh deploy.
