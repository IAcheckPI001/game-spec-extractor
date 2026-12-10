import hmac
import json
from datetime import timedelta

import httpx
import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy import select, update

from specsnap.core.config import Settings
from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionJob, ExtractionResult, WebhookDelivery
from specsnap.webhooks import WebhookSender
from specsnap.worker import runner
from specsnap.worker.runner import Worker
from tests.conftest import MakeEnv

SECRET = "webhook-test-secret-" * 2


async def setup_env(make_env: MakeEnv):
    env = await make_env(run_worker=False)
    org = await env.make_org()
    settings = env.settings.model_copy(
        update={
            "webhook_url": "https://test.invalid/hook",
            "webhook_org_id": org,
            "webhook_secret": SecretStr(SECRET),
            "webhook_retry_s": (0, 0, 0, 0, 0),
        }
    )
    return env, org, Worker(settings, env.sf, env.app.state.queue, env.app.state.store)


@pytest.mark.parametrize("failed", [False, True])
async def test_audience_and_wire_contract(make_env: MakeEnv, failed: bool):
    env, org, worker = await setup_env(make_env)
    other = await env.make_org()
    expected = {}
    for tenant, mode, enabled in [
        (org, "live", True),
        (org, "test", True),
        (other, "live", True),
        (other, "test", True),
        (org, "live", False),
    ]:
        key = await env.make_key(tenant, env=mode)
        job = (
            await env.upload(
                key, metadata='{"goscan_upload_id":"gs-1"}', webhook_url="http://ignored"
            )
        ).json()["id"]
        if failed:
            async with env.sf.begin() as s:
                await s.execute(
                    update(ExtractionJob)
                    .where(ExtractionJob.id == job)
                    .values(original_object_key=None)
                )
        worker.settings.webhook_url = "https://test.invalid/hook" if enabled else ""
        assert await env.app.state.queue.claim(utcnow()) == job
        await worker.process(job)
        if enabled and tenant == org and mode == "live":
            expected[job] = (
                await env.client.get(f"/v1/extractions/{job}", headers=env.auth(key))
            ).json()
    async with env.sf() as s:
        rows = (await s.scalars(select(WebhookDelivery))).all()
        assert [row.job_id for row in rows] == list(expected)
    worker.settings.webhook_url = "https://test.invalid/hook"
    received = []

    def receiver(req: httpx.Request):
        assert str(req.url) == worker.settings.webhook_url
        t, v = req.headers["SpecSnap-Signature"].split(",")
        assert (
            v
            == "v1="
            + hmac.new(SECRET.encode(), t[2:].encode() + b"." + req.content, "sha256").hexdigest()
        )
        body = json.loads(req.content)
        assert body["data"] == expected[body["data"]["id"]]
        assert (
            body["event"]
            == req.headers["SpecSnap-Event"]
            == "extraction." + ("failed" if failed else "completed")
        )
        received.append(body)
        if len(received) == 1:
            raise httpx.ReadTimeout("lost response")
        return httpx.Response([302, 404, 503, 204][len(received) - 2])

    async with httpx.AsyncClient(transport=httpx.MockTransport(receiver)) as client:
        for _ in range(5):
            assert await WebhookSender(worker.settings, env.sf).send_batch(client)
    assert len(received) == 5
    async with env.sf() as s:
        row = (await s.scalars(select(WebhookDelivery))).one()
        assert (row.status, row.attempts, row.last_status_code) == ("delivered", 5, 204)
        assert (await s.get(ExtractionJob, row.job_id)).attempts == 1


async def test_lease_recovery_and_exhaustion(make_env: MakeEnv, caplog):
    env, org, worker = await setup_env(make_env)
    key = await env.make_key(org)
    job = (await env.upload(key)).json()["id"]
    await env.app.state.queue.claim(utcnow())
    await worker.process(job)
    async with env.sf.begin() as s:
        await s.execute(
            update(WebhookDelivery).values(
                attempts=1, next_attempt_at=utcnow() - timedelta(seconds=1)
            )
        )

    def receiver(req):
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(receiver)) as client:
        sender = WebhookSender(worker.settings, env.sf)
        for _ in range(5):
            assert await sender.send_batch(client)
        assert not await sender.send_batch(client)
    async with env.sf() as s:
        row = (await s.scalars(select(WebhookDelivery))).one()
        assert (row.status, row.attempts) == ("exhausted", 6)
    assert job in caplog.text
    assert (
        await env.client.get(f"/v1/extractions/{job}", headers=env.auth(key))
    ).status_code == 200


async def test_commit_failure_rolls_back_and_worker_continues(make_env: MakeEnv, monkeypatch):
    env, org, worker = await setup_env(make_env)
    key = await env.make_key(org)
    job = (await env.upload(key)).json()["id"]
    original = runner.enqueue

    async def broken(s, settings, j):
        if j.id == job and j.status == "completed":
            raise RuntimeError("storage")
        await original(s, settings, j)

    monkeypatch.setattr(runner, "enqueue", broken)
    for n in range(3):
        assert await env.app.state.queue.claim(utcnow()) == job
        await worker.process(job)
        async with env.sf() as s:
            assert await s.get(ExtractionResult, job) is None
            rows = (await s.scalars(select(WebhookDelivery))).all()
            assert [row.event for row in rows] == (["extraction.failed"] if n == 2 else [])
    following = (await env.upload(key)).json()["id"]
    assert await env.app.state.queue.claim(utcnow()) == following
    await worker.process(following)
    await worker._fail(following, "late", "late", utcnow(), 1)
    async with env.sf() as s:
        assert (await s.get(ExtractionJob, following)).status == "completed"


@pytest.mark.parametrize(
    "opts",
    [
        {"webhook_org_id": "org"},
        {"webhook_secret": SECRET},
        {"webhook_org_id": "org", "webhook_secret": "short"},
    ],
)
def test_invalid_config(opts):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, webhook_url="https://test.invalid", **opts)


async def test_requeued_after_last_attempt_skips_ocr(make_env: MakeEnv, monkeypatch):
    env, org, worker = await setup_env(make_env)
    key = await env.make_key(org)
    job = (await env.upload(key)).json()["id"]
    async with env.sf.begin() as s:
        await s.execute(update(ExtractionJob).where(ExtractionJob.id == job).values(attempts=3))
    monkeypatch.setattr(runner, "run_pipeline", lambda *a, **kw: pytest.fail("extra OCR attempt"))
    assert await env.app.state.queue.claim(utcnow()) == job
    await worker.process(job)
    async with env.sf() as s:
        assert (await s.get(ExtractionJob, job)).error["code"] == "attempts_exhausted"
        assert (await s.scalars(select(WebhookDelivery.event))).one() == "extraction.failed"


async def test_worker_retries_then_completes_once(make_env: MakeEnv, monkeypatch):
    env, org, worker = await setup_env(make_env)
    key = await env.make_key(org)
    job = (await env.upload(key)).json()["id"]
    calls = 0

    def pipeline(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TimeoutError
        return runner.PipelineOutput(decision="needs_review", fields={})

    monkeypatch.setattr(runner, "run_pipeline", pipeline)
    for _ in range(2):
        assert await env.app.state.queue.claim(utcnow()) == job
        await worker.process(job)
    async with env.sf() as s:
        assert (await s.scalars(select(WebhookDelivery.event))).one() == "extraction.completed"
    assert calls == 2


def test_env_settings(monkeypatch):
    monkeypatch.setenv("SPECSNAP_WEBHOOK_URL", "   ")
    monkeypatch.setenv("SPECSNAP_WEBHOOK_RETRY_S", "[1,2]")
    settings = Settings(_env_file=None)
    assert settings.webhook_url == ""
    assert settings.webhook_retry_s == (1, 2)


async def test_openapi_webhook(make_env: MakeEnv):
    env = await make_env(run_worker=False)
    spec = (await env.client.get("/v1/openapi.json")).json()
    operation = spec["webhooks"]["extraction"]["post"]
    assert {p["name"] for p in operation["parameters"]} == {"SpecSnap-Event", "SpecSnap-Signature"}
    assert operation["requestBody"]["required"]
    assert "/extraction" not in spec["paths"]
