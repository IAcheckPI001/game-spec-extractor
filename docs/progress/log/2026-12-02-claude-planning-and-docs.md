# 2026-12-02 — claude — Lập kế hoạch & dựng bộ tài liệu

- **Agent**: claude
- **Nhánh / commit**: `deploy` @ chưa commit
- **Giai đoạn ROADMAP**: Giai đoạn 0
- **Yêu cầu**: Lập kế hoạch dịch vụ trích xuất dữ liệu ảnh có nhãn (API key kiểu OpenAI, hàng chờ, độ tin cậy); sau đó tách thành bộ tài liệu sống + khu vực ghi nhận tiến độ cho AI agent.

## Đã làm
- Kế hoạch v0.1 → v0.3 (nay là [docs/ROADMAP.md](../../ROADMAP.md)), qua 3 vòng phản hồi của khách.
- Tách chi tiết kỹ thuật thành [ARCHITECTURE.md](../../ARCHITECTURE.md), [API.md](../../API.md), [PIPELINE.md](../../PIPELINE.md), [LABELS.md](../../LABELS.md).
- [DECISIONS.md](../../DECISIONS.md) (ADR-001…009), [OPEN_QUESTIONS.md](../../OPEN_QUESTIONS.md) (Q-001…007).
- `AGENTS.md` (hướng dẫn chung cho mọi agent), `CLAUDE.md` (import AGENTS.md), `docs/progress/` (STATUS + log), `docs/templates/`, `CHANGELOG.md`.
- Khung thư mục `src/specsnap/...`, `eval/`, `tests/`, `datasets/` (gitignored); profile `keno.yaml`, `lol.yaml` (draft); `.gitignore`.

## Quyết định / phát hiện
- Ảnh mẫu đợt 1 (bảng đỏ) thỏa `Total Profit = Insert Coin + Add Credits − Refund Credits − Refund Coin`, nhưng khách chốt **không dùng công thức**, chỉ lấy IN/OUT (ADR-003).
- Từ mẫu LoL (`200179` → 2001) suy ra truncate; khách xác nhận truncate **chỉ cho LoL** (ADR-007). Keno chưa rõ quy tắc thập phân (Q-001).
- Khách loại bỏ việc đọc QR/nhãn dán số máy (ADR-005).
- 5 ảnh mẫu đã chép vào `datasets/` (gitignored, chỉ có trên máy local): `keno/` (2 ảnh), `lol/` (1 ảnh) kèm `ground_truth.jsonl`; 2 ảnh bảng đỏ ở `_unassigned/` chờ Q-002. Đây là ảnh chụp lại từ hội thoại — nên xin file gốc độ phân giải đầy đủ từ khách.

## Kiểm chứng
- Chỉ là tài liệu; chưa có code để test. Đã rà link nội bộ giữa các file docs.

## Tài liệu đã cập nhật
- [x] STATUS.md  - [x] ROADMAP.md  - [x] CHANGELOG.md  - [x] DECISIONS.md  - [x] OPEN_QUESTIONS.md  - [x] ARCHITECTURE/API/PIPELINE/LABELS

## Việc tiếp theo / bàn giao
- Bắt đầu Giai đoạn 1 theo [STATUS.md](../STATUS.md) mục "Tiếp theo".
- Gửi khách Q-001…Q-007 và [phiếu onboarding nhãn](../../templates/label-onboarding.md).
