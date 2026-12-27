"""Khởi tạo ứng dụng FastAPI: API + pool worker + janitor trong một tiến trình (ADR-011)."""

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from importlib import resources
from typing import Any

import yaml
from fastapi import FastAPI, Header, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import text

from specsnap import __version__
from specsnap.api import responses as docs
from specsnap.api.errors import install_error_handlers
from specsnap.api.ratelimit import RateLimiter
from specsnap.api.routes import admin, extractions, labels
from specsnap.core.config import Settings
from specsnap.db.base import utcnow
from specsnap.db.models import Organization
from specsnap.db.session import create_engine, create_session_factory
from specsnap.queue.sqlite_queue import SqliteJobQueue
from specsnap.storage.local import LocalObjectStore
from specsnap.webhooks import WebhookSender
from specsnap.worker.janitor import Janitor
from specsnap.worker.runner import Worker

log = logging.getLogger("specsnap")


class SpecSnapAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        if self.openapi_schema is not None:
            return self.openapi_schema
        schema = super().openapi()
        docs.extraction_examples(schema["paths"])
        # RequestValidationError is returned as HTTP 400 by install_error_handlers.
        for path in schema["paths"].values():
            for operation in path.values():
                operation["responses"].pop("422", None)
        return schema


def load_label_specs() -> dict[str, dict[str, Any]]:
    """Nạp profile nhãn seed (src/specsnap/labels/*.yaml)."""
    specs: dict[str, dict[str, Any]] = {}
    for entry in resources.files("specsnap.labels").iterdir():
        if entry.name.endswith(".yaml"):
            spec = yaml.safe_load(entry.read_text(encoding="utf-8"))
            specs[spec["label"]] = spec
    return specs


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logging.basicConfig(level=settings.log_level)
        engine = create_engine(settings)
        sf = create_session_factory(engine)
        store = LocalObjectStore(settings.objects_dir)
        queue = SqliteJobQueue(sf)
        app.state.settings = settings
        app.state.engine = engine
        app.state.session_factory = sf
        app.state.store = store
        app.state.queue = queue
        app.state.job_added = asyncio.Event()
        app.state.labels = load_label_specs()
        app.state.rate_limiter = RateLimiter()

        tasks: list[asyncio.Task[None]] = []
        workers: list[Worker] = []
        janitor: Janitor | None = None
        sender = None
        if settings.webhook_url:
            async with sf() as session:
                found = await session.get(Organization, settings.webhook_org_id)
            if found is None:
                await engine.dispose()
                raise ValueError("Unknown webhook organization")
        if settings.run_worker:
            if settings.webhook_url:
                sender = WebhookSender(settings, sf)
                tasks.append(asyncio.create_task(sender.run()))
            # Tiến trình trước có thể chết giữa chừng: job `processing` còn lại là mồ côi.
            await queue.requeue_stuck(utcnow(), 0)
            for _ in range(settings.worker_concurrency):
                worker = Worker(settings, sf, queue, store, app.state.job_added)
                workers.append(worker)
                tasks.append(asyncio.create_task(worker.run()))
        if settings.run_janitor:
            janitor = Janitor(settings, sf, queue, store)
            tasks.append(asyncio.create_task(janitor.run()))
        try:
            yield
        finally:
            for worker in workers:
                worker.stop()
            if sender:
                sender.stopped.set()
            if janitor:
                janitor.stop()
            await asyncio.gather(*tasks, return_exceptions=True)
            await engine.dispose()

    app = SpecSnapAPI(
        title="SpecSnap",
        version=__version__,
        lifespan=lifespan,
        openapi_url="/v1/openapi.json",
    )

    @app.webhooks.post("extraction", status_code=204, tags=["extractions"])
    def extraction_event(
        body: docs.ExtractionEvent,
        specsnap_event: str = Header(alias="SpecSnap-Event"),
        specsnap_signature: str = Header(alias="SpecSnap-Signature"),
    ) -> None:
        """GoScan nhận POST tại URL riêng cho job live thuộc tổ chức đã cấu hình.

        Kiểm HMAC trên timestamp + dấu chấm + byte body gốc. Từ chối timestamp
        lệch quá 300 giây. Lưu theo (data.id, event) rồi trả 2xx trong 10 giây.
        """

    install_error_handlers(app)

    @app.middleware("http")
    async def request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers["X-Request-Id"] = request.headers.get("x-request-id") or uuid.uuid4().hex
        return response

    @app.get(
        "/healthz",
        tags=["ops"],
        response_model=None,
        responses=docs.success(docs.Health, "Dịch vụ và cơ sở dữ liệu sẵn sàng."),
    )
    async def healthz(request: Request) -> dict[str, str]:
        async with request.app.state.session_factory() as session:
            await session.execute(text("SELECT 1"))
        return {"status": "ok", "version": __version__}

    if settings.enable_ui:

        @app.get("/ui", include_in_schema=False)
        async def test_ui() -> HTMLResponse:
            # Đọc mỗi lần gọi để sửa HTML không cần khởi động lại khi dev.
            html = (resources.files("specsnap.ui") / "index.html").read_text(encoding="utf-8")
            return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    app.include_router(extractions.router)
    app.include_router(labels.router)
    app.include_router(admin.router)
    return app
