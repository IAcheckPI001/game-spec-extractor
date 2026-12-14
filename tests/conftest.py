import asyncio
import hashlib
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from specsnap.api.app import create_app
from specsnap.api.routes.admin import CreateKeyBody, create_key_record
from specsnap.core.config import Settings
from specsnap.core.ids import new_id
from specsnap.db.base import Base
from specsnap.db.models import ApiKey, ExtractionJob, Organization
from specsnap.db.session import create_engine, create_session_factory


def _textured_png() -> bytes:
    """Ảnh giải mã được và qua quality gate (nhiễu = nhiều cạnh, không chói)."""
    import cv2
    import numpy as np

    rng = np.random.default_rng(0)
    ok, buf = cv2.imencode(".png", rng.integers(0, 200, (48, 64, 3), dtype=np.uint8))
    assert ok
    return bytes(buf.tobytes())


PNG = _textured_png()

ALL_SCOPES = ["extractions:write", "extractions:read", "reviews:write", "admin"]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,  # không đọc .env thật (vd đã bật MATCH_SELECT)
        data_dir=tmp_path / "data",
        backup_dir=tmp_path / "backups",
        key_pepper="test-pepper",
        worker_poll_s=0.02,
        retry_backoff_s=(0, 0),
        run_janitor=False,
    )


class Env:
    """Ứng dụng đang chạy + client + tiện ích tạo key/job cho test."""

    def __init__(
        self,
        app: FastAPI,
        client: AsyncClient,
        sf: async_sessionmaker[AsyncSession],
        settings: Settings,
    ) -> None:
        self.app = app
        self.client = client
        self.sf = sf
        self.settings = settings

    async def make_org(self, name: str = "org") -> str:
        async with self.sf() as s:
            org = Organization(id=new_id("org"), name=name)
            s.add(org)
            await s.commit()
            return org.id

    async def make_key(
        self,
        org_id: str | None = None,
        scopes: list[str] | None = None,
        env: str = "live",
        rate: int = 1000,
    ) -> str:
        org_id = org_id or await self.make_org()
        async with self.sf() as s:
            _, full = await create_key_record(
                s,
                self.settings,
                org_id,
                CreateKeyBody(name="t", env=env, scopes=scopes or ALL_SCOPES, rate_limit_rpm=rate),
            )
        return full

    @staticmethod
    def auth(key: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {key}"}

    async def upload(self, key: str, data: bytes = PNG, **kw: Any) -> Any:
        headers = {**self.auth(key), **kw.pop("headers", {})}
        return await self.client.post(
            "/v1/extractions",
            files={"file": ("a.png", data, "image/png")},
            data=kw,
            headers=headers,
        )

    async def wait_done(self, key: str, job_id: str, max_wait: float = 5) -> dict[str, Any]:
        deadline = asyncio.get_running_loop().time() + max_wait
        while True:
            r = await self.client.get(f"/v1/extractions/{job_id}", headers=self.auth(key))
            body: dict[str, Any] = r.json()
            if body["status"] in ("completed", "failed", "canceled"):
                return body
            if asyncio.get_running_loop().time() > deadline:
                raise AssertionError(f"job {job_id} chưa xong: {body['status']}")
            await asyncio.sleep(0.05)

    async def insert_job(self, org_id: str, key_id: str | None = None, **kw: Any) -> str:
        """Chèn thẳng một job (bỏ qua API). Tự tạo bản ghi API key nếu không chỉ định."""
        job_id = new_id("ext")
        async with self.sf() as s:
            if key_id is None:
                key_id = new_id("key")
                s.add(
                    ApiKey(
                        id=key_id,
                        org_id=org_id,
                        name="direct",
                        prefix=key_id[-12:],
                        hash="0" * 64,
                        env="test",
                        scopes=[],
                    )
                )
                await s.flush()
            # Mỗi job một ảnh khác nhau (ADR-035: ảnh trùng SHA không được đếm khi củng cố).
            kw.setdefault("image_sha256", hashlib.sha256(job_id.encode()).hexdigest())
            s.add(ExtractionJob(id=job_id, org_id=org_id, api_key_id=key_id, **kw))
            await s.commit()
        return job_id


MakeEnv = Callable[..., Awaitable[Env]]


@pytest_asyncio.fixture
async def make_env(settings: Settings) -> AsyncIterator[MakeEnv]:
    stack: list[Any] = []

    async def _make(**overrides: Any) -> Env:
        s = settings.model_copy(update=overrides)
        engine = create_engine(s)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        sf = create_session_factory(engine)
        app = create_app(s)
        ctx = app.router.lifespan_context(app)
        await ctx.__aenter__()
        client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        stack.append((ctx, client, engine))
        return Env(app, client, sf, s)

    yield _make
    for ctx, client, engine in stack:
        await client.aclose()
        await ctx.__aexit__(None, None, None)
        await engine.dispose()


@pytest_asyncio.fixture
async def env(make_env: MakeEnv) -> Env:
    return await make_env()
