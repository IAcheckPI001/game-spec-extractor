import asyncio
from datetime import timedelta

import pytest

from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionJob
from specsnap.pipeline.stub import PipelineOutput
from specsnap.queue.sqlite_queue import SqliteJobQueue
from specsnap.worker import runner
from specsnap.worker.runner import Worker
from tests.conftest import PNG, MakeEnv


async def test_claim_is_atomic_across_concurrent_workers(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    org = await env.make_org()
    ids = {await env.insert_job(org) for _ in range(3)}
    queue = SqliteJobQueue(env.sf)

    claimed = await asyncio.gather(*(queue.claim(utcnow()) for _ in range(8)))
    got = [c for c in claimed if c]
    assert sorted(got) == sorted(ids)  # mỗi job đúng một lần, không trùng
    assert await queue.claim(utcnow()) is None

    async with env.sf() as s:
        job = await s.get(ExtractionJob, got[0])
        assert job is not None and job.status == "processing" and job.attempts == 1


async def test_claim_respects_next_attempt_at(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    org = await env.make_org()
    await env.insert_job(org, next_attempt_at=utcnow() + timedelta(minutes=5))
    assert await SqliteJobQueue(env.sf).claim(utcnow()) is None


async def test_requeue_stuck(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    org = await env.make_org()
    old = await env.insert_job(
        org, status="processing", started_at=utcnow() - timedelta(minutes=10)
    )
    fresh = await env.insert_job(org, status="processing", started_at=utcnow())
    queue = SqliteJobQueue(env.sf)
    assert await queue.requeue_stuck(utcnow(), 300) == 1
    async with env.sf() as s:
        a, b = await s.get(ExtractionJob, old), await s.get(ExtractionJob, fresh)
        assert a is not None and b is not None
        assert (a.status, b.status) == ("queued", "processing")


async def _worker(env, queue: SqliteJobQueue) -> Worker:  # type: ignore[no-untyped-def]
    return Worker(env.settings, env.sf, queue, env.app.state.store)


async def test_pipeline_error_retries_then_fails(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(run_worker=False, max_attempts=2)
    key = await env.make_key()
    job_id = (await env.upload(key)).json()["id"]

    def boom(image: bytes, label: str | None, **_: object) -> PipelineOutput:
        raise RuntimeError("OCR hỏng")

    monkeypatch.setattr(runner, "run_pipeline", boom)
    queue = SqliteJobQueue(env.sf)
    worker = await _worker(env, queue)

    assert await queue.claim(utcnow()) == job_id
    await worker.process(job_id)
    async with env.sf() as s:
        job = await s.get(ExtractionJob, job_id)
        assert job is not None
        assert (job.status, job.attempts) == ("queued", 1)  # còn lượt → xếp lại
        assert job.error is not None and job.error["code"] == "RuntimeError"

    assert await queue.claim(utcnow() + timedelta(seconds=1)) == job_id
    await worker.process(job_id)
    async with env.sf() as s:
        job = await s.get(ExtractionJob, job_id)
        assert job is not None
        assert (job.status, job.attempts) == ("failed", 2)  # hết lượt
        assert job.completed_at is not None and job.expires_at is not None
        assert job.decision is None  # failed ≠ rejected


async def test_pipeline_timeout_counts_as_failure(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    import time

    env = await make_env(run_worker=False, max_attempts=1, job_timeout_s=0)
    key = await env.make_key()
    job_id = (await env.upload(key)).json()["id"]
    monkeypatch.setattr(runner, "run_pipeline", lambda image, label, **_: time.sleep(0.2))  # type: ignore[arg-type]
    queue = SqliteJobQueue(env.sf)
    assert await queue.claim(utcnow()) == job_id
    await (await _worker(env, queue)).process(job_id)
    async with env.sf() as s:
        job = await s.get(ExtractionJob, job_id)
        assert job is not None and job.status == "failed"
        assert job.error is not None and job.error["code"] == "job_timeout"


async def test_worker_passes_deadline_and_pipeline_timeout_is_job_timeout(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pipeline tự dừng khi quá hạn (PipelineTimeout) được ghi như timeout của job."""
    from specsnap.pipeline.deadline import Deadline, PipelineTimeout

    env = await make_env(run_worker=False, max_attempts=1, job_timeout_s=30)
    key = await env.make_key()
    job_id = (await env.upload(key)).json()["id"]
    seen: list[Deadline | None] = []

    def stops(image: bytes, label: str | None, **kw: object) -> PipelineOutput:
        d = kw.get("deadline")
        seen.append(d if isinstance(d, Deadline) else None)
        raise PipelineTimeout("ocr")

    monkeypatch.setattr(runner, "run_pipeline", stops)
    queue = SqliteJobQueue(env.sf)
    assert await queue.claim(utcnow()) == job_id
    await (await _worker(env, queue)).process(job_id)
    d = seen[0]
    assert d is not None and 25 < d.remaining() <= 30
    async with env.sf() as s:
        job = await s.get(ExtractionJob, job_id)
        assert job is not None and job.status == "failed"
        assert job.error is not None and job.error["code"] == "job_timeout"
        assert "ocr" in job.error["message"]


async def test_missing_image_fails_immediately(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    org = await env.make_org()
    job_id = await env.insert_job(org, original_object_key=None)
    queue = SqliteJobQueue(env.sf)
    assert await queue.claim(utcnow()) == job_id
    await (await _worker(env, queue)).process(job_id)
    async with env.sf() as s:
        job = await s.get(ExtractionJob, job_id)
        assert job is not None and job.status == "failed"
        assert job.error is not None and job.error["code"] == "image_missing"


async def test_restart_requeues_orphaned_processing_jobs(make_env: MakeEnv) -> None:
    """Job 'processing' mồ côi sau khi tiến trình chết được xếp lại khi ứng dụng khởi động."""
    env = await make_env(run_worker=False)
    org = await env.make_org()
    orphan = await env.insert_job(org, status="processing", started_at=utcnow())
    await SqliteJobQueue(env.sf).requeue_stuck(utcnow(), 0)
    async with env.sf() as s:
        job = await s.get(ExtractionJob, orphan)
        assert job is not None and job.status == "queued"
    assert PNG  # tránh cảnh báo import chưa dùng
