"""Pipeline v1 (Giai đoạn 2, lát cắt đầu): OCR toàn ảnh → locator → chuẩn hóa.

CHƯA có: cắt/nắn màn hình (Bước 3), nhận dạng loại màn hình, OCR đa nguồn, chấm tin cậy.
Vì vậy kết quả luôn là `needs_review` (không bao giờ tự `accepted`); chỉ chạy khi client gửi
`label` có profile seed và locator của profile đã cài đặt. Còn lại rơi về bản giả.
"""

import time
from functools import cache
from importlib import resources
from typing import Any

import yaml

from specsnap.pipeline import ocr, screen, stub
from specsnap.pipeline.locators import REGISTRY
from specsnap.pipeline.normalize import normalize
from specsnap.pipeline.stub import PipelineOutput
from specsnap.pipeline.textlines import TextLine, main_cluster


@cache
def load_profile(label: str) -> dict[str, Any] | None:
    if not label.isidentifier():
        return None
    path = resources.files("specsnap.labels") / f"{label}.yaml"
    if not path.is_file():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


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


def run_pipeline(image: bytes, label_hint: str | None) -> PipelineOutput:
    profile = load_profile(label_hint) if label_hint else None
    if profile is None or not _supported(profile) or not ocr.available():
        return stub.run_pipeline(image, label_hint)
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
    lines, dropped = main_cluster(ocr.read_text_lines(image))
    t_ocr = time.perf_counter()
    fields = extract_fields(lines, profile)
    for f in fields.values():
        f["status"] = "needs_review" if f["status"] != "unreadable" else "unreadable"
        f["reasons"] += ["pipeline_v1_unscored", "screen_not_cropped"]
    # ADR-012: chưa cắt màn hình; chữ lẻ ở xa cụm chính đã bị loại trước locator.
    return PipelineOutput(
        decision="needs_review",
        fields=fields,
        quality=quality.as_dict() if quality else {},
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
        ],
        timings_ms={
            "ocr": round((t_ocr - t0) * 1000),
            "total": round((time.perf_counter() - t0) * 1000),
        },
        confirmation_reason="unscored",
    )
