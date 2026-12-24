# 2026-12-24 — claude — Trả kết quả không chờ Vision đối chiếu (ADR-041)

- **Agent**: claude
- **Nhánh / commit**: `deploy`, commit ngay sau `26ca0a7`
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: không chờ Vision đối chiếu khi số đã do OCR đọc; kèm test.

## Đã làm
- `pipeline/run.py`: tham số `defer_rows`; tách `_score_rows` khỏi `_finish_shadow`.
- `pipeline/stub.py`: `PendingShadow`, `PipelineOutput.pending_shadow`.
- `worker/runner.py`: lưu kết quả trước, `_attach_shadow` ghi `vision`/`shadow`/check sau; `drain` khi worker dừng.
- `learning/service.py`: `attach_vision_rows` dạy bù bộ nhớ dòng khi review đến trước Vision (bỏ qua ảnh trùng).
- `tests/test_deferred_vision.py`: 7 test (không chờ, mặc định vẫn chờ, đường Vision không hoãn, worker hoàn tất trước rồi ghi bổ sung, review đến sớm, ảnh trùng, Vision lỗi).

## Quyết định / phát hiện
- [ADR-041](../../DECISIONS.md).
- Webhook gửi ngay khi job xong nên có thể mang `usage_status = partial`, token `null`. Đã ghi vào API.md và TICH_HOP_API.md.
- Đo trước khi sửa (DB dev, job từ 10/12): phần ngoài OCR của `seed:*` trung vị 8,2 s, p90 25 s (9 job); `learned:*` trung vị 1,3 s, p90 12,3 s (5 job). Số này gồm cả việc khác ngoài chờ Vision.

## Kiểm chứng
- `pytest -q`: 291 passed. `ruff check`, `ruff format --check`, `mypy`: sạch.
- `eval/replay.py --db data/specsnap.db`: 283 ảnh, lần đầu đúng cả hai 156 (55%). Replay không đi qua `run_pipeline` hay worker nên không đo thay đổi này; không so trực tiếp với 152/277 ngày 14/12 (khác số ảnh).
- Chưa đo độ trễ với Vision thật và chưa chạy server thật.

## Đo thêm: Haiku 5.5 mặc định so với `effort: low` (chưa sửa code)
20 ảnh đã xác nhận (không trùng), chỉ lần gọi `read_rows`, gọi thật Anthropic API, mỗi ảnh mỗi cấu hình một lần.

| | mặc định (`medium`) | `low` |
|---|---|---|
| Độ trễ p50 / p90 / max (s) | 4,92 / 7,63 / 11,99 | 2,90 / 4,40 / 8,80 |
| Token đầu ra trung bình | 1.144 | 736 |
| Đọc đủ số IN và OUT | 20/20 | 20/20 |
| Vision đoán đúng IN/OUT | 11/20 | 11/20 |

- Áp bộ nhớ dòng đã học (14 ảnh có): cả hai đúng cả hai trường 7/14, đúng 15/28 trường, 0 trường sai.
- Tên dòng giữa hai cấu hình chỉ khớp 152/269 khóa. Chưa đo dao động khi chạy cùng một cấu hình hai lần, nên chưa rõ phần nào do `effort`.
- Chưa đo lần gọi `read` (đọc riêng IN/OUT).

## Áp dụng: `SPECSNAP_VISION_EFFORT` (ADR-042)
- Mặc định `low`; `default` = không gửi. Truyền qua `build_reader` (worker) và `eval/run.py --vision`.
- `tests/test_vision_effort.py`: 9 test. `pytest -q` 300 passed; ruff, mypy sạch.

## Tài liệu đã cập nhật
- [x] STATUS.md  - [x] ROADMAP.md  - [x] CHANGELOG.md  - [x] DECISIONS.md  - [ ] OPEN_QUESTIONS.md  - [x] ARCHITECTURE/API/PIPELINE, TICH_HOP_API

## Việc tiếp theo / bàn giao
- Khởi động lại server, gửi vài ảnh qua Vision thật và so `usage_events.duration_ms` với số đo cũ.
- Nếu GoScan cần token ngay trong webhook thì phải bàn thêm.
- Chưa giới hạn số lượt Vision chạy nền đồng thời; theo dõi giới hạn tốc độ của nhà cung cấp khi tải cao.
