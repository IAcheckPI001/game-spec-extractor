"""Cấu hình dịch vụ, đọc từ biến môi trường `SPECSNAP_*` (docs/ARCHITECTURE.md §7)."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SPECSNAP_", env_file=".env", extra="ignore")

    data_dir: Path = Path("data")
    database_url: str | None = None
    key_pepper: str = "dev-pepper-change-me"

    max_upload_mb: int = 15
    worker_concurrency: int = 2
    job_timeout_s: int = 60
    max_attempts: int = 3
    retry_backoff_s: tuple[int, ...] = (10, 60)
    stuck_after_s: int = 300
    worker_poll_s: float = 0.5

    backup_dir: Path = Path("backups")
    backup_keep: int = 14

    # Vision LLM (ADR-013). Công tắc tổng mặc định TẮT: ảnh chỉ rời máy chủ khi bật rõ ràng
    # VÀ có API key VÀ org không tắt (organizations.settings.allow_external_llm, mặc định true).
    allow_external_llm: bool = False
    anthropic_api_key: str | None = None
    vision_model: str = "claude-sonnet-5-5"
    # Mỗi lần gọi (SDK thử lại 1 lần → tối đa ~2×). Các lần đọc chạy song song nên
    # 2 × vision_timeout_s + OCR phải nằm trong job_timeout_s.
    vision_timeout_s: float = 20.0

    # Cờ kiểm thử tô đen tem QR (ADR-014): off | shadow (chỉ ghi) | on (tô đen trước OCR/Vision).
    sticker_mask: Literal["off", "shadow", "on"] = "off"

    # Cờ kiểm thử luồng chỉ-có-ảnh (ADR-015): không có nhãn → `match` chọn profile; lạ → Vision.
    match_select: bool = False

    # Chấm tin cậy v1 chạy bóng (ADR-019): Vision đọc mọi dòng trên mọi ảnh (khi cổng Vision mở),
    # chấm đồng thuận OCR template + Vision, chỉ ghi lại "lẽ ra tự duyệt"; quyết định không đổi.
    confidence_shadow: bool = False

    # Giao diện kiểm thử tĩnh tại /ui (không chứa bí mật; người dùng tự nhập API key).
    enable_ui: bool = True

    run_worker: bool = True
    run_janitor: bool = True
    log_level: str = "INFO"

    @property
    def db_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite+aiosqlite:///{(self.data_dir / 'specsnap.db').as_posix()}"

    @property
    def objects_dir(self) -> Path:
        return self.data_dir / "objects"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024
