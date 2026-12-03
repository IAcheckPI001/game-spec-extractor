"""Endpoint /v1/extractions (docs/API.md §5.1–5.5)."""

import asyncio
import hashlib
import json
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.api.deps import Auth, get_session, require_scope
from specsnap.api.errors import ApiError, invalid_param, invalid_state, not_found
from specsnap.api.serialize import serialize_job
from specsnap.core.ids import new_id
from specsnap.core.images import detect_image
from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionJob, ExtractionResult, Review, ScreenTemplate
from specsnap.learning.service import learn_from_review

router = APIRouter(prefix="/v1/extractions", tags=["extractions"])

TERMINAL = ("completed", "failed", "canceled")
_CANCEL_KEEP = timedelta(days=3)


async def _load(session: AsyncSession, job: ExtractionJob) -> dict[str, Any]:
    result = await session.get(ExtractionResult, job.id)
    review = (
        await session.execute(
            select(Review)
            .where(Review.job_id == job.id)
            .order_by(Review.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    tpl = await session.get(ScreenTemplate, job.template_id) if job.template_id else None
    return serialize_job(job, result, review, tpl.status if tpl else None)


async def _get_owned(session: AsyncSession, auth: Auth, job_id: str) -> ExtractionJob:
    job = await session.get(ExtractionJob, job_id)
    if job is None or job.org_id != auth.org_id:
        raise not_found("Không tìm thấy extraction")
    return job


@router.post("", status_code=202)
async def create_extraction(
    request: Request,
    response: Response,
    auth: Auth = Depends(require_scope("extractions:write")),
    session: AsyncSession = Depends(get_session),
    file: UploadFile | None = File(None),
    image_url: str | None = Form(None),
    label: str | None = Form(None),
    machine_id: str | None = Form(None),
    metadata: str | None = Form(None),
    webhook_url: str | None = Form(None),
    wait: int = Form(0),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    app = request.app
    settings = app.state.settings

    if image_url:
        raise invalid_param("image_url chưa được hỗ trợ; hãy gửi file", "image_url")
    if file is None:
        raise ApiError(400, "invalid_request_error", "missing_param", "Thiếu file ảnh", "file")
    if not 0 <= wait <= 30:
        raise invalid_param("wait phải trong khoảng 0–30", "wait")
    if idempotency_key is not None and len(idempotency_key) > 255:
        raise invalid_param("Idempotency-Key tối đa 255 ký tự", "Idempotency-Key")

    meta: dict[str, Any] = {}
    if metadata:
        if len(metadata.encode()) > 4096:
            raise invalid_param("metadata tối đa 4 KB", "metadata")
        try:
            parsed = json.loads(metadata)
        except json.JSONDecodeError as exc:
            raise invalid_param("metadata phải là JSON hợp lệ", "metadata") from exc
        if not isinstance(parsed, dict):
            raise invalid_param("metadata phải là object JSON", "metadata")
        meta = parsed

    if label and label not in app.state.labels:
        raise ApiError(
            400,
            "invalid_request_error",
            "unknown_label",
            f"Nhãn '{label}' không tồn tại hoặc không active",
            "label",
        )

    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise ApiError(
            413,
            "invalid_request_error",
            "file_too_large",
            f"Ảnh vượt quá {settings.max_upload_mb} MB",
            "file",
        )
    detected = detect_image(data)
    if detected is None:
        raise ApiError(
            400,
            "invalid_request_error",
            "unsupported_image",
            "Không phải ảnh JPEG/PNG/WebP/HEIC hợp lệ",
            "file",
        )
    content_type, ext = detected

    sha = hashlib.sha256(data).hexdigest()
    fingerprint = hashlib.sha256(f"{sha}|{label or ''}|{machine_id or ''}".encode()).hexdigest()

    if idempotency_key:
        existing = (
            await session.execute(
                select(ExtractionJob).where(
                    ExtractionJob.api_key_id == auth.key_id,
                    ExtractionJob.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return await _idempotent(session, existing, fingerprint, response)

    job_id = new_id("ext")
    object_key = f"orgs/{auth.org_id}/extractions/{job_id}/original.{ext}"
    await app.state.store.put(object_key, data)
    job = ExtractionJob(
        id=job_id,
        org_id=auth.org_id,
        api_key_id=auth.key_id,
        label=label,
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint,
        image_sha256=sha,
        original_object_key=object_key,
        content_type=content_type,
        machine_id=machine_id,
        job_metadata=meta,
        webhook_url=webhook_url,
    )
    session.add(job)
    try:
        await session.commit()
    except IntegrityError:
        # Hai request cùng Idempotency-Key đến cùng lúc: bên thua dùng lại job của bên thắng.
        await session.rollback()
        await app.state.store.delete(object_key)
        existing = (
            await session.execute(
                select(ExtractionJob).where(
                    ExtractionJob.api_key_id == auth.key_id,
                    ExtractionJob.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            raise
        return await _idempotent(session, existing, fingerprint, response)

    if wait > 0:
        deadline = asyncio.get_running_loop().time() + wait
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(0.2)
            await session.refresh(job)
            if job.status in TERMINAL:
                response.status_code = 200
                return await _load(session, job)

    return {
        "id": job.id,
        "object": "extraction",
        "status": job.status,
        "label": job.label,
        "created_at": job.created_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


async def _idempotent(
    session: AsyncSession, existing: ExtractionJob, fingerprint: str, response: Response
) -> dict[str, Any]:
    if existing.request_fingerprint != fingerprint:
        raise ApiError(
            409,
            "invalid_request_error",
            "idempotency_conflict",
            "Idempotency-Key đã dùng với nội dung khác",
        )
    response.status_code = 200
    return await _load(session, existing)


@router.get("/{job_id}")
async def get_extraction(
    job_id: str,
    auth: Auth = Depends(require_scope("extractions:read")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    job = await _get_owned(session, auth, job_id)
    return await _load(session, job)


@router.get("")
async def list_extractions(
    auth: Auth = Depends(require_scope("extractions:read")),
    session: AsyncSession = Depends(get_session),
    status: str | None = None,
    decision: str | None = None,
    label: str | None = None,
    machine_id: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    limit: int = Query(20, ge=1, le=100),
    after: str | None = None,
) -> dict[str, Any]:
    stmt = select(ExtractionJob).where(ExtractionJob.org_id == auth.org_id)
    if status:
        stmt = stmt.where(ExtractionJob.status == status)
    if decision:
        stmt = stmt.where(ExtractionJob.decision == decision)
    if label:
        stmt = stmt.where(ExtractionJob.label == label)
    if machine_id:
        stmt = stmt.where(ExtractionJob.machine_id == machine_id)
    if created_after:
        stmt = stmt.where(ExtractionJob.created_at >= created_after)
    if created_before:
        stmt = stmt.where(ExtractionJob.created_at <= created_before)
    if after:
        stmt = stmt.where(ExtractionJob.id < after)  # ULID tăng theo thời gian
    rows = (
        (await session.execute(stmt.order_by(ExtractionJob.id.desc()).limit(limit + 1)))
        .scalars()
        .all()
    )
    has_more = len(rows) > limit
    page = rows[:limit]
    return {
        "object": "list",
        "data": [await _load(session, j) for j in page],
        "has_more": has_more,
        "next_cursor": page[-1].id if has_more and page else None,
    }


@router.post("/{job_id}/cancel")
async def cancel_extraction(
    job_id: str,
    auth: Auth = Depends(require_scope("extractions:write")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    now = utcnow()
    result = await session.execute(
        update(ExtractionJob)
        .where(
            ExtractionJob.id == job_id,
            ExtractionJob.org_id == auth.org_id,
            ExtractionJob.status == "queued",
        )
        .values(status="canceled", completed_at=now, expires_at=now + _CANCEL_KEEP)
    )
    await session.commit()
    job = await _get_owned(session, auth, job_id)
    if result.rowcount == 0:  # type: ignore[attr-defined]
        raise invalid_state(f"Chỉ hủy được job đang 'queued' (hiện là '{job.status}')")
    await session.refresh(job)
    return await _load(session, job)


class ReviewBody(BaseModel):
    confirmed: bool | None = None
    values: dict[str, float] | None = None
    reviewer: str | None = None
    note: str | None = None


@router.post("/{job_id}/review")
async def review_extraction(
    job_id: str,
    body: ReviewBody,
    auth: Auth = Depends(require_scope("reviews:write")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    if (body.confirmed is True) == (body.values is not None):
        raise invalid_param("Chỉ gửi đúng một trong 'confirmed: true' hoặc 'values'")
    if body.confirmed is False:
        raise invalid_param("confirmed chỉ nhận true; muốn sửa hãy gửi 'values'", "confirmed")

    job = await _get_owned(session, auth, job_id)
    if job.status != "completed":
        raise invalid_state(f"Chỉ review được job đã 'completed' (hiện là '{job.status}')")
    result = await session.get(ExtractionResult, job.id)
    assert result is not None  # job completed luôn có result

    if body.values is not None:
        if set(body.values) != {"in", "out"} or any(v < 0 for v in body.values.values()):
            raise invalid_param("values phải có đúng hai khóa 'in' và 'out' không âm", "values")
        values, kind = {k: _num(v) for k, v in body.values.items()}, "correct"
    else:
        current = {k: result.fields.get(k, {}).get("value") for k in ("in", "out")}
        if any(v is None for v in current.values()):
            raise invalid_param("Không có kết quả để xác nhận; hãy gửi 'values'", "confirmed")
        values, kind = current, "confirm"

    review = Review(
        id=new_id("rev"),
        job_id=job.id,
        kind=kind,
        values=values,
        learning_outcome=None,
        reviewer=body.reviewer,
        note=body.note,
    )
    session.add(review)
    result.final = {"in": values["in"], "out": values["out"], "source": "human"}
    job.confirmation_required = False
    learning = await learn_from_review(session, job, result, values, kind)
    review.learning_outcome = learning["outcome"]
    await session.commit()
    data = await _load(session, job)
    data["learning"] = learning
    return data


def _num(v: float) -> int | float:
    return int(v) if float(v).is_integer() else v
