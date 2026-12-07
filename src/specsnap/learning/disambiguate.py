"""Test competing OCR locations against earlier, independently reviewed images."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.db.models import ExtractionJob, ExtractionResult
from specsnap.learning.derive import agrees, derive_field, same_value
from specsnap.learning.localize import Localized
from specsnap.pipeline.fingerprint import compute
from specsnap.pipeline.learned import lines_from_json
from specsnap.pipeline.locators import REGISTRY
from specsnap.pipeline.match import DEFAULT_ACCEPT, signals
from specsnap.pipeline.normalize import normalize
from specsnap.pipeline.textlines import TextLine, screen_group_key

Example = tuple[list[TextLine], dict[str, Any]]


MAX_EXAMPLES = 120


async def prior_examples(
    session: AsyncSession, job: ExtractionJob, lines: list[TextLine]
) -> list[Example]:
    """Only earlier completed reviews, scoped to the org; repeated uploads give no new evidence."""
    group = screen_group_key(line.text for line in lines)
    if group is None:
        return []
    rows = await session.stream(
        select(ExtractionJob.image_sha256, ExtractionResult.text_lines, ExtractionResult.final)
        .join(ExtractionJob, ExtractionJob.id == ExtractionResult.job_id)
        .where(
            ExtractionJob.org_id == job.org_id,
            ExtractionResult.screen_group_key == group,
            ExtractionJob.image_sha256 != job.image_sha256,
            func.json_extract(ExtractionResult.final, "$.source") == "human",
        )
        .order_by(ExtractionJob.created_at.desc(), ExtractionJob.id.desc())
        .execution_options(yield_per=MAX_EXAMPLES)
    )
    fp = compute(lines)
    examples: list[Example] = []
    seen: set[str] = set()
    try:
        async for sha, stored, truth in rows:
            if sha in seen or not stored or not truth:
                continue
            other = lines_from_json(stored)
            if signals(fp, compute(other)).score() < DEFAULT_ACCEPT:
                continue
            examples.append((other, truth))
            seen.add(sha)
            if len(examples) == MAX_EXAMPLES:
                break
    finally:
        await rows.close()
    return examples


def _fits(spec: dict[str, Any], lines: list[TextLine], truth: Any) -> bool | None:
    hit = REGISTRY[spec["locator"]](lines, spec)
    if hit.line is None or hit.reasons:
        return None
    number = normalize(
        hit.line.text, raw_format=spec["raw_format"], unit=spec["unit"], rounding=spec["rounding"]
    )
    if number.value is None:
        return None
    if "rounding_unknown" in number.reasons:
        return None if agrees(number.value, truth) else False
    return same_value(number.value, truth)


def resolve_locations(
    locations: dict[str, Localized], lines: list[TextLine], history: Sequence[Example]
) -> dict[str, Localized]:
    """A missing reading cannot eliminate a rival. Only a measured contradiction can do so."""
    if not history:
        return locations
    resolved = dict(locations)
    common_examples = set(range(len(history)))
    for field, loc in locations.items():
        survivors = []
        for candidate in loc.candidates:
            single = candidate.localized()
            spec = derive_field(lines, candidate.cell, single.rounding, single.unit)
            evidence = [_fits(spec, old, truth[field]) for old, truth in history] if spec else []
            if False not in evidence:
                survivors.append((single, {i for i, fit in enumerate(evidence) if fit is True}))
        if len(survivors) != 1:
            return locations
        resolved[field], supporting = survivors[0]
        common_examples.intersection_update(supporting)
    # At least one independent review must support the pair, including the field that
    # may already have been unique on the current image.
    return resolved if common_examples else locations
