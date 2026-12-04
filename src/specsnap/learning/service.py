"""Vòng học (ADR-010): xác nhận/sửa của người dùng → mẫu → template.

Quy tắc bất biến: số khách gửi CHỈ để học; chỉ học khi số khớp đúng một ô OCR thực sự đọc được
(`localize`); template mới/sửa phải trích đúng mọi mẫu đã xác nhận trước đó (hồi quy, không LLM).
Hạn chế v1: chưa dùng `BEGIN IMMEDIATE` (ADR-011 mục 6) — hai review đồng thời trên cùng template
có thể làm sai `recent_outcomes`; chưa xử lý lại ảnh sau khi `learned` (revision + 1).
"""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.core.ids import new_id
from specsnap.db.models import (
    ExtractionJob,
    ExtractionResult,
    ScreenTemplate,
    TemplateSample,
    TemplateVersion,
)
from specsnap.learning.derive import agrees, derive_field, spec_reproduces
from specsnap.learning.localize import Localized, localize
from specsnap.pipeline.fingerprint import Fingerprint, compute
from specsnap.pipeline.learned import LearnedTemplate, lines_from_json
from specsnap.pipeline.textlines import TextLine

DEFAULT_N = 5
DEFAULT_K = 5
KEEP_OUTCOMES = 50
ACTIVE_STATUSES = ("learning", "auto", "relearning")


def _outcome(outcome: str, template: ScreenTemplate | None = None, **extra: Any) -> dict[str, Any]:
    return {
        "outcome": outcome,
        "template_id": template.id if template else None,
        "template_status": template.status if template else None,
        **extra,
    }


def _push(tpl: ScreenTemplate, what: str) -> None:
    tpl.recent_outcomes = [*tpl.recent_outcomes, what][-KEEP_OUTCOMES:]


def _maybe_promote(tpl: ScreenTemplate) -> None:
    """`learning` → `auto` khi trong n lần gần nhất có ≥ k lần xác nhận đúng (ADR-010 mục 3)."""
    n = int(tpl.settings.get("n", DEFAULT_N))
    k = int(tpl.settings.get("k", DEFAULT_K))
    recent = tpl.recent_outcomes[-n:]
    if tpl.status == "learning" and len(recent) >= n and recent.count("confirm") >= k:
        tpl.status = "auto"


async def _ensure_seed(session: AsyncSession, label: str) -> ScreenTemplate:
    tpl = (
        await session.execute(
            select(ScreenTemplate).where(
                ScreenTemplate.origin == "seed", ScreenTemplate.name == label
            )
        )
    ).scalar_one_or_none()
    if tpl is None:
        tpl = ScreenTemplate(
            id=new_id("tpl"),
            name=label,
            origin="seed",
            status="learning",
            fingerprint={},
            settings={"n": DEFAULT_N, "k": DEFAULT_K},
            recent_outcomes=[],
        )
        session.add(tpl)
        await session.flush()
    return tpl


def _add_sample(
    session: AsyncSession,
    job: ExtractionJob,
    result: ExtractionResult,
    tpl: ScreenTemplate | None,
    status: str,
    values: dict[str, Any],
    located: dict[str, Any] | None = None,
) -> None:
    session.add(
        TemplateSample(
            id=new_id("smp"),
            template_id=tpl.id if tpl else None,
            job_id=job.id,
            status=status,
            truth=values,
            located=located,
            text_lines=result.text_lines,
        )
    )


def _located_json(loc: dict[str, Localized]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in loc.items():
        out[k] = {
            "status": v.status,
            "text": v.cell.text if v.cell else None,
            "bbox": [v.cell.x0, v.cell.y0, v.cell.x1, v.cell.y1] if v.cell else None,
            "unit": v.unit,
            "rounding": v.rounding,
        }
    return out


async def learn_from_review(
    session: AsyncSession,
    job: ExtractionJob,
    result: ExtractionResult,
    values: dict[str, Any],
    kind: str,
) -> dict[str, Any]:
    """Trả `learning` object (API.md §5.5). Caller commit."""
    lines = lines_from_json(result.text_lines) if result.text_lines else []
    source = result.profile_source or ""
    tpl: ScreenTemplate | None = None
    if source.startswith("learned:"):
        tpl = await session.get(ScreenTemplate, source.split(":")[1])
    elif source.startswith("seed:"):
        tpl = await _ensure_seed(session, source.split(":", 1)[1])
    if (
        tpl is not None
        and kind == "correct"
        and all(agrees(result.fields.get(k, {}).get("value"), values[k]) for k in ("in", "out"))
    ):
        kind = "confirm"  # "sửa" ra đúng số máy đã đọc = xác nhận, không học lại (tránh vòng lặp)
    sample_status = "confirmed" if kind == "confirm" else "corrected"
    what = "confirm" if kind == "confirm" else "correct"

    # Xác nhận đúng trên template đã có: củng cố, không cần định vị lại (số có thể do Vision đọc).
    if tpl is not None and kind == "confirm":
        _add_sample(session, job, result, tpl, sample_status, values)
        _push(tpl, what)
        _maybe_promote(tpl)
        job.template_id = tpl.id
        return _outcome("reinforced", tpl)

    if not lines:
        _add_sample(session, job, result, tpl, "unlocalized", values)
        return _outcome("unlocalized", tpl, reason="no_text_lines")

    loc = {k: localize(lines, values[k]) for k in ("in", "out")}
    located = _located_json(loc)
    statuses = {v.status for v in loc.values()}
    cells_same = (
        loc["in"].cell is not None
        and loc["out"].cell is not None
        and loc["in"].cell.box == loc["out"].cell.box
    )
    if "none" in statuses:
        _add_sample(session, job, result, tpl, "unlocalized", values, located)
        return _outcome("unlocalized", tpl, reason="value_not_read_by_ocr")
    if "ambiguous" in statuses or cells_same:
        _add_sample(session, job, result, tpl, "ambiguous", values, located)
        return _outcome("ambiguous", tpl, reason="value_matches_several_cells")

    fields: dict[str, dict[str, Any]] = {}
    for k in ("in", "out"):
        cell = loc[k].cell
        assert cell is not None
        spec = derive_field(lines, cell, loc[k].rounding, loc[k].unit)
        if spec is None:
            _add_sample(session, job, result, tpl, "unlocalized", values, located)
            return _outcome("unlocalized", tpl, reason="cannot_derive_rule")
        fields[k] = spec

    if tpl is not None and tpl.origin == "seed":
        # Template seed viết tay không tự sửa (ADR-010: sửa seed do người nội bộ).
        _add_sample(session, job, result, tpl, sample_status, values, located)
        _push(tpl, what)
        tpl.status = "learning"
        return _outcome("recorded", tpl, reason="seed_template_not_auto_edited")

    if tpl is not None:
        # Hồi quy không LLM: spec mới phải đúng trên mọi mẫu đã xác nhận trước đó + mẫu này.
        prior = (
            (
                await session.execute(
                    select(TemplateSample).where(
                        TemplateSample.template_id == tpl.id,
                        TemplateSample.status.in_(("confirmed", "corrected")),
                    )
                )
            )
            .scalars()
            .all()
        )
        for s in prior:
            if s.text_lines and not spec_reproduces(lines_from_json(s.text_lines), fields, s.truth):
                _add_sample(session, job, result, tpl, "conflict", values, located)
                return _outcome("conflict", tpl, reason="regression_failed")
        latest = (
            await session.execute(
                select(TemplateVersion.version)
                .where(TemplateVersion.template_id == tpl.id)
                .order_by(TemplateVersion.version.desc())
                .limit(1)
            )
        ).scalar_one()
        version = latest + 1
        _add_sample(session, job, result, tpl, sample_status, values, located)
        _push(tpl, what)
        tpl.status = "learning"
    else:
        tpl = ScreenTemplate(
            id=new_id("tpl"),
            name=None,
            origin="learned",
            status="learning",
            fingerprint=compute(lines).to_dict(),
            settings={"n": DEFAULT_N, "k": DEFAULT_K},
            recent_outcomes=[what],
        )
        session.add(tpl)
        await session.flush()
        version = 1
        _add_sample(session, job, result, tpl, sample_status, values, located)
    session.add(
        TemplateVersion(
            template_id=tpl.id,
            version=version,
            spec={"fields": fields},
            change_reason=f"learned from review of {job.id}",
            regression={"checked": True},
        )
    )
    job.template_id = tpl.id
    job.template_version = version
    reprocessed = _reprocess(job, result, tpl, version, fields, lines, values)
    return _outcome("learned", tpl, template_version=version, reprocessed=reprocessed)


def _reprocess(
    job: ExtractionJob,
    result: ExtractionResult,
    tpl: ScreenTemplate,
    version: int,
    spec_fields: dict[str, dict[str, Any]],
    lines: list[TextLine],
    values: dict[str, Any],
) -> bool:
    """Xử lý lại CÙNG ảnh bằng template vừa học (revision + 1), dùng `text_lines` đã lưu.

    Không chạy lại OCR/Vision. Chỉ áp dụng nếu template mới thật sự cho ra số người dùng đã
    xác nhận (nếu không, giữ nguyên kết quả cũ). Kết quả mới vẫn cần người dùng xác nhận lại.
    """
    from specsnap.pipeline.run import extract_fields

    if not spec_reproduces(lines, spec_fields, values):
        return False
    new_fields = extract_fields(lines, {"fields": spec_fields})
    for f in new_fields.values():
        f["status"] = "needs_review" if f["status"] != "unreadable" else "unreadable"
        f["reasons"] += [
            "screen_auto_matched",
            "reprocessed_after_learning",
            "pipeline_v1_unscored",
            "screen_not_cropped",
        ]
    before = {k: result.fields.get(k, {}).get("value") for k in ("in", "out")}
    job.revision += 1
    result.fields = new_fields
    result.profile_source = f"learned:{tpl.id}:{version}"
    result.checks = [
        *result.checks,
        {
            "check": "reprocessed",
            "passed": True,
            "detail": f"revision {job.revision} sau khi học template {tpl.id} v{version}; "
            f"trước đó in={before['in']} out={before['out']}",
        },
    ]
    job.confirmation_required = True  # API.md §5.5: xác nhận lại kết quả mới
    job.confirmation_reason = "learning"
    return True


async def load_learned_templates(session: AsyncSession) -> list[LearnedTemplate]:
    """Template tự học đang dùng (phiên bản mới nhất) cho `match` — một truy vấn, không N+1."""
    latest = (
        select(TemplateVersion.template_id, func.max(TemplateVersion.version).label("v"))
        .group_by(TemplateVersion.template_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(ScreenTemplate, TemplateVersion)
            .join(latest, latest.c.template_id == ScreenTemplate.id)
            .join(
                TemplateVersion,
                (TemplateVersion.template_id == latest.c.template_id)
                & (TemplateVersion.version == latest.c.v),
            )
            .where(ScreenTemplate.origin == "learned", ScreenTemplate.status.in_(ACTIVE_STATUSES))
            .order_by(ScreenTemplate.created_at, ScreenTemplate.id)
        )
    ).all()
    return [
        LearnedTemplate(t.id, v.version, Fingerprint.from_dict(t.fingerprint), v.spec["fields"])
        for t, v in rows
        if t.fingerprint
    ]


async def _learned_stamp(session: AsyncSession) -> tuple[Any, ...]:
    """Dấu thay đổi rẻ của kho template tự học: số template + lần sửa cuối + số phiên bản.

    Template mới, đổi trạng thái (onupdate `updated_at`) hay thêm phiên bản đều đổi dấu này.
    """
    learned = ScreenTemplate.origin == "learned"
    row = (
        await session.execute(
            select(
                select(func.count()).select_from(ScreenTemplate).where(learned).scalar_subquery(),
                select(func.max(ScreenTemplate.updated_at)).where(learned).scalar_subquery(),
                select(func.count()).select_from(TemplateVersion).scalar_subquery(),
            )
        )
    ).one()
    return tuple(row)


class LearnedTemplateCache:
    """Giữ danh sách template tự học giữa các job; chỉ nạp lại khi dấu thay đổi (1 truy vấn rẻ).

    Worker gọi `get` mỗi job thay vì nạp lại toàn bộ kho và parse lại dấu vân tay.
    """

    def __init__(self) -> None:
        self._stamp: tuple[Any, ...] | None = None
        self._items: list[LearnedTemplate] = []

    async def get(self, session: AsyncSession) -> list[LearnedTemplate]:
        stamp = await _learned_stamp(session)
        if stamp != self._stamp:
            self._items = await load_learned_templates(session)
            self._stamp = stamp
        return self._items
