"""Interface hàng chờ (ADR-011): bản SQLite hiện tại, sau này có thể thay bằng Redis + Arq."""

from datetime import datetime
from typing import Protocol


class JobQueue(Protocol):
    async def claim(self, now: datetime) -> str | None:
        """Nhận một job `queued` đã đến hạn, đánh dấu `processing`. Nguyên tử."""

    async def requeue_stuck(self, now: datetime, stuck_after_s: int) -> int:
        """Đưa job `processing` quá hạn về `queued`. Trả số job."""
