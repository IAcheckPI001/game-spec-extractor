"""Gộp template tự học trùng nhau (công cụ quản trị, chạy tay; ADR-018, ADR-032).

Template B gộp được vào A khi: dấu vân tay giống ≥ `min_sim` VÀ rule hiện tại của A trích đúng MỌI
mẫu tốt của B (không LLM, không đoán). Thứ tự ưu tiên giữ lại: `auto` trước, nhiều mẫu tốt hơn,
tạo sớm hơn. Gộp = chuyển mẫu của B sang A, B chuyển `disabled` + `settings.merged_into` (kèm danh
sách mẫu đã chuyển trong `settings.merged_samples` để hoàn tác).

`gated_cleanup` (ADR-032) thêm gộp về seed và tắt template có rule hỏng, mỗi thay đổi chỉ được
giữ khi không ảnh đã review nào đang đúng bị hỏng.
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.db.models import (
    ExtractionJob,
    ExtractionResult,
    Review,
    ScreenTemplate,
    TemplateSample,
)
from specsnap.learning.derive import agrees, spec_reproduces
from specsnap.learning.service import (
    GOOD_SAMPLES,
    KnownTemplate,
    known_templates,
    load_templates,
)
from specsnap.pipeline.learned import apply_overrides, lines_from_json
from specsnap.pipeline.match import signals
from specsnap.pipeline.textlines import TextLine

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
    """Thực hiện kế hoạch (caller commit). Ghi lại mẫu đã chuyển để hoàn tác được."""
    for p in plans:
        moved = list(
            (
                await session.execute(
                    select(TemplateSample.id).where(TemplateSample.template_id == p.source)
                )
            ).scalars()
        )
        await session.execute(
            update(TemplateSample)
            .where(TemplateSample.template_id == p.source)
            .values(template_id=p.target)
        )
        src = await session.get(ScreenTemplate, p.source)
        if src is not None:
            src.status = "disabled"
            src.settings = {**src.settings, "merged_into": p.target, "merged_samples": moved}


# ---------------------------------------------------------------- dọn kho có cổng (ADR-032)
@dataclass(frozen=True)
class Change:
    kind: str  # merge | merge_seed | retire
    source: str
    target: str | None = None
    target_name: str | None = None
    samples: int = 0
    similarity: float | None = None
    images_fixed: int = 0  # ảnh đã review chuyển sang đúng nhờ thay đổi này


@dataclass
class CleanupReport:
    before: Counter[str] = field(default_factory=Counter)
    after: Counter[str] = field(default_factory=Counter)
    applied: list[Change] = field(default_factory=list)
    rejected: list[tuple[Change, list[str]]] = field(default_factory=list)  # (thay đổi, job hỏng)


MAX_ROUNDS = 5
_VISION = object()  # chỉ để `select_profile` coi cổng Vision là mở: ảnh lạ → "vision"


async def reviewed_images(
    session: AsyncSession,
) -> list[tuple[str, list[TextLine], dict[str, Any]]]:
    """Mỗi ảnh khác nhau đã review: (job, text_lines, đáp án review cuối) — job mới nhất."""
    truth: dict[str, dict[str, Any]] = {}
    for job_id, values in await session.execute(
        select(Review.job_id, Review.values).order_by(Review.created_at)
    ):
        truth[job_id] = values
    seen: set[str] = set()
    out: list[tuple[str, list[TextLine], dict[str, Any]]] = []
    rows = await session.execute(
        select(ExtractionJob.id, ExtractionJob.image_sha256, ExtractionResult.text_lines)
        .join(ExtractionResult, ExtractionResult.job_id == ExtractionJob.id)
        .order_by(ExtractionJob.created_at.desc(), ExtractionJob.id.desc())
    )
    for job_id, sha, text_lines in rows:
        if job_id in truth and text_lines and sha not in seen:
            seen.add(sha)
            out.append((job_id, lines_from_json(text_lines), truth[job_id]))
    return out


async def score_images(
    session: AsyncSession, images: list[tuple[str, list[TextLine], dict[str, Any]]]
) -> dict[str, str]:
    """job → ok | wrong | vision theo kho template HIỆN TẠI của session (kể cả thay đổi chưa
    commit): matcher chọn profile như pipeline, trích bằng rule OCR, so đáp án."""
    from specsnap.pipeline import run

    store = await load_templates(session)
    out: dict[str, str] = {}
    for job_id, lines, truth in images:
        profile, _, _, source = run.select_profile(
            lines,
            _VISION,  # type: ignore[arg-type]
            store.learned,
            store.seed_fingerprints,
            store.info,
        )
        if profile is None or not run.supported(profile):
            out[job_id] = "vision"
            continue
        if (source or "").startswith("seed:"):
            ti = store.info.get(source or "")
            profile = apply_overrides(profile, ti.overrides if ti else None)
        got = run.extract_fields(lines, profile)
        ok = all(agrees(got[k]["value"], truth.get(k)) for k in ("in", "out"))
        out[job_id] = "ok" if ok else "wrong"
    return out


async def _good(session: AsyncSession, template_id: str) -> list[TemplateSample]:
    rows = await session.execute(
        select(TemplateSample).where(
            TemplateSample.template_id == template_id, TemplateSample.status.in_(GOOD_SAMPLES)
        )
    )
    return [s for s in rows.scalars() if s.text_lines]


def _explains(fields: dict[str, dict[str, Any]], samples: list[TemplateSample]) -> bool:
    return all(
        spec_reproduces(lines_from_json(s.text_lines or []), fields, s.truth) for s in samples
    )


async def plan_seed_merges(
    session: AsyncSession, min_sim: float = DEFAULT_MIN_SIM
) -> list[MergePlan]:
    """Template học tách từ seed (ADR-018) mà rule seed hiện tại (kèm lớp đè ADR-020) đã trích
    đúng MỌI mẫu tốt của nó → gộp về seed giống nhất (dấu vân tay ≥ `min_sim`)."""
    known = await known_templates(session)
    seeds = [
        k
        for k in known
        if k.row is not None and k.row.origin == "seed" and "in" in (k.fields or {})
    ]
    plans: list[MergePlan] = []
    for cand in known:
        if cand.row is None or cand.row.origin != "learned":
            continue
        mine = await _good(session, cand.row.id)
        if not mine:
            continue
        best: tuple[KnownTemplate, float] | None = None
        for seed in seeds:
            sim = _sim(seed, cand)
            if sim >= min_sim and (best is None or sim > best[1]) and _explains(seed.fields, mine):
                best = (seed, sim)
        if best is not None:
            assert best[0].row is not None
            plans.append(MergePlan(cand.row.id, best[0].row.id, len(mine), round(best[1], 3)))
    return plans


async def plan_retire(session: AsyncSession) -> list[str]:
    """Template học có mẫu tốt nhưng rule hiện tại không trích đúng mẫu nào trong đó."""
    out: list[str] = []
    for k in await known_templates(session):
        if k.row is None or k.row.origin != "learned":
            continue
        mine = await _good(session, k.row.id)
        if mine and not any(_explains(k.fields, [s]) for s in mine):
            out.append(k.row.id)
    return out


async def _apply_change(session: AsyncSession, ch: Change) -> Any:
    """Áp một thay đổi, trả trạng thái để hoàn tác."""
    src = await session.get(ScreenTemplate, ch.source)
    assert src is not None
    undo = (src.status, dict(src.settings))
    if ch.kind == "retire":
        src.status = "disabled"
        src.settings = {**src.settings, "retired": "rule_fails_own_samples"}
        await session.flush()
        return undo, []
    assert ch.target is not None
    moved = list(
        (
            await session.execute(
                select(TemplateSample.id).where(TemplateSample.template_id == ch.source)
            )
        ).scalars()
    )
    await session.execute(
        update(TemplateSample).where(TemplateSample.id.in_(moved)).values(template_id=ch.target)
    )
    src.status = "disabled"
    src.settings = {**src.settings, "merged_into": ch.target, "merged_samples": moved}
    await session.flush()
    return undo, moved


async def _revert(session: AsyncSession, ch: Change, state: Any) -> None:
    (status, settings), moved = state
    src = await session.get(ScreenTemplate, ch.source)
    assert src is not None
    src.status, src.settings = status, settings
    if moved:
        await session.execute(
            update(TemplateSample).where(TemplateSample.id.in_(moved)).values(template_id=ch.source)
        )
    await session.flush()


async def gated_cleanup(session: AsyncSession, min_sim: float = DEFAULT_MIN_SIM) -> CleanupReport:
    """Dọn kho template theo ba bước, mỗi thay đổi qua cổng "không tệ đi" (ADR-032):

    1. gộp template học trùng nhau (`plan_consolidation`);
    2. gộp template học về seed khi rule seed đã trích đúng mọi mẫu của nó;
    3. tắt template học có rule không còn trích đúng mẫu tốt nào của chính nó.

    Mỗi thay đổi được áp thử trong transaction của `session` rồi chấm lại MỌI ảnh đã review
    (matcher + rule thật). Có ảnh đang đúng bị hỏng (sai hoặc rơi về Vision) → hoàn tác thay đổi
    đó. Không ghi gì nếu caller không commit (chạy thử = rollback).
    """
    images = await reviewed_images(session)
    base = await score_images(session, images)
    rep = CleanupReport(before=Counter(base.values()))
    names = {t.id: t.name for t in (await session.execute(select(ScreenTemplate))).scalars()}

    async def attempt(ch: Change) -> None:
        nonlocal base
        state = await _apply_change(session, ch)
        new = await score_images(session, images)
        broken = [j for j, v in base.items() if v == "ok" and new.get(j) != "ok"]
        if broken:
            await _revert(session, ch, state)
            rep.rejected.append((ch, broken))
            return
        fixed = sum(1 for j, v in new.items() if v == "ok" and base.get(j) != "ok")
        rep.applied.append(
            Change(ch.kind, ch.source, ch.target, ch.target_name, ch.samples, ch.similarity, fixed)
        )
        base = new

    # Lặp tới điểm dừng: thay đổi ở bước sau (vd gộp về seed) có thể mở ra phép gộp mới ở bước
    # trước. Thay đổi đã bị cổng chặn không thử lại.
    tried: set[tuple[str, str, str | None]] = set()
    for _ in range(MAX_ROUNDS):
        done = len(rep.applied)
        todo = [
            Change("merge", p.source, p.target, None, p.samples, p.similarity)
            for p in await plan_consolidation(session, min_sim)
        ]
        for ch in todo:
            if (ch.kind, ch.source, ch.target) not in tried:
                tried.add((ch.kind, ch.source, ch.target))
                await attempt(ch)
        for p in await plan_seed_merges(session, min_sim):
            ch = Change(
                "merge_seed", p.source, p.target, names.get(p.target), p.samples, p.similarity
            )
            if (ch.kind, ch.source, ch.target) not in tried:
                tried.add((ch.kind, ch.source, ch.target))
                await attempt(ch)
        for tid in await plan_retire(session):
            if ("retire", tid, None) not in tried:
                tried.add(("retire", tid, None))
                await attempt(Change("retire", tid))
        if len(rep.applied) == done:
            break
    rep.after = Counter(base.values())
    return rep
