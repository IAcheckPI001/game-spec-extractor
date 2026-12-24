"""ADR-041: số do OCR đọc được trả ngay; Vision đối chiếu ghi bổ sung sau."""

from collections.abc import AsyncIterator
from threading import Event
from typing import Any

import cv2
import numpy as np
import pytest
from sqlalchemy import select

from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionResult, ScreenTemplate
from specsnap.pipeline import run
from specsnap.pipeline.learned import TemplateInfo
from specsnap.pipeline.vision import VisionReading
from specsnap.pipeline.vision_rows import VisionRows
from specsnap.worker.runner import Worker
from tests.conftest import Env, MakeEnv
from tests.test_confidence_shadow import rows
from tests.test_learning_api import review
from tests.test_template_phases import LOL_LINES, _patch_ocr

ROWS = rows(("TOTAL BILLS IN $", None, "2917"), ("TOTAL HANDPAYS", None, "200179"))


class SlowRows:
    """Vision giả: `read_rows` đứng chờ tới khi test cho chạy tiếp."""

    def __init__(self) -> None:
        self.release = Event()
        self.error: Exception | None = None

    def with_usage(self, usage: object) -> "SlowRows":
        return self

    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> Any:
        return VisionReading("6980.00", "4684.00", variant)

    def read_rows(self, image: bytes) -> VisionRows:
        assert self.release.wait(timeout=10)
        if self.error is not None:
            raise self.error
        return ROWS


@pytest.fixture
def vision() -> Any:
    reader = SlowRows()
    yield reader
    reader.release.set()  # không để thread treo khi test hỏng giữa chừng


def _run(vision: SlowRows, **kw: Any) -> Any:
    info = {"seed:lol": TemplateInfo("t", "learning")}
    return run.run_pipeline(b"img", "lol", vision=vision, template_info=info, **kw)


def test_ocr_numbers_do_not_wait_for_vision(
    monkeypatch: pytest.MonkeyPatch, vision: SlowRows
) -> None:
    _patch_ocr(monkeypatch)
    out = _run(vision, defer_rows=True)
    assert out.pending_shadow is not None and not out.pending_shadow.rows.done()
    assert [out.fields[k]["value"] for k in ("in", "out")] == [2917, 2001]
    assert out.decision == "needs_review" and out.confirmation_reason == "learning"
    assert out.vision is None and out.shadow is None
    assert "confidence_shadow" not in [c["check"] for c in out.checks]

    vision.release.set()
    out.pending_shadow.rows.result(timeout=5)
    stored, shadow, entry = out.pending_shadow.score()
    assert stored is not None and len(stored["rows"]) == 2
    assert shadow["vision"] == "ok" and entry["check"] == "confidence_shadow"


def test_default_still_waits_for_vision(monkeypatch: pytest.MonkeyPatch, vision: SlowRows) -> None:
    _patch_ocr(monkeypatch)
    vision.release.set()
    out = _run(vision)
    assert out.pending_shadow is None and out.vision is not None


def test_vision_numbers_are_never_deferred(
    monkeypatch: pytest.MonkeyPatch, vision: SlowRows
) -> None:
    _patch_ocr(monkeypatch)
    monkeypatch.setattr(run.ocr, "read_text_lines", lambda _: [])
    vision.release.set()
    out = run.run_pipeline(b"img", "keno", vision=vision, shadow=True, defer_rows=True)
    assert "vision_proposed" in out.fields["in"]["reasons"]
    assert out.pending_shadow is None and out.vision is not None


class Rig:
    def __init__(self, env: Env, key: str, worker: Worker) -> None:
        self.env, self.key, self.worker = env, key, worker

    async def process(self, seed: int = 0) -> str:
        pixels = np.random.default_rng(seed).integers(0, 200, (64, 96, 3), dtype=np.uint8)
        data = cv2.imencode(".png", pixels)[1].tobytes()
        job_id: str = (await self.env.upload(self.key, data=data, label="lol")).json()["id"]
        assert await self.env.app.state.queue.claim(utcnow()) == job_id
        await self.worker.process(job_id)
        return job_id

    async def job(self, job_id: str) -> dict[str, Any]:
        url = f"/v1/extractions/{job_id}"
        resp = await self.env.client.get(url, headers=self.env.auth(self.key))
        body: dict[str, Any] = resp.json()
        return body

    async def stored(self, job_id: str) -> ExtractionResult:
        async with self.env.sf() as s:
            result = await s.get(ExtractionResult, job_id)
            assert result is not None
            return result

    async def vision_spec(self) -> dict[str, Any] | None:
        async with self.env.sf() as s:
            tpl = await s.scalar(select(ScreenTemplate).filter_by(origin="seed", name="lol"))
            return None if tpl is None else tpl.settings.get("vision_spec")


@pytest.fixture
async def rig(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch, vision: SlowRows
) -> AsyncIterator[Rig]:
    env = await make_env(run_worker=False, audit_rate=0)
    monkeypatch.setattr(Worker, "_vision_for", lambda *args: vision)
    monkeypatch.setattr(run.ocr, "available", lambda: True)
    monkeypatch.setattr(run.ocr, "read_text_lines", lambda _: LOL_LINES)
    worker = Worker(env.settings, env.sf, env.app.state.queue, env.app.state.store)
    yield Rig(env, await env.make_key(), worker)
    vision.release.set()
    await worker.drain()


def _checks(job: dict[str, Any]) -> list[str]:
    return [c["check"] for c in job["checks"]]


async def test_job_completes_first_then_stores_vision(rig: Rig, vision: SlowRows) -> None:
    job_id = await rig.process()
    job = await rig.job(job_id)
    assert job["status"] == "completed"
    assert [job["fields"][k]["value"] for k in ("in", "out")] == [2917, 2001]
    assert "confidence_shadow" not in _checks(job)
    assert (await rig.stored(job_id)).vision is None

    vision.release.set()
    await rig.worker.drain()
    after = await rig.job(job_id)
    assert after["fields"] == job["fields"] and after["decision"] == job["decision"]
    assert _checks(after) == [*_checks(job), "confidence_shadow"]
    result = await rig.stored(job_id)
    assert result.vision is not None and result.shadow is not None


async def test_review_before_vision_still_teaches_rows(rig: Rig, vision: SlowRows) -> None:
    job_id = await rig.process()
    saved = await review(rig.env, rig.key, job_id, {"confirmed": True})
    assert saved["learning"]["outcome"] == "reinforced"
    assert "vision" not in saved["learning"]
    assert await rig.vision_spec() is None

    vision.release.set()
    await rig.worker.drain()
    spec = await rig.vision_spec()
    assert spec is not None and spec["samples"] == 1
    assert (await rig.stored(job_id)).final == {"in": 2917, "out": 2001, "source": "human"}


async def test_late_rows_do_not_learn_duplicate_image(rig: Rig, vision: SlowRows) -> None:
    vision.release.set()
    first = await rig.process()
    await rig.worker.drain()
    await review(rig.env, rig.key, first, {"confirmed": True})
    assert (await rig.vision_spec() or {}).get("samples") == 1

    vision.release.clear()
    second = await rig.process()  # cùng ảnh
    saved = await review(rig.env, rig.key, second, {"confirmed": True})
    assert saved["learning"]["reason"] == "duplicate_image"
    vision.release.set()
    await rig.worker.drain()
    assert (await rig.vision_spec() or {}).get("samples") == 1


async def test_late_vision_error_keeps_the_result(rig: Rig, vision: SlowRows) -> None:
    vision.error = RuntimeError("boom")
    job_id = await rig.process()
    vision.release.set()
    await rig.worker.drain()
    job = await rig.job(job_id)
    assert job["status"] == "completed" and job["fields"]["in"]["value"] == 2917
    result = await rig.stored(job_id)
    assert result.vision is None
    assert result.shadow is not None and result.shadow["vision"] == "error:RuntimeError"
