# 2026-12-07 — codex — Dùng lại nhãn IN/OUT và đo OUT trên Bill

> Cập nhật lần cuối ngày 2026-12-07.

- **Agent** codex, nhánh `deploy`, đường cơ sở `7a3fd00`.
- **Giai đoạn ROADMAP** 2/2b, nhận dạng và trích số từ ảnh.
- **Yêu cầu** Dùng cặp nhãn IN/OUT mà các template đã cùng học, lấy số liền sau mỗi nhãn và so sánh kết quả lần đầu trên Bill.

## Đã làm

- Thêm locator `next_to_label` và nhánh `shared_labels`. Tất cả ứng viên trong khoảng mơ hồ phải đạt ngưỡng nhận dạng và thống nhất cặp nhãn. Cả hai số phải do OCR đọc được trên ảnh đang xét, có ô riêng và cách quy đổi cho kết quả rõ ràng. [Chọn profile](../../../src/specsnap/pipeline/run.py) · [Định vị ô](../../../src/specsnap/pipeline/locators.py)
- Worker có thể trả gợi ý khi matcher mơ hồ mà không gắn ảnh vào một template cụ thể. Nhánh dùng lại nhãn không đủ điều kiện tự duyệt. Replay dùng chính hàm chọn profile của worker với bộ nhớ đã học tại thời điểm mỗi ảnh. [ADR-021](../../DECISIONS.md) · [Replay](../../../eval/replay.py)

## Kiểm chứng

| Kết quả ở lần đầu, trước review của chính ảnh | Trước | Sau |
|---|---:|---:|
| OUT đúng trên 22 job Bill | 7/22 | 10/22 |
| OUT sai / trống trên Bill | 10 / 5 | 9 / 3 |
| Cả hai đúng trên Bill | 6/22 | 9/22 |
| OUT đúng trên Bill, chỉ tính lần xuất hiện đầu của mỗi SHA-256 | 6/21 | 9/21 |
| IN đúng / OUT đúng trên toàn bộ 153 job | 103 / 72 | 105 / 77 |
| Cả hai đúng trên toàn bộ 153 job | 66/153 | 71/153 |
| Trường template trả sai dù bỏ qua khác biệt làm tròn | 20 | 20 |

- Đối chiếu từng job Bill cho thấy 2 OUT trống và 1 OUT sai chuyển thành đúng. Cả 7 OUT đã đúng vẫn đúng. Nhánh mới chạy trên 6 job toàn bộ replay (4 Bill), cả 6 đều khớp review ở cả hai trường.
- **Ảnh mới do người dùng gửi** chưa có SHA-256 trong DB. Dùng cùng tệp và kho template dev cố định, `match_select=True`, Vision tắt ở cả hai lần. Trước thay đổi, matcher báo mơ hồ và trả trống. Sau thay đổi, ba ứng viên (0,894 / 0,868 / 0,831) cùng chọn `Coin in` và `ACO`. OCR trả IN 4612, OUT 4403 ngay lần đầu, `decision=needs_review`. Căn cứ đánh giá ảnh này là chữ trên ảnh và cặp nhãn đã học qua các review Bill. Chưa có kết quả so trực tiếp với Sonnet chạy mới trên cùng tệp.
- **Replay theo trình tự upload** dùng `eval.replay.load_from_db` trên DB dev chỉ đọc để cố định 153 bản ghi đã review vào JSONL. Cố định JSON Vision theo job ID, ưu tiên `extraction_results.vision` đã có, nếu thiếu dùng `datasets/spike/vision_first/<job_id>.json`. Tổng cộng 151 job có Vision. Chạy `python eval/replay.py --jsonl <snapshot.jsonl> --vision-cache <cache> --json <details.json>` ở mỗi phiên bản, mỗi lần bắt đầu với DB học trống. Replay chỉ dùng lại câu trả lời Vision tổng quát nếu job gốc cũng đi nhánh đó. Toàn bộ phép đo chạy cục bộ.
- **Nhóm Bill** cố định trước khi chạy. Sau khi chuyển về chữ thường và bỏ ký tự ngoài a–z, tiêu đề Vision thuộc `bill`, `totalbill`, `billtotalbill`, hoặc OCR có một token trọn vẹn thuộc `totalbill`, `billtotalbill`, `delaya`, `delayb`, `delayc`. So `per.out` theo cùng job ID. Phép đếm 21 tệp giữ job đầu tiên theo SHA-256, không loại được ảnh chụp khác của cùng một máy.
- **Kiểm thử** 144 test đạt. Ruff lint/format và mypy strict đạt. `eval/run.py` trên bộ 24 ảnh seed vẫn có 24/24 `MATCH_OK`, kết quả trường giống [mốc trước](2026-12-07-codex-image-extraction-assessment.md).

## Quyết định và tài liệu

Đã cập nhật [ADR-021](../../DECISIONS.md), [pipeline](../../PIPELINE.md), [locator](../../LABELS.md), [API](../../API.md), [ROADMAP](../../ROADMAP.md), [STATUS](../STATUS.md) và [changelog](../../../CHANGELOG.md).

## Việc tiếp theo / bàn giao

Còn 9 OUT sai và 3 OUT trống trong 22 job Bill. Cần phân loại các ca này theo dấu vết OCR và template trước khi quyết định mở rộng nhánh. Đo thêm trên máy và phiên chụp mới để ước lượng độ chính xác ngoài nhóm đã replay.
