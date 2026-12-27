"""Vòng học của thẻ màn hình (ADR-045).

Phần đồng bộ (trong request review) chỉ cập nhật đơn vị/làm tròn và mẫu đã xác nhận. Viết lại
thẻ cần gọi model nên chạy nền sau khi trả lời. Số khách gửi chỉ dùng để học và kiểm hồi quy:
không bao giờ nằm trong chữ của thẻ.
"""

import asyncio
import logging
import re
from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool

from specsnap.core.config import Settings
from specsnap.core.ids import new_id
from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionJob, ExtractionResult, Organization, ScreenCard
from specsnap.db.session import configure_sqlite
from specsnap.db.usage import VisionUsage
from specsnap.learning.rounding import consistent_modes, decide, unrounded
from specsnap.pipeline import card_reader
from specsnap.pipeline.card_reader import MAX_CARD_CHARS, Card, CardReading
from specsnap.storage.base import ObjectStore

log = logging.getLogger(__name__)

MAX_CARDS = 40
MAX_SAMPLES = 10
CHECK_SAMPLES = 3
FIELDS = ("in", "out")


def _rows(org_id: str) -> Any:
    return (
        select(ScreenCard)
        .where(ScreenCard.org_id == org_id)
        .order_by(ScreenCard.updated_at.desc())
        .limit(MAX_CARDS)
    )


async def load_cards(session: AsyncSession, org_id: str) -> list[Card]:
    rows = (await session.execute(_rows(org_id))).scalars().all()
    # Thứ tự cố định theo tên để prefix của lời nhắc (prompt cache) ổn định.
    return sorted((Card(r.slug, r.text, r.rules) for r in rows), key=lambda c: c.slug)


def evidence(raw: str | None, truth: Any, unit: str | None) -> tuple[str, frozenset[str]] | None:
    """Đơn vị + cách làm tròn khiến chuỗi model đọc khớp số đã xác nhận; None = đọc sai."""
    if not raw or truth is None:
        return None
    want = Decimal(str(truth))
    units = [unit] if unit else []
    units += [u for u in ("dollar", "cent") if u != unit]
    for u in units:
        if u == "cent" and "." in raw:
            continue
        value = unrounded(raw, u)
        if value is not None and (modes := consistent_modes(value, want)):
            return u, modes
    return None


def learn_rules(
    rules: dict[str, Any], raws: dict[str, str | None], values: dict[str, Any]
) -> tuple[dict[str, Any], bool]:
    """(quy tắc mới, cả hai trường đọc đúng)."""
    out = dict(rules)
    right = True
    for name in FIELDS:
        old = out.get(name) or {}
        found = evidence(raws.get(name), values.get(name), old.get("unit"))
        if found is None:
            right = False
            continue
        unit, modes = found
        if old.get("unit") == unit and old.get("modes"):
            modes = modes & frozenset(old["modes"]) or modes
        mode = decide(modes)
        out[name] = {
            "unit": unit,
            "rounding": mode if mode and mode != "conflict" else "unknown",
            "modes": sorted(modes),
        }
    return out, right


def _sample(job_id: str, values: dict[str, Any]) -> dict[str, Any]:
    return {"job_id": job_id, "in": str(values["in"]), "out": str(values["out"])}


def _with_sample(
    samples: Sequence[dict[str, Any]], job_id: str, values: dict[str, Any]
) -> list[dict[str, Any]]:
    kept = [s for s in samples if s["job_id"] != job_id]
    return [*kept, _sample(job_id, values)][-MAX_SAMPLES:]


async def review_card(
    session: AsyncSession, job: ExtractionJob, result: ExtractionResult, values: dict[str, Any]
) -> str:
    """`card_confirmed` = đọc đúng theo thẻ, chỉ cập nhật; `card_queued` = cần viết thẻ."""
    slug = (result.profile_source or "").split(":", 1)[1]
    if not slug:
        return "card_queued"
    row = await session.scalar(select(ScreenCard).filter_by(org_id=job.org_id, slug=slug))
    if row is None:
        return "card_queued"
    raws = {n: (result.fields.get(n) or {}).get("raw") for n in FIELDS}
    rules, right = learn_rules(row.rules, raws, values)
    row.rules = rules
    if not right:
        return "card_queued"
    row.samples = _with_sample(row.samples, job.id, values)
    return "card_confirmed"


def leaks(card_text: str, values: dict[str, Any]) -> bool:
    """Thẻ nhắc lại con số đã xác nhận (cả dạng cent) → bỏ, không được lưu."""
    digits = re.sub(r"(?<=\d),(?=\d{3})", "", card_text)
    for name in FIELDS:
        whole = int(Decimal(str(values[name])))
        if whole >= 100 and re.search(rf"(?<!\d){whole}(\d{{2}})?(?!\d)", digits):
            return True
    return False


def _usage_engine(settings: Settings) -> Any:
    engine = create_engine(make_url(settings.db_url).set(drivername="sqlite"), poolclass=NullPool)
    configure_sqlite(engine)
    return engine


async def write_card(
    settings: Settings,
    sessions: async_sessionmaker[AsyncSession],
    store: ObjectStore,
    job_id: str,
    values: dict[str, Any],
) -> None:
    """Chạy nền sau review. Mọi lỗi chỉ ghi log: thẻ cũ giữ nguyên, review đã được lưu."""
    try:
        await _write_card(settings, sessions, store, job_id, values)
    except Exception:  # noqa: BLE001
        log.exception("Cannot write screen card for %s", job_id)


async def _write_card(
    settings: Settings,
    sessions: async_sessionmaker[AsyncSession],
    store: ObjectStore,
    job_id: str,
    values: dict[str, Any],
) -> None:
    async with sessions() as session:
        job = await session.get(ExtractionJob, job_id)
        result = await session.get(ExtractionResult, job_id)
        if job is None or result is None or job.original_object_key is None:
            return
        org = await session.get(Organization, job.org_id)
        reader = card_reader.build_card_reader(settings, org.settings if org else {})
        if reader is None:
            return
        cards = await load_cards(session, job.org_id)
        org_id, key, attempt = job.org_id, job.original_object_key, job.attempts
        raws = {n: (result.fields.get(n) or {}).get("raw") for n in FIELDS}
    reader = reader.with_usage(VisionUsage(_usage_engine(settings), job_id, attempt))
    image = await store.get(key)
    slug, card_text = await asyncio.to_thread(reader.write, image, values, cards)
    if not slug or not card_text or len(card_text) > MAX_CARD_CHARS or leaks(card_text, values):
        log.warning("card for %s rejected (empty, too long, or contains a value)", job_id)
        return

    async with sessions() as session:
        row = await session.scalar(select(ScreenCard).filter_by(org_id=org_id, slug=slug))
        old_rules = dict(row.rules) if row else {}
        samples = list(row.samples) if row else []
        keys = {}
        for s in [s for s in samples if s["job_id"] != job_id][-CHECK_SAMPLES:]:
            other = await session.get(ExtractionJob, s["job_id"])
            if other is not None and other.original_object_key:
                keys[s["job_id"]] = (other.original_object_key, s)
    rules, _ = learn_rules(old_rules, raws, values)
    draft = Card(slug, card_text, rules)
    trial = [c for c in cards if c.slug != slug] + [draft]
    for sample_key, sample in keys.values():
        try:
            earlier = await store.get(sample_key)
        except Exception:  # noqa: BLE001 — ảnh đã hết hạn lưu thì không kiểm được mẫu này
            continue
        reading: CardReading = await asyncio.to_thread(reader.read, earlier, trial)
        _, right = learn_rules(rules, {"in": reading.in_raw, "out": reading.out_raw}, sample)
        if not right:
            log.warning("card %s not updated: it misreads confirmed job %s", slug, sample_key)
            return

    async with sessions() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        row = await session.scalar(select(ScreenCard).filter_by(org_id=org_id, slug=slug))
        if row is None:
            row = ScreenCard(
                id=new_id("card"), org_id=org_id, slug=slug, version=0, rules={}, samples=[]
            )
            session.add(row)
        final = replace(draft, rules=learn_rules(row.rules, raws, values)[0])
        row.text = final.text
        row.rules = final.rules
        row.samples = _with_sample(row.samples, job_id, values)
        row.version += 1
        row.updated_at = utcnow()
        await session.commit()
