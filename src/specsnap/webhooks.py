"""Durable GoScan webhook deliveries."""

import asyncio
import contextlib
import hmac
import json
import logging
import time
from datetime import timedelta

import httpx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from specsnap.core.config import Settings
from specsnap.core.ids import new_id
from specsnap.db.base import utcnow
from specsnap.db.extractions import load_extraction
from specsnap.db.models import ApiKey, ExtractionJob, WebhookDelivery

log = logging.getLogger(__name__)


async def enqueue(session: AsyncSession, settings: Settings, job: ExtractionJob) -> None:
    if not settings.webhook_url or job.org_id != settings.webhook_org_id:
        return
    key = await session.get(ApiKey, job.api_key_id)
    if key and key.org_id == job.org_id and key.env == "live":
        session.add(
            WebhookDelivery(id=new_id("whd"), job_id=job.id, event=f"extraction.{job.status}")
        )


class WebhookSender:
    def __init__(self, settings: Settings, sf: async_sessionmaker[AsyncSession]) -> None:
        self.settings = settings
        self.sf = sf
        self.stopped = asyncio.Event()

    async def run(self) -> None:
        async with httpx.AsyncClient(
            follow_redirects=False, timeout=self.settings.webhook_timeout_s
        ) as client:
            while not self.stopped.is_set():
                try:
                    if await self.send_batch(client):
                        continue
                except Exception:
                    log.exception("Webhook batch failed")
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self.stopped.wait(), self.settings.webhook_poll_s)

    async def send_batch(self, client: httpx.AsyncClient) -> bool:
        now = utcnow()
        due = (
            select(WebhookDelivery.id)
            .join(ExtractionJob)
            .where(
                ExtractionJob.org_id == self.settings.webhook_org_id,
                WebhookDelivery.status == "pending",
                WebhookDelivery.next_attempt_at <= now,
            )
            .order_by(WebhookDelivery.next_attempt_at)
            .limit(4)
        )
        async with self.sf.begin() as s:
            rows = (
                await s.scalars(
                    update(WebhookDelivery)
                    .where(WebhookDelivery.id.in_(due))
                    .values(
                        last_attempt_at=now,
                        next_attempt_at=now
                        + timedelta(seconds=self.settings.webhook_timeout_s + 30),
                        attempts=WebhookDelivery.attempts + 1,
                    )
                    .returning(WebhookDelivery)
                )
            ).all()
        await asyncio.gather(*(self.deliver(client, row) for row in rows))
        return bool(rows)

    async def deliver(self, client: httpx.AsyncClient, row: WebhookDelivery) -> None:
        code = None
        error = None
        retry = self.settings.webhook_retry_s
        try:
            if row.attempts > 1 + len(retry):
                # Lease expired after a crash on the last allowed attempt.
                raise TimeoutError("last lease expired")
            async with self.sf() as s:
                job = await s.get(ExtractionJob, row.job_id)
                if job is None or job.org_id != self.settings.webhook_org_id:
                    raise ValueError("Invalid delivery organization")
                data = await load_extraction(s, job)
            body = json.dumps(
                {"event": row.event, "data": data}, ensure_ascii=False, separators=(",", ":")
            ).encode()
            stamp = str(int(time.time()))
            secret = self.settings.webhook_secret
            assert secret is not None
            signature = hmac.digest(
                secret.get_secret_value().encode(), stamp.encode() + b"." + body, "sha256"
            ).hex()
            async with asyncio.timeout(self.settings.webhook_timeout_s):
                response = await client.post(
                    self.settings.webhook_url,
                    content=body,
                    headers={
                        "Content-Type": "application/json",
                        "SpecSnap-Event": row.event,
                        "SpecSnap-Signature": f"t={stamp},v1={signature}",
                    },
                )
            code = response.status_code
            if not response.is_success:
                error = f"HTTP {code}"
        except Exception as exc:
            error = type(exc).__name__
        now = utcnow()
        async with self.sf.begin() as s:
            stmt = (
                update(WebhookDelivery)
                .where(
                    WebhookDelivery.id == row.id,
                    WebhookDelivery.status == "pending",
                    WebhookDelivery.attempts == row.attempts,
                )
                .values(last_error=error, last_status_code=code)
            )
            if error is None:
                stmt = stmt.values(status="delivered", delivered_at=now)
            elif row.attempts <= len(retry):
                stmt = stmt.values(next_attempt_at=now + timedelta(seconds=retry[row.attempts - 1]))
            else:
                log.error(
                    "Webhook exhausted job=%s event=%s error=%s", row.job_id, row.event, error
                )
                stmt = stmt.values(status="exhausted", attempts=min(row.attempts, 1 + len(retry)))
            await s.execute(stmt)
