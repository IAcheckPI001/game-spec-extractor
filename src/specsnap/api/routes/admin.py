"""Admin: quản lý API key (docs/API.md §5.8)."""

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.api import responses as docs
from specsnap.api.deps import Auth, get_session, require_scope
from specsnap.api.errors import ApiError, invalid_param, not_found
from specsnap.api.serialize import iso
from specsnap.core.config import Settings
from specsnap.core.ids import new_id
from specsnap.core.security import SCOPES, TEMPLATE_SETTINGS_SCOPE, generate_api_key, hash_api_key
from specsnap.db.base import utcnow
from specsnap.db.models import ApiKey, Organization, ScreenTemplate
from specsnap.learning.service import KEEP_OUTCOMES

router = APIRouter(prefix="/v1/admin", tags=["admin"], responses=docs.errors(401, 403, 429))


class CreateKeyBody(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    env: str = "live"
    scopes: list[str] = Field(
        default_factory=lambda: ["extractions:write", "extractions:read", "reviews:write"]
    )
    rate_limit_rpm: int = Field(120, ge=1, le=100_000)


def _public(key: ApiKey) -> dict[str, Any]:
    return {
        "id": key.id,
        "object": "api_key",
        "name": key.name,
        "prefix": key.prefix,
        "env": key.env,
        "scopes": key.scopes,
        "rate_limit_rpm": key.rate_limit_rpm,
        "status": key.status,
        "last_used_at": iso(key.last_used_at),
        "created_at": iso(key.created_at),
        "revoked_at": iso(key.revoked_at),
    }


async def create_key_record(
    session: AsyncSession, settings: Settings, org_id: str, body: CreateKeyBody
) -> tuple[ApiKey, str]:
    """Dùng chung cho endpoint admin và CLI. Trả (bản ghi, key đầy đủ — chỉ hiện một lần)."""
    unknown = set(body.scopes) - SCOPES
    if unknown or body.env not in ("live", "test"):
        raise invalid_param(f"scopes/env không hợp lệ: {sorted(unknown) or body.env}")
    full, prefix = generate_api_key(body.env)
    record = ApiKey(
        id=new_id("key"),
        org_id=org_id,
        name=body.name,
        prefix=prefix,
        hash=hash_api_key(full, settings.key_pepper),
        env=body.env,
        scopes=sorted(body.scopes),
        rate_limit_rpm=body.rate_limit_rpm,
    )
    session.add(record)
    await session.commit()
    return record, full


@router.post(
    "/api-keys",
    status_code=201,
    response_model=None,
    responses=docs.success(docs.CreatedKey, "API key vừa tạo, kèm khóa đầy đủ.", 400, status=201),
)
async def create_api_key(
    body: CreateKeyBody,
    request: Request,
    auth: Auth = Depends(require_scope("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Tạo API key. Body JSON yêu cầu `name` <font color="red">&#42;</font> (1–200 ký tự).

    Các trường tùy chọn là `env` (mặc định live), `scopes` và `rate_limit_rpm` (mặc định 120).
    """
    if TEMPLATE_SETTINGS_SCOPE in body.scopes:
        raise ApiError(
            403, "permission_error", "insufficient_scope", "Cấp templates:configure qua CLI"
        )
    record, full = await create_key_record(session, request.app.state.settings, auth.org_id, body)
    return {**_public(record), "key": full}


@router.get(
    "/api-keys",
    response_model=None,
    responses=docs.success(docs.ListResponse[docs.PublicKey], "Danh sách API key của tổ chức."),
)
async def list_api_keys(
    auth: Auth = Depends(require_scope("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    rows = (
        (
            await session.execute(
                select(ApiKey).where(ApiKey.org_id == auth.org_id).order_by(ApiKey.created_at)
            )
        )
        .scalars()
        .all()
    )
    return {"object": "list", "data": [_public(k) for k in rows], "has_more": False}


@router.get(
    "/templates",
    response_model=None,
    responses=docs.success(
        docs.ListResponse[docs.Template], "Danh sách template và số lần xác nhận."
    ),
)
async def list_templates(
    auth: Auth = Depends(require_scope("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Template màn hình (seed đã có xác nhận + tự học) và tiến độ lên `auto` (ADR-010)."""
    rows = (
        (await session.execute(select(ScreenTemplate).order_by(ScreenTemplate.created_at)))
        .scalars()
        .all()
    )
    data = []
    for t in rows:
        n = int(t.settings.get("n", 5))
        recent = t.recent_outcomes[-n:]
        data.append(
            {
                "id": t.id,
                "object": "screen_template",
                "name": t.name,
                "origin": t.origin,
                "status": t.status,
                "window": len(recent),
                "confirmed_correct": recent.count("confirm"),
                "corrected": recent.count("correct"),
                "settings": t.settings,
                "created_at": iso(t.created_at),
            }
        )
    return {"object": "list", "data": data, "has_more": False}


class TemplateThreshold(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    k: int = Field(ge=1, le=KEEP_OUTCOMES)
    n: int = Field(ge=1, le=KEEP_OUTCOMES)


@router.put(
    "/templates/{template_id}/settings",
    response_model=None,
    responses=docs.success(docs.Threshold, "Ngưỡng k và n đã lưu.", 400, 404),
)
async def set_template_threshold(
    template_id: str,
    body: TemplateThreshold,
    auth: Auth = Depends(require_scope(TEMPLATE_SETTINGS_SCOPE)),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    if body.k > body.n:
        raise invalid_param("k phải nhỏ hơn hoặc bằng n", "k")
    template = await session.scalar(
        update(ScreenTemplate)
        .where(ScreenTemplate.id == template_id)
        .values(settings=func.json_set(ScreenTemplate.settings, "$.k", body.k, "$.n", body.n))
        .returning(ScreenTemplate.id)
    )
    if template is None:
        raise not_found("Không tìm thấy template")
    await session.commit()
    return {"template_id": template, "k": body.k, "n": body.n}


class LearningSwitch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    enabled: bool


@router.patch(
    "/learning",
    response_model=None,
    responses=docs.success(docs.LearningSetting, "Trạng thái học đã lưu cho tổ chức.", 400),
)
async def set_learning_enabled(
    body: LearningSwitch,
    auth: Auth = Depends(require_scope("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    await session.execute(
        update(Organization)
        .where(Organization.id == auth.org_id)
        .values(
            settings=func.json_set(
                Organization.settings,
                "$.learning_enabled",
                func.json("true" if body.enabled else "false"),
            )
        )
    )
    await session.commit()
    return {"org_id": auth.org_id, "enabled": body.enabled}


@router.delete(
    "/api-keys/{key_id}",
    response_model=None,
    responses=docs.success(docs.PublicKey, "API key đã thu hồi.", 404),
)
async def revoke_api_key(
    key_id: str,
    auth: Auth = Depends(require_scope("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    key = await session.get(ApiKey, key_id)
    if key is None or key.org_id != auth.org_id:
        raise not_found("Không tìm thấy API key")
    if key.status != "revoked":
        key.status = "revoked"
        key.revoked_at = utcnow()
        await session.commit()
    return _public(key)
