"""Pipeline v1: OCR toàn ảnh, chọn profile, định vị và chuẩn hóa IN/OUT.

Khi không có nhãn, `match_select` bật nhận dạng từ ảnh và cho phép dùng cặp nhãn đã học
chung giữa các template cạnh tranh. Kết quả trích được cần review, kể cả khi chạy bóng.
"""

import json
import logging
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from decimal import Decimal
from functools import cache
from importlib import resources
from typing import Any

import yaml

from specsnap.pipeline import ocr, screen, stickers, stub
from specsnap.pipeline.deadline import Deadline, check
from specsnap.pipeline.fingerprint import Fingerprint, compute
from specsnap.pipeline.generic_vision import GENERIC_VISION_PROFILE
from specsnap.pipeline.learned import (
    LearnedTemplate,
    TemplateInfo,
    apply_overrides,
    lines_to_json,
    shared_label_profile,
)
from specsnap.pipeline.locators import REGISTRY
from specsnap.pipeline.match import DEFAULT_ACCEPT, DEFAULT_MARGIN, match
from specsnap.pipeline.normalize import normalize
from specsnap.pipeline.stub import PipelineOutput
from specsnap.pipeline.textlines import TextLine, main_cluster
from specsnap.pipeline.vision import VisionReader, VisionReading, verify_reads
from specsnap.pipeline.vision_rows import (
    COMBOS,
    VisionRows,
    apply_combo,
    ocr_has,
    predict_any,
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
def load_fingerprint_store() -> dict[str, list[Fingerprint]]:
    """Dấu vân tay seed (eval/build_fingerprints.py). Thiếu file → kho rỗng (`no_templates`)."""
    path = resources.files("specsnap.labels") / "fingerprints.json"
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {k: [Fingerprint.from_dict(d) for d in v] for k, v in raw.items()}


def shadow_match(lines: list[TextLine], label_hint: str | None) -> dict[str, Any]:
    """CHẾ ĐỘ GHI NHẬN: nhận dạng loại màn hình song song, chỉ ghi vào `checks`/log.

    Không ảnh hưởng quyết định, locator hay giá trị trả về. `passed` = template khớp trùng
    nhãn client gửi. Dùng để thu số liệu thực trước khi cho `match` chọn locator.
    """
    result = match(compute(lines), load_fingerprint_store())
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


def extract_fields(lines: list[TextLine], profile: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for name in ("in", "out"):
        spec = profile["fields"][name]
        loc = REGISTRY[spec["locator"]](lines, spec)
        fld = stub._empty_field()
        fld["reasons"] = list(loc.reasons)
        if loc.line is None:
            fld["status"] = "unreadable"
            out[name] = fld
            continue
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
        out[name] = fld
    return out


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


def apply_row_memory(
    fields: dict[str, dict[str, Any]],
    vr: VisionRows,
    info: Mapping[str, TemplateInfo] | None,
    ocr_texts: list[str],
) -> dict[str, Any]:
    """Mức 0 cho nhánh Vision tổng quát: dò các dòng Vision đọc trong bộ nhớ tên dòng của MỌI
    template (`predict_any`). Các template cùng cho một giá trị → thay đề xuất Vision tổng quát
    (đã có đơn vị/làm tròn học từ review); lệch nhau → giữ đề xuất cũ, gắn
    `vision_memory_conflict`. Luôn `needs_review`; trả check `vision_row_memory`.
    """
    specs = {k: t.vision_spec for k, t in (info or {}).items() if t.vision_spec}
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
    return {
        "check": "vision_row_memory",
        "passed": hits == 2,
        "detail": f"{len(specs)} template có bộ nhớ dòng; " + "; ".join(parts),
    }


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
    """Chấm đồng thuận chạy bóng, gắn vào `out` (vision, shadow, check). Không bao giờ làm hỏng
    job và không đổi `decision`: Vision lỗi/quá hạn → chỉ ghi lại."""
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
    out.vision = vr.to_json() if vr is not None else None
    out.shadow = shadow
    out.checks = [*out.checks, shadow_check(shadow)]


BENIGN_REASONS = frozenset({"rounding_unknown"})  # cờ không làm mất "trích sạch"
ROW_MEMORY = 1  # 1 = bật Mức 0 ở nhánh Vision tổng quát; replay tắt bằng --set run.ROW_MEMORY=0


def clean_extraction(
    fields: dict[str, dict[str, Any]], allowed_reasons: frozenset[str] = BENIGN_REASONS
) -> bool:
    """Rule cho ra cả IN và OUT, không cờ locator/định dạng, hai ô khác nhau (ADR-018)."""
    for f in fields.values():
        if f.get("value") is None or set(f.get("reasons", [])) - allowed_reasons:
            return False
    return fields["in"].get("bbox") != fields["out"].get("bbox")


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
    store: dict[str, list[Fingerprint]] = {k: list(v) for k, v in load_fingerprint_store().items()}
    for k, extra in (seed_extra or {}).items():
        store.setdefault(k, []).extend(extra)
    by_key = {t.key: t for t in learned}
    for t in learned:
        store[t.key] = list(t.fingerprints)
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
        if p is not None and (supported(p) or ("vision" in p and vision is not None)):
            return p, ["screen_auto_matched"], [ok], f"seed:{res.template}"
        detail += "; template không dùng được (chưa có profile/locator hoặc cổng Vision đóng)"
    check = {"check": "screen_match", "passed": False, "detail": detail}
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
) -> PipelineOutput:
    """`vision`: reader đã qua cổng allow_external_llm (do worker quyết định); None = không gọi.

    `deadline`: hạn chót của job; hết hạn → `PipelineTimeout` ở ranh giới bước kế tiếp.

    `sticker_mask`: cờ kiểm thử off|shadow|on (xem `_sticker_step`).
    `match_select`: cờ kiểm thử luồng chỉ-có-ảnh (ADR-015) — không có profile từ nhãn thì để
    `match` chọn; màn hình lạ → Vision tổng quát nếu cổng mở.
    `shadow`: chấm tin cậy chạy bóng (ADR-019) — Vision đọc mọi dòng song song với OCR, chấm đồng
    thuận với OCR template theo `template_info`; chỉ ghi lại, không đổi quyết định.
    """
    profile = load_profile(label_hint) if label_hint else None
    selecting = profile is None and match_select
    if not ocr.available() or (profile is None and not selecting):
        return stub.run_pipeline(image, label_hint)
    if profile is not None:
        use_vision = not supported(profile) and "vision" in profile
        if not supported(profile) and not (use_vision and vision is not None):
            out = stub.run_pipeline(image, label_hint)
            if use_vision:
                out.checks.append(
                    {
                        "check": "vision_gate",
                        "passed": False,
                        "detail": "nhãn cần Vision LLM nhưng cổng allow_external_llm đang tắt",
                    }
                )
            return out
    t0 = time.perf_counter()
    img = screen.decode(image)
    quality = screen.assess_quality(img) if img is not None else None
    if img is None or (quality is not None and quality.reject_reasons):
        reasons = quality.reject_reasons if quality else ["unreadable_image"]
        out = stub.run_pipeline(image, label_hint)
        out.decision = "rejected"
        out.reject_reasons = reasons
        out.quality = quality.as_dict() if quality else {}
        out.confirmation_required = False
        out.confirmation_reason = None
        return out
    check(deadline, "sticker_mask")
    work, sticker_checks = _sticker_step(image, img, sticker_mask)
    rows_fut = _start_rows(work, vision) if shadow and vision is not None else None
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
    assert profile is not None
    if source and source.startswith("seed:"):
        ti = (template_info or {}).get(source)
        profile = apply_overrides(profile, ti.overrides if ti else None)
    use_vision = not supported(profile) and "vision" in profile
    ocr_fields: dict[str, dict[str, Any]] | None = None
    memory_rows: VisionRows | None = None
    if source == "generic" and vision is not None and rows_fut is None:
        rows_fut = _start_rows(work, vision)  # Mức 0 cần các dòng Vision đọc, kể cả khi tắt bóng
    if use_vision and vision is not None:
        fields, candidates, vchecks = vision_fields(work, lines, profile, vision, deadline)
        extra_checks += vchecks
        if source == "generic" and rows_fut is not None and ROW_MEMORY:
            memory_rows, _ = _await_rows(rows_fut, deadline)
            if memory_rows is not None:
                extra_checks.append(
                    apply_row_memory(fields, memory_rows, template_info, [t.text for t in lines])
                )
    else:
        fields = extract_fields(lines, profile)
        ocr_fields = {k: dict(v) for k, v in fields.items()}
    for f in fields.values():
        f["status"] = "needs_review" if f["status"] != "unreadable" else "unreadable"
        f["reasons"] += auto_reasons + ["pipeline_v1_unscored"]
        if "screen_not_cropped" not in f["reasons"]:
            f["reasons"].append("screen_not_cropped")
    # ADR-012: chưa cắt màn hình; chữ lẻ ở xa cụm chính đã bị loại trước locator.
    out = PipelineOutput(
        decision="needs_review",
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
            *([] if selecting else [shadow_match(lines, label_hint)]),
            *extra_checks,
        ],
        timings_ms={
            "ocr": round((t_ocr - t0) * 1000),
            "total": round((time.perf_counter() - t0) * 1000),
        },
        confirmation_reason="unscored",
        text_lines=json_lines,
        profile_source=source,
    )
    if shadow and vision is not None:
        _finish_shadow(
            out,
            rows_fut,
            deadline,
            ocr_fields=ocr_fields,
            source=source,
            info=template_info,
            lines=lines,
        )
        out.timings_ms = {
            **(out.timings_ms or {}),
            "total": round((time.perf_counter() - t0) * 1000),
        }
    elif memory_rows is not None:
        out.vision = memory_rows.to_json()  # để review dạy bộ nhớ dòng như khi chạy bóng
    return out
