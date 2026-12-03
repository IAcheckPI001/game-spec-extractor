"""Janitor: dọn ảnh/dữ liệu cũ, đưa job treo về hàng chờ, sao lưu (ADR-011).

Các hàm thuần (nhận session_factory + thời điểm `now`) để test được; `Janitor.run` lập lịch.
Việc dọn `template_samples`/`template_versions`/`usage_events` thêm ở Giai đoạn 2b (khi có dữ liệu).
"""

import asyncio
import logging
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from specsnap.core.config import Settings
from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionJob, ExtractionResult
from specsnap.queue.base import JobQueue
from specsnap.storage.base import ObjectStore

log = logging.getLogger("specsnap.janitor")

IDEMPOTENCY_TTL = timedelta(hours=24)
DEBUG_DATA_TTL = timedelta(days=90)

SessionFactory = async_sessionmaker[AsyncSession]


async def delete_expired_artifacts(sf: SessionFactory, store: ObjectStore, now: datetime) -> int:
    """Xóa ảnh gốc của job đã quá `expires_at`; giữ dòng kết quả."""
    async with sf() as session, session.begin():
        rows = (
            await session.execute(
                select(ExtractionJob.id, ExtractionJob.original_object_key).where(
                    ExtractionJob.expires_at <= now,
                    ExtractionJob.original_object_key.is_not(None),
                )
            )
        ).all()
        for job_id, key in rows:
            if key:
                await store.delete(key)
            await session.execute(
                update(ExtractionJob)
                .where(ExtractionJob.id == job_id)
                .values(original_object_key=None)
            )
    return len(rows)


async def expire_idempotency(sf: SessionFactory, now: datetime) -> int:
    """Khóa idempotency hết hạn sau 24 giờ: bỏ khóa để dùng lại được."""
    async with sf() as session, session.begin():
        result = await session.execute(
            update(ExtractionJob)
            .where(
                ExtractionJob.idempotency_key.is_not(None),
                ExtractionJob.created_at <= now - IDEMPOTENCY_TTL,
            )
            .values(idempotency_key=None, request_fingerprint=None)
        )
        return int(result.rowcount or 0)  # type: ignore[attr-defined]


async def purge_debug_data(sf: SessionFactory, now: datetime) -> int:
    """Xóa `candidates`/`timings_ms` của kết quả quá 90 ngày; giữ fields, decision, final."""
    async with sf() as session, session.begin():
        old_jobs = select(ExtractionJob.id).where(
            ExtractionJob.completed_at <= now - DEBUG_DATA_TTL
        )
        result = await session.execute(
            update(ExtractionResult)
            .where(
                ExtractionResult.job_id.in_(old_jobs),
                (ExtractionResult.candidates.is_not(None))
                | (ExtractionResult.timings_ms.is_not(None)),
            )
            .values(candidates=None, timings_ms=None)
        )
        return int(result.rowcount or 0)  # type: ignore[attr-defined]


def backup_database(db_path: Path, backup_dir: Path, keep: int, now: datetime) -> Path:
    """Sao lưu bằng sqlite3 backup API (an toàn khi đang ghi); giữ `keep` bản gần nhất."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    target = backup_dir / f"specsnap-{now:%Y%m%d-%H%M%S}.db"
    src = sqlite3.connect(db_path)
    try:
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    for old in sorted(backup_dir.glob("specsnap-*.db"))[:-keep] if keep > 0 else []:
        old.unlink(missing_ok=True)
    return target


def integrity_and_vacuum(db_path: Path) -> str:
    """PRAGMA integrity_check rồi VACUUM; trả kết quả kiểm tra ('ok' nếu tốt)."""
    conn = sqlite3.connect(db_path)
    try:
        result = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
        if result == "ok":
            conn.execute("VACUUM")
        return result
    finally:
        conn.close()


class Janitor:
    def __init__(
        self,
        settings: Settings,
        sf: SessionFactory,
        queue: JobQueue,
        store: ObjectStore,
    ) -> None:
        self.settings = settings
        self._sf = sf
        self._queue = queue
        self._store = store
        self._stop = asyncio.Event()

    def stop(self) -> None:
        self._stop.set()

    async def _sleep(self, seconds: float) -> bool:
        """True nếu bị yêu cầu dừng."""
        try:
            await asyncio.wait_for(self._stop.wait(), timeout=seconds)
        except TimeoutError:
            return False
        return True

    async def run(self) -> None:
        minute = hour = day = week = 0.0
        tick = 5.0
        while not await self._sleep(tick):
            minute += tick
            hour += tick
            day += tick
            week += tick
            try:
                now = utcnow()
                if minute >= 60:
                    minute = 0
                    await self._queue.requeue_stuck(now, self.settings.stuck_after_s)
                if hour >= 3600:
                    hour = 0
                    await delete_expired_artifacts(self._sf, self._store, now)
                    await expire_idempotency(self._sf, now)
                if day >= 86400:
                    day = 0
                    await purge_debug_data(self._sf, now)
                    self._backup(now)
                if week >= 7 * 86400:
                    week = 0
                    self._maintenance()
            except Exception:  # noqa: BLE001 — janitor không được chết vì một lần lỗi
                log.exception("janitor lỗi")

    def _db_file(self) -> Path | None:
        if not self.settings.db_url.startswith("sqlite"):
            return None
        return self.settings.data_dir / "specsnap.db"

    def _backup(self, now: datetime) -> None:
        db = self._db_file()
        if db and db.exists():
            backup_database(db, self.settings.backup_dir, self.settings.backup_keep, now)

    def _maintenance(self) -> None:
        db = self._db_file()
        if db and db.exists():
            result = integrity_and_vacuum(db)
            if result != "ok":
                log.error("integrity_check thất bại: %s", result)
