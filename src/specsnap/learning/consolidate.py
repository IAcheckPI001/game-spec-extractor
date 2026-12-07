"""Gộp template tự học trùng nhau đã sinh trước ADR-018 (công cụ quản trị, chạy tay).

Template B gộp được vào A khi: dấu vân tay giống ≥ `min_sim` VÀ rule hiện tại của A trích đúng MỌI
mẫu tốt của B (không LLM, không đoán). Thứ tự ưu tiên giữ lại: `auto` trước, nhiều mẫu tốt hơn,
tạo sớm hơn. Gộp = chuyển mẫu của B sang A, B chuyển `disabled` + `settings.merged_into`.
"""

from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.db.models import TemplateSample
from specsnap.learning.derive import spec_reproduces
from specsnap.learning.service import GOOD_SAMPLES, KnownTemplate, known_templates
from specsnap.pipeline.learned import lines_from_json
from specsnap.pipeline.match import signals

DEFAULT_MIN_SIM = 0.5


@dataclass(frozen=True)
class MergePlan:
    source: str  # template bị gộp
    target: str  # template giữ lại
    samples: int  # số mẫu tốt của source (đều được rule của target trích đúng)
    similarity: float


def _sim(a: KnownTemplate, b: KnownTemplate) -> float:
    return max((signals(x, y).score() for x in a.fingerprints for y in b.fingerprints), default=0.0)


async def plan_consolidation(
    session: AsyncSession, min_sim: float = DEFAULT_MIN_SIM
) -> list[MergePlan]:
    learned = [k for k in await known_templates(session) if k.row and k.row.origin == "learned"]
    ids = [k.row.id for k in learned if k.row]
    good: dict[str, list[TemplateSample]] = {i: [] for i in ids}
    for s in (
        await session.execute(
            select(TemplateSample).where(
                TemplateSample.template_id.in_(ids), TemplateSample.status.in_(GOOD_SAMPLES)
            )
        )
    ).scalars():
        if s.template_id is not None and s.text_lines:
            good[s.template_id].append(s)

    def rank(k: KnownTemplate) -> tuple[bool, int, object]:
        assert k.row is not None
        return (k.row.status != "auto", -len(good[k.row.id]), k.row.created_at)

    kept: list[KnownTemplate] = []
    plans: list[MergePlan] = []
    for cand in sorted(learned, key=rank):
        assert cand.row is not None
        mine = good[cand.row.id]
        target = None
        if mine:
            for a in kept:
                sim = _sim(a, cand)
                if sim >= min_sim and all(
                    spec_reproduces(lines_from_json(s.text_lines or []), a.fields, s.truth)
                    for s in mine
                ):
                    target = (a, sim)
                    break
        if target is None:
            kept.append(cand)
            continue
        a, sim = target
        assert a.row is not None
        plans.append(MergePlan(cand.row.id, a.row.id, len(mine), round(sim, 3)))
    return plans


async def apply_consolidation(session: AsyncSession, plans: list[MergePlan]) -> None:
    """Thực hiện kế hoạch (caller commit)."""
    from specsnap.db.models import ScreenTemplate

    for p in plans:
        await session.execute(
            update(TemplateSample)
            .where(TemplateSample.template_id == p.source)
            .values(template_id=p.target)
        )
        src = await session.get(ScreenTemplate, p.source)
        if src is not None:
            src.status = "disabled"
            src.settings = {**src.settings, "merged_into": p.target}
