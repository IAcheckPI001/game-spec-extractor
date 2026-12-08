"""Endpoint /v1/extractions (docs/API.md §5.1–5.5)."""

import asyncio
import hashlib
import json
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, Response, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Select, case, exists, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.api import responses as docs
from specsnap.api.deps import Auth, get_session, require_scope
from specsnap.api.errors import ApiError, invalid_param, invalid_state, not_found
from specsnap.api.serialize import serialize_job, serialize_vision_call
from specsnap.core.ids import new_id
from specsnap.core.images import detect_image
from specsnap.db.base import utcnow
from specsnap.db.models import (
    ExtractionJob,
    ExtractionResult,
    Review,
    ScreenTemplate,
    UsageEvent,
    VisionCall,
)
from specsnap.learning.service import CellError, check_cells, learn_from_review

router = APIRouter(
    prefix="/v1/extractions", tags=["extractions"], responses=docs.errors(401, 403, 429)
)

TERMINAL = ("completed", "failed", "canceled")
REVIEW_STATUSES = ("pending", "done", "not_required")
_CANCEL_KEEP = timedelta(days=3)


def _effective_label_expr() -> Any:
    """SQL của `serialize.effective_label`: nhãn client gửi, không có thì template seed đã chọn."""
    seed = case(
        (
            ExtractionResult.profile_source.like("seed:%"),
            func.substr(ExtractionResult.profile_source, len("seed:") + 1),
        ),
        else_=None,
    )
    return func.coalesce(ExtractionJob.label, seed)


def _extractions() -> Select[tuple[ExtractionJob, ExtractionResult, Review, str, UsageEvent]]:
    latest_review = (
        select(Review.id)
        .where(Review.job_id == ExtractionJob.id)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .limit(1)
        .correlate(ExtractionJob)
        .scalar_subquery()
    )
    return (
        select(ExtractionJob, ExtractionResult, Review, ScreenTemplate.status, UsageEvent)
        .select_from(ExtractionJob)
        .outerjoin(ExtractionResult, ExtractionResult.job_id == ExtractionJob.id)
        .outerjoin(Review, Review.id == latest_review)
        .outerjoin(ScreenTemplate, ScreenTemplate.id == ExtractionJob.template_id)
        .outerjoin(UsageEvent, UsageEvent.job_id == ExtractionJob.id)
    )


async def _load(session: AsyncSession, job: ExtractionJob) -> dict[str, Any]:
    row = (await session.execute(_extractions().where(ExtractionJob.id == job.id))).one()
    return serialize_job(*row)


async def _get_owned(session: AsyncSession, auth: Auth, job_id: str) -> ExtractionJob:
    job = await session.get(ExtractionJob, job_id)
    if job is None or job.org_id != auth.org_id:
        raise not_found("Không tìm thấy extraction")
    return job


@router.post(
    "",
    status_code=202,
    response_model=None,
    responses={
        **docs.errors(413),
        400: {
            "model": docs.ErrorResponse,
            "description": "missing_param, invalid_param, unknown_label hoặc unsupported_image.",
        },
        409: {
            "model": docs.ErrorResponse,
            "description": "Idempotency-Key đã dùng với nội dung khác (idempotency_conflict).",
        },
        202: {
            "model": docs.ExtractionReceipt,
            "description": "Đã nhận ảnh. Dùng id để tra cứu kết quả.",
            "content": {
                "application/json": {
                    "example": {
                        "id": "ext_01M9ABM7RVJZGQ0P62G2M3CXZ2",
                        "object": "extraction",
                        "status": "queued",
                        "label": "lol",
                        "created_at": "2026-12-08T08:16:53Z",
                    }
                }
            },
        },
        200: {
            "model": docs.Extraction,
            "description": "Job chi tiết khi đã xử lý kịp hoặc dùng lại Idempotency-Key.",
        },
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "required": ["file"],
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                }
            },
        }
    },
)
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
    """Gửi ảnh bằng multipart/form-data.

    **Bắt buộc**: `file` <font color="red">&#42;</font>.
    **Tùy chọn**: `label`, `machine_id`, `metadata`, `wait`, `webhook_url`.
    Dịch vụ chỉ lưu webhook_url. Gửi file trực tiếp; image_url chưa được hỗ trợ.
    Idempotency-Key là header tùy chọn.
    """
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


@router.get(
    "/{job_id}",
    response_model=None,
    responses=docs.success(
        docs.ExtractionDetail, "Chi tiết extraction. Có thể yêu cầu thêm vision_calls.", 400, 404
    ),
)
async def get_extraction(
    job_id: str,
    include_vision_calls: bool = False,
    auth: Auth = Depends(require_scope("extractions:read")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    job = await _get_owned(session, auth, job_id)
    data = await _load(session, job)
    if include_vision_calls:
        calls = await session.scalars(
            select(VisionCall)
            .where(VisionCall.job_id == job.id)
            .order_by(VisionCall.started_at, VisionCall.call_id)
        )
        data["vision_calls"] = [serialize_vision_call(call) for call in calls]
    return data


@router.get(
    "",
    response_model=None,
    responses=docs.success(
        docs.ExtractionPage, "Danh sách extraction và thông tin phân trang.", 400
    ),
)
async def list_extractions(
    auth: Auth = Depends(require_scope("extractions:read")),
    session: AsyncSession = Depends(get_session),
    status: str | None = None,
    decision: str | None = None,
    label: str | None = None,
    review_status: str | None = None,
    machine_id: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    limit: int = Query(20, ge=1, le=100),
    after: str | None = None,
    offset: int | None = Query(None, ge=0),
) -> dict[str, Any]:
    if after is not None and offset is not None:
        raise invalid_param("Chỉ dùng một trong 'after' hoặc 'offset'", "offset")
    if review_status is not None and review_status not in REVIEW_STATUSES:
        raise invalid_param(f"review_status phải thuộc {list(REVIEW_STATUSES)}", "review_status")

    conds: list[Any] = [ExtractionJob.org_id == auth.org_id]
    if status:
        conds.append(ExtractionJob.status == status)
    if decision:
        conds.append(ExtractionJob.decision == decision)
    if label:
        eff = _effective_label_expr()
        conds.append(eff.is_(None) if label == "other" else eff == label)
    if review_status:
        has_review = exists().where(Review.job_id == ExtractionJob.id).correlate(ExtractionJob)
        if review_status == "done":
            conds.append(has_review)
        else:
            conds.append(~has_review)
            conds.append(ExtractionJob.confirmation_required.is_(review_status == "pending"))
    if machine_id:
        conds.append(ExtractionJob.machine_id == machine_id)
    if created_after:
        conds.append(ExtractionJob.created_at >= created_after)
    if created_before:
        conds.append(ExtractionJob.created_at <= created_before)

    join_on = ExtractionResult.job_id == ExtractionJob.id
    total = (
        await session.execute(
            select(func.count())
            .select_from(ExtractionJob)
            .outerjoin(ExtractionResult, join_on)
            .where(*conds)
        )
    ).scalar_one()

    stmt = _extractions().where(*conds)
    if after:
        stmt = stmt.where(ExtractionJob.id < after)  # ULID tăng theo thời gian
    stmt = stmt.order_by(ExtractionJob.id.desc())
    if offset:
        stmt = stmt.offset(offset)
    rows = (await session.execute(stmt.limit(limit + 1))).all()
    has_more = len(rows) > limit
    page = rows[:limit]
    return {
        "object": "list",
        "data": [serialize_job(*row) for row in page],
        "has_more": has_more,
        "next_cursor": page[-1][0].id if has_more and page else None,
        "total": total,
    }


@router.get(
    "/{job_id}/artifacts/{name}",
    response_class=Response,
    responses={
        200: {
            "description": "Nội dung nhị phân của ảnh gốc.",
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in ("image/jpeg", "image/png", "image/webp", "image/heic")
            },
            "headers": {
                "Cache-Control": {"schema": {"type": "string", "example": "private, max-age=300"}}
            },
        },
        **docs.errors(404, 410),
    },
)
async def get_artifact(
    request: Request,
    job_id: str,
    name: str,
    auth: Auth = Depends(require_scope("extractions:read")),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """v1 chỉ có `original`; trả thẳng nội dung ảnh (kho cục bộ không có presigned URL)."""
    job = await _get_owned(session, auth, job_id)
    if name != "original":
        raise not_found(f"Artifact '{name}' chưa được tạo (v1 chỉ có 'original')")
    store = request.app.state.store
    key = job.original_object_key
    if key is None or not await store.exists(key):
        raise ApiError(
            410,
            "invalid_request_error",
            "artifact_expired",
            "Ảnh đã bị xóa theo chính sách lưu trữ",
        )
    return Response(
        content=await store.get(key),
        media_type=job.content_type,
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.post(
    "/{job_id}/cancel",
    response_model=None,
    responses=docs.success(docs.Extraction, "Extraction đã hủy, status=canceled.", 404, 409),
)
async def cancel_extraction(
    job_id: str,
    auth: Auth = Depends(require_scope("extractions:write")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Hủy job đang queued. Truyền job_id trong URL. Gửi request không kèm body."""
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
    model_config = ConfigDict(
        json_schema_extra={
            "oneOf": [
                {
                    "required": ["confirmed"],
                    "properties": {"confirmed": {"const": True}, "values": {"type": "null"}},
                },
                {
                    "required": ["values"],
                    "properties": {
                        "confirmed": {"type": "null"},
                        "values": {
                            "type": "object",
                            "required": ["in", "out"],
                            "additionalProperties": False,
                            "properties": {
                                "in": {"type": "number", "minimum": 0},
                                "out": {"type": "number", "minimum": 0},
                            },
                        },
                    },
                },
            ],
            "examples": [{"confirmed": True}, {"values": {"in": 6980, "out": 4689}}],
        }
    )

    confirmed: bool | None = None
    values: dict[str, float] | None = None
    # ADR-017: ô người dùng chọn khi số khớp nhiều ô — chỉ số dòng trong `text_lines` của job
    cells: dict[str, int] | None = None
    reviewer: str | None = None
    note: str | None = None


@router.post(
    "/{job_id}/review",
    response_model=None,
    responses=docs.success(
        docs.ReviewedExtraction,
        "Extraction sau xác nhận hoặc sửa IN/OUT, kèm kết quả học.",
        400,
        404,
        409,
    ),
)
async def review_extraction(
    job_id: str,
    body: ReviewBody,
    auth: Auth = Depends(require_scope("reviews:write")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Chọn đúng một trong hai payload cho một job completed.

    * Xác nhận cả hai số đã đọc: `confirmed` <font color="red">&#42;</font> bằng `true`.
    * Sửa số: `values` <font color="red">&#42;</font> gồm `in` <font color="red">&#42;</font>
      và `out` <font color="red">&#42;</font>. Gửi đủ hai số không âm dù chỉ sửa một trường.

    Cả hai cách đều cho phép bỏ qua `reviewer`, `note` và `cells`.
    """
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
    cells = body.cells or {}
    if set(cells) - {"in", "out"}:
        raise invalid_param("cells chỉ nhận khóa 'in' và 'out'", "cells")
    try:
        check_cells(result, values, cells)
    except CellError as exc:
        raise invalid_param(str(exc), f"cells.{exc.field}") from exc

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
    job.confirmation_reason = None
    learning = await learn_from_review(session, job, result, values, kind, cells)
    review.learning_outcome = learning["outcome"]
    await session.commit()
    data = await _load(session, job)
    data["learning"] = learning
    return data


def _num(v: float) -> int | float:
    return int(v) if float(v).is_integer() else v
