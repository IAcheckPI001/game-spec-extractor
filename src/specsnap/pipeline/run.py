"""Pipeline v1 (Giai đoạn 2, lát cắt đầu): OCR toàn ảnh → locator → chuẩn hóa.

CHƯA có: cắt/nắn màn hình (Bước 3), nhận dạng loại màn hình, OCR đa nguồn, chấm tin cậy.
Vì vậy kết quả luôn là `needs_review` (không bao giờ tự `accepted`); chỉ chạy khi client gửi
`label` có profile seed và locator của profile đã cài đặt. Còn lại rơi về bản giả.
"""

import json
import logging
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from importlib import resources
from typing import Any

import yaml

from specsnap.pipeline import ocr, screen, stickers, stub
from specsnap.pipeline.deadline import Deadline, check
from specsnap.pipeline.fingerprint import Fingerprint, compute
from specsnap.pipeline.generic_vision import GENERIC_VISION_PROFILE
from specsnap.pipeline.learned import LearnedTemplate, lines_to_json
from specsnap.pipeline.locators import REGISTRY
from specsnap.pipeline.match import match
from specsnap.pipeline.normalize import normalize
from specsnap.pipeline.stub import PipelineOutput
from specsnap.pipeline.textlines import TextLine, main_cluster
from specsnap.pipeline.vision import VisionReader, VisionReading, verify_reads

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


def _supported(profile: dict[str, Any]) -> bool:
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


def _select_profile(
    lines: list[TextLine],
    vision: VisionReader | None,
    learned: Sequence[LearnedTemplate] = (),
) -> tuple[dict[str, Any] | None, list[str], list[dict[str, Any]], str | None]:
    """Luồng chỉ-có-ảnh (ADR-015): chọn profile bằng `match`; lạ → Vision tổng quát.

    Kho so khớp = template seed + template tự học (ADR-010). Trả (profile | None, lý do gắn vào
    trường, checks, nguồn profile). None = không xử lý được (cổng Vision đóng).
    """
    store = dict(load_fingerprint_store())
    by_key = {t.key: t for t in learned}
    for t in learned:
        store[t.key] = [t.fingerprint]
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
        if p is not None and (_supported(p) or ("vision" in p and vision is not None)):
            return p, ["screen_auto_matched"], [ok], f"seed:{res.template}"
        detail += "; template không dùng được (chưa có profile/locator hoặc cổng Vision đóng)"
    check = {"check": "screen_match", "passed": False, "detail": detail}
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
    deadline: Deadline | None = None,
) -> PipelineOutput:
    """`vision`: reader đã qua cổng allow_external_llm (do worker quyết định); None = không gọi.

    `deadline`: hạn chót của job; hết hạn → `PipelineTimeout` ở ranh giới bước kế tiếp.

    `sticker_mask`: cờ kiểm thử off|shadow|on (xem `_sticker_step`).
    `match_select`: cờ kiểm thử luồng chỉ-có-ảnh (ADR-015) — không có profile từ nhãn thì để
    `match` chọn; màn hình lạ → Vision tổng quát nếu cổng mở.
    """
    profile = load_profile(label_hint) if label_hint else None
    selecting = profile is None and match_select
    if not ocr.available() or (profile is None and not selecting):
        return stub.run_pipeline(image, label_hint)
    if profile is not None:
        use_vision = not _supported(profile) and "vision" in profile
        if not _supported(profile) and not (use_vision and vision is not None):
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
        chosen, auto_reasons, sel_checks, source = _select_profile(lines, vision, learned)
        extra_checks += sel_checks
        if chosen is None:
            out = stub.run_pipeline(image, label_hint)
            out.checks += extra_checks
            out.quality = quality.as_dict() if quality else {}
            out.text_lines = json_lines  # người dùng vẫn sửa được → học template mới
            return out
        profile = chosen
    assert profile is not None
    use_vision = not _supported(profile) and "vision" in profile
    if use_vision and vision is not None:
        fields, candidates, vchecks = vision_fields(work, lines, profile, vision, deadline)
        extra_checks += vchecks
    else:
        fields = extract_fields(lines, profile)
    for f in fields.values():
        f["status"] = "needs_review" if f["status"] != "unreadable" else "unreadable"
        f["reasons"] += auto_reasons + ["pipeline_v1_unscored"]
        if "screen_not_cropped" not in f["reasons"]:
            f["reasons"].append("screen_not_cropped")
    # ADR-012: chưa cắt màn hình; chữ lẻ ở xa cụm chính đã bị loại trước locator.
    return PipelineOutput(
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
