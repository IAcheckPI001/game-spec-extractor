# 2026-12-14 — claude — Thêm OpenAI làm nhà cung cấp Vision (ADR-038)

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ `74e531a` + thay đổi chưa commit
- **Giai đoạn ROADMAP**: 2/2b
- **Yêu cầu**: ngoài key Anthropic, cho phép dùng key OpenAI để người vận hành chọn nhà cung cấp Vision.

## Đã làm
- `pipeline/vision.py`: lớp chung `MeteredVisionReader` (gắn usage, `read`, `read_rows`); `AnthropicVisionReader` và `OpenAIVisionReader` (Responses API, ảnh data URL `detail=high`, ngân sách đầu ra ×4) chỉ cài `_send`; `build_reader` chọn theo nhà cung cấp.
- `pipeline/vision_http.py`: lớp trộn `MeteredSend` dùng chung cho hai SDK; `usage_tokens` đọc `input/output_tokens` hoặc `prompt/completion_tokens`.
- `core/config.py`: `vision_provider`, `openai_api_key`, `openai_vision_model` (bắt buộc khi chọn openai và có key), `openai_base_url`, thuộc tính `vision_api_key`. `worker/runner.py` dùng `build_reader`.
- `pyproject.toml`: extra `openai`. Cài `openai` 3.68.0 vào venv.
- `tests/test_vision_openai.py`: 4 test với máy chủ giả lập Responses API cục bộ (nội dung gửi đi, cổng theo nhà cung cấp, đọc usage, worker ghi `vision_calls`).

## Quyết định / phát hiện
- ADR-038: chọn nhà cung cấp ở cấp máy chủ, chỉ API key, không dùng tài khoản ChatGPT/Codex cá nhân.
- SDK Anthropic trong venv dùng gói `httpx2`, SDK OpenAI dùng `httpx`; lớp trộn đo usage vì vậy không kế thừa client cụ thể nào.
- Dockerfile `pip install .` không kèm extra nào, nên bản Docker hiện chưa có Vision lẫn OCR.

## Kiểm chứng
- `pytest -q`: 277 passed. `ruff check`, `ruff format --check`, `mypy` (63 tệp): sạch.
- Chưa gọi OpenAI hay Anthropic thật; chưa so độ chính xác giữa hai nhà cung cấp.

## Tài liệu đã cập nhật
- [x] DECISIONS.md (ADR-038)  - [x] CHANGELOG.md  - [x] ARCHITECTURE.md  - [x] README.md, env.example  - [x] STATUS.md

## Việc tiếp theo / bàn giao
- Chạy một ảnh tổng hợp qua key thật của từng nhà cung cấp, so token và kết quả.
- Sửa Dockerfile cài extra `[ocr,vision,openai]` nếu triển khai bằng Docker.
