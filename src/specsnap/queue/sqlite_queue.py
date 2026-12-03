"""Hàng chờ bền trong bảng `extraction_jobs` (ADR-011).

Nhận việc bằng một câu UPDATE ... RETURNING nguyên tử nên nhiều worker không nhận trùng job.
"""

from datetime import datetime, timedelta

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from specsnap.db.base import UTCDateTime

_CLAIM = text(
    """
    UPDATE extraction_jobs
       SET status = 'processing', started_at = :now, attempts = attempts + 1
     WHERE id = (
        SELECT id FROM extraction_jobs
         WHERE status = 'queued'
           AND (next_attempt_at IS NULL OR next_attempt_at <= :now)
         ORDER BY created_at
         LIMIT 1
     )
    RETURNING id
    """
).bindparams(bindparam("now", type_=UTCDateTime))

_REQUEUE = text(
    """
    UPDATE extraction_jobs
       SET status = 'queued', next_attempt_at = NULL
     WHERE status = 'processing' AND started_at <= :cutoff
    """
).bindparams(bindparam("cutoff", type_=UTCDateTime))


class SqliteJobQueue:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sf = session_factory

    async def claim(self, now: datetime) -> str | None:
        async with self._sf() as session, session.begin():
            row = (await session.execute(_CLAIM, {"now": now})).first()
            return str(row[0]) if row else None

    async def requeue_stuck(self, now: datetime, stuck_after_s: int) -> int:
        async with self._sf() as session, session.begin():
            result = await session.execute(
                _REQUEUE, {"cutoff": now - timedelta(seconds=stuck_after_s)}
            )
            return int(result.rowcount or 0)  # type: ignore[attr-defined]
