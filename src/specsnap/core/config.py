"""Cấu hình dịch vụ, đọc từ biến môi trường `SPECSNAP_*` (docs/ARCHITECTURE.md §7)."""

from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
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

    webhook_url: str = ""
    webhook_org_id: str = ""
    webhook_secret: SecretStr | None = None
    webhook_timeout_s: float = Field(10, gt=0)
    webhook_poll_s: float = Field(1, gt=0)
    webhook_retry_s: tuple[Annotated[int, Field(ge=0)], ...] = (10, 60, 300, 1800, 7200)

    @model_validator(mode="after")
    def validate_webhook(self) -> Self:
        self.webhook_url = self.webhook_url.strip()
        if self.webhook_url:
            url = urlsplit(self.webhook_url)
            if url.scheme not in ("http", "https") or not url.hostname:
                raise ValueError("Invalid webhook URL")
            if (
                not self.webhook_org_id.strip()
                or not self.webhook_secret
                or len(self.webhook_secret.get_secret_value().strip()) < 32
            ):
                raise ValueError("Webhook requires org ID and secret of at least 32 characters")
        return self

    backup_dir: Path = Path("backups")
    backup_keep: int = 14

    # Vision LLM (ADR-013). Công tắc tổng mặc định TẮT: ảnh chỉ rời máy chủ khi bật rõ ràng
    # VÀ có API key VÀ org không tắt (organizations.settings.allow_external_llm, mặc định true).
    allow_external_llm: bool = False
    # ADR-038: nhà cung cấp Vision của máy chủ. Chỉ dùng API key, không dùng tài khoản cá nhân.
    vision_provider: Literal["anthropic", "openai"] = "anthropic"
    anthropic_api_key: str | None = None
    vision_model: str = "claude-sonnet-5-5"  # model Anthropic
    # ADR-042: mức suy luận của model Anthropic. `default` = không gửi tham số (dùng cho model
    # không nhận `effort`, VD Haiku 4.5). Không áp dụng cho OpenAI.
    vision_effort: Literal["low", "medium", "high", "default"] = "low"
    openai_api_key: str | None = None
    openai_vision_model: str | None = None  # bắt buộc khi chọn openai và có key
    openai_base_url: str | None = None  # endpoint tương thích OpenAI (tùy chọn)

    @model_validator(mode="after")
    def validate_vision_provider(self) -> Self:
        if (
            self.vision_provider == "openai"
            and self.openai_api_key
            and not self.openai_vision_model
        ):
            raise ValueError("SPECSNAP_OPENAI_VISION_MODEL is required with vision_provider=openai")
        return self

    @property
    def vision_api_key(self) -> str | None:
        """Key của nhà cung cấp đang chọn (cổng ADR-013)."""
        if self.vision_provider == "openai":
            return self.openai_api_key
        return self.anthropic_api_key

    # ADR-045: ảnh không kèm nhãn được model đọc một lượt kèm thẻ màn hình đã học (chỉ Anthropic,
    # độc lập với `vision_provider`). Cần `allow_external_llm` và `anthropic_api_key`.
    card_reader: bool = False
    card_model: str = "claude-opus-5-6"
    card_timeout_s: float = Field(default=8.0, gt=0)
    card_write_timeout_s: float = Field(default=60.0, gt=0)

    # Mỗi lần gọi (SDK thử lại 1 lần → tối đa ~2×). Các lần đọc chạy song song nên
    # 2 × vision_timeout_s + OCR phải nằm trong job_timeout_s.
    vision_timeout_s: float = 20.0

    # Cờ kiểm thử tô đen tem QR (ADR-014): off | shadow (chỉ ghi) | on (tô đen trước OCR/Vision).
    sticker_mask: Literal["off", "shadow", "on"] = "off"

    # Cờ kiểm thử luồng chỉ-có-ảnh (ADR-015): không có nhãn → `match` chọn profile; lạ → Vision.
    match_select: bool = False

    # ADR-036: shadow không gọi Vision cho template auto ngoài audit_sample.
    confidence_shadow: bool = False

    # ADR-035: tỉ lệ ảnh lẽ ra tự duyệt (template `auto`) được giữ lại để người dùng xác nhận,
    # kèm Vision đọc mọi dòng để đối chiếu (`confirmation_reason = audit_sample`).
    audit_rate: float = Field(default=0.05, ge=0.0, le=1.0)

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
