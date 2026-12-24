"""Pipeline GIẢ cho Giai đoạn 1: chưa đọc ảnh, luôn trả `needs_review`.

Thay bằng pipeline thật ở Giai đoạn 2 (docs/PIPELINE.md). Giữ nguyên hình dạng đầu ra
để tầng API/worker/test không phải đổi khi thay.
"""

from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PendingShadow:
    """Lần đọc đối chiếu Vision còn chạy sau khi đã có kết quả (ADR-041)."""

    rows: "Future[Any]"
    # Gọi khi `rows` đã xong (hoặc đã chờ đủ lâu): trả (vision, shadow, check). Không chặn lâu.
    score: Callable[[], tuple[dict[str, Any] | None, dict[str, Any], dict[str, Any]]]


@dataclass
class PipelineOutput:
    decision: str
    fields: dict[str, Any]
    checks: list[dict[str, Any]] = field(default_factory=list)
    quality: dict[str, Any] = field(default_factory=dict)
    reject_reasons: list[str] = field(default_factory=list)
    candidates: dict[str, Any] | None = None
    timings_ms: dict[str, Any] | None = None
    confirmation_required: bool = True
    confirmation_reason: str | None = "unknown_screen"
    final: dict[str, Any] | None = None
    text_lines: list[dict[str, Any]] | None = None
    profile_source: str | None = None
    ocr_prediction: dict[str, Any] | None = None
    # ADR-019 (chạy bóng): Vision đọc mọi dòng + kết quả chấm đồng thuận; không đổi `decision`.
    vision: dict[str, Any] | None = None
    shadow: dict[str, Any] | None = None
    pending_shadow: PendingShadow | None = None


def _empty_field() -> dict[str, Any]:
    return {
        "value": None,
        "raw": None,
        "unit": None,
        "confidence": 0.0,
        "status": "needs_review",
        "source_row": None,
        "bbox": None,
        "rounding": "unknown",
        "reasons": ["pipeline_stub", "unknown_screen"],
    }


def run_pipeline(image: bytes, label_hint: str | None) -> PipelineOutput:
    return PipelineOutput(
        decision="needs_review",
        fields={"in": _empty_field(), "out": _empty_field()},
        checks=[
            {"check": "pipeline_stub", "passed": False, "detail": "pipeline chưa được cài đặt"}
        ],
        timings_ms={"total": 0},
    )
