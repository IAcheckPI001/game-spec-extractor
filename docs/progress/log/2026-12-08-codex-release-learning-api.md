# Phát hành API cấu hình học lên nhánh deploy

Cập nhật lần cuối ngày 2026-12-08 bởi Codex.

- **Nhánh** `deploy`, bản gốc `2573d45`. **Giai đoạn** 2b.
- **Yêu cầu** Đưa hai API cấu hình học và tài liệu tích hợp lên GitHub, bàn giao lệnh cập nhật cho người vận hành goscan.
- **Kiểm chứng** Chạy lại `tests/test_learning_settings.py`: 2 test đạt. [Kiểm thử toàn bộ và replay](2026-12-08-codex-learning-settings-api.md).
- **Tài liệu** [Hợp đồng API](../../API.md) và [hướng dẫn khách hàng](../../TICH_HOP_API.md).
- **Bàn giao** Trên goscan, cập nhật checkout bằng `git pull --ff-only origin deploy`, rebuild service với `/etc/specsnap/compose.yaml`, kiểm tra `/healthz` và hai method/path trong `/v1/openapi.json`. Lần cập nhật này dùng các cột JSON hiện có.
