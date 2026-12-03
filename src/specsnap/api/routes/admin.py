"""Admin: quản lý API key (docs/API.md §5.8)."""

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.api.deps import Auth, get_session, require_scope
from specsnap.api.errors import invalid_param, not_found
from specsnap.api.serialize import iso
from specsnap.core.config import Settings
from specsnap.core.ids import new_id
from specsnap.core.security import SCOPES, generate_api_key, hash_api_key
from specsnap.db.base import utcnow
from specsnap.db.models import ApiKey, ScreenTemplate

router = APIRouter(prefix="/v1/admin", tags=["admin"])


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


@router.post("/api-keys", status_code=201)
async def create_api_key(
    body: CreateKeyBody,
    request: Request,
    auth: Auth = Depends(require_scope("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    record, full = await create_key_record(session, request.app.state.settings, auth.org_id, body)
    return {**_public(record), "key": full}


@router.get("/api-keys")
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


@router.get("/templates")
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


@router.delete("/api-keys/{key_id}")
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
