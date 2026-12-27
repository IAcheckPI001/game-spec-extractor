"""Vòng học (ADR-010): xác nhận/sửa của người dùng → mẫu → template.

Quy tắc bất biến: số khách gửi CHỈ để học; chỉ học khi số khớp đúng một ô OCR thực sự đọc được
(`localize`); template mới/sửa phải trích đúng mọi mẫu đã xác nhận trước đó (hồi quy, không LLM).
ADR-018: mỗi template nhớ dấu vân tay của các mẫu tốt; số đúng mà template sẵn có trích được →
gắn mẫu vào template đó (`linked`) thay vì học template trùng.
API giữ khóa ghi SQLite từ trước khi đọc job để tuần tự hóa review (ADR-036).
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.core.ids import new_id
from specsnap.db.models import (
    ExtractionJob,
    ExtractionResult,
    Organization,
    Review,
    ScreenTemplate,
    TemplateSample,
    TemplateVersion,
)
from specsnap.learning.cards import review_card
from specsnap.learning.derive import derive_field, pair_location, spec_reproduces
from specsnap.learning.disambiguate import prior_examples, resolve_locations
from specsnap.learning.localize import Localized, localize, pair_up
from specsnap.learning.rounding import (
    FIELDS,
    MODES,
    classify,
    consistent_modes,
    evidence,
    plan,
    unrounded,
    with_rounding,
)
from specsnap.pipeline.fingerprint import Fingerprint, compute
from specsnap.pipeline.learned import (
    LearnedTemplate,
    TemplateInfo,
    TemplateStore,
    apply_overrides,
    lines_from_json,
    rule_hash,
)
from specsnap.pipeline.locators import NUMERIC
from specsnap.pipeline.match import signals
from specsnap.pipeline.run import (
    clean_extraction,
    extract_fields,
    load_fingerprint_store,
    load_profile,
    supported,
)
from specsnap.pipeline.textlines import TextLine, group_rows, screen_group_key
from specsnap.pipeline.vision_rows import VisionRows, learn_spec, predict

DEFAULT_N = 10  # ADR-035: learning → auto cần 10/10 lần OCR trích đúng
DEFAULT_K = 10
RELEARN_N = 3  # ADR-035: relearning (bị sửa khi đã auto) → auto cần 3/3
KEEP_OUTCOMES = 50
ACTIVE_STATUSES = ("learning", "auto", "relearning")
GOOD_SAMPLES = ("confirmed", "corrected")
MAX_SAMPLE_FPS = 15  # dấu vân tay cộng thêm tối đa / template (mẫu mới nhất) — ADR-018
LINK_MIN = 0.40  # độ giống tối thiểu để gắn mẫu vào template sẵn có trích đúng số
MERGE_MIN = 0.6  # template học gần giống: thêm phiên bản thay vì tạo template mới (replay)


def _outcome(outcome: str, template: ScreenTemplate | None = None, **extra: Any) -> dict[str, Any]:
    return {
        "outcome": outcome,
        "template_id": template.id if template else None,
        "template_status": template.status if template else None,
        **extra,
    }


def _push(tpl: ScreenTemplate, what: str) -> None:
    tpl.recent_outcomes = [*tpl.recent_outcomes, what][-KEEP_OUTCOMES:]


def required_confirmations(tpl: ScreenTemplate) -> int:
    """A custom policy may require a longer streak, never fewer than ten."""
    if tpl.status == "relearning" or (
        tpl.status == "auto" and tpl.settings.get("qualified_after") == RELEARN_N
    ):
        return RELEARN_N
    return max(DEFAULT_N, int(tpl.settings.get("n", DEFAULT_N)))


def _maybe_promote(tpl: ScreenTemplate) -> None:
    """Require an uninterrupted sequence of first-pass predictions."""
    if tpl.status not in ("learning", "relearning"):
        return
    n = required_confirmations(tpl)
    if tpl.recent_outcomes[-n:] == ["confirm"] * n:
        tpl.status = "auto"
        tpl.settings = {**tpl.settings, "qualified_after": n}


def _demote(tpl: ScreenTemplate) -> None:
    """Người dùng sửa số (ADR-035): `auto`/`relearning` → `relearning`; `learning` giữ nguyên."""
    tpl.learning_epoch = (tpl.learning_epoch or 0) + 1
    tpl.ocr_rule_hash = None
    tpl.recent_outcomes = ["correct"]
    tpl.settings = {
        k: v for k, v in tpl.settings.items() if k not in ("decimal_fields", "qualified_after")
    }
    if tpl.status in ("auto", "relearning"):
        tpl.status = "relearning"
    elif tpl.status != "disabled":
        tpl.status = "learning"


async def current_prediction(
    session: AsyncSession, tpl: ScreenTemplate, prediction: dict[str, Any]
) -> bool:
    """Only the exact rule and learning epoch that produced the values can use them."""
    if tpl.status not in ACTIVE_STATUSES or prediction.get("epoch") != tpl.learning_epoch:
        return False
    fields, _ = await _current_fields(session, tpl)
    if not supported({"fields": fields}):
        return False
    if tpl.origin == "seed":
        source = f"seed:{tpl.name}"
    else:
        source = f"learned:{tpl.id}:{await _new_version(session, tpl) - 1}"
    return prediction.get("source") == source and prediction.get("rule") == rule_hash(
        source, fields
    )


async def _seen_image(session: AsyncSession, job: ExtractionJob) -> bool:
    """A reviewed image cannot become fresh evidence by changing jobs or templates."""
    hit = await session.scalar(
        select(TemplateSample.id)
        .join(ExtractionJob, ExtractionJob.id == TemplateSample.job_id)
        .where(
            ExtractionJob.image_sha256 == job.image_sha256,  # gồm cả review lại chính job này
        )
        .limit(1)
    )
    return hit is not None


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


def _row_label(lines: list[TextLine], cell: TextLine) -> str:
    """Chữ nhãn của hàng chứa ô, dùng trong danh sách ứng viên của API."""
    for row in group_rows(lines):
        if any(t.box == cell.box for t in row):
            return " ".join(
                t.text for t in row if t.box != cell.box and not NUMERIC.fullmatch(t.text.strip())
            )
    return ""


def _candidates_json(lines: list[TextLine], loc: Localized) -> list[dict[str, Any]]:
    """Ứng viên khi mơ hồ, giữ dạng phản hồi của client v1 (ADR-017, ADR-022)."""
    seen: dict[int, dict[str, Any]] = {}
    for c in loc.candidates:
        item = seen.get(c.line)
        if item is None:
            seen[c.line] = {
                "line": c.line,
                "text": c.cell.text,
                "row": _row_label(lines, c.cell),
                "units": [c.unit],
                "bbox": [c.cell.x0, c.cell.y0, c.cell.x1, c.cell.y1],
            }
        elif c.unit not in item["units"]:
            item["units"].append(c.unit)
    return list(seen.values())


class CellError(ValueError):
    """Ô người dùng chọn không hợp lệ; `field` = in|out (route trả 400 `cells.<field>`)."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


def check_cells(result: ExtractionResult, values: dict[str, Any], cells: dict[str, int]) -> None:
    """Kiểm `cells` trước khi ghi review (ADR-017 mục 2): dòng có thật và số khớp ô đó đúng một
    cách hiểu. Không hợp lệ → `CellError`."""
    lines = lines_from_json(result.text_lines) if result.text_lines else []
    if cells.get("in") is not None and cells.get("in") == cells.get("out"):
        raise CellError("out", "IN và OUT không thể cùng một ô")
    for k, idx in cells.items():
        if not lines:
            raise CellError(k, "Job không còn text_lines để chọn ô")
        if not 0 <= idx < len(lines):
            raise CellError(k, f"Ô {idx} không tồn tại (có {len(lines)} dòng)")
        loc = localize(lines, values[k], line=idx)
        if loc.status == "none":
            raise CellError(
                k, f"Số {values[k]} không khớp chữ OCR đọc trong ô đã chọn ('{lines[idx].text}')"
            )
        if loc.status == "ambiguous":
            raise CellError(k, f"Số {values[k]} khớp ô đã chọn theo nhiều cách hiểu đơn vị")


# ---------------------------------------------------------------- template đã biết (ADR-018)
@dataclass
class KnownTemplate:
    """Template có rule chạy được trên `text_lines`: learned đang dùng hoặc seed có locator OCR.

    `row` None = seed chưa có bản ghi trong DB (tạo khi cần bằng `_ensure_seed`).
    """

    source: str  # "learned:<id>:<v>" | "seed:<nhãn>"
    fields: dict[str, dict[str, Any]]
    fingerprints: list[Fingerprint]
    row: ScreenTemplate | None
    version: int | None = None
    name: str | None = None

    @property
    def template_id(self) -> str | None:
        return self.row.id if self.row is not None else None


def _good_sample_lines(
    sample: TemplateSample, fields: dict[str, dict[str, Any]] | None
) -> list[TextLine] | None:
    """Mẫu tốt cho dấu vân tay của template: đã xác nhận, hoặc rule hiện tại trích đúng đáp án.

    Mẫu `corrected` mà rule không giải thích (vd seed bị nhận nhầm rồi người dùng sửa) KHÔNG được
    cộng vào — nếu không dấu vân tay của màn hình khác sẽ kéo ảnh sai loại về template này.
    """
    if not sample.text_lines:
        return None
    lines = lines_from_json(sample.text_lines)
    if sample.status == "confirmed":
        return lines
    if fields is not None and spec_reproduces(lines, fields, sample.truth):
        return lines
    return None


async def _sample_fingerprints(
    session: AsyncSession, specs: dict[str, dict[str, dict[str, Any]] | None]
) -> dict[str, list[Fingerprint]]:
    """template_id → dấu vân tay của tối đa `MAX_SAMPLE_FPS` mẫu tốt mới nhất."""
    if not specs:
        return {}
    rows = (
        (
            await session.execute(
                select(TemplateSample)
                .where(
                    TemplateSample.template_id.in_(list(specs)),
                    TemplateSample.status.in_(GOOD_SAMPLES),
                )
                .order_by(TemplateSample.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    out: dict[str, list[Fingerprint]] = {}
    for s in rows:
        assert s.template_id is not None
        got = out.setdefault(s.template_id, [])
        if len(got) >= MAX_SAMPLE_FPS:
            continue
        lines = _good_sample_lines(s, specs[s.template_id])
        if lines:
            got.append(compute(lines))
    return out


async def _latest_learned(session: AsyncSession) -> list[tuple[ScreenTemplate, TemplateVersion]]:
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
    return [(t, v) for t, v in rows if t.fingerprint]


async def _seed_rows(session: AsyncSession) -> dict[str, ScreenTemplate]:
    rows = (
        (await session.execute(select(ScreenTemplate).where(ScreenTemplate.origin == "seed")))
        .scalars()
        .all()
    )
    return {t.name: t for t in rows if t.name and t.status != "disabled"}


async def known_templates(session: AsyncSession) -> list[KnownTemplate]:
    """Mọi template có rule OCR chạy được (learned đang dùng + seed có locator), kèm dấu vân tay
    nhiều mẫu. Dùng khi học (gắn mẫu, gộp gần trùng) và khi nạp kho cho pipeline."""
    learned = await _latest_learned(session)
    seeds = await _seed_rows(session)
    seed_specs: dict[str, dict[str, Any] | None] = {}
    for label in set(load_fingerprint_store()) | set(seeds):
        p = load_profile(label)
        seed_specs[label] = p["fields"] if p is not None and supported(p) else None
    specs: dict[str, dict[str, dict[str, Any]] | None] = {
        t.id: v.spec["fields"] for t, v in learned
    }
    for label, row in seeds.items():
        specs[row.id] = seed_specs.get(label)
    extra = await _sample_fingerprints(session, specs)
    out = [
        KnownTemplate(
            source=f"learned:{t.id}:{v.version}",
            fields=v.spec["fields"],
            fingerprints=[Fingerprint.from_dict(t.fingerprint), *extra.get(t.id, [])],
            row=t,
            version=v.version,
        )
        for t, v in learned
    ]
    packaged = load_fingerprint_store()
    for label, fields in sorted(seed_specs.items()):
        seed_row = seeds.get(label)
        fps = [*packaged.get(label, []), *(extra.get(seed_row.id, []) if seed_row else [])]
        if fields and seed_row is not None:  # lớp đè làm tròn học từ review (ADR-020)
            fields = apply_overrides({"fields": fields}, seed_row.settings.get("overrides"))[
                "fields"
            ]
        out.append(
            KnownTemplate(
                source=f"seed:{label}",
                fields=fields or {},
                fingerprints=fps,
                row=seed_row,
                name=label,
            )
        )
    return out


async def load_templates(session: AsyncSession) -> TemplateStore:
    """Kho cho pipeline: template tự học (phiên bản mới nhất, nhiều dấu vân tay) + dấu vân tay cộng
    thêm cho seed từ mẫu đã xác nhận (ADR-018)."""
    known = await known_templates(session)
    packaged = load_fingerprint_store()
    learned = tuple(
        LearnedTemplate(k.row.id, k.version, tuple(k.fingerprints), k.fields)
        for k in known
        if k.row is not None and k.version is not None
    )
    seed_extra: dict[str, tuple[Fingerprint, ...]] = {}
    info: dict[str, TemplateInfo] = {}
    for k in known:
        if k.name is not None:
            more = k.fingerprints[len(packaged.get(k.name, [])) :]
            if more:
                seed_extra[k.name] = tuple(more)
        if k.row is not None:
            info[k.source] = _info(k.row, rule_hash(k.source, k.fields))
    # Seed chỉ có locator Vision không nằm trong `known` nhưng vẫn có bộ nhớ Vision
    # và lớp đè làm tròn.
    for label, row in (await _seed_rows(session)).items():
        info.setdefault(f"seed:{label}", _info(row))
    # Template chỉ-Vision (ADR-030): không vào matcher (không có rule OCR), chỉ góp bộ nhớ dòng
    # cho Mức 0 ở nhánh Vision tổng quát.
    for row in await _vision_only_rows(session):
        info[f"vision:{row.id}"] = _info(row)
    return TemplateStore(learned, seed_extra, info)


def _info(row: ScreenTemplate, rule: str | None = None) -> TemplateInfo:
    s = row.settings
    overrides = s.get("overrides") if row.origin == "seed" else None
    status = row.status
    if status == "auto" and (not rule or row.ocr_rule_hash != rule):
        status = "learning"
    return TemplateInfo(
        row.id,
        status,
        s.get("vision_spec"),
        overrides,
        row.learning_epoch,
        frozenset(s.get("decimal_fields", [])),
        Fingerprint.from_dict(row.fingerprint) if row.fingerprint else None,
    )


async def _store_stamp(session: AsyncSession) -> tuple[Any, ...]:
    """Dấu thay đổi rẻ của kho.

    Kết quả nạp phụ thuộc tập template đang dùng, phiên bản mới nhất và mẫu tốt (dấu vân tay cộng
    thêm), nên dấu = số template đang dùng + số phiên bản + số mẫu + lần sửa template cuối. Không
    dựa riêng vào `updated_at`: đồng hồ Windows ~ms, hai lần ghi liền nhau có thể trùng giá trị.
    """
    active = ScreenTemplate.status.in_(ACTIVE_STATUSES)
    row = (
        await session.execute(
            select(
                select(func.count()).select_from(ScreenTemplate).where(active).scalar_subquery(),
                select(func.count()).select_from(TemplateVersion).scalar_subquery(),
                select(func.count()).select_from(TemplateSample).scalar_subquery(),
                select(func.max(ScreenTemplate.updated_at)).scalar_subquery(),
            )
        )
    ).one()
    return tuple(row)


class TemplateStoreCache:
    """Giữ kho template giữa các job; chỉ nạp lại khi dấu thay đổi (1 truy vấn rẻ).

    Worker gọi `get` mỗi job thay vì nạp lại toàn bộ kho và tính lại dấu vân tay.
    """

    def __init__(self) -> None:
        self._stamp: tuple[Any, ...] | None = None
        self._store = TemplateStore()

    async def get(self, session: AsyncSession) -> TemplateStore:
        stamp = await _store_stamp(session)
        if stamp != self._stamp:
            self._store = await load_templates(session)
            self._stamp = stamp
        return self._store


# ---------------------------------------------------------------- học từ review
def _similarity(fp: Fingerprint, k: KnownTemplate) -> float:
    return max((signals(fp, x).score() for x in k.fingerprints), default=0.0)


def _exact(got: Any, truth: Any) -> bool:
    if got is None or truth is None:
        return False
    return Decimal(str(got)) == Decimal(str(truth))


def _same_box(field: dict[str, Any], line: TextLine) -> bool:
    bbox = field.get("bbox")
    return bbox is not None and list(bbox) == [line.x0, line.y0, line.x1, line.y1]


def find_link(
    lines: list[TextLine],
    values: dict[str, Any],
    known: list[KnownTemplate],
    *,
    exclude: str | None = None,
    cells: dict[str, int] | None = None,
    min_sim: float | None = None,
) -> tuple[KnownTemplate, dict[str, dict[str, Any]]] | None:
    """Template SẴN CÓ mà rule trích sạch đúng số người dùng gửi (ADR-018 mục 3).

    Đó là dấu hiệu màn hình đã biết nhưng không được nhận ra (dưới ngưỡng, mơ hồ, khớp nhầm) →
    gắn mẫu vào template đó thay vì học template trùng. Cần độ giống ≥ `LINK_MIN`; nếu người dùng
    chỉ định ô thì rule phải trích đúng ô đó. Các rule cùng trả số nhưng trỏ khác ô
    hoặc hiểu khác đơn vị chưa đủ bằng chứng để gắn mẫu.
    """
    fp = compute(lines)
    best: tuple[float, KnownTemplate, dict[str, dict[str, Any]]] | None = None
    mapping: list[tuple[Any, Any]] | None = None
    for k in known:
        if not k.fields or (exclude is not None and exclude in (k.source, k.template_id)):
            continue
        got = extract_fields(lines, {"fields": k.fields})
        if not clean_extraction(got):
            continue
        # Khớp ĐÚNG số (không chấp nhận "đúng sau khi làm tròn"): rule chưa biết cách làm tròn thì
        # để học template mới — template mới ghi được quy tắc làm tròn suy từ số người dùng.
        if not all(_exact(got[f]["value"], values[f]) for f in ("in", "out")):
            continue
        if cells and not all(_same_box(got[f], lines[i]) for f, i in cells.items()):
            continue
        sim = _similarity(fp, k)
        if sim < (LINK_MIN if min_sim is None else min_sim):
            continue
        observed = [(got[f]["bbox"], got[f]["unit"]) for f in FIELDS]
        if mapping is not None and mapping != observed:
            return None
        mapping = observed
        if best is None or sim > best[0]:
            best = (sim, k, got)
    return (best[1], best[2]) if best else None


def _located_from_fields(fields: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {
        k: {
            "status": "unique",
            "text": f.get("raw"),
            "bbox": f.get("bbox"),
            "unit": f.get("unit"),
            "rounding": f.get("rounding"),
        }
        for k, f in fields.items()
    }


async def _regression_ok(
    session: AsyncSession, tpl: ScreenTemplate, fields: dict[str, dict[str, Any]]
) -> bool:
    """Hồi quy không LLM: spec phải trích đúng mọi mẫu đã xác nhận/sửa trước đó của template."""
    prior = (
        (
            await session.execute(
                select(TemplateSample).where(
                    TemplateSample.template_id == tpl.id,
                    TemplateSample.status.in_(GOOD_SAMPLES),
                )
            )
        )
        .scalars()
        .all()
    )
    return all(
        spec_reproduces(lines_from_json(s.text_lines), fields, s.truth)
        for s in prior
        if s.text_lines
    )


async def _new_version(session: AsyncSession, tpl: ScreenTemplate) -> int:
    latest = (
        await session.execute(
            select(TemplateVersion.version)
            .where(TemplateVersion.template_id == tpl.id)
            .order_by(TemplateVersion.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    return (latest or 0) + 1


async def learn_from_review(
    session: AsyncSession,
    job: ExtractionJob,
    result: ExtractionResult,
    values: dict[str, Any],
    kind: str,
    cells: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Trả `learning` object (API.md §5.5). Caller commit.

    `cells`: ô người dùng chọn cho từng trường (đã qua `check_cells`) — chỉ định vị trong ô đó.
    Học hai phía: rule OCR (ADR-016/017/018) rồi bộ nhớ Vision theo tên dòng (ADR-019).
    """
    org_settings = await session.scalar(
        select(Organization.settings).where(Organization.id == job.org_id)
    )
    if org_settings is not None and org_settings.get("learning_enabled", True) is False:
        # A later review may replace an earlier human result used by prior_examples.
        result.screen_group_key = None
        return _outcome("learning_disabled")
    if (result.profile_source or "").startswith("card:"):
        # ADR-045: thẻ màn hình học riêng, không qua rule OCR.
        result.screen_group_key = None
        return _outcome(await review_card(session, job, result, values))
    result.screen_group_key = screen_group_key(line["text"] for line in result.text_lines or [])
    out = await _learn_ocr(session, job, result, values, kind, cells)
    if out.get("reason") in ("duplicate_image", "stale_prediction"):
        return out
    vision = await _learn_vision(session, job, result, values, out)
    if vision is not None:
        out["vision"] = vision
    return out


VISION_TARGET_OUTCOMES = (
    "reinforced",
    "linked",
    "learned",
    "unlocalized",
    "ambiguous",
    "rounding_pending",
    "rounding_conflict",
)
# OCR không học được rule: template của job lấy từ `learning.template_id` (template đã dùng).
_NO_OCR_RULE = ("unlocalized", "ambiguous")
VISION_ONLY = "vision_only"  # settings: template chỉ có bộ nhớ dòng Vision, không rule OCR


async def _learn_vision(
    session: AsyncSession,
    job: ExtractionJob,
    result: ExtractionResult,
    values: dict[str, Any],
    learning: dict[str, Any],
) -> str | None:
    """Thu hẹp bộ nhớ Vision theo tên dòng của template mà job thuộc về (ADR-019, ADR-030).

    Chỉ học khi job có lần đọc Vision mọi dòng. Gồm cả khi OCR không học được rule (`unlocalized`
    — VD LCD; `ambiguous`): phía Vision vẫn học để gợi ý; tự duyệt vẫn cần OCR xác nhận. Chỉ ghi
    dòng mà Vision thật sự đọc ra đúng số; không ghi số người dùng.

    ADR-030: review `ambiguous` không được xóa bộ nhớ cũ của template (`reset`) — template đó có
    thể là template matcher chọn nhầm. Job không gắn template nào → template chỉ-Vision.
    """
    outcome = learning.get("outcome")
    if not result.vision or outcome not in VISION_TARGET_OUTCOMES:
        return None
    vr = VisionRows.from_json(result.vision)
    tid = learning.get("template_id") if outcome in _NO_OCR_RULE else job.template_id
    if not tid:
        if outcome in _NO_OCR_RULE:
            return await _learn_vision_only(session, job, result, values, vr)
        return None
    tpl = await session.get(ScreenTemplate, tid)
    if tpl is None:
        return None
    spec, state = learn_spec(tpl.settings.get("vision_spec"), vr, values)
    if outcome == "ambiguous" and state == "reset":
        return "kept"
    if state != "unreadable":
        tpl.settings = {**tpl.settings, "vision_spec": spec}  # gán mới để ORM ghi JSON
    return state


async def attach_vision_rows(
    session: AsyncSession,
    job_id: str,
    vision: dict[str, Any] | None,
    shadow: dict[str, Any],
    check: dict[str, Any],
) -> None:
    """ADR-041: ghi bản đối chiếu Vision về sau kết quả. Caller giữ khóa ghi và commit.

    Review gửi trước lúc này chưa dạy được bộ nhớ dòng Vision → dạy bù tại đây, chỉ khi review đó
    đã thêm mẫu (ảnh trùng không thêm mẫu, đường chờ Vision cũng không học lại).
    """
    job = await session.get(ExtractionJob, job_id)
    result = await session.get(ExtractionResult, job_id)
    if job is None or result is None:
        return
    result.vision = vision
    result.shadow = shadow
    result.checks = [*result.checks, check]
    review = await session.scalar(
        select(Review)
        .where(Review.job_id == job_id)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .limit(1)
    )
    if review is None:
        return
    sampled = await session.scalar(
        select(TemplateSample.id).where(TemplateSample.job_id == job_id).limit(1)
    )
    if sampled is None:
        return
    await _learn_vision(
        session,
        job,
        result,
        review.values,
        {"outcome": review.learning_outcome, "template_id": job.template_id},
    )


async def _vision_only_rows(session: AsyncSession) -> list[ScreenTemplate]:
    rows = (
        (
            await session.execute(
                select(ScreenTemplate)
                .where(
                    ScreenTemplate.origin == "learned",
                    ScreenTemplate.status.in_(ACTIVE_STATUSES),
                )
                .order_by(ScreenTemplate.created_at, ScreenTemplate.id)
            )
        )
        .scalars()
        .all()
    )
    return [t for t in rows if t.settings.get(VISION_ONLY)]


async def _learn_vision_only(
    session: AsyncSession,
    job: ExtractionJob,
    result: ExtractionResult,
    values: dict[str, Any],
    vr: VisionRows,
) -> str | None:
    """ADR-030: ảnh không thuộc template nào và OCR không học được rule → nhớ màn hình bằng tên
    dòng Vision, để Mức 0 (ADR-024) đề xuất cho ảnh sau cùng loại.

    Template chỉ-Vision nào đã "nhận" ảnh này (bộ nhớ tìm thấy dòng cho một trường) được thu hẹp,
    hoặc học lại nếu nó dự đoán sai — không để hai bộ nhớ cãi nhau ở ảnh sau. Không template nào
    nhận → tạo mới, nhưng chỉ khi Vision đọc ra đúng CẢ HAI số ở dòng có tên.
    """
    fresh, state = learn_spec(None, vr, values)
    if state != "learned":
        return None
    claimed = [
        t
        for t in await _vision_only_rows(session)
        if any(
            predict(t.settings.get("vision_spec"), vr, f)[2]
            not in ("no_vision_rule", "row_missing")
            for f in FIELDS
        )
    ]
    if claimed:
        states = []
        for tpl in claimed:
            spec, st = learn_spec(tpl.settings.get("vision_spec"), vr, values)
            tpl.settings = {**tpl.settings, "vision_spec": spec}
            states.append(st)
        job.template_id = claimed[0].id
        return "vision_only:" + ("reset" if "reset" in states else "narrowed")
    lines = lines_from_json(result.text_lines) if result.text_lines else []
    tpl = ScreenTemplate(
        id=new_id("tpl"),
        name=None,
        origin="learned",
        status="learning",
        fingerprint=compute(lines).to_dict() if lines else {},
        settings={"n": DEFAULT_N, "k": DEFAULT_K, VISION_ONLY: True, "vision_spec": fresh},
        recent_outcomes=[],
    )
    session.add(tpl)
    await session.flush()
    job.template_id = tpl.id
    return "vision_only:learned"


async def _learn_ocr(
    session: AsyncSession,
    job: ExtractionJob,
    result: ExtractionResult,
    values: dict[str, Any],
    kind: str,
    cells: dict[str, int] | None = None,
) -> dict[str, Any]:
    cells = cells or {}
    lines = lines_from_json(result.text_lines) if result.text_lines else []
    source = result.profile_source or ""
    tpl: ScreenTemplate | None = None
    if source.startswith("learned:"):
        tpl = await session.get(ScreenTemplate, source.split(":")[1])
    elif source.startswith("seed:"):
        tpl = await _ensure_seed(session, source.split(":", 1)[1])
    if tpl is not None:
        job.template_id = tpl.id
        kinds = [classify(result.fields.get(k, {}), values[k]) for k in FIELDS]
        if all(c == "exact" for c in kinds):
            kind = "confirm"
        if kind == "confirm" and await _seen_image(session, job):
            return _outcome("reinforced", tpl, reason="duplicate_image")
        if (
            result.ocr_prediction
            and job.revision == 1
            and not await current_prediction(session, tpl, result.ocr_prediction)
        ):
            # Never let an old prediction train a newer rule, even through Vision.
            _add_sample(session, job, result, tpl, "conflict", values)
            return _outcome("recorded", tpl, reason="stale_prediction")
        if kind == "correct":
            # A bad prediction breaks the streak even when no replacement rule
            # can be derived, or when this review links the job to a different template.
            _demote(tpl)
            if "different" not in kinds:
                return await _learn_rounding(session, job, result, tpl, values, lines)
    sample_status = "confirmed" if kind == "confirm" else "corrected"

    # Xác nhận đúng trên template đã có: củng cố, không cần định vị lại (số có thể do Vision đọc).
    if tpl is not None and kind == "confirm":
        _add_sample(session, job, result, tpl, sample_status, values)
        prediction = result.ocr_prediction
        if (
            not prediction
            or job.revision != 1
            or prediction.get("source") != source
            or not all(_exact(prediction.get("values", {}).get(k), values[k]) for k in FIELDS)
        ):
            return _outcome("reinforced", tpl, reason="not_ocr_prediction")
        if tpl.ocr_rule_hash and tpl.ocr_rule_hash != prediction["rule"]:
            tpl.status = "learning"
            tpl.recent_outcomes = []
            tpl.settings = {k: v for k, v in tpl.settings.items() if k != "decimal_fields"}
        tpl.ocr_rule_hash = prediction["rule"]
        _note_rounding(tpl, result, values)
        # Only flag a missing decimal separator when every confirmed raw
        # reading of this rule contained one. Never infer the missing digits.
        decimals = set(prediction["decimal_fields"])
        if "decimal_fields" in tpl.settings:
            decimals.intersection_update(tpl.settings["decimal_fields"])
        tpl.settings = {**tpl.settings, "decimal_fields": sorted(decimals)}
        _push(tpl, "confirm")
        _maybe_promote(tpl)
        return _outcome("reinforced", tpl)

    if not lines:
        _add_sample(session, job, result, tpl, "unlocalized", values)
        return _outcome("unlocalized", tpl, reason="no_text_lines")

    # ADR-018: template đã dùng trả sai (hoặc không nhận ra loại) nhưng một template SẴN CÓ trích
    # đúng → màn hình đã biết, chỉ nhận dạng trượt: gắn mẫu vào đó, không học template trùng.
    known = await known_templates(session)
    link = find_link(lines, values, known, exclude=tpl.id if tpl else None, cells=cells)
    if link is not None:
        kt, got = link
        linked_tpl = kt.row if kt.row is not None else await _ensure_seed(session, kt.name or "")
        _add_sample(
            session, job, result, linked_tpl, "confirmed", values, _located_from_fields(got)
        )
        job.template_id = linked_tpl.id
        job.template_version = kt.version
        reprocessed = _reprocess(job, result, kt.source, kt.fields, lines, values)
        return _outcome("linked", linked_tpl, template_version=kt.version, reprocessed=reprocessed)

    loc = {k: localize(lines, values[k], line=cells.get(k)) for k in ("in", "out")}
    reviewed_evidence = False
    if all(v.candidates for v in loc.values()) and any(
        v.status == "ambiguous" for v in loc.values()
    ):
        history = await prior_examples(session, job, lines)
        loc = resolve_locations(loc, lines, history)
        reviewed_evidence = all(v.status == "unique" for v in loc.values())
    # ADR-025/028: một đại lượng in ở hai ô (lặp không nhãn, hoặc hai dòng có nhãn / khác đơn vị)
    loc = {k: pair_up(v, lines, field=k) for k, v in loc.items()}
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
        # Giữ danh sách ứng viên cho client v1. Review đã hoàn tất.
        pending = [k for k in ("in", "out") if loc[k].status == "ambiguous" or cells_same]
        return _outcome(
            "ambiguous",
            tpl,
            reason="awaiting_distinguishing_example",
            candidates={k: _candidates_json(lines, loc[k]) for k in pending},
        )

    fields: dict[str, dict[str, Any]] = {}
    for k in ("in", "out"):
        cell = loc[k].cell
        assert cell is not None
        spec = derive_field(lines, cell, loc[k].rounding, loc[k].unit)
        twin = loc[k].twin
        if spec is not None and twin is not None:
            pair = derive_field(lines, twin.cell, loc[k].rounding, twin.unit)  # đơn vị riêng
            spec = {**spec, "pair": pair_location(pair)} if pair is not None else None
        if spec is None:
            _add_sample(session, job, result, tpl, "unlocalized", values, located)
            return _outcome("unlocalized", tpl, reason="cannot_derive_rule")
        fields[k] = spec

    reason: str | None = None
    target: ScreenTemplate | None = None
    if tpl is not None and tpl.origin == "seed":
        # Seed viết tay không tự sửa (ADR-010). Rule học được tách thành template học riêng
        # (ADR-018): ảnh này và ảnh giống nó sẽ khớp template mới (dấu vân tay gần hơn seed).
        reason = f"forked_from_seed:{tpl.name}"
    elif tpl is not None:
        if await _regression_ok(session, tpl, fields):
            target = tpl
        else:
            # Rule mới mâu thuẫn mẫu cũ của template đã dùng → nhiều khả năng ảnh khác loại
            # (khớp nhầm): ghi mẫu conflict cho template cũ, học template riêng cho ảnh này.
            _add_sample(session, job, result, tpl, "conflict", values, located)
            reason = f"split_after_conflict:{tpl.id}"
    if target is None:
        # Template học gần trùng (cùng màn hình, rule cũ không trích được ảnh này) → thêm phiên
        # bản cho nó nếu rule mới vẫn đúng với mọi mẫu cũ, thay vì tạo template trùng.
        fp = compute(lines)
        near = sorted(
            (
                (s, k)
                for k in known
                if k.row is not None
                and k.row.origin == "learned"
                and k.row is not tpl
                and (s := _similarity(fp, k)) >= MERGE_MIN
            ),
            key=lambda sk: -sk[0],
        )
        for _, cand in near:
            assert cand.row is not None
            if await _regression_ok(session, cand.row, fields):
                target = cand.row
                reason = (reason + ";" if reason else "") + "merged_into_similar"
                break

    if target is not None:
        version = await _new_version(session, target)
        _add_sample(session, job, result, target, sample_status, values, located)
        if target is not tpl:
            _demote(target)
        # Rule mới có thể đọc ô khác → bằng chứng làm tròn cũ (theo ô cũ) không còn chắc đúng.
        target.settings = {k: v for k, v in target.settings.items() if k != ROUNDING_EVIDENCE}
    else:
        target = ScreenTemplate(
            id=new_id("tpl"),
            name=None,
            origin="learned",
            status="learning",
            fingerprint=compute(lines).to_dict(),
            settings={"n": DEFAULT_N, "k": DEFAULT_K},
            recent_outcomes=[],
        )
        session.add(target)
        await session.flush()
        version = 1
        _add_sample(session, job, result, target, sample_status, values, located)
    session.add(
        TemplateVersion(
            template_id=target.id,
            version=version,
            spec={"fields": fields},
            change_reason=f"learned from review of {job.id}" + (f" ({reason})" if reason else ""),
            regression={"checked": True},
        )
    )
    job.template_id = target.id
    job.template_version = version
    reprocessed = _reprocess(job, result, f"learned:{target.id}:{version}", fields, lines, values)
    extra: dict[str, Any] = {"reason": reason} if reason else {}
    if reviewed_evidence:
        extra["evidence"] = "prior_reviews"
    return _outcome("learned", target, template_version=version, reprocessed=reprocessed, **extra)


# ---------------------------------------------------------------- học cách làm tròn (ADR-020)
ROUNDING_EVIDENCE = "rounding_evidence"  # settings: trường → các cách làm tròn còn khả dĩ


def _stored_evidence(tpl: ScreenTemplate) -> dict[str, frozenset[str]]:
    raw = tpl.settings.get(ROUNDING_EVIDENCE) or {}
    return {f: frozenset(raw[f]) if f in raw else MODES for f in FIELDS}


def _observed(result: ExtractionResult, values: dict[str, Any]) -> dict[str, frozenset[str]]:
    """Bằng chứng của ảnh hiện tại: chuỗi máy đã đọc (chưa làm tròn) so với số người dùng."""
    out: dict[str, frozenset[str]] = {}
    for f in FIELDS:
        fld = result.fields.get(f, {})
        v = unrounded(fld.get("raw"), fld.get("unit"))
        t = values.get(f)
        out[f] = MODES if v is None or t is None else consistent_modes(v, Decimal(str(t)))
    return out


def _note_rounding(tpl: ScreenTemplate, result: ExtractionResult, values: dict[str, Any]) -> None:
    """Xác nhận đúng: cộng bằng chứng làm tròn vào template (không đổi rule; bỏ qua nếu trái)."""
    stored, seen = _stored_evidence(tpl), _observed(result, values)
    merged = {f: stored[f] & seen[f] for f in FIELDS}
    if merged != stored and all(merged.values()):
        tpl.settings = {**tpl.settings, ROUNDING_EVIDENCE: {f: sorted(merged[f]) for f in FIELDS}}


async def _current_fields(
    session: AsyncSession, tpl: ScreenTemplate
) -> tuple[dict[str, dict[str, Any]], dict[str, Any] | None]:
    """FieldSpec đang dùng của template (+ spec đầy đủ của phiên bản mới nhất nếu là template học).

    Seed: profile YAML + lớp đè trong DB.
    """
    if tpl.origin == "seed":
        p = load_profile(tpl.name or "")
        if p is None:
            return {}, None
        return apply_overrides(p, tpl.settings.get("overrides"))["fields"], None
    latest = (
        await session.execute(
            select(TemplateVersion)
            .where(TemplateVersion.template_id == tpl.id)
            .order_by(TemplateVersion.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest is None:
        return {}, None
    return dict(latest.spec["fields"]), dict(latest.spec)


async def _good_samples(
    session: AsyncSession, tpl: ScreenTemplate
) -> list[tuple[list[TextLine], dict[str, Any]]]:
    rows = (
        (
            await session.execute(
                select(TemplateSample).where(
                    TemplateSample.template_id == tpl.id,
                    TemplateSample.status.in_(GOOD_SAMPLES),
                )
            )
        )
        .scalars()
        .all()
    )
    return [(lines_from_json(s.text_lines), s.truth) for s in rows if s.text_lines]


async def _learn_rounding(
    session: AsyncSession,
    job: ExtractionJob,
    result: ExtractionResult,
    tpl: ScreenTemplate,
    values: dict[str, Any],
    lines: list[TextLine],
) -> dict[str, Any]:
    """Người dùng sửa chỉ khác cách làm tròn (vd 16960.99 → 16960): học cách làm tròn cho
    template thay vì coi là xác nhận (ADR-020).

    Bằng chứng = giao qua: mẫu tốt cũ (chạy lại locator), bằng chứng đã tích lũy, ảnh hiện tại.
    Hồi quy chặt: trường đổi cách làm tròn phải ra ĐÚNG số trên mọi mẫu tốt mà rule cũ trích đúng.
    Không tạo số: chỉ chọn cách làm tròn cho chuỗi máy đã đọc.
    """
    job.template_id = tpl.id
    fields, latest_spec = await _current_fields(session, tpl)
    ocr_rule = bool(fields) and supported({"fields": fields})
    samples = await _good_samples(session, tpl) if ocr_rule else []
    seen = _observed(result, values)
    ev = evidence(fields if ocr_rule else {}, samples)
    stored = _stored_evidence(tpl)
    ev = {f: ev[f] & stored[f] & seen[f] for f in FIELDS}
    changes, conflicts = plan(fields, ev)
    if conflicts:
        _add_sample(session, job, result, tpl, "conflict", values)
        return _outcome("rounding_conflict", tpl, reason="rounding:" + ",".join(conflicts))
    tpl.settings = {**tpl.settings, ROUNDING_EVIDENCE: {f: sorted(ev[f]) for f in FIELDS}}
    if not changes:
        _add_sample(session, job, result, tpl, "corrected", values)
        return _outcome("rounding_pending", tpl)

    new_fields = with_rounding(fields, changes)
    if ocr_rule and not _regression_strict_ok(samples, fields, new_fields, changes):
        _add_sample(session, job, result, tpl, "conflict", values)
        return _outcome("rounding_conflict", tpl, reason="rounding_regression")

    _add_sample(session, job, result, tpl, "corrected", values)
    reason = _rounding_reason(changes)
    source, version = await _apply_rounding(
        session, tpl, new_fields, latest_spec, changes, f"review of {job.id}"
    )
    if version is not None:
        job.template_version = version
    reprocessed = ocr_rule and _reprocess(job, result, source, new_fields, lines, values)
    return _outcome(
        "learned", tpl, template_version=version, reprocessed=reprocessed, reason=reason
    )


def _rounding_reason(changes: dict[str, str]) -> str:
    return "rounding:" + ",".join(f"{f}={m}" for f, m in sorted(changes.items()))


def _regression_strict_ok(
    samples: list[tuple[list[TextLine], dict[str, Any]]],
    fields: dict[str, dict[str, Any]],
    new_fields: dict[str, dict[str, Any]],
    changes: dict[str, str],
) -> bool:
    """Mẫu mà rule cũ trích đúng phải ra ĐÚNG số ở trường đổi cách làm tròn."""
    return all(
        spec_reproduces(s, new_fields, t, strict=changes)
        for s, t in samples
        if spec_reproduces(s, fields, t)
    )


async def _apply_rounding(
    session: AsyncSession,
    tpl: ScreenTemplate,
    new_fields: dict[str, dict[str, Any]],
    latest_spec: dict[str, Any] | None,
    changes: dict[str, str],
    why: str,
) -> tuple[str, int | None]:
    """Ghi cách làm tròn mới: seed → lớp đè `settings.overrides`; học → phiên bản mới."""
    if tpl.origin == "seed":
        overrides = dict(tpl.settings.get("overrides") or {})
        for f, m in changes.items():
            overrides[f] = {**overrides.get(f, {}), "rounding": m}
        tpl.settings = {**tpl.settings, "overrides": overrides}
        return f"seed:{tpl.name}", None
    version = await _new_version(session, tpl)
    session.add(
        TemplateVersion(
            template_id=tpl.id,
            version=version,
            spec={**(latest_spec or {}), "fields": new_fields},
            change_reason=f"rounding learned from {why} ({_rounding_reason(changes)})",
            regression={"checked": True, "strict": sorted(changes)},
        )
    )
    return f"learned:{tpl.id}:{version}", version


async def relearn_rounding(session: AsyncSession, apply: bool = False) -> list[dict[str, Any]]:
    """Tính lại cách làm tròn của mọi template đang dùng từ mẫu tốt đã có (ADR-020).

    Dùng một lần cho dữ liệu cũ: trước ADR-020, sửa chỉ khác làm tròn bị ghi như xác nhận nên
    rule chưa học. Caller commit khi `apply`.
    """
    rows = (
        (
            await session.execute(
                select(ScreenTemplate).where(ScreenTemplate.status.in_(ACTIVE_STATUSES))
            )
        )
        .scalars()
        .all()
    )
    out: list[dict[str, Any]] = []
    for tpl in sorted(rows, key=lambda t: (t.origin, t.name or "", t.id)):
        fields, latest_spec = await _current_fields(session, tpl)
        if not fields or not supported({"fields": fields}):
            continue
        samples = await _good_samples(session, tpl)
        ev = evidence(fields, samples)
        stored = _stored_evidence(tpl)
        ev = {f: ev[f] & stored[f] for f in FIELDS}
        changes, conflicts = plan(fields, ev)
        if not changes and not conflicts:
            continue
        new_fields = with_rounding(fields, changes)
        ok = _regression_strict_ok(samples, fields, new_fields, changes) if changes else True
        row: dict[str, Any] = {
            "template_id": tpl.id,
            "name": tpl.name,
            "origin": tpl.origin,
            "samples": len(samples),
            "current": {f: fields.get(f, {}).get("rounding") for f in FIELDS},
            "changes": changes,
            "conflicts": conflicts,
            "regression_ok": ok,
            "applied": False,
        }
        if apply and changes and ok and not conflicts:
            _demote(tpl)
            await _apply_rounding(session, tpl, new_fields, latest_spec, changes, "relearn")
            tpl.settings = {**tpl.settings, ROUNDING_EVIDENCE: {f: sorted(ev[f]) for f in FIELDS}}
            row["applied"] = True
        out.append(row)
    return out


def _reprocess(
    job: ExtractionJob,
    result: ExtractionResult,
    profile_source: str,
    spec_fields: dict[str, dict[str, Any]],
    lines: list[TextLine],
    values: dict[str, Any],
) -> bool:
    """Xử lý lại CÙNG ảnh bằng template vừa học/gắn (revision + 1), dùng `text_lines` đã lưu.

    Không chạy lại OCR/Vision. Chỉ áp dụng nếu template thật sự cho ra số người dùng đã xác nhận
    (nếu không, giữ nguyên kết quả cũ). Review vừa gửi là kết quả cuối của ảnh.
    """
    if not spec_reproduces(lines, spec_fields, values, strict=FIELDS):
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
    result.profile_source = profile_source
    result.checks = [
        *result.checks,
        {
            "check": "reprocessed",
            "passed": True,
            "detail": f"revision {job.revision} theo {profile_source}; "
            f"trước đó in={before['in']} out={before['out']}",
        },
    ]
    job.confirmation_required = False
    job.confirmation_reason = None
    return True
