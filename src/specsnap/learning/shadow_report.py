"""Báo cáo chấm tin cậy chạy bóng (ADR-019): luật đồng thuận lẽ ra tự duyệt bao nhiêu ảnh, sai bao
nhiêu so với số người dùng đã xác nhận/sửa, và cận trên tỉ lệ sai (95%)."""

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.db.models import ExtractionResult, Review
from specsnap.pipeline.vision_rows import FIELDS, to_decimal

Z95 = 1.959964


def upper_bound(errors: int, n: int) -> float | None:
    """Cận trên 95% của tỉ lệ sai: 0 lỗi → quy tắc "ba" (3/n); có lỗi → Wilson."""
    if n == 0:
        return None
    if errors == 0:
        return min(3.0 / n, 1.0)
    p = errors / n
    z2 = Z95 * Z95
    centre = p + z2 / (2 * n)
    margin = Z95 * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return min((centre + margin) / (1 + z2 / n), 1.0)


@dataclass
class Tally:
    n: int = 0
    wrong: int = 0
    wrong_jobs: list[str] = field(default_factory=list)

    def add(self, job_id: str, ok: bool) -> None:
        self.n += 1
        if not ok:
            self.wrong += 1
            self.wrong_jobs.append(job_id)

    @property
    def bound(self) -> float | None:
        return upper_bound(self.wrong, self.n)


@dataclass
class ShadowReport:
    with_shadow: int = 0
    reviewed: int = 0
    vision: Counter[str] = field(default_factory=Counter)
    rules: Counter[str] = field(default_factory=Counter)
    agree: Tally = field(default_factory=Tally)
    would_accept: Tally = field(default_factory=Tally)


def correct(shadow: dict[str, Any], truth: dict[str, Any]) -> bool:
    vals = shadow.get("values") or {}
    return all(
        (a := to_decimal(vals.get(f))) is not None and a == to_decimal(truth.get(f)) for f in FIELDS
    )


def build_report(pairs: list[tuple[str, dict[str, Any], dict[str, Any] | None]]) -> ShadowReport:
    """`pairs`: (job_id, shadow, số người dùng của review cuối | None)."""
    rep = ShadowReport()
    for job_id, shadow, truth in pairs:
        rep.with_shadow += 1
        rep.vision[str(shadow.get("vision", "none")).split(":")[0]] += 1
        if truth is None:
            continue
        rep.reviewed += 1
        if not shadow.get("agree"):
            continue
        for r in shadow.get("rules") or []:
            rep.rules[r] += 1
        ok = correct(shadow, truth)
        rep.agree.add(job_id, ok)
        if shadow.get("would_accept"):
            rep.would_accept.add(job_id, ok)
    return rep


async def load_pairs(
    session: AsyncSession,
) -> list[tuple[str, dict[str, Any], dict[str, Any] | None]]:
    results = (
        (
            await session.execute(
                select(ExtractionResult).where(ExtractionResult.shadow.is_not(None))
            )
        )
        .scalars()
        .all()
    )
    reviews = (await session.execute(select(Review).order_by(Review.created_at))).scalars().all()
    last: dict[str, dict[str, Any]] = {r.job_id: r.values for r in reviews}  # review cuối thắng
    return [(r.job_id, r.shadow or {}, last.get(r.job_id)) for r in results]


def format_report(rep: ShadowReport) -> list[str]:
    def pct(x: float | None) -> str:
        return "—" if x is None else f"{x * 100:.2f}%"

    lines = [
        f"Kết quả có chấm chạy bóng: {rep.with_shadow} (đã review: {rep.reviewed})",
        f"Vision: {dict(rep.vision)}",
        f"Đạt đồng thuận (đã review): {rep.agree.n}, sai {rep.agree.wrong}, "
        f"cận trên tỉ lệ sai 95% {pct(rep.agree.bound)}; theo luật {dict(rep.rules)}",
        f"Lẽ ra tự duyệt (template auto): {rep.would_accept.n}, sai {rep.would_accept.wrong}, "
        f"cận trên 95% {pct(rep.would_accept.bound)}",
        "Mục tiêu ADR-019: cận trên ≤ 0.50% (≈ 600 ca đồng thuận không sai) trước khi bật thật.",
    ]
    if rep.agree.wrong_jobs:
        lines.append("Job đồng thuận mà SAI: " + ", ".join(rep.agree.wrong_jobs[:20]))
    return lines
