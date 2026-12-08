"""Worker and real SDK retry loop against a local Messages API stand-in."""

import asyncio
import json
from collections.abc import Callable, Iterator
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Barrier, Event, Thread
from typing import Any

import cv2
import numpy as np
import pytest
from sqlalchemy import select

from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionJob, UsageEvent, VisionCall
from specsnap.db.usage import VisionUsage
from specsnap.pipeline import ocr
from specsnap.pipeline.stub import PipelineOutput
from specsnap.pipeline.vision import AnthropicVisionReader
from specsnap.pipeline.vision_rows import ROWS_PROMPT
from specsnap.worker import runner
from specsnap.worker.runner import Worker
from tests.conftest import Env, MakeEnv


def message(n_in: int, n_out: int, text: str = "{}") -> dict[str, Any]:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "test",
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "content": [{"type": "text", "text": text}],
        "usage": {"input_tokens": n_in, "output_tokens": n_out},
    }


Response = tuple[int, dict[str, Any]]


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[Callable[[str], Response]]]:
    handlers: list[Callable[[str], Response]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            prompt = data["messages"][0]["content"][-1]["text"]
            status, body = handlers[0](prompt)
            encoded = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("retry-after-ms", "1")
            self.end_headers()
            # A transport timeout closes the socket before the response.
            with suppress(ConnectionError):
                self.wfile.write(encoded)

        def log_message(self, *args: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{server.server_port}")
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield handlers
        finally:
            server.shutdown()
            thread.join()


async def work(make_env: MakeEnv, *, label: str = "", **options: Any) -> tuple[Env, Worker, str]:
    env = await make_env(
        run_worker=False, allow_external_llm=True, anthropic_api_key="test", **options
    )
    worker = Worker(env.settings, env.sf, env.app.state.queue, env.app.state.store)
    pixels = (np.indices((16, 16)).sum(axis=0) % 2 * 128).astype(np.uint8)
    _, png = cv2.imencode(".png", pixels)
    job_id = (await env.upload(await env.make_key(), data=png.tobytes(), label=label)).json()["id"]
    assert await env.app.state.queue.claim(utcnow()) == job_id
    return env, worker, job_id


async def usage(env: Env, job_id: str) -> tuple[UsageEvent, list[VisionCall]]:
    async with env.sf() as session:
        summary = (await session.scalars(select(UsageEvent).filter_by(job_id=job_id))).one()
        calls = (await session.scalars(select(VisionCall).filter_by(job_id=job_id))).all()
        return summary, list(calls)


async def test_parallel_variants_rows_and_repeated_receipt(
    make_env: MakeEnv,
    provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    variants = iter([(100, 10), (120, 12)])

    def serve(prompt: str) -> Response:
        if prompt == ROWS_PROMPT:
            return 200, message(80, 8)
        return 200, message(*next(variants), text='{"in_raw":"20.00","out_raw":"8.00"}')

    provider.append(serve)
    env, worker, job_id = await work(make_env, label="keno", confidence_shadow=True)
    monkeypatch.setattr(ocr, "available", lambda: True)
    monkeypatch.setattr(ocr, "read_text_lines", lambda _: [])
    await worker.process(job_id)
    summary, calls = await usage(env, job_id)
    assert sorted((c.operation, c.variant) for c in calls) == [
        ("read", "enhanced"),
        ("read", "original"),
        ("read_rows", "original"),
    ]
    assert summary.used_llm and summary.usage_status == "complete"
    assert summary.decision == "needs_review"
    assert (summary.input_tokens, summary.output_tokens, summary.llm_tokens) == (300, 30, 330)
    assert summary.duration_ms is not None and summary.duration_ms > 0
    c = calls[0]
    assert c.duration_ms is not None
    VisionUsage(worker._usage_engine, job_id, 1).finish(
        c.call_id, c.status, c.duration_ms, c.input_tokens, c.output_tokens
    )
    assert (await usage(env, job_id))[0].llm_tokens == 330


async def test_sdk_retry_and_invalid_model_json_keep_reported_tokens(
    make_env: MakeEnv,
    provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = iter([(503, {"error": {"message": "busy"}}), (200, message(41, 5, "bad JSON"))])
    provider.append(lambda _: next(responses))
    env, worker, job_id = await work(make_env, max_attempts=1)

    def pipeline(image: bytes, label: str | None, *, vision: AnthropicVisionReader, **kw: Any):
        vision.read(image, "read")

    monkeypatch.setattr(runner, "run_pipeline", pipeline)
    await worker.process(job_id)
    summary, calls = await usage(env, job_id)
    assert sorted(c.status for c in calls) == ["http_200", "http_503"]
    assert {c.worker_attempt for c in calls} == {1}
    assert summary.used_llm and summary.usage_status == "partial" and summary.duration_ms
    assert (summary.input_tokens, summary.output_tokens, summary.llm_tokens) == (41, 5, None)
    async with env.sf() as session:
        job = await session.get(ExtractionJob, job_id)
        assert job.status == "failed" and job.error["code"] == "ValueError"


async def test_worker_timeout_retry_and_late_usage(
    make_env: MakeEnv,
    provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered, release, finished = Event(), Event(), Event()

    def serve(_: str) -> Response:
        if not entered.is_set():
            entered.set()
            assert release.wait(15)
            return 200, message(40, 4)
        return 200, message(60, 6)

    provider.append(serve)
    env, worker, job_id = await work(make_env, job_timeout_s=2, max_attempts=2)

    def pipeline(image: bytes, label: str | None, *, vision: AnthropicVisionReader, **kw: Any):
        vision.read(image, "read")
        if release.is_set():
            finished.set()
        return PipelineOutput("needs_review", {})

    monkeypatch.setattr(runner, "run_pipeline", pipeline)
    try:
        await worker.process(job_id)
        async with env.sf() as session:
            job = await session.get(ExtractionJob, job_id)
            assert job.status == "queued" and job.error["code"] == "job_timeout"
        summary, calls = await usage(env, job_id)
        assert entered.is_set() and [c.status for c in calls] == ["pending"]
        assert summary.used_llm and summary.usage_status == "partial"
        assert (summary.input_tokens, summary.output_tokens, summary.llm_tokens) == (
            None,
            None,
            None,
        )
        assert await env.app.state.queue.claim(utcnow()) == job_id
        await worker.process(job_id)
        summary, calls = await usage(env, job_id)
        assert (summary.input_tokens, summary.output_tokens, summary.llm_tokens) == (60, 6, None)
        duration = summary.duration_ms
    finally:
        release.set()
        assert await asyncio.to_thread(finished.wait, 5)
    summary, calls = await usage(env, job_id)
    assert sorted(c.worker_attempt for c in calls) == [1, 2]
    assert (summary.input_tokens, summary.output_tokens, summary.llm_tokens) == (100, 10, 110)
    assert summary.usage_status == "complete" and summary.duration_ms == duration


async def test_image_preparation_error_records_zero_calls(
    make_env: MakeEnv,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env, worker, job_id = await work(make_env, max_attempts=1)

    def pipeline(image: bytes, label: str | None, *, vision: AnthropicVisionReader, **kw: Any):
        vision.read(b"invalid", "read")

    monkeypatch.setattr(runner, "run_pipeline", pipeline)
    await worker.process(job_id)
    summary, calls = await usage(env, job_id)
    assert not calls and summary.used_llm is False and summary.usage_status == "complete"
    assert (summary.input_tokens, summary.output_tokens, summary.llm_tokens) == (0, 0, 0)


async def test_two_jobs_sharing_reader_and_one_transport_timeout(
    make_env: MakeEnv,
    provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    barrier, release = Barrier(2), Event()

    def serve(prompt: str) -> Response:
        if prompt == "slow":
            release.wait(10)
        return 200, message(70, 7)

    provider.append(serve)
    env, worker, first_job = await work(make_env, max_attempts=1, vision_timeout_s=0.4)
    second_job = (await env.upload(await env.make_key(), label="lol")).json()["id"]
    assert await env.app.state.queue.claim(utcnow()) == second_job
    _, png = cv2.imencode(".png", np.zeros((16, 16, 3), dtype=np.uint8))

    def pipeline(image: bytes, label: str | None, *, vision: AnthropicVisionReader, **kw: Any):
        barrier.wait(timeout=10)
        vision.read(png.tobytes(), "slow" if label == "lol" else "fast")
        return PipelineOutput("needs_review", {})

    monkeypatch.setattr(runner, "run_pipeline", pipeline)
    try:
        await asyncio.gather(worker.process(first_job), worker.process(second_job))
    finally:
        release.set()
    success, good = await usage(env, first_job)
    failed, bad = await usage(env, second_job)
    assert len(good) == 1 and success.used_llm and success.llm_tokens == 77
    assert len(bad) == 2 and all(c.status == "ReadTimeout" for c in bad)
    assert failed.used_llm and failed.usage_status == "partial"
    assert (failed.input_tokens, failed.output_tokens, failed.llm_tokens) == (None, None, None)
    assert failed.duration_ms and success.duration_ms
    async with env.sf() as session:
        job = await session.get(ExtractionJob, second_job)
        assert job.status == "failed" and job.error["code"] == "APITimeoutError"
