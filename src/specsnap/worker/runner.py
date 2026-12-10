"""Worker: nhận job từ hàng chờ, chạy pipeline, lưu kết quả; retry + timeout (ARCHITECTURE §2)."""

import asyncio
import contextlib
import logging
from datetime import datetime, timedelta
from functools import cached_property, partial
from typing import Any

from sqlalchemy import Engine, create_engine, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool

from specsnap.core.config import Settings
from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionJob, ExtractionResult, Organization, UsageEvent
from specsnap.db.session import configure_sqlite
from specsnap.db.usage import VisionUsage
from specsnap.learning.service import TemplateStoreCache
from specsnap.pipeline.deadline import Deadline, PipelineTimeout
from specsnap.pipeline.run import run_pipeline
from specsnap.pipeline.stub import PipelineOutput
from specsnap.pipeline.vision import AnthropicVisionReader
from specsnap.queue.base import JobQueue
from specsnap.storage.base import ObjectStore
from specsnap.webhooks import enqueue

log = logging.getLogger("specsnap.worker")

# Thời hạn lưu ảnh theo decision (ARCHITECTURE §5)
RETENTION = {
    "accepted": timedelta(days=7),
    "needs_review": timedelta(days=30),
    "rejected": timedelta(days=3),
    "failed": timedelta(days=7),
}


class Worker:
    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        queue: JobQueue,
        store: ObjectStore,
    ) -> None:
        self.settings = settings
        self._sf = session_factory
        self._queue = queue
        self._store = store
        self._stop = asyncio.Event()
        self._vision: AnthropicVisionReader | None = None
        self._templates = TemplateStoreCache()

    @cached_property
    def _usage_engine(self) -> Engine:
        # Vision can finish on its own thread after the worker times out or shuts down.
        url = make_url(self.settings.db_url).set(drivername="sqlite")
        engine = create_engine(url, poolclass=NullPool)
        configure_sqlite(engine)
        return engine

    def _vision_for(self, org_settings: dict[str, Any]) -> AnthropicVisionReader | None:
        """Cổng gửi ảnh ra ngoài (ADR-013): công tắc tổng + API key + org không tắt."""
        s = self.settings
        if not s.allow_external_llm or not s.anthropic_api_key:
            return None
        if org_settings.get("allow_external_llm", True) is False:
            return None
        if self._vision is None:
            self._vision = AnthropicVisionReader(
                s.anthropic_api_key, s.vision_model, timeout_s=s.vision_timeout_s
            )
        return self._vision

    def stop(self) -> None:
        self._stop.set()

    async def run(self) -> None:
        """Vòng lặp một worker; chạy `worker_concurrency` bản song song."""
        while not self._stop.is_set():
            try:
                job_id = await self._queue.claim(utcnow())
            except Exception:  # noqa: BLE001 — lỗi DB tạm thời không được làm chết worker
                log.exception("claim job lỗi")
                job_id = None
            if job_id is None:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stop.wait(), timeout=self.settings.worker_poll_s)
                continue
            try:
                await self.process(job_id)
            except Exception:
                # Persistence itself may be unavailable. Janitor recovers the lease.
                log.exception("Cannot persist attempt for %s", job_id)

    async def process(self, job_id: str) -> None:
        started = utcnow()
        async with self._sf() as session:
            job = await session.get(ExtractionJob, job_id)
            if job is None or job.status != "processing":
                return
            attempt = job.attempts
        if attempt > self.settings.max_attempts:
            await self._fail(
                job_id,
                "attempts_exhausted",
                "Worker attempts exhausted",
                started,
                attempt,
                final=True,
            )
            return
        try:
            await self._process(job_id, started, attempt)
        except Exception as exc:
            log.exception("Cannot process job %s", job_id)
            await self._fail(job_id, type(exc).__name__, str(exc), started, attempt)

    async def _process(self, job_id: str, started: datetime, attempt: int) -> None:
        async with self._sf() as session, session.begin():
            job = await session.get(ExtractionJob, job_id)
            if job is None or job.status != "processing" or job.attempts != attempt:
                return
            await session.execute(
                insert(UsageEvent)
                .values(
                    org_id=job.org_id,
                    api_key_id=job.api_key_id,
                    job_id=job_id,
                    label=job.label,
                    used_llm=False,
                    input_tokens=0,
                    output_tokens=0,
                    llm_tokens=0,
                    usage_status="complete",
                )
                .on_conflict_do_nothing(index_elements=["job_id"])
            )
            key, label = job.original_object_key, job.label
            org = await session.get(Organization, job.org_id)
            org_settings = org.settings if org is not None else {}
        if key is None:
            await self._fail(
                job_id, "image_missing", "Ảnh gốc không còn", started, attempt, final=True
            )
            return
        vision = self._vision_for(org_settings)
        if vision is not None:
            vision = vision.with_usage(VisionUsage(self._usage_engine, job_id, attempt))
        # Luôn nạp kho (có cache): kể cả job có nhãn cũng cần lớp đè seed (ADR-020).
        async with self._sf() as session:
            templates = await self._templates.get(session)
        try:
            image = await self._store.get(key)
            # Hạn chót chung cho cả thread: hết hạn thì pipeline tự dừng ở ranh giới bước kế
            # tiếp, không chạy tiếp ngầm (giữ khóa OCR, gọi Vision) khi job đã được thử lại.
            deadline = Deadline.after(self.settings.job_timeout_s)
            output = await asyncio.wait_for(
                asyncio.to_thread(
                    partial(
                        run_pipeline,
                        image,
                        label,
                        vision=vision,
                        sticker_mask=self.settings.sticker_mask,
                        match_select=self.settings.match_select,
                        learned=templates.learned,
                        seed_extra=templates.seed_fingerprints,
                        deadline=deadline,
                        shadow=self.settings.confidence_shadow,
                        template_info=templates.info,
                    )
                ),
                timeout=self.settings.job_timeout_s,
            )
        except (TimeoutError, PipelineTimeout) as exc:
            stage = exc.args[0] if isinstance(exc, PipelineTimeout) and exc.args else None
            log.warning("job %s quá hạn %ss (bước %s)", job_id, self.settings.job_timeout_s, stage)
            await self._fail(
                job_id,
                "job_timeout",
                f"Quá {self.settings.job_timeout_s}s" + (f" (trước bước {stage})" if stage else ""),
                started,
                attempt,
            )
            return
        except Exception as exc:  # noqa: BLE001 — mọi lỗi pipeline đều phải được ghi nhận
            log.warning("job %s lỗi: %r", job_id, exc)
            await self._fail(
                job_id, type(exc).__name__, str(exc) or "lỗi không rõ", started, attempt
            )
            return
        await self._complete(job_id, output, started, attempt)

    async def _complete(
        self, job_id: str, out: PipelineOutput, started: datetime, attempt: int
    ) -> None:
        now = utcnow()
        async with self._sf() as session, session.begin():
            job = await session.scalar(
                update(ExtractionJob)
                .where(
                    ExtractionJob.id == job_id,
                    ExtractionJob.status == "processing",
                    ExtractionJob.attempts == attempt,
                )
                .values(status="processing")
                .returning(ExtractionJob)
            )
            if job is None:
                return
            job.status = "completed"
            job.decision = out.decision
            job.confirmation_required = out.confirmation_required
            job.confirmation_reason = out.confirmation_reason
            job.completed_at = now
            await enqueue(session, self.settings, job)
            job.error = None
            job.expires_at = now + RETENTION[out.decision]
            session.add(
                ExtractionResult(
                    job_id=job_id,
                    fields=out.fields,
                    checks=out.checks,
                    quality=out.quality,
                    reject_reasons=out.reject_reasons,
                    candidates=out.candidates,
                    timings_ms=out.timings_ms,
                    final=out.final,
                    text_lines=out.text_lines,
                    profile_source=out.profile_source,
                    vision=out.vision,
                    shadow=out.shadow,
                )
            )
            if out.profile_source and out.profile_source.startswith("learned:"):
                _, tid, ver = out.profile_source.split(":")
                job.template_id, job.template_version = tid, int(ver)
            await session.execute(
                update(UsageEvent)
                .where(UsageEvent.job_id == job_id)
                .values(
                    decision=out.decision, duration_ms=int((now - started).total_seconds() * 1000)
                )
            )

    async def _fail(
        self,
        job_id: str,
        code: str,
        message: str,
        started: datetime,
        attempt: int,
        *,
        final: bool = False,
    ) -> None:
        """Còn lượt retry → xếp lại sau backoff; hết lượt → `failed`."""
        now = utcnow()
        async with self._sf() as session, session.begin():
            job = await session.scalar(
                update(ExtractionJob)
                .where(
                    ExtractionJob.id == job_id,
                    ExtractionJob.status == "processing",
                    ExtractionJob.attempts == attempt,
                )
                .values(status="processing")
                .returning(ExtractionJob)
            )
            if job is None:
                return
            await session.execute(
                update(UsageEvent)
                .where(UsageEvent.job_id == job_id)
                .values(duration_ms=int((now - started).total_seconds() * 1000))
            )
            backoff = self.settings.retry_backoff_s
            if not final and job.attempts < self.settings.max_attempts:
                delay = backoff[min(job.attempts - 1, len(backoff) - 1)]
                job.status = "queued"
                job.next_attempt_at = now + timedelta(seconds=delay)
                job.error = {"code": code, "message": message}
            else:
                job.status = "failed"
                job.completed_at = now
                job.expires_at = now + RETENTION["failed"]
                job.error = {"code": code, "message": message}
                await enqueue(session, self.settings, job)
