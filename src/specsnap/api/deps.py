"""Phụ thuộc dùng chung của route: xác thực API key, scope, session."""

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from fastapi import Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.api.errors import ApiError
from specsnap.core.security import PREFIX_LEN, verify_api_key
from specsnap.db.base import utcnow
from specsnap.db.models import ApiKey


@dataclass
class Auth:
    key_id: str
    org_id: str
    env: str
    scopes: frozenset[str]


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session


def _auth_error(code: str, message: str) -> ApiError:
    return ApiError(401, "authentication_error", code, message)


async def authenticate(
    request: Request, response: Response, session: AsyncSession = Depends(get_session)
) -> Auth:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _auth_error("invalid_api_key", "Thiếu hoặc sai header Authorization: Bearer <key>")

    key = (
        await session.execute(select(ApiKey).where(ApiKey.prefix == token[:PREFIX_LEN]))
    ).scalar_one_or_none()
    settings = request.app.state.settings
    if (
        key is None
        or key.status != "active"
        or not verify_api_key(token, key.hash, settings.key_pepper)
    ):
        raise _auth_error("invalid_api_key", "API key không hợp lệ hoặc đã bị thu hồi")

    allowed, remaining, reset = request.app.state.rate_limiter.check(key.id, key.rate_limit_rpm)
    rl_headers = {
        "X-RateLimit-Limit-Requests": str(key.rate_limit_rpm),
        "X-RateLimit-Remaining-Requests": str(remaining),
        "X-RateLimit-Reset-Requests": f"{reset}s",
    }
    if not allowed:
        raise ApiError(
            429,
            "rate_limit_error",
            "rate_limit_exceeded",
            "Vượt giới hạn tốc độ",
            headers={**rl_headers, "Retry-After": str(reset)},
        )
    response.headers.update(rl_headers)

    now = utcnow()
    if key.last_used_at is None or now - key.last_used_at > timedelta(minutes=1):
        key.last_used_at = now
        await session.commit()
    return Auth(key.id, key.org_id, key.env, frozenset(key.scopes))


def require_scope(scope: str) -> Callable[..., Any]:
    async def _dep(auth: Auth = Depends(authenticate)) -> Auth:
        if scope not in auth.scopes:
            raise ApiError(403, "permission_error", "insufficient_scope", f"Thiếu scope '{scope}'")
        return auth

    return _dep
