# Kế hoạch triển khai và nghiệm thu webhook SpecSnap → GoScan

**Bản 0.2 · Cập nhật lần cuối 10/12/2026 · Chờ GoScan kiểm duyệt kế hoạch.**

SpecSnap sẽ chủ động báo cho GoScan khi một yêu cầu đọc ảnh đã xử lý xong hoặc thất bại hẳn. Đề nghị GoScan xem xét phạm vi dữ liệu, hợp đồng giao nhận và tiêu chí nghiệm thu dưới đây, rồi ghi ý kiến ở mục 5.

Mốc đối chiếu là nhánh `deploy`, commit `393a3fa`. Tại mốc này SpecSnap đã có upload, tra cứu và review IN/OUT. API nhận và lưu trường `webhook_url`; callback và migration `0006` đã được bổ sung trong working tree sau mốc này. Bản 0.2 ghi kết quả kiểm thử local. Việc xác nhận tài liệu này chỉ chốt phạm vi triển khai. Nghiệm thu kỹ thuật và quyết định bật gửi thật là hai mốc sau.

## 1. Các cập nhật so với kế hoạch gốc

| Nội dung | Phạm vi đưa ra kiểm duyệt |
|---|---|
| Job được phép gửi | Kế hoạch gốc lọc theo khóa `live`. Phạm vi đã thống nhất phía SpecSnap bổ sung điều kiện **job thuộc đúng tổ chức GoScan**. Kiểm tra cả hai điều kiện trước khi ghi thông báo vào SQLite. Dùng tổ chức và khóa đã xác thực của job để quyết định quyền gửi. |
| Điều kiện bật | URL trống thì tắt cả ghi và gửi webhook. Khi có URL, kế hoạch gốc yêu cầu secret ít nhất 32 ký tự. Bản triển khai local yêu cầu cấu hình rõ `org_id` GoScan được phép nhận; thiếu hoặc không xác định được tổ chức này thì báo lỗi cấu hình trước khi gửi thật. |
| Phạm vi nghiệm thu | **Đợt 1 nghiệm thu SpecSnap** bằng đầu nhận giả lập, chạy trên dữ liệu kiểm thử với khóa loại `live`. **Đợt 2 bàn giao tích hợp** để GoScan kiểm tra endpoint, ghép upload, chống xử lý trùng và hiển thị review. |
| Môi trường triển khai | Tệp gốc hướng dẫn dùng venv và `.env` ở gốc dự án. Lần triển khai goscan được ghi nhận sử dụng Docker Compose. Trước khi phát hành, người vận hành xác minh dịch vụ thực tế, đường dẫn SQLite, volume, cấu hình và gói OCR/Vision đang dùng, rồi chọn hướng dẫn tương ứng. |

## 2. Hợp đồng API hai bên cần thống nhất

| Bước | Bên thực hiện và dữ liệu |
|---|---|
| Gửi ảnh | GoScan gọi `POST /v1/extractions` với API key, multipart `file`, một `Idempotency-Key` riêng cho mỗi upload và `metadata={"goscan_upload_id":"gs-demo-001"}`. Khi gửi lại cùng upload, dùng lại cùng khóa và metadata. Lưu cặp `goscan_upload_id` và `id` của SpecSnap. Phản hồi bất đồng bộ là `202`; khi chờ kịp kết quả hoặc gửi lại cùng khóa có thể nhận `200`. |
| Báo kết quả | SpecSnap gửi `POST` đến URL cố định cấu hình phía server. Trường `webhook_url` trong upload vẫn được chấp nhận để tương thích và không quyết định đích gửi. JSON gồm `event` và `data`; `data` có cấu trúc của `GET /v1/extractions/{id}` tại thời điểm gửi. `data.id` là mã job, `data.metadata.goscan_upload_id` là mã đối chiếu. Lần giao lại có thể mang trạng thái mới hơn nếu đã có review. |
| Xử lý nghiệp vụ | Với `extraction.completed`, GoScan đọc `data.decision` và `data.screen.confirmation_required`. Nếu cần review, hiển thị `data.fields.in.value` và `data.fields.out.value`; `data.result` có thể là `null`. Dùng phản hồi của `POST /v1/extractions/{id}/review` để cập nhật kết quả cuối. Với `extraction.failed`, đọc `data.error.code` và `data.error.message`. Hai sự kiện trên là toàn bộ phạm vi đợt này. |
| Xác minh và phản hồi | GoScan kiểm tra `SpecSnap-Event` và `SpecSnap-Signature: t=<unix>,v1=<hex>`. Tính HMAC-SHA256 bằng secret dùng chung trên byte của timestamp, dấu chấm và **body gốc trước khi parse JSON**. So sánh chữ ký theo thời gian hằng và từ chối timestamp lệch quá 300 giây. Khi đã ghi nhận bền vững theo cặp `(data.id, event)`, trả `2xx` trong 10 giây, kể cả khi nhận lại cùng sự kiện. Việc người dùng xác nhận IN/OUT diễn ra riêng. |
| Thử lại và đối soát | SpecSnap gửi một lần ngay khi thông báo sẵn sàng, rồi tối đa năm lần nữa sau các khoảng 10 giây, 1 phút, 5 phút, 30 phút và 2 giờ. Mỗi lần giới hạn tổng 10 giây. Timeout, lỗi mạng hoặc HTTP ngoài `2xx` đều dẫn đến thử lại; không theo redirect. Hết lượt thì ghi `exhausted`, log ERROR và cho vận hành tra bằng CLI `webhooks`. GoScan dùng `GET /v1/extractions/{id}` khi chờ quá lâu hoặc dùng khóa `test`. |

**Điểm cần đồng bộ ở đầu nhận:** tài liệu SpecSnap đề xuất HTTP `401` cho chữ ký sai; ghi chú đối chiếu phía GoScan trong kế hoạch gốc nêu `400`. Cả hai đều kích hoạt thử lại. Đề nghị GoScan xác nhận mã sẽ dùng để hai bên ghi log và tài liệu nhất quán.

## 3. Tiến độ theo sáu tệp nguồn

Các tệp thuộc bộ kế hoạch `261209-0255-specsnap-webhook-outbox`. Trạng thái dưới đây phản ánh bằng chứng hiện có. Khi hoàn thành từng giai đoạn, bổ sung commit hoặc báo cáo kiểm thử vào cột cuối.

| Nguồn | Đầu việc và điều kiện hoàn thành | Tiến độ / bằng chứng |
|---|---|---|
| `plan.md` | Chốt sự kiện, phạm vi tổ chức, trách nhiệm hai bên và ranh giới nghiệm thu. | Đã đối chiếu với repo; bản 0.2 chờ GoScan phản hồi. |
| `phase-01-outbox-schema-migration.md` | Thêm bảng `webhook_deliveries` bằng migration `0006`, ràng buộc duy nhất `(job_id, event)`, lịch gửi và trạng thái `pending / delivered / exhausted`. Kiểm tra nâng cấp, hạ về `0005` và nâng lại trên bản sao DB. Job cũ, review và template được đối chiếu trước/sau. | Đã kiểm tra 0005 → 0006 → 0005 → 0006 trên SQLite bản sao. |
| `phase-02-enqueue-in-worker-transaction.md` | Ghi kết quả cuối của job và dòng outbox trong cùng giao dịch. Lỗi OCR còn lượt thì tiếp tục xử lý; ảnh mất dẫn đến thất bại hẳn. Lỗi lưu kết quả tính vào giới hạn lượt xử lý, mặc định 3. Lượt cũ hoàn tất muộn không được ghi đè trạng thái cuối. | Đã triển khai local, kiểm tra rollback, cách ly tổ chức và các lượt worker. |
| `phase-03-webhook-sender.md` | Tạo tác vụ gửi riêng, dựng payload từ DB đã commit, ký và gửi theo mục 2. Dòng đang gửi phải có thể được nhận lại sau khi tiến trình dừng. Bổ sung CLI để tra lần gửi và lỗi gần nhất. | Đã kiểm tra chữ ký, timeout, retry, CLI và phục hồi sau restart. |
| `phase-04-verification-scenarios.md` | Chạy ca lỗi, khởi động lại, cách ly tổ chức và hồi quy OCR ở mục 4. Kiểm tra pytest, Ruff, format, mypy và Alembic; ghi kết quả với phiên bản code, cấu hình và dữ liệu thử. | 240 test pytest đạt, replay 102 ảnh và luồng upload/review với 5 ảnh confirmed. Xem báo cáo bên dưới. |
| `phase-05-docs-and-deploy.md` | Cập nhật hợp đồng API, Swagger, hướng dẫn khách hàng, kiến trúc, ADR, changelog và mẫu cấu hình. Trước khi khởi động image mới, sao lưu SQLite bằng backup API, kiểm tra đúng DB và revision vì image có thể tự chạy migration lúc khởi động. Kiểm tra upload → GET → review khi webhook tắt, sau đó mới lên lịch thử với GoScan. | Đã hoàn tất đợt kiểm thử local phía SpecSnap. Chờ xác nhận của GoScan và lịch phát hành lên goscan. |

## 4. Bằng chứng cần có khi nghiệm thu

| Mã | Ca kiểm thử | Kết quả dùng để xác nhận |
|---|---|---|
| T1 | Chạy cả job thành công và thất bại cho GoScan/live, GoScan/test, tổ chức khác/live và tổ chức khác/test. Lặp lại GoScan/live khi URL trống. | Chỉ GoScan/live khi bật webhook có dòng outbox và request. Các trường hợp còn lại đều có **0 dòng và 0 request**, kể cả khi tổ chức khác gửi cùng một `goscan_upload_id`. |
| T2 | Lỗi ghi outbox giữa giao dịch; dừng ngay sau commit; dừng giữa lúc giao rồi khởi động lại. | Lỗi giữa giao dịch không để lại kết quả hoàn tất một phần. Sau commit, sự kiện còn trong SQLite và được gửi khi tiến trình hoạt động lại. |
| T3 | OCR lỗi rồi thành công, hết lượt, timeout, mất ảnh; lỗi lưu ở mọi lượt; hai lượt xử lý về đích lệch nhau. | Chỉ có sự kiện tương ứng với trạng thái cuối. Job đã hoàn tất giữ nguyên. Ảnh lỗi không giữ worker vô hạn và worker vẫn xử lý được job kế tiếp. |
| T4 | Đầu nhận giả lập kiểm chữ ký độc lập. Giả lập đã nhận body nhưng mất phản hồi, sau đó lần lượt thử timeout, redirect, 4xx, 5xx và 2xx. | Chữ ký hợp lệ trên raw body. Mã job và mã upload khớp. Giao trùng có cùng khóa nghiệp vụ. Chỉ `2xx` đánh dấu `delivered`. Gửi lại webhook không làm tăng lượt OCR/Vision. |
| T5 | Đầu nhận liên tục trả lỗi. Kiểm tra thêm cấu hình có URL nhưng thiếu secret, và quy tắc thiếu tổ chức sau khi được duyệt. | Tối đa 6 lần gửi theo lịch mặc định, sau đó có `exhausted` trong CLI và log. Kết quả job vẫn tra được qua GET. Cấu hình gửi thật sai phải được phát hiện trước khi giao dữ liệu. |
| T6 | Trước và sau thay đổi, chạy cùng bộ ảnh đã nghiệm thu qua upload → GET → review trên hai bản sao có cùng trạng thái học ban đầu, phiên bản OCR và cấu hình Vision tương ứng. Dùng replay trên dữ liệu đã lưu để đối chiếu thêm. | Báo cáo theo từng ảnh gồm IN, OUT, `decision`, `confirmation_required`, thời gian xử lý và lượt Vision. Điều tra mọi sai khác nghiệp vụ trước khi đề nghị phát hành; ghi riêng biến động do dịch vụ Vision nếu có. |

**Bàn giao sau đợt 1:** SpecSnap cung cấp báo cáo T1–T6, ví dụ request đã ẩn thông tin nhạy cảm, kết quả migration và hướng dẫn đối soát. GoScan bố trí endpoint để kiểm tra ghép đúng upload, ghi nhận trùng đúng một lần và hiển thị đúng bước review. Hai bên thống nhất thời điểm bật thật sau lượt kiểm tra này. Nếu cần tạm dừng gửi, tắt URL và khởi động lại; các dòng đang chờ sẽ tiếp tục khi bật lại.

### Bằng chứng và cách bật trên goscan

[Báo cáo thử nghiệm ngày 10/12](progress/log/2026-12-10-codex-goscan-webhook-outbox.md). Mốc thực hiện hiện tại là bản local, chờ kiểm tra endpoint của GoScan. Ví dụ sau minh họa các trường đối soát trong một thông báo thất bại (rút gọn phần `data`):

```json
{"event":"extraction.failed","data":{"id":"ext_demo","status":"failed","metadata":{"goscan_upload_id":"gs-demo-001"},"error":{"code":"image_missing","message":"Ảnh gốc không còn"}}}
```

1. Kiểm tra dịch vụ và volume đang chạy bằng `sudo docker compose -f /etc/specsnap/compose.yaml ps`. Xác định đường dẫn SQLite sử dụng thực tế từ cấu hình của tiến trình, kể cả trường hợp đặt DATABASE_URL. Sao lưu bằng SQLite backup API, kiểm tra integrity_check, revision và số job trên bản sao trước khi thay container. Giữ thêm một bản sao ngoài server.
2. Với URL webhook trống, cập nhật image và kiểm tra migration lên 0006. Kiểm tra healthz, một lần upload → GET → review. Dockerfile mặc định tự migrate ở lúc start. Nếu Compose ghi đè command hoặc chạy venv thì chạy Alembic trên đúng DB sau backup.
3. Khi đầu nhận sẵn sàng, đặt `SPECSNAP_WEBHOOK_ORG_ID` bằng ID tổ chức GoScan đang tồn tại, `SPECSNAP_WEBHOOK_URL` bằng URL đầu nhận và `SPECSNAP_WEBHOOK_SECRET` bằng secret chung tối thiểu 32 ký tự trong cấu hình riêng của dịch vụ. Nạp lại biến môi trường khi tạo lại container. Kiểm tra một upload live qua GoScan, rồi tra `sudo docker compose -f /etc/specsnap/compose.yaml exec specsnap python -m specsnap.cli webhooks --status delivered`. CLI mặc định liệt kê exhausted.
4. Để dừng giao, xóa giá trị URL và nạp lại cấu hình. Các job mới tiếp tục phục vụ qua GET, các dòng đang pending có thể gửi khi bật lại cho cùng org. Nếu cần quay về schema 0005, dừng tiến trình ghi và bảo toàn bản sao outbox trước khi downgrade vì bước này xóa bảng giao nhận.

## 5. Phản hồi của GoScan

Vui lòng chọn một phương án và ghi các mục cần chỉnh theo số mục hoặc mã kiểm thử. Nội dung xác nhận áp dụng cho **kế hoạch bản 0.2**.

- [ ] Đồng ý phạm vi và tiêu chí nghiệm thu, bao gồm điều kiện bắt buộc xác định đúng tổ chức GoScan trước khi bật gửi.
- [ ] Đề nghị chỉnh sửa và gửi lại bản kế hoạch để kiểm duyệt.

| Nội dung phản hồi | GoScan điền |
|---|---|
| Người đại diện / bộ phận | |
| Ngày xác nhận | |
| Mã HTTP đầu nhận trả khi chữ ký sai | |
| Mục cần sửa hoặc điều kiện kèm theo | |
| Đầu mối phối hợp kiểm tra tích hợp sau nghiệm thu SpecSnap | |
