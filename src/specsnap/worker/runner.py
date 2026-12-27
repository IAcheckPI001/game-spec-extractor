"""Worker: nhận job từ hàng chờ, chạy pipeline, lưu kết quả; retry + timeout (ARCHITECTURE §2)."""

import asyncio
import contextlib
import logging
from datetime import datetime, timedelta
from functools import cached_property, partial
from typing import Any

from sqlalchemy import Engine, create_engine, select, text, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool

from specsnap.core.config import Settings
from specsnap.db.base import utcnow
from specsnap.db.models import (
    ExtractionJob,
    ExtractionResult,
    Organization,
    ScreenTemplate,
    UsageEvent,
)
from specsnap.db.session import configure_sqlite
from specsnap.db.usage import VisionUsage
from specsnap.learning.cards import load_cards
from specsnap.learning.service import TemplateStoreCache, attach_vision_rows, current_prediction
from specsnap.pipeline import card_reader
from specsnap.pipeline.deadline import Deadline, PipelineTimeout
from specsnap.pipeline.run import run_pipeline
from specsnap.pipeline.stub import PendingShadow, PipelineOutput
from specsnap.pipeline.vision import MeteredVisionReader, build_reader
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
        wake: asyncio.Event | None = None,
    ) -> None:
        self.settings = settings
        self._sf = session_factory
        self._queue = queue
        self._store = store
        self._stop = asyncio.Event()
        # API đặt cờ khi có job mới để không chờ hết chu kỳ poll.
        self._wake = wake or asyncio.Event()
        self._vision: MeteredVisionReader | None = None
        self._templates = TemplateStoreCache()
        self._followups: set[asyncio.Task[None]] = set()

    @cached_property
    def _usage_engine(self) -> Engine:
        # Vision can finish on its own thread after the worker times out or shuts down.
        url = make_url(self.settings.db_url).set(drivername="sqlite")
        engine = create_engine(url, poolclass=NullPool)
        configure_sqlite(engine)
        return engine

    def _vision_for(self, org_settings: dict[str, Any]) -> MeteredVisionReader | None:
        """Cổng gửi ảnh ra ngoài (ADR-013): công tắc tổng + key của nhà cung cấp đang chọn
        (ADR-038) + org không tắt."""
        s = self.settings
        if not s.allow_external_llm or not s.vision_api_key:
            return None
        if org_settings.get("allow_external_llm", True) is False:
            return None
        if self._vision is None:
            self._vision = build_reader(
                s.vision_provider,
                anthropic_api_key=s.anthropic_api_key,
                anthropic_model=s.vision_model,
                openai_api_key=s.openai_api_key,
                openai_model=s.openai_vision_model,
                openai_base_url=s.openai_base_url,
                timeout_s=s.vision_timeout_s,
                anthropic_effort=s.vision_effort,
            )
        return self._vision

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    async def run(self) -> None:
        """Vòng lặp một worker; chạy `worker_concurrency` bản song song."""
        while not self._stop.is_set():
            # Xóa trước khi claim: job đến trong lúc claim vẫn đánh thức lượt chờ kế tiếp.
            self._wake.clear()
            try:
                job_id = await self._queue.claim(utcnow())
            except Exception:  # noqa: BLE001 — lỗi DB tạm thời không được làm chết worker
                log.exception("claim job lỗi")
                job_id = None
            if job_id is None:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._wake.wait(), timeout=self.settings.worker_poll_s)
                continue
            try:
                await self.process(job_id)
            except Exception:
                # Persistence itself may be unavailable. Janitor recovers the lease.
                log.exception("Cannot persist attempt for %s", job_id)
        await self.drain()

    async def drain(self) -> None:
        """Chờ các lượt đối chiếu Vision còn chạy nền (ADR-041)."""
        if self._followups:
            await asyncio.gather(*self._followups, return_exceptions=True)

    async def _attach_shadow(self, job_id: str, pending: PendingShadow) -> None:
        """Ghi bản đối chiếu Vision vào kết quả đã trả. Lỗi ở đây không đổi trạng thái job."""
        try:
            # Lỗi/quá hạn của lần đọc được `score` ghi lại; shield để không hủy future đang chạy.
            with contextlib.suppress(Exception):
                await asyncio.wait_for(
                    asyncio.shield(asyncio.wrap_future(pending.rows)),
                    timeout=self.settings.job_timeout_s,
                )
            vision, shadow, check = await asyncio.to_thread(pending.score)
            async with self._sf() as session:
                await session.execute(text("BEGIN IMMEDIATE"))
                await attach_vision_rows(session, job_id, vision, shadow, check)
                await session.commit()
        except Exception:  # noqa: BLE001 — kết quả đã trả; mất bản đối chiếu chỉ mất dữ liệu học
            log.exception("Cannot attach Vision rows to %s", job_id)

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
            key, label, org_id = job.original_object_key, job.label, job.org_id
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
        cards = None
        if label is None and (reader := card_reader.build_card_reader(self.settings, org_settings)):
            async with self._sf() as session:
                known = await load_cards(session, org_id)
            usage = VisionUsage(self._usage_engine, job_id, attempt)
            cards = (reader.with_usage(usage), known)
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
                        audit_rate=self.settings.audit_rate,
                        defer_rows=True,
                        cards=cards,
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
        saved = await self._complete(job_id, output, started, attempt)
        if saved and output.pending_shadow is not None:
            task = asyncio.create_task(self._attach_shadow(job_id, output.pending_shadow))
            self._followups.add(task)
            task.add_done_callback(self._followups.discard)

    async def _complete(
        self, job_id: str, out: PipelineOutput, started: datetime, attempt: int
    ) -> bool:
        """False = lượt này đã bị lượt khác thay, không ghi gì."""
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
                return False
            # The UPDATE above holds the same SQLite writer lock as a review.
            # A cached template can have changed while the OCR thread was busy.
            source = out.profile_source or ""
            tpl = None
            if source.startswith("learned:"):
                _, tid, ver = source.split(":")
                tpl = await session.get(ScreenTemplate, tid)
                job.template_version = int(ver)
            elif source.startswith("seed:"):
                tpl = await session.scalar(
                    select(ScreenTemplate).filter_by(origin="seed", name=source.split(":", 1)[1])
                )
            if tpl is not None:
                job.template_id = tpl.id
            if out.decision == "accepted" and not (
                tpl
                and tpl.status == "auto"
                and out.ocr_prediction
                and tpl.ocr_rule_hash == out.ocr_prediction["rule"]
                and await current_prediction(session, tpl, out.ocr_prediction)
            ):
                out.decision = "needs_review"
                out.confirmation_required = True
                out.confirmation_reason = "low_confidence"
                out.final = None
                for field in out.fields.values():
                    field["status"] = "needs_review"
                    field["reasons"].append("stale_prediction")
                out.checks.append(
                    {
                        "check": "template_current",
                        "passed": False,
                        "detail": "Template đã đổi trong lúc xử lý",
                    }
                )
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
                    ocr_prediction=out.ocr_prediction,
                    vision=out.vision,
                    shadow=out.shadow,
                )
            )
            await session.execute(
                update(UsageEvent)
                .where(UsageEvent.job_id == job_id)
                .values(
                    decision=out.decision, duration_ms=int((now - started).total_seconds() * 1000)
                )
            )
        return True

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
