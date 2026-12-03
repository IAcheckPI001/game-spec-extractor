"""Rate limit cửa sổ trượt 60 giây, đếm trong bộ nhớ theo tiến trình (ADR-011)."""

import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key_id: str, limit: int, now: float | None = None) -> tuple[bool, int, int]:
        """Trả (được phép, còn lại, giây đến lúc reset)."""
        now = time.monotonic() if now is None else now
        hits = self._hits[key_id]
        while hits and now - hits[0] >= 60:
            hits.popleft()
        reset = int(60 - (now - hits[0])) + 1 if hits else 60
        if len(hits) >= limit:
            return False, 0, reset
        hits.append(now)
        return True, limit - len(hits), reset
