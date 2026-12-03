"""Cấu hình dịch vụ, đọc từ biến môi trường `SPECSNAP_*` (docs/ARCHITECTURE.md §7)."""

from pathlib import Path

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
