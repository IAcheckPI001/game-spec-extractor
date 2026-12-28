"""Pipeline v1: OCR toàn ảnh, chọn profile, định vị và chuẩn hóa IN/OUT.

Khi không có nhãn, `match_select` bật nhận dạng từ ảnh và cho phép dùng cặp nhãn đã học
chung giữa các template cạnh tranh. Kết quả trích được cần review, kể cả khi chạy bóng.
"""

import json
import logging
import random
import re
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher
from functools import cache, partial
from importlib import resources
from typing import Any

import yaml

from specsnap.pipeline import ocr, pixel_column, screen, stickers, stub
from specsnap.pipeline.card_reader import Card, CardReader, card_output
from specsnap.pipeline.deadline import Deadline, check
from specsnap.pipeline.fingerprint import Fingerprint, compute
from specsnap.pipeline.generic_vision import GENERIC_VISION_PROFILE
from specsnap.pipeline.learned import (
    LearnedTemplate,
    TemplateInfo,
    apply_overrides,
    lines_to_json,
    rule_hash,
    shared_label_profile,
)
from specsnap.pipeline.locators import ANCHOR_MIN, REGISTRY
from specsnap.pipeline.match import DEFAULT_ACCEPT, DEFAULT_MARGIN, MatchResult, match, signals
from specsnap.pipeline.normalize import clean_numeric, normalize
from specsnap.pipeline.stub import PendingShadow, PipelineOutput
from specsnap.pipeline.textlines import TextLine, compact, group_rows, main_cluster
from specsnap.pipeline.vision import VisionReader, VisionReading, verify_reads
from specsnap.pipeline.vision_rows import (
    COMBOS,
    VisionRows,
    apply_combo,
    ocr_has,
    predict_any,
    predict_position,
    score_shadow,
    shadow_check,
)

log = logging.getLogger(__name__)


@cache
def load_profile(label: str) -> dict[str, Any] | None:
    if not label.isidentifier():
        return None
    path = resources.files("specsnap.labels") / f"{label}.yaml"
    if not path.is_file():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


@cache
def seed_labels() -> tuple[str, ...]:
    """Tên mọi profile seed đóng gói (`labels/*.yaml`)."""
    return tuple(
        sorted(
            p.name[: -len(".yaml")]
            for p in resources.files("specsnap.labels").iterdir()
            if p.name.endswith(".yaml")
        )
    )


@cache
def load_fingerprint_store() -> dict[str, list[Fingerprint]]:
    """Dấu vân tay seed (eval/build_fingerprints.py). Thiếu file → kho rỗng (`no_templates`)."""
    path = resources.files("specsnap.labels") / "fingerprints.json"
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {k: [Fingerprint.from_dict(d) for d in v] for k, v in raw.items()}


def shadow_match(
    lines: list[TextLine],
    label_hint: str | None,
    seed_extra: Mapping[str, Sequence[Fingerprint]] | None = None,
    learned: Sequence[LearnedTemplate] = (),
) -> dict[str, Any]:
    """Keep the requested locator, but require independent matching for auto approval."""
    store = {k: list(v) for k, v in load_fingerprint_store().items()}
    for k, extra in (seed_extra or {}).items():
        store.setdefault(k, []).extend(extra)
    store.update({t.key: list(t.fingerprints) for t in learned})
    result = match(compute(lines), store)
    agrees = result.template is not None and result.template == label_hint
    detail = (
        f"template={result.template} reason={result.reason} score={result.score:.2f} "
        f"runner_up={result.runner_up}:{result.runner_up_score:.2f} hint={label_hint}"
    )
    log.info("screen_match_shadow %s", detail)
    return {"check": "screen_match_shadow", "passed": agrees, "detail": detail}


def supported(profile: dict[str, Any]) -> bool:
    fields = profile.get("fields", {})
    return all(fields.get(f, {}).get("locator") in REGISTRY for f in ("in", "out"))


def uses_pixel_column(profile: dict[str, Any]) -> bool:
    return all(
        profile.get("fields", {}).get(k, {}).get("locator") == "pixel_column" for k in ("in", "out")
    )


def _selectable(profile: dict[str, Any], vision_open: bool, lines: list[TextLine]) -> bool:
    if "vision" in profile and vision_open:
        return True
    if uses_pixel_column(profile):
        header = profile["fields"]["in"]["column_header"]
        return pixel_column.column_header(lines, header) is not None
    return supported(profile)


def extract_fields(lines: list[TextLine], profile: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for name in ("in", "out"):
        spec = profile["fields"][name]
        fld = _extract_one(lines, spec)
        if spec.get("pair"):
            # Ô cặp mang vị trí + đơn vị riêng (ADR-029); định dạng và cách làm tròn đã học luôn
            # theo ô chính. Template cũ (ADR-025) không lưu đơn vị cặp → dùng đơn vị ô chính.
            norm = {k: spec[k] for k in ("raw_format", "unit", "rounding") if k in spec}
            twin_spec = {**spec["pair"], **norm, "unit": spec["pair"].get("unit", spec.get("unit"))}
            fld = _check_pair(fld, _extract_one(lines, twin_spec))
        out[name] = fld
    return out


def _same_quantity(a: Any, b: Any) -> bool:
    """Hai ô của cặp cùng đại lượng: bằng nhau, hoặc một bên còn phần lẻ mà cắt/làm tròn ra đúng
    bên kia (ô đô in `1025`, ô cent in `102531` → 1025.31; ADR-029)."""
    x, y = Decimal(str(a)), Decimal(str(b))
    if x == y:
        return True
    for frac, whole in ((x, y), (y, x)):
        rounded = (frac.to_integral_value(ROUND_DOWN), frac.to_integral_value(ROUND_HALF_UP))
        if frac != frac.to_integral_value() and whole in rounded:
            return True
    return False


def _check_pair(main: dict[str, Any], twin: dict[str, Any]) -> dict[str, Any]:
    """Luật cặp ô (ADR-025): màn hình in cùng một số ở hai ô; hai lần đọc độc lập phải khớp.

    Không chọn hộ bên nào khi lệch: giữ ô chính và gắn `pair_disagree`. Ô chính không đọc được
    mà ô cặp đọc được → dùng ô cặp (cũng là ô OCR đọc thật theo template) kèm `pair_missing`.
    """
    if main["value"] is None and twin["value"] is not None:
        twin["reasons"] = [*twin["reasons"], "pair_missing"]
        return twin
    if twin["value"] is None:
        if main["value"] is not None:
            main["reasons"] = [*main["reasons"], "pair_missing"]
        return main
    if not _same_quantity(main["value"], twin["value"]):
        main["reasons"] = [*main["reasons"], "pair_disagree"]
    return main


def _extract_one(lines: list[TextLine], spec: dict[str, Any]) -> dict[str, Any]:
    loc = REGISTRY[spec["locator"]](lines, spec)
    fld = stub._empty_field()
    fld["reasons"] = list(loc.reasons)
    if loc.line is None:
        fld["status"] = "unreadable"
        return fld
    n = normalize(
        loc.line.text,
        raw_format=spec["raw_format"],
        unit=spec["unit"],
        rounding=str(spec.get("rounding", "unknown")),
    )
    fld["raw"] = loc.line.text
    fld["unit"] = spec["unit"]
    fld["rounding"] = spec.get("rounding", "unknown")
    fld["source_row"] = loc.row_text
    fld["bbox"] = [loc.line.x0, loc.line.y0, loc.line.x1, loc.line.y1]
    fld["confidence"] = round(min(loc.line.conf, loc.score), 3)
    fld["reasons"] += n.reasons
    if n.value is not None:
        fld["value"] = int(n.value) if n.value == n.value.to_integral_value() else str(n.value)
    return fld


def vision_fields(
    image: bytes,
    lines: list[TextLine],
    profile: dict[str, Any],
    reader: VisionReader,
    deadline: Deadline | None = None,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    """IN/OUT từ Vision LLM (nguồn B) qua kiểm chứng cục bộ (lớp B); không bao giờ accepted.

    Các lần đọc độc lập chạy SONG SONG (thời gian ≈ một lần gọi thay vì cộng dồn); thứ tự kết
    quả giữ theo `variants`.
    """
    cfg = profile["vision"]
    variants: list[str] = list(cfg.get("reads", ["original"]))
    reads: list[VisionReading] = []
    checks: list[dict[str, Any]] = []
    error: str | None = None
    check(deadline, "vision")
    with ThreadPoolExecutor(max_workers=max(len(variants), 1)) as pool:
        futures = [(v, pool.submit(reader.read, image, cfg["prompt"], variant=v)) for v in variants]
        for v, fut in futures:
            try:
                reads.append(fut.result())
            except Exception as exc:  # noqa: BLE001 — mạng/API lỗi không được làm hỏng cả job
                error = type(exc).__name__
                log.warning("vision read (%s) lỗi: %r", v, exc)
    checks.append(
        {
            "check": "vision_reads",
            "passed": error is None and len(reads) == len(variants),
            "detail": f"{len(reads)}/{len(variants)} lần đọc" + (f"; lỗi {error}" if error else ""),
        }
    )
    ocr_texts = [t.text for t in lines]
    fields: dict[str, dict[str, Any]] = {}
    candidates: dict[str, Any] = {}
    for name in ("in", "out"):
        spec = profile["fields"][name]
        fld = stub._empty_field()
        fld["reasons"] = ["vision_proposed"]
        if not reads:
            fld["status"] = "unreadable"
            fld["reasons"].append("vision_unavailable")
            fields[name] = fld
            continue
        ver = verify_reads(
            reads,
            f"{name}_raw",
            raw_format=spec["raw_format"],
            unit=spec["unit"],
            rounding=str(spec.get("rounding", "unknown")),
            ocr_texts=ocr_texts,
        )
        candidates[name] = ver.candidates
        fld["reasons"] += ver.reasons + ["screen_not_cropped"]
        fld["unit"] = spec["unit"]
        fld["rounding"] = spec.get("rounding", "unknown")
        if ver.raw is None:
            fld["status"] = "unreadable"
        else:
            n = normalize(
                ver.raw,
                raw_format=spec["raw_format"],
                unit=spec["unit"],
                rounding=str(spec.get("rounding", "unknown")),
            )
            fld["raw"] = ver.raw
            fld["reasons"] += n.reasons
            fld["status"] = "needs_review"
            if n.value is not None:
                fld["value"] = (
                    int(n.value) if n.value == n.value.to_integral_value() else str(n.value)
                )
        fields[name] = fld
    return fields, candidates, checks


def _sticker_step(image: bytes, img: Any, mode: str) -> tuple[bytes, list[dict[str, Any]]]:
    """Cờ kiểm thử tô đen tem QR (ADR-014): off = bỏ qua; shadow = chỉ ghi; on = tô đen thật."""
    if mode not in ("shadow", "on") or img is None:
        return image, []
    if not stickers.available():
        return image, [
            {"check": "sticker_mask", "passed": False, "detail": f"mode={mode}; thiếu zxing-cpp"}
        ]
    dets = stickers.detect(img)
    applied = mode == "on" and bool(dets)
    detail = f"mode={mode} qr={len(dets)} masked={applied}"
    log.info("sticker_mask %s boxes=%s", detail, [d.mask for d in dets])
    work = stickers.encode(stickers.apply_mask(img, dets)) if applied else image
    return work, [{"check": "sticker_mask", "passed": True, "detail": detail}]


def _start_rows(image: bytes, vision: VisionReader | None) -> "Future[VisionRows] | None":
    """Gọi Vision đọc mọi dòng (ADR-019) song song với OCR; reader không hỗ trợ → None."""
    read_rows = getattr(vision, "read_rows", None)
    if read_rows is None:
        return None
    pool = ThreadPoolExecutor(max_workers=1)
    fut: Future[VisionRows] = pool.submit(read_rows, image)
    pool.shutdown(wait=False)
    return fut


def _await_rows(
    fut: "Future[VisionRows] | None", deadline: Deadline | None
) -> tuple[VisionRows | None, str | None]:
    """Chờ lần đọc mọi dòng; lỗi/quá hạn → (None, lý do), không bao giờ ném ra."""
    if fut is None:
        return None, "reader_unsupported"
    wait = 60.0 if deadline is None else max(deadline.remaining() - 2.0, 0.1)
    try:
        return fut.result(timeout=wait), None
    except FutureTimeout:
        return None, "timeout"
    except Exception as exc:  # noqa: BLE001 — đọc mọi dòng không được làm hỏng job
        log.warning("vision read_rows lỗi: %r", exc)
        return None, type(exc).__name__


def _num_out(d: Decimal) -> int | str:
    return int(d) if d == d.to_integral_value() else str(d)


ROW_MEMORY_MIN_SIM = 0.4  # ADR-039: điểm giống màn hình tối thiểu của template cấp bộ nhớ dòng


def _matcher_store(
    learned: Sequence[LearnedTemplate], seed_extra: Mapping[str, Sequence[Fingerprint]] | None
) -> dict[str, list[Fingerprint]]:
    store: dict[str, list[Fingerprint]] = {k: list(v) for k, v in load_fingerprint_store().items()}
    for k, extra in (seed_extra or {}).items():
        store.setdefault(k, []).extend(extra)
    for t in learned:
        store[t.key] = list(t.fingerprints)
    return store


def memory_similarity(
    lines: list[TextLine],
    info: Mapping[str, TemplateInfo] | None,
    learned: Sequence[LearnedTemplate] = (),
    seed_extra: Mapping[str, Sequence[Fingerprint]] | None = None,
) -> dict[str, float]:
    """ADR-039: điểm giống màn hình (thang của matcher) giữa ảnh và từng template có bộ nhớ dòng.

    Seed/learned lấy điểm matcher; template chỉ-Vision so với dấu vân tay lưu trong `info`.
    Template không đo được điểm thì không có trong kết quả (không được cấp bộ nhớ).
    """
    fp = compute(lines)
    scores = match(fp, _matcher_store(learned, seed_extra)).scores
    out: dict[str, float] = {}
    for key, t in (info or {}).items():
        if not t.vision_spec:
            continue
        if key.startswith("seed:"):
            s = scores.get(key[len("seed:") :])
        elif key.startswith("learned:"):
            s = scores.get(key)
        else:
            s = signals(fp, t.fingerprint).score() if t.fingerprint is not None else None
        if s is not None:
            out[key] = s
    return out


def apply_row_memory(
    fields: dict[str, dict[str, Any]],
    vr: VisionRows,
    info: Mapping[str, TemplateInfo] | None,
    ocr_texts: list[str],
    similarity: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Mức 0 cho nhánh Vision tổng quát: dò các dòng Vision đọc trong bộ nhớ tên dòng của các
    template (`predict_any`). Các template cùng cho một giá trị → thay đề xuất Vision tổng quát
    (đã có đơn vị/làm tròn học từ review); lệch nhau → giữ đề xuất cũ, gắn
    `vision_memory_conflict`. Luôn `needs_review`; trả check `vision_row_memory`.

    `similarity` (ADR-039): chỉ dùng bộ nhớ của template có điểm giống màn hình
    ≥ `ROW_MEMORY_MIN_SIM`, để tên dòng trùng của loại màn hình khác không ghi đè đề xuất.
    None = không lọc (gọi trực tiếp trong eval/test cũ).
    """
    all_specs = {k: t.vision_spec for k, t in (info or {}).items() if t.vision_spec}
    if similarity is None:
        specs = all_specs
    else:
        specs = {k: v for k, v in all_specs.items() if similarity.get(k, 0.0) >= ROW_MEMORY_MIN_SIM}
    parts: list[str] = []
    hits = 0
    for name in ("in", "out"):
        raw, value, why, sources = predict_any(specs, vr, name)
        parts.append(f"{name}={why}" + (f"[{','.join(sources)}]" if sources else ""))
        fld = fields[name]
        if why == "memory_conflict":
            fld["reasons"].append("vision_memory_conflict")
            continue
        if why != "ok" or value is None:
            continue
        hits += 1
        previous = fld.get("raw")
        unit, rnd = next(
            ((u, r) for u, r in COMBOS if apply_combo(raw, u, r) == value), ("dollar", "unknown")
        )
        fld.update(
            raw=raw,
            value=_num_out(value),
            unit=unit,
            rounding="none" if rnd == "keep" else rnd,
            status="needs_review",
            bbox=None,
            reasons=[
                "vision_proposed",
                "vision_row_memory",
                "ocr_corroborated" if ocr_has(raw, ocr_texts) else "ocr_not_corroborated",
            ],
        )
        if previous is not None and previous != raw:
            parts[-1] += f" (thay {previous!r})"
    skipped = len(all_specs) - len(specs)
    return {
        "check": "vision_row_memory",
        "passed": hits == 2,
        "detail": f"{len(specs)} template có bộ nhớ dòng"
        + (f" (bỏ {skipped} template khác loại màn hình)" if skipped else "")
        + "; "
        + "; ".join(parts),
    }


def apply_position_memory(
    fields: dict[str, dict[str, Any]],
    vr: VisionRows,
    spec: dict[str, Any] | None,
    ocr_texts: list[str],
) -> dict[str, Any]:
    """ADR-031: dự phòng cho nhánh Vision của template (seed chỉ có locator Vision, vd keno).

    Chỉ điền trường mà Vision không trả được số nào (`raw` None) bằng bộ nhớ vị trí trong cột
    của chính template đó (`predict_position`). Không bao giờ thay số Vision đã đọc. Luôn
    `needs_review`, gắn `vision_position_memory`; trả check cùng tên.
    """
    parts: list[str] = []
    hits = 0
    for name in ("in", "out"):
        fld = fields[name]
        if fld.get("raw") is not None:
            parts.append(f"{name}=vision_read")
            continue
        raw, value, why = predict_position(spec, vr, name)
        parts.append(f"{name}={why}")
        if why != "ok" or value is None:
            continue
        hits += 1
        unit, rnd = next(
            ((u, r) for u, r in COMBOS if apply_combo(raw, u, r) == value), ("dollar", "unknown")
        )
        fld.update(
            raw=raw,
            value=_num_out(value),
            unit=unit,
            rounding="none" if rnd == "keep" else rnd,
            status="needs_review",
            bbox=None,
            reasons=[
                "vision_proposed",
                "vision_position_memory",
                "ocr_corroborated" if ocr_has(raw, ocr_texts) else "ocr_not_corroborated",
            ],
        )
    return {
        "check": "vision_position_memory",
        "passed": hits > 0,
        "detail": "; ".join(parts),
    }


def _score_rows(
    fut: "Future[VisionRows] | None",
    deadline: Deadline | None,
    *,
    ocr_fields: dict[str, dict[str, Any]] | None,
    source: str | None,
    info: Mapping[str, TemplateInfo] | None,
    lines: list[TextLine],
) -> tuple[dict[str, Any] | None, dict[str, Any], dict[str, Any]]:
    """Chờ lần đọc mọi dòng rồi chấm đồng thuận → (vision, shadow, check). Vision lỗi/quá hạn
    → chỉ ghi lại, không ném ra."""
    vr, error = _await_rows(fut, deadline)
    ti = (info or {}).get(source or "")
    shadow = score_shadow(
        ocr_fields=ocr_fields,
        vr=vr,
        spec=ti.vision_spec if ti else None,
        template_source=source if source not in ("generic", "shared_labels") else None,
        template_status=ti.status if ti else None,
        ocr_texts=[t.text for t in lines],
        vision_error=error,
    )
    log.info("confidence_shadow %s", shadow_check(shadow)["detail"])
    return (vr.to_json() if vr is not None else None), shadow, shadow_check(shadow)


def _finish_shadow(
    out: PipelineOutput,
    fut: "Future[VisionRows] | None",
    deadline: Deadline | None,
    *,
    ocr_fields: dict[str, dict[str, Any]] | None,
    source: str | None,
    info: Mapping[str, TemplateInfo] | None,
    lines: list[TextLine],
) -> None:
    """Chấm đồng thuận chạy bóng, gắn vào `out` (vision, shadow, check). Không đổi `decision`."""
    out.vision, out.shadow, entry = _score_rows(
        fut, deadline, ocr_fields=ocr_fields, source=source, info=info, lines=lines
    )
    out.checks = [*out.checks, entry]


BENIGN_REASONS = frozenset({"rounding_unknown"})  # cờ không làm mất "trích sạch"
ROW_MEMORY = 1  # 1 = bật Mức 0 ở nhánh Vision tổng quát; replay tắt bằng --set run.ROW_MEMORY=0
POS_MEMORY = 1  # 1 = nhánh Vision của template đọc mọi dòng + dự phòng vị trí (ADR-031)


def clean_extraction(
    fields: dict[str, dict[str, Any]], allowed_reasons: frozenset[str] = BENIGN_REASONS
) -> bool:
    """Rule cho ra cả IN và OUT, không cờ locator/định dạng, hai ô khác nhau (ADR-018)."""
    for f in fields.values():
        if f.get("value") is None or set(f.get("reasons", [])) - allowed_reasons:
            return False
    return fields["in"].get("bbox") != fields["out"].get("bbox")


def rivals_agree(
    lines: list[TextLine],
    rivals: Sequence[str],
    by_key: Mapping[str, LearnedTemplate],
    scores: Mapping[str, float] | None = None,
) -> tuple[dict[str, Any], str] | None:
    """ADR-025: nhiều template cùng khớp (mơ hồ) nhưng MỌI template trích sạch ra cùng IN/OUT.

    Thường gặp khi một màn hình có vài template (seed + học thêm từ ảnh lệch). Không chọn bên nào
    là "đúng loại" — chỉ dùng kết quả khi mọi đối thủ đồng thuận; một đối thủ không trích được,
    có cờ, hoặc ra số khác → None (giữ đường cũ). Trả (profile, nguồn) của đối thủ đứng đầu.
    """
    if len(rivals) < 2 or (scores and any(scores[k] < DEFAULT_ACCEPT for k in rivals)):
        return None
    seen: set[tuple[Decimal, Decimal]] = set()
    first: tuple[dict[str, Any], str] | None = None
    for k in rivals:
        lt = by_key.get(k)
        profile, source = (lt.profile(), lt.key) if lt else (load_profile(k), f"seed:{k}")
        if profile is None or not supported(profile):
            return None
        fields = extract_fields(lines, profile)
        if not clean_extraction(fields):
            return None
        seen.add((Decimal(str(fields["in"]["value"])), Decimal(str(fields["out"]["value"]))))
        first = first or (profile, source)
    return first if len(seen) == 1 else None


def _text_anchored(profile: dict[str, Any]) -> bool:
    """Cả IN và OUT được định vị bằng chữ nhãn trên dòng, không chỉ bằng vị trí."""
    return all(profile["fields"][k].get("locator") == "row_anchor" for k in ("in", "out"))


def anchored_rival(
    lines: list[TextLine],
    rivals: Sequence[str],
    by_key: Mapping[str, LearnedTemplate],
    scores: Mapping[str, float],
) -> tuple[dict[str, Any], str] | None:
    """ADR-043: matcher mơ hồ, chọn đối thủ đọc sạch bằng chữ nhãn khi không ai nói ngược lại.

    Đối thủ không đọc được số thì không có ý kiến, thay vì phủ quyết như `rivals_agree`. Rule chỉ
    theo vị trí không đủ bằng chứng để được chọn (bố cục gần giống vẫn cho ra số trông sạch) và chỉ
    được phủ quyết khi trích sạch. Rule theo nhãn phủ quyết bằng mọi số nó đọc được, kể cả có cờ.
    """
    chosen: tuple[dict[str, Any], str] | None = None
    picked: dict[str, Any] = {}
    readings: list[dict[str, Any]] = []
    for k in sorted(rivals, key=lambda k: -scores[k]):
        lt = by_key.get(k)
        profile, source = (lt.profile(), lt.key) if lt else (load_profile(k), f"seed:{k}")
        if profile is None or not supported(profile):
            continue
        fields = extract_fields(lines, profile)
        clean, anchored = clean_extraction(fields), _text_anchored(profile)
        if not (clean or anchored):
            continue
        reading = {n: f["value"] for n, f in fields.items() if f["value"] is not None}
        readings.append(reading)
        if chosen is None and clean and anchored and scores[k] >= DEFAULT_ACCEPT:
            chosen, picked = (profile, source), reading
    if chosen is None:
        return None
    agreed = all(_same_quantity(v, picked[n]) for r in readings for n, v in r.items())
    return chosen if agreed else None


TITLE_FLOOR = 0.5  # điểm matcher tối thiểu để tiêu đề cứu được (khác loại thường ≤ 0.65)
TITLE_RESCUE = 1  # replay tắt bằng --set run.TITLE_RESCUE=0
# ADR-040: ký tự OCR hay nhầm khi so chữ phụ (LE1SURE → LEISURE, TIOKET ≈ TICKET).
_CONFUSABLE = str.maketrans({"1": "i", "0": "o", "5": "s", "8": "b", "|": "i"})
MARKER_MIN = 0.8  # độ giống tối thiểu của một chữ phụ với đoạn chữ OCR cùng độ dài


def _ocr_norm(s: str) -> str:
    return compact(s).lower().translate(_CONFUSABLE)


def marker_present(marker: str, texts: Sequence[str]) -> bool:
    """Chữ phụ có trong một dòng OCR, cho phép nhầm ký tự quen thuộc và một ký tự sai (ADR-040).

    `texts` đã qua `_ocr_norm`. So với mọi đoạn cùng độ dài trong dòng (chữ phụ hay dính chữ khác).
    """
    m = _ocr_norm(marker)
    if not m:
        return False
    for t in texts:
        if m in t:
            return True
        for i in range(max(1, len(t) - len(m) + 1)):
            if SequenceMatcher(None, m, t[i : i + len(m)]).ratio() >= MARKER_MIN:
                return True
    return False


def title_anchor_rescue(
    lines: list[TextLine],
    res: MatchResult,
    by_key: Mapping[str, LearnedTemplate],
    vision_open: bool,
) -> tuple[dict[str, Any], str, str] | None:
    """Unique seed title or corroborating table markers. Always requires review."""
    if res.template is not None or not TITLE_RESCUE or not res.runner_up:
        return None
    texts = {compact(t.text) for t in lines}
    # A clipped title may span two boxes, with unrelated text elsewhere on the row.
    for row in group_rows(lines):
        for left, right in zip(row, row[1:], strict=False):
            if right.x0 - left.x1 <= 2 * min(left.height, right.height):
                texts.add(compact(left.text + right.text))
    norm_texts = [_ocr_norm(t) for t in texts]
    hits = []
    for name, score in res.scores.items():
        if name in by_key or score <= 0:
            continue
        p = load_profile(name)
        if p is None or not _selectable(p, vision_open, lines):
            continue
        recognition = p.get("screen", {})
        title = next(
            (
                a
                for a in recognition.get("title_anchor") or []
                if compact(a)
                and score >= TITLE_FLOOR
                and any(SequenceMatcher(None, compact(a), t).ratio() >= ANCHOR_MIN for t in texts)
            ),
            None,
        )
        markers = recognition.get("supporting_text", [])
        by_markers = False
        if (
            not title
            and markers
            and uses_pixel_column(p)
            and all(marker_present(marker, norm_texts) for marker in markers)
        ):
            header = p["fields"]["in"]["column_header"]
            if pixel_column.column_header(lines, header):
                title = " + ".join([header, *markers])
                by_markers = True
        if title:
            hits.append((p, name, title, by_markers))
    if len(hits) != 1:
        return None
    chosen, name, title, by_markers = hits[0]
    # Đủ mọi chữ phụ + tiêu đề cột là bằng chứng riêng của template đó (ADR-040): không cần
    # đứng thứ hai trong matcher (font điểm ảnh làm điểm chữ thấp). Vẫn luôn cần người xem.
    if (
        not by_markers
        and name != res.runner_up
        and (
            res.reason != "ambiguous"
            or res.score - res.scores[name] >= DEFAULT_MARGIN
            or not supported(chosen)
            or not clean_extraction(extract_fields(lines, chosen))
        )
    ):
        return None
    return chosen, f"seed:{name}", title


VISION_TITLE = 1  # ADR-040; replay tắt bằng --set run.VISION_TITLE=0
VISION_TITLE_LEAD = 6  # số chữ cái tối thiểu của từ đầu tiêu đề khi tiêu đề bị cắt


def vision_title_profile(
    title: str | None, vision_open: bool, lines: list[TextLine]
) -> tuple[dict[str, Any], str, str] | None:
    """ADR-040: tiêu đề màn hình do Vision đọc khớp `title_anchor` của đúng một seed.

    Khớp khi cả tiêu đề giống tiêu đề neo (≥ ANCHOR_MIN), hoặc tiêu đề bị cắt mà từ đầu tiên
    (≥ 6 chữ cái) là phần đầu của tiêu đề neo (`TERMINAL` → `TERMINAL AUDIT`). Chữ đọc được mà
    còn nằm trong tiêu đề neo của seed KHÁC (`METER` ⊂ `MISC CREDIT METER`) → mơ hồ, không chọn.
    Chỉ phân loại màn hình; số vẫn do đường của seed đọc và luôn cần người xem.
    """
    if not title or not VISION_TITLE:
        return None
    head = re.split(r"\(|\[|;|\.\.\.|…", title)[0]
    whole = compact(head).lower()
    words = re.findall(r"[A-Za-z]+", head)
    lead = words[0].lower() if words else ""
    if not whole:
        return None
    hits: list[tuple[dict[str, Any], str, str]] = []
    related: set[str] = set()
    for name in seed_labels():
        p = load_profile(name)
        if p is None:
            continue
        for anchor in (p.get("screen") or {}).get("title_anchor") or []:
            a = compact(anchor).lower()
            if not a:
                continue
            if whole in a or (len(lead) >= VISION_TITLE_LEAD and lead in a):
                related.add(name)
            if SequenceMatcher(None, whole, a).ratio() >= ANCHOR_MIN or (
                len(lead) >= VISION_TITLE_LEAD and a.startswith(lead)
            ):
                related.add(name)
                if _selectable(p, vision_open, lines):
                    hits.append((p, name, anchor))
                break
    if len(hits) != 1 or related - {hits[0][1]}:
        return None
    return hits[0]


def select_profile(
    lines: list[TextLine],
    vision: VisionReader | None,
    learned: Sequence[LearnedTemplate] = (),
    seed_extra: Mapping[str, Sequence[Fingerprint]] | None = None,
    template_info: Mapping[str, TemplateInfo] | None = None,
) -> tuple[dict[str, Any] | None, list[str], list[dict[str, Any]], str | None]:
    """Luồng chỉ-có-ảnh (ADR-015): chọn profile bằng `match`; lạ → Vision tổng quát.

    Kho so khớp = template seed (dấu vân tay đóng gói + `seed_extra` từ mẫu đã xác nhận) + template
    tự học, mỗi template nhiều dấu vân tay (ADR-018). Trả (profile | None, lý do gắn vào trường,
    checks, nguồn profile). None = không xử lý được (cổng Vision đóng).
    """
    store = _matcher_store(learned, seed_extra)
    by_key = {t.key: t for t in learned}
    res = match(compute(lines), store)
    detail = (
        f"template={res.template} reason={res.reason} score={res.score:.2f} "
        f"runner_up={res.runner_up}:{res.runner_up_score:.2f}"
    )
    log.info("screen_match %s", detail)
    if res.template is not None:
        ok = {"check": "screen_match", "passed": True, "detail": detail}
        lt = by_key.get(res.template)
        if lt is not None:
            return lt.profile(), ["screen_auto_matched"], [ok], lt.key
        p = load_profile(res.template)
        if p is not None and _selectable(p, vision is not None, lines):
            return p, ["screen_auto_matched"], [ok], f"seed:{res.template}"
        detail += "; template không dùng được (chưa có profile/locator hoặc cổng Vision đóng)"
    check = {"check": "screen_match", "passed": False, "detail": detail}
    titled = title_anchor_rescue(lines, res, by_key, vision is not None)
    if titled is not None:
        profile, key, anchor = titled
        evidence = {
            "check": "title_anchor",
            "passed": True,
            "detail": f"{key} (điểm {res.scores[profile['label']]:.2f}): OCR nhận ra {anchor!r}",
        }
        return profile, ["screen_auto_matched", "title_anchor"], [check, evidence], key
    if res.reason == "ambiguous":
        rivals = [k for k, s in res.scores.items() if res.score - s < DEFAULT_MARGIN]
        rivals.sort(key=lambda k: -res.scores[k])
        agreed = rivals_agree(lines, rivals, by_key, res.scores)
        if agreed is not None:
            profile, key = agreed
            evidence = {
                "check": "rivals_agree",
                "passed": True,
                "detail": f"{len(rivals)} templates trích cùng IN/OUT: {', '.join(rivals)}",
            }
            return profile, ["screen_auto_matched", "rivals_agree"], [check, evidence], key
        single = anchored_rival(lines, rivals, by_key, res.scores)
        if single is not None:
            profile, key = single
            evidence = {
                "check": "anchored_rival",
                "passed": True,
                "detail": f"{key} đọc sạch theo chữ nhãn; không template nào trong "
                f"{len(rivals)} ứng viên đọc ra số khác",
            }
            return profile, ["screen_auto_matched", "anchored_rival"], [check, evidence], key
    if res.reason == "ambiguous" and template_info:
        rivals = [k for k, s in res.scores.items() if res.score - s < DEFAULT_MARGIN]
        if all(res.scores[k] >= DEFAULT_ACCEPT for k in rivals):
            shared = shared_label_profile(
                [template_info.get(k if k in by_key else f"seed:{k}") for k in rivals]
            )
            if shared is not None:
                fields = extract_fields(lines, shared)
                if clean_extraction(fields, allowed_reasons=frozenset()):
                    labels = shared["fields"]
                    evidence = {
                        "check": "shared_labels",
                        "passed": True,
                        "detail": f"{len(rivals)} templates: IN={labels['in']['label']} "
                        f"OUT={labels['out']['label']}",
                    }
                    return shared, ["shared_labels"], [check, evidence], "shared_labels"
    if vision is not None:
        return GENERIC_VISION_PROFILE, ["screen_unknown"], [check], "generic"
    gate = {
        "check": "vision_gate",
        "passed": False,
        "detail": "màn hình lạ cần Vision LLM nhưng cổng allow_external_llm đang tắt",
    }
    return None, [], [check, gate], None


GATE_REASON: dict[str, str | None] = {
    "accept": None,
    "audit": "audit_sample",
    "low_confidence": "low_confidence",
    "learning": "learning",
}


def _template_status(info: Mapping[str, TemplateInfo] | None, source: str | None) -> str | None:
    ti = (info or {}).get(source or "")
    return ti.status if ti else None


def template_gate(
    fields: dict[str, dict[str, Any]],
    *,
    source: str | None,
    use_vision: bool,
    status: str | None,
    auto_reasons: Sequence[str],
    audit_rate: float,
    rng: Callable[[], float] | None = None,
) -> str | None:
    """ADR-035: cổng theo trạng thái template OCR. None = không phải template OCR (Vision/lạ).

    Chạy TRƯỚC khi gắn lý do chung vào trường. `auto` + khớp trực tiếp + trích sạch (không một cờ
    nào, kể cả `rounding_unknown`) → "accept" (hoặc "audit" theo `audit_rate`); `auto` không đạt →
    "low_confidence"; còn lại (`learning`, `relearning`, seed chưa có bản ghi) → "learning".
    """
    if use_vision or not source or not source.startswith(("seed:", "learned:")):
        return None
    if status != "auto":
        return "learning"
    direct = all(r == "screen_auto_matched" for r in auto_reasons)
    if not (direct and clean_extraction(fields, allowed_reasons=frozenset())):
        return "low_confidence"
    draw = (rng or random.random)()
    return "audit" if audit_rate > 0 and draw < audit_rate else "accept"


def ocr_prediction(
    source: str | None,
    profile: dict[str, Any],
    fields: dict[str, dict[str, Any]],
    info: TemplateInfo | None,
) -> dict[str, Any] | None:
    """Freeze first-pass evidence. Neither Vision nor reprocessing calls this function."""
    if not source or not source.startswith(("seed:", "learned:")) or not supported(profile):
        return None
    values = {k: fields[k]["value"] for k in ("in", "out")}
    if (
        not all(fields[k].get("bbox") and fields[k].get("raw") for k in values)
        or fields["in"]["bbox"] == fields["out"]["bbox"]
        or any(
            {"vision_proposed", "pipeline_stub", "reprocessed_after_learning"}.intersection(
                fields[k].get("reasons", [])
            )
            for k in values
        )
    ):
        values = {}
    return {
        "source": source,
        "rule": rule_hash(source, profile["fields"]),
        "epoch": info.learning_epoch if info else 0,
        "values": values,
        "decimal_fields": [k for k in values if "." in clean_numeric(fields[k]["raw"])],
    }


def _with_quality(out: PipelineOutput, quality: screen.Quality) -> PipelineOutput:
    out.quality = quality.as_dict()
    return out


def _hold_for_review(out: PipelineOutput) -> None:
    out.decision = "needs_review"
    out.confirmation_required = True
    out.confirmation_reason = "low_confidence"
    out.final = None
    for fld in out.fields.values():
        fld["status"] = "needs_review"


def run_pipeline(
    image: bytes,
    label_hint: str | None,
    *,
    vision: VisionReader | None = None,
    sticker_mask: str = "off",
    match_select: bool = False,
    learned: Sequence[LearnedTemplate] = (),
    seed_extra: Mapping[str, Sequence[Fingerprint]] | None = None,
    deadline: Deadline | None = None,
    shadow: bool = False,
    template_info: Mapping[str, TemplateInfo] | None = None,
    audit_rate: float = 0.0,
    defer_rows: bool = False,
    cards: "tuple[CardReader, Sequence[Card]] | None" = None,
) -> PipelineOutput:
    """`cards`: (ADR-045) ảnh không kèm nhãn đọc bằng model + thẻ màn hình; lỗi → luồng OCR.

    `vision`: reader đã qua cổng allow_external_llm (do worker quyết định); None = không gọi.

    ADR-035 (template OCR): `learning`/`relearning` → thêm Vision đọc mọi dòng, `needs_review`;
    `auto` → chỉ OCR, đạt kiểm tra tối thiểu thì `accepted`; `audit_rate` = tỉ lệ ảnh lẽ ra
    `accepted` được giữ lại làm mẫu kiểm tra (`audit_sample`, có Vision).

    `deadline`: hạn chót của job; hết hạn → `PipelineTimeout` ở ranh giới bước kế tiếp.

    `sticker_mask`: cờ kiểm thử off|shadow|on (xem `_sticker_step`).
    `match_select`: cờ kiểm thử luồng chỉ-có-ảnh (ADR-015) — không có profile từ nhãn thì để
    `match` chọn; màn hình lạ → Vision tổng quát nếu cổng mở.
    `shadow`: chấm đồng thuận sau khi chọn template, bỏ qua auto ngoài mẫu audit.
    `defer_rows`: (ADR-041) số do OCR đọc thì không chờ Vision đối chiếu; trả `pending_shadow` để
    người gọi ghi bổ sung sau. Đường lấy số từ Vision vẫn chờ.
    """
    # Quality gate chạy trước mọi nhánh khác: ảnh hỏng luôn bị loại, kể cả khi job sẽ rơi về
    # pipeline giả (không nhãn + tắt match_select, thiếu OCR, nhãn cần Vision mà cổng đóng).
    t0 = time.perf_counter()
    img = screen.decode(image)
    quality = screen.assess_quality(img) if img is not None else None
    if img is None or quality is None or quality.reject_reasons:
        reasons = quality.reject_reasons if quality else ["unreadable_image"]
        return PipelineOutput(
            decision="rejected",
            fields={k: {**stub._empty_field(), "reasons": reasons} for k in ("in", "out")},
            checks=[{"check": "quality", "passed": False, "detail": ", ".join(reasons)}],
            quality=quality.as_dict() if quality else {},
            reject_reasons=reasons,
            confirmation_required=False,
            confirmation_reason=None,
            timings_ms={"total": round((time.perf_counter() - t0) * 1000)},
        )
    profile = load_profile(label_hint) if label_hint else None
    card_failed: str | None = None
    if profile is None and cards is not None:
        check(deadline, "card_read")
        try:
            out = card_output(image, *cards)
        except Exception as exc:  # noqa: BLE001 — model lỗi/quá hạn thì vẫn còn luồng OCR
            card_failed = type(exc).__name__
            log.warning("card reader lỗi: %r", exc)
        else:
            out.timings_ms = {"total": round((time.perf_counter() - t0) * 1000)}
            return _with_quality(out, quality)
    if card_failed is not None:
        out = run_pipeline(
            image,
            label_hint,
            vision=vision,
            sticker_mask=sticker_mask,
            match_select=match_select,
            learned=learned,
            seed_extra=seed_extra,
            deadline=deadline,
            shadow=shadow,
            template_info=template_info,
            audit_rate=audit_rate,
            defer_rows=defer_rows,
        )
        out.checks.append({"check": "card_reader", "passed": False, "detail": card_failed})
        if out.decision == "accepted":  # ADR-048: luồng thẻ đang bật thì không tự duyệt
            _hold_for_review(out)
        return out
    selecting = profile is None and match_select
    if not ocr.available() or (profile is None and not selecting):
        return _with_quality(stub.run_pipeline(image, label_hint), quality)
    if profile is not None:
        use_vision = not supported(profile) and "vision" in profile
        if not supported(profile) and not (use_vision and vision is not None):
            out = _with_quality(stub.run_pipeline(image, label_hint), quality)
            if use_vision:
                out.checks.append(
                    {
                        "check": "vision_gate",
                        "passed": False,
                        "detail": "nhãn cần Vision LLM nhưng cổng allow_external_llm đang tắt",
                    }
                )
            return out
    check(deadline, "sticker_mask")
    work, sticker_checks = _sticker_step(image, img, sticker_mask)
    rows_fut = None
    pre_generic: (
        Future[tuple[dict[str, dict[str, Any]], dict[str, Any], list[dict[str, Any]]]] | None
    )
    pre_generic = None
    check(deadline, "ocr")
    lines, dropped = main_cluster(ocr.read_text_lines(work))
    t_ocr = time.perf_counter()
    check(deadline, "locate")
    candidates: dict[str, Any] | None = None
    extra_checks: list[dict[str, Any]] = list(sticker_checks)
    auto_reasons: list[str] = []
    source: str | None = f"seed:{label_hint}" if profile is not None else None
    json_lines = lines_to_json(lines)
    if selecting:
        chosen, auto_reasons, sel_checks, source = select_profile(
            lines, vision, learned, seed_extra, template_info
        )
        extra_checks += sel_checks
        if chosen is None:
            out = stub.run_pipeline(image, label_hint)
            out.checks += extra_checks
            out.quality = quality.as_dict() if quality else {}
            out.text_lines = json_lines  # người dùng vẫn sửa được → học template mới
            return out  # cổng Vision đóng → không có Vision để chạy bóng
        profile = chosen
        if source == "generic" and vision is not None and VISION_TITLE:
            # ADR-040: đọc mọi dòng song song với hai lần đọc tổng quát; tiêu đề Vision khớp đúng
            # một seed → dùng seed đó (lời nhắc + quy tắc riêng), bỏ kết quả đọc tổng quát.
            if rows_fut is None:
                rows_fut = _start_rows(work, vision)
            pool = ThreadPoolExecutor(max_workers=1)
            pre_generic = pool.submit(vision_fields, work, lines, profile, vision, deadline)
            pool.shutdown(wait=False)
            title_rows, _ = _await_rows(rows_fut, deadline)
            hit = vision_title_profile(title_rows.screen_title if title_rows else None, True, lines)
            if hit is not None:
                profile, name, anchor = hit
                source = f"seed:{name}"
                auto_reasons = ["screen_auto_matched", "title_anchor", "vision_title"]
                pre_generic = None  # lượt đọc tổng quát vẫn chạy xong và được ghi usage
                extra_checks.append(
                    {
                        "check": "vision_title",
                        "passed": True,
                        "detail": f"{source}: Vision đọc tiêu đề "
                        f"{title_rows.screen_title if title_rows else ''!r} ≈ {anchor!r}",
                    }
                )
    assert profile is not None
    ti = (template_info or {}).get(source or "")
    if source and source.startswith("seed:"):
        profile = apply_overrides(profile, ti.overrides if ti else None)
    use_vision = not supported(profile) and "vision" in profile
    if uses_pixel_column(profile):
        check(deadline, "pixel_column")
        pixels = img if work is image else screen.decode(work)
        cells = (
            pixel_column.recognize_column(pixels, lines, profile["fields"])
            if pixels is not None
            else []
        )
        extra_checks.append(
            {
                "check": "pixel_column",
                "passed": bool(cells),
                "detail": "Đã đọc cả hai ô bằng OCR" if cells else "Không xác định được đủ hai ô",
            }
        )
        if cells:
            lines = [*lines, *cells]
            json_lines = lines_to_json(lines)
        elif not ti or ti.status != "auto":
            use_vision = "vision" in profile and vision is not None
            if "vision" in profile and vision is None:
                extra_checks.append(
                    {"check": "vision_gate", "passed": False, "detail": "Vision đang tắt"}
                )
    ocr_fields: dict[str, dict[str, Any]] | None = None
    prediction = None
    memory_rows: VisionRows | None = None
    # Mức 0 (generic) và bộ nhớ vị trí (template chỉ có locator Vision, ADR-031) cần các dòng
    # Vision đọc, kể cả khi tắt bóng; với template, bản đọc này còn để review dạy vị trí.
    template_vision = use_vision and source not in (None, "generic") and bool(POS_MEMORY)
    if (
        (source == "generic" or template_vision or (shadow and use_vision))
        and vision is not None
        and rows_fut is None
    ):
        rows_fut = _start_rows(work, vision)
    if use_vision and vision is not None:
        if pre_generic is not None:
            fields, candidates, vchecks = pre_generic.result()
        else:
            fields, candidates, vchecks = vision_fields(work, lines, profile, vision, deadline)
        extra_checks += vchecks
        if source == "generic" and rows_fut is not None and ROW_MEMORY:
            memory_rows, _ = _await_rows(rows_fut, deadline)
            if memory_rows is not None:
                extra_checks.append(
                    apply_row_memory(
                        fields,
                        memory_rows,
                        template_info,
                        [t.text for t in lines],
                        memory_similarity(lines, template_info, learned, seed_extra),
                    )
                )
        elif template_vision and rows_fut is not None:
            memory_rows, _ = _await_rows(rows_fut, deadline)
            ti = (template_info or {}).get(source or "")
            if memory_rows is not None and any(f.get("raw") is None for f in fields.values()):
                extra_checks.append(
                    apply_position_memory(
                        fields,
                        memory_rows,
                        ti.vision_spec if ti else None,
                        [t.text for t in lines],
                    )
                )
    else:
        fields = extract_fields(lines, profile)
        ocr_fields = {k: dict(v) for k, v in fields.items()}
        prediction = ocr_prediction(source, profile, fields, ti)
    if not selecting:
        hint = shadow_match(lines, label_hint, seed_extra, learned)
        extra_checks.append(hint)
        if ti and ti.status == "auto" and not hint["passed"]:
            auto_reasons.append("label_mismatch")
    if ti and ti.status == "auto" and prediction:
        minimum = profile.get("thresholds", {}).get("field_accept", 0.92)
        for k, field in fields.items():
            if field["value"] is None:
                continue
            # Positional locators cap their location score at 0.8. Check the
            # OCR confidence on the matched box independently of that score.
            confidence = min(
                (
                    line.conf
                    for line in lines
                    if [line.x0, line.y0, line.x1, line.y1] == field["bbox"]
                ),
                default=0.0,
            )
            if confidence < minimum:
                field["reasons"].append("low_ocr_confidence")
            if k in ti.decimal_fields and k not in prediction["decimal_fields"]:
                field["reasons"].append("missing_decimal_separator")
        if screen.excessive_tilt(lines):
            auto_reasons.append("screen_tilted")
    gate = template_gate(
        fields,
        source=source,
        use_vision=use_vision,
        status=_template_status(template_info, source),
        auto_reasons=auto_reasons,
        audit_rate=audit_rate,
    )
    accepted = gate == "accept"
    # ADR-035: template OCR đang học (hoặc ảnh được chọn làm mẫu kiểm tra) → Vision đọc mọi dòng
    # để đối chiếu và để review dạy bộ nhớ dòng; `auto` thì chỉ OCR.
    score_rows = gate in ("learning", "audit") or (shadow and gate is None)
    if score_rows and vision is not None and rows_fut is None:
        rows_fut = _start_rows(work, vision)
    for f in fields.values():
        if accepted:
            f["status"] = "accepted"
            f["reasons"] += auto_reasons
        else:
            f["status"] = "needs_review" if f["status"] != "unreadable" else "unreadable"
            f["reasons"] += auto_reasons + ["pipeline_v1_unscored"]
        if "screen_not_cropped" not in f["reasons"]:
            f["reasons"].append("screen_not_cropped")
    if gate is not None:
        extra_checks.append(
            {
                "check": "template_gate",
                "passed": accepted,
                "detail": f"template {_template_status(template_info, source) or 'learning'}"
                f" → {gate}",
            }
        )
    # ADR-012: chưa cắt màn hình; chữ lẻ ở xa cụm chính đã bị loại trước locator.
    out = PipelineOutput(
        decision="accepted" if accepted else "needs_review",
        confirmation_required=not accepted,
        final={"in": fields["in"]["value"], "out": fields["out"]["value"], "source": "auto"}
        if accepted
        else None,
        fields=fields,
        quality=quality.as_dict() if quality else {},
        candidates=candidates,
        checks=[
            {
                "check": "pipeline_v1",
                "passed": True,
                "detail": "chưa chấm tin cậy; OCR trên ảnh gốc (chưa cắt màn hình)",
            },
            {
                "check": "stray_text_filter",
                "passed": True,
                "detail": f"loại {len(dropped)} dòng chữ lẻ ngoài cụm chính",
            },
            *extra_checks,
        ],
        timings_ms={
            "ocr": round((t_ocr - t0) * 1000),
            "total": round((time.perf_counter() - t0) * 1000),
        },
        confirmation_reason=GATE_REASON.get(gate or "", "unscored"),
        text_lines=json_lines,
        profile_source=source,
        ocr_prediction=prediction,
    )
    if score_rows and vision is not None:
        evidence: dict[str, Any] = {
            "ocr_fields": ocr_fields,
            "source": source,
            "info": template_info,
            "lines": lines,
        }
        if defer_rows and ocr_fields is not None and rows_fut is not None and not rows_fut.done():
            # Hạn chót 0: `score` không chờ thêm nếu người gọi đã bỏ cuộc trước khi Vision xong.
            out.pending_shadow = PendingShadow(
                rows_fut, partial(_score_rows, rows_fut, Deadline.after(0), **evidence)
            )
        else:
            _finish_shadow(out, rows_fut, deadline, **evidence)
            out.timings_ms = {
                **(out.timings_ms or {}),
                "total": round((time.perf_counter() - t0) * 1000),
            }
    elif memory_rows is not None:
        out.vision = memory_rows.to_json()  # để review dạy bộ nhớ dòng như khi chạy bóng
    return out
