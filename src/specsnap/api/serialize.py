"""Chuyển ORM → object `Extraction` theo docs/API.md §6."""

from datetime import datetime
from typing import Any

from specsnap.db.models import ExtractionJob, ExtractionResult, Review, UsageEvent, VisionCall
from specsnap.pipeline.card_reader import PHOTO_PROBLEMS

CHECK_MESSAGE = "Một số chữ số chưa rõ. Kiểm tra lại số trước khi xác nhận."
RETAKE_MESSAGES = {
    "blurry": "Ảnh bị nhòe. Giữ chắc máy và chụp lại.",
    "too_small": "Chữ số quá nhỏ. Chụp gần màn hình hơn và gửi ảnh gốc.",
    "glare": "Màn hình bị lóa. Đổi góc chụp để tránh ánh đèn.",
    "bad_angle": "Góc chụp quá nghiêng. Chụp thẳng trước màn hình.",
    "cut_off": "Ảnh thiếu một phần màn hình. Chụp trọn màn hình.",
    "covered": "Số bị che. Bỏ vật che và chụp lại.",
    "not_meter_screen": "Không thấy màn hình số liệu. Mở đúng màn hình rồi chụp lại.",
}


def iso(dt: datetime | None) -> str | None:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


def effective_label(job_label: str | None, profile_source: str | None) -> str | None:
    """Nhãn gợi ý của client; không có thì tên template seed pipeline đã chọn (`seed:<nhãn>`)."""
    if job_label:
        return job_label
    if profile_source and profile_source.startswith("seed:"):
        return profile_source[len("seed:") :]
    return None


def serialize_retake(result: ExtractionResult | None) -> dict[str, Any] | None:
    """Ảnh khiến model đọc thiếu hoặc không chắc (ADR-046).

    `required` chỉ đúng khi có số bị trống: client yêu cầu chụp lại; còn lại chỉ nhắc kiểm số.
    """
    check = next(
        (c for c in (result.checks if result else []) if c.get("check") == "image_problem"), None
    )
    if check is None:
        return None
    reasons = check["detail"].split(",")
    if reasons[0] not in PHOTO_PROBLEMS:
        return None
    fields = result.fields if result and result.fields else {}
    if any((fields.get(n) or {}).get("value") is None for n in ("in", "out")):
        return {"required": True, "reasons": reasons, "message": RETAKE_MESSAGES[reasons[0]]}
    return {"required": False, "reasons": reasons, "message": CHECK_MESSAGE}


def serialize_job(
    job: ExtractionJob,
    result: ExtractionResult | None,
    review: Review | None,
    template_status: str | None = None,
    usage: UsageEvent | None = None,
) -> dict[str, Any]:
    return {
        "id": job.id,
        "object": "extraction",
        "status": job.status,
        "decision": job.decision,
        "label": effective_label(job.label, result.profile_source if result else None),
        "revision": job.revision,
        "screen": {
            "template_id": job.template_id,
            "template_version": job.template_version,
            "template_status": template_status,
            "match_score": None,
            "confirmation_required": job.confirmation_required,
            "confirmation_reason": job.confirmation_reason,
        },
        "machine_id": job.machine_id,
        "metadata": job.job_metadata,
        "result": result.final if result else None,
        "fields": result.fields if result else {},
        "quality": result.quality if result else {},
        "checks": result.checks if result else [],
        "usage": serialize_usage(usage, result),
        "reject_reasons": result.reject_reasons if result else [],
        "retake": serialize_retake(result),
        "review": {
            "status": "done"
            if review
            else ("pending" if job.confirmation_required else "not_required"),
            "values": review.values if review else None,
            "reviewer": review.reviewer if review else None,
            "reviewed_at": iso(review.created_at) if review else None,
        },
        "error": job.error,
        "created_at": iso(job.created_at),
        "completed_at": iso(job.completed_at),
        "artifacts_expire_at": iso(job.expires_at),
    }


def serialize_usage(
    usage: UsageEvent | None, result: ExtractionResult | None
) -> dict[str, Any] | None:
    if usage is None:
        return None
    used_llm = usage.used_llm
    if usage.usage_status == "legacy_unknown" and not used_llm:
        # Older workers can still write their default false after the schema upgrade.
        evidence = result and (
            isinstance(result.vision, dict)
            or any(c.get("check") == "vision_reads" and c.get("passed") for c in result.checks)
        )
        used_llm = True if evidence else None
    return {
        "used_llm": used_llm,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "duration_ms": usage.duration_ms,
        "usage_status": usage.usage_status,
    }


def serialize_vision_call(call: VisionCall) -> dict[str, Any]:
    return {
        "call_id": call.call_id,
        "worker_attempt": call.worker_attempt,
        "operation": call.operation,
        "variant": call.variant,
        "model": call.model,
        "started_at": call.started_at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "status": call.status,
        "duration_ms": call.duration_ms,
        "input_tokens": call.input_tokens,
        "output_tokens": call.output_tokens,
    }
