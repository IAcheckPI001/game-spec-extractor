"""ADR-036: exercise the API, worker, matcher, locators and SQLite together."""

import asyncio
from dataclasses import replace
from threading import Event

import cv2
import numpy as np
import pytest
from sqlalchemy import select

from specsnap.db.models import ExtractionResult, ScreenTemplate
from specsnap.pipeline import run
from specsnap.pipeline.textlines import TextLine
from specsnap.pipeline.vision import VisionReading
from specsnap.pipeline.vision_rows import VisionRows
from specsnap.worker.runner import Worker
from tests.conftest import Env, MakeEnv
from tests.test_learning_api import review, screen, tl
from tests.test_ocr_recovery import table
from tests.test_template_phases import LOL_LINES


class Rig:
    def __init__(self, env: Env, key: str):
        self.env = env
        self.key = key
        self.lines = LOL_LINES
        self.calls = 0
        self.direct = 0

    def with_usage(self, usage):
        return self

    def read(self, image, instructions, *, variant="original"):
        self.direct += 1
        return VisionReading("6980.00", "4684.00", variant)

    def read_rows(self, image):
        self.calls += 1
        return VisionRows(in_guess="6980.00", out_guess="4684.00")

    async def send(self, seed: int, label: str | None = "lol", image=None):
        pixels = np.random.default_rng(seed).integers(0, 200, (64, 96, 3), dtype=np.uint8)
        data = cv2.imencode(".png", pixels if image is None else image)[1].tobytes()
        resp = await self.env.upload(self.key, data=data, **({"label": label} if label else {}))
        job = await self.env.wait_done(self.key, resp.json()["id"], max_wait=12)
        assert job["status"] == "completed", job
        return job

    async def confirm(self, job, values=None):
        body = (
            {"confirmed": True}
            if values is None
            else {"values": {"in": values[0], "out": values[1]}}
        )
        saved = await review(self.env, self.key, job["id"], body)
        return saved["learning"]

    async def train(self, n=10, label="lol"):
        for i in range(n):
            job = await self.send(i, label)
            assert job["screen"]["confirmation_reason"] == "learning"
            outcome = await self.confirm(job)
            assert outcome["template_status"] == ("auto" if i == 9 else "learning")

    async def progress(self):
        resp = await self.env.client.get("/v1/admin/templates", headers=self.env.auth(self.key))
        (t,) = resp.json()["data"]
        return t["status"], t["confirmed_correct"], t["required_correct"]


@pytest.fixture
async def rig(make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch):
    env = await make_env(audit_rate=0, match_select=True, worker_concurrency=1)
    r = Rig(env, await env.make_key())
    monkeypatch.setattr(Worker, "_vision_for", lambda *args: r)
    monkeypatch.setattr(run.ocr, "available", lambda: True)
    monkeypatch.setattr(run.ocr, "read_text_lines", lambda _: r.lines)
    return r


async def test_new_rule_does_not_count_generic_vision(rig, monkeypatch):
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {})
    rig.lines = screen("6980.00", "4684.00")
    job = await rig.send(0, None)
    assert all("vision_proposed" in f["reasons"] for f in job["fields"].values())
    assert (await rig.confirm(job))["outcome"] == "learned"
    assert await rig.progress() == ("learning", 0, 10)
    assert (await rig.confirm(job))["reason"] == "duplicate_image"
    for i in range(1, 11):
        rig.lines = screen(f"{6980 + i}.00", f"{4684 + i}.00")
        job = await rig.send(i, None)
        assert job["screen"]["confirmation_reason"] == "learning"
        assert job["fields"]["in"]["value"] == 6980 + i
        saved = await rig.confirm(job)
        assert saved["template_status"] == ("auto" if i == 10 else "learning")
    assert (await rig.send(11, None))["decision"] == "accepted"
    assert rig.direct == 2 and rig.calls == 11


async def test_concurrent_reviews_and_sha_after_correction(rig):
    await rig.train(8)
    jobs = [await rig.send(8), await rig.send(8)]
    results = await asyncio.gather(*(rig.confirm(j) for j in jobs))
    assert sum(r.get("reason") == "duplicate_image" for r in results) == 1
    assert await rig.progress() == ("learning", 9, 10)
    job = await rig.send(9)
    assert (await rig.confirm(job, (2917, 99999)))["outcome"] == "unlocalized"
    assert (await rig.confirm(await rig.send(9)))["reason"] == "duplicate_image"
    assert await rig.progress() == ("learning", 0, 10)
    await rig.confirm(await rig.send(10))
    assert await rig.progress() == ("learning", 1, 10)


@pytest.mark.parametrize("audit", [False, True])
async def test_auto_correction_resets_even_if_value_cannot_be_located(rig, audit):
    await rig.train()
    rig.env.settings.confidence_shadow = True
    rig.env.settings.audit_rate = float(audit)
    job = await rig.send(10)
    assert job["screen"]["template_id"] and job["screen"]["template_status"] == "auto"
    assert job["screen"]["confirmation_reason"] == ("audit_sample" if audit else None)
    assert job["decision"] == ("needs_review" if audit else "accepted")
    assert rig.calls == 10 + int(audit)
    assert (await rig.confirm(job, (2917, 99999)))["template_status"] == "relearning"
    assert await rig.progress() == ("relearning", 0, 3)
    rig.env.settings.audit_rate = 0
    for i in range(2):
        await rig.confirm(await rig.send(11 + i))
    await rig.confirm(await rig.send(13), (2917, 99999))
    assert await rig.progress() == ("relearning", 0, 3)
    for i in range(3):
        new = await rig.send(14 + i)
        assert new["screen"]["confirmation_reason"] == "learning"
        assert (await rig.confirm(new))["template_status"] == ("auto" if i == 2 else "relearning")
    assert await rig.progress() == ("auto", 3, 3)
    assert (await rig.send(17))["decision"] == "accepted"
    assert rig.calls == 16 + int(audit)


async def test_old_jobs_cannot_validate_new_rounding_rule(rig):
    rig.lines = screen("7000.00", "4700.00", "TOTAL IN", "TOTAL OUT")
    await rig.train(label="meters")
    pending = []
    for i in range(3):
        rig.lines = screen("7000.00", f"{4700 + i}.79", "TOTAL IN", "TOTAL OUT")
        job = await rig.send(11 + i, "meters")
        assert job["screen"]["confirmation_reason"] == "low_confidence"
        assert "rounding_unknown" in job["fields"]["out"]["reasons"]
        pending.append(job)
    rig.lines = screen("7000.00", "4710.79", "TOTAL IN", "TOTAL OUT")
    fix = await rig.send(14, "meters")
    assert (await rig.confirm(fix, (7000, 4711)))["template_status"] == "relearning"
    async with rig.env.sf() as s:
        result = await s.get(ExtractionResult, fix["id"])
        assert result.fields["out"]["value"] == 4711
        assert result.ocr_prediction["values"]["out"] == "4710.79"
    for job in pending:
        assert (await rig.confirm(job))["reason"] == "stale_prediction"
    assert await rig.progress() == ("relearning", 0, 3)
    assert rig.calls == 10
    for i in range(3):
        rig.lines = screen("7000.00", f"{4700 + i}.79", "TOTAL IN", "TOTAL OUT")
        job = await rig.send(20 + i, "meters")
        assert job["fields"]["out"]["value"] == 4701 + i
        assert job["screen"]["confirmation_reason"] == "learning"
        assert (await rig.confirm(job))["template_status"] == ("auto" if i == 2 else "relearning")
    assert rig.calls == 13
    rig.lines = screen("7000.00", "470279", "TOTAL IN", "TOTAL OUT")
    suspect = await rig.send(30, "meters")
    assert "missing_decimal_separator" in suspect["fields"]["out"]["reasons"]
    assert suspect["decision"] == "needs_review"


async def test_in_flight_auto_job_cannot_commit_after_demotion(rig, monkeypatch):
    await rig.train()
    edit = await rig.send(30)
    started, resume = Event(), Event()

    def delayed(image):
        started.set()
        assert resume.wait(timeout=10)
        return rig.lines

    monkeypatch.setattr(run.ocr, "read_text_lines", delayed)
    busy = asyncio.create_task(rig.send(31))
    try:
        assert await asyncio.to_thread(started.wait, 5)
        assert (await rig.confirm(edit, (2917, 99999)))["template_status"] == "relearning"
    finally:
        resume.set()
    job = await busy
    assert job["decision"] == "needs_review" and job["result"] is None
    assert job["review"]["status"] == "pending"
    assert "stale_prediction" in job["fields"]["in"]["reasons"]
    assert (await rig.confirm(job))["reason"] == "stale_prediction"


async def test_auto_rejects_low_confidence_missing_or_tilted_fields(rig):
    await rig.train()
    rig.lines = [replace(line, conf=0.55) for line in LOL_LINES]
    low = await rig.send(11)
    assert low["decision"] == "needs_review"
    assert "low_ocr_confidence" in low["fields"]["out"]["reasons"]
    rig.lines = LOL_LINES[:2]
    assert (await rig.send(12))["screen"]["confirmation_reason"] == "low_confidence"
    rig.lines = [
        TextLine(t.text, t.conf, ((t.x0, t.y0), (t.x1, t.y0 + 30), (t.x1, t.y1 + 30), (t.x0, t.y1)))
        for t in LOL_LINES
    ]
    tilted = await rig.send(13)
    assert "screen_tilted" in tilted["fields"]["in"]["reasons"]
    assert tilted["decision"] == "needs_review" and rig.calls == 10


async def test_no_lines_and_ambiguous_corrections_break_streak(rig):
    await rig.train()
    rig.lines = []
    missing = await rig.send(20)
    assert (await rig.confirm(missing, (1234, 5678)))["reason"] == "no_text_lines"
    assert await rig.progress() == ("relearning", 0, 3)
    rig.lines = LOL_LINES
    await rig.confirm(await rig.send(21))
    assert await rig.progress() == ("relearning", 1, 3)
    rig.lines = [tl("12345", 30, 45)]
    ambiguous = await rig.send(22)
    assert (await rig.confirm(ambiguous, (12345, 12345)))["outcome"] == "ambiguous"
    assert await rig.progress() == ("relearning", 0, 3)


async def test_changing_policy_closes_auto_and_invalidates_unreviewed_jobs(rig):
    await rig.train()
    pending = await rig.send(10)
    tid = pending["screen"]["template_id"]
    operator = await rig.env.make_key(scopes=["templates:configure"])
    for n in (10, 11, 11):
        saved = await rig.env.client.put(
            f"/v1/admin/templates/{tid}/settings",
            headers=rig.env.auth(operator),
            json={"k": n, "n": n},
        )
        assert saved.status_code == 200
        if n == 10:
            assert await rig.progress() == ("auto", 10, 10)
    assert (await rig.confirm(pending))["reason"] == "stale_prediction"
    assert await rig.progress() == ("learning", 0, 11)
    for seed in range(11, 22):
        job = await rig.send(seed)
        assert job["decision"] == "needs_review"
        await rig.confirm(job)
        assert await rig.progress() == ("auto" if seed == 21 else "learning", seed - 10, 11)
    assert (await rig.send(22))["decision"] == "accepted"


async def test_keno_local_cells_count_once_per_sha_then_auto_requires_row_text(rig, monkeypatch):
    image, header = table()
    rig.lines = header + [tl("CASH IN", 2, 48, 62, 10), tl("CASHOUT", 2, 60, 62, 10)]
    monkeypatch.setattr(
        run, "shadow_match", lambda *_: {"check": "screen_match_shadow", "passed": True}
    )
    monkeypatch.setattr(
        run.ocr, "recognize_cells", lambda _: [("8123.00", 0.98)] * 6 + [("605.00", 0.99)] * 6
    )
    for i in range(10):
        image[0, 0] = (i, 0, 0)
        job = await rig.send(i, "keno", image)
        assert job["decision"] == "needs_review"
        assert [job["fields"][k]["value"] for k in ("in", "out")] == [8123, 605]
        await rig.confirm(job)
        if i == 0:
            repeat = await rig.send(i, "keno", image)
            assert (await rig.confirm(repeat))["reason"] == "duplicate_image"
        assert await rig.progress() == ("auto" if i == 9 else "learning", i + 1, 10)
    image[0, 0] = (10, 0, 0)
    assert (await rig.send(10, "keno", image))["decision"] == "accepted"
    rig.lines = header
    image[0, 0] = (11, 0, 0)
    weak = await rig.send(11, "keno", image)
    assert weak["decision"] == "needs_review"
    assert "column_position" in weak["fields"]["in"]["reasons"]
    assert rig.calls == 11 and rig.direct == 0


async def test_keno_vision_fallback_never_promotes(rig):
    for i in range(10):
        job = await rig.send(i, "keno")
        assert "vision_proposed" in job["fields"]["in"]["reasons"]
        assert (await rig.confirm(job))["reason"] == "not_ocr_prediction"
    assert await rig.progress() == ("learning", 0, 10)
    async with rig.env.sf() as s:
        assert (await s.scalar(select(ScreenTemplate))).recent_outcomes == []


async def test_rejected_has_no_inference_and_no_review(rig):
    image = np.zeros((200, 200, 3), np.uint8)
    image[:120] = 255
    image[120, 0] = 255
    rejected = await rig.send(1, image=image)
    assert rejected["quality"]["glare"] > 0.6
    assert rejected["reject_reasons"] == ["too_much_glare"]
    assert rejected["review"]["status"] == "not_required"
    assert rejected["checks"][0]["check"] == "quality"
    resp = await rig.env.client.post(
        f"/v1/extractions/{rejected['id']}/review",
        json={"values": {"in": 1, "out": 2}},
        headers=rig.env.auth(rig.key),
    )
    assert resp.status_code == 409
    thin = await rig.send(2, image=np.zeros((1, 2000, 3), np.uint8))
    assert thin["decision"] == "rejected" and "low_resolution" in thin["reject_reasons"]
    assert rig.calls == rig.direct == 0
    image[120, 0] = 0
    assert not (await rig.send(3, image=image))["reject_reasons"]


def test_merged_label_values_in_single_line_are_flagged():
    profile = run.load_profile("red_table")
    fields = run.extract_fields(
        [tl("Insert Coin:123 Refund Coin:456", 0, 0), tl("Refund Credits:101", 0, 50)], profile
    )
    assert "mixed_row" in fields["in"]["reasons"]
