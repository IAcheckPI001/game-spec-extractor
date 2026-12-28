"""ADR-045: đọc bằng model + thẻ màn hình học từ xác nhận."""

from collections.abc import Sequence
from typing import Any, Self

import pytest
from sqlalchemy import select

from specsnap.db.models import ScreenCard
from specsnap.learning import cards
from specsnap.pipeline import card_reader
from specsnap.pipeline import run as run_module
from specsnap.pipeline.card_reader import Card, CardReading, card_fields
from specsnap.pipeline.stub import PipelineOutput
from tests.conftest import PNG, Env, MakeEnv
from tests.test_learning_api import review

# Ảnh khác nội dung byte nhưng vẫn qua quality gate.
PNG2 = PNG + b"\0"
ON = {"card_reader": True, "allow_external_llm": True, "anthropic_api_key": "test"}


class FakeReader:
    def __init__(self, in_raw: str = "5220.00", out_raw: str = "179850") -> None:
        self.answer: tuple[str | None, str | None] = (in_raw, out_raw)
        self.card_text = "Terminal screen: IN is the first row, OUT the second, OUT in cents."
        self.writes: list[dict[str, Any]] = []
        self.seen: list[list[str]] = []
        self.fail = False
        self.problem: str | None = None
        self.sure = (True, True)

    def with_usage(self, usage: Any) -> Self:
        return self

    def read(self, image: bytes, known: Sequence[Card]) -> CardReading:
        if self.fail:
            raise TimeoutError("slow")
        self.seen.append([c.slug for c in known])
        return CardReading(known[0].slug if known else None, *self.answer, self.problem, *self.sure)

    def write(self, image: bytes, values: dict[str, Any], known: Sequence[Card]) -> tuple[str, str]:
        self.writes.append(values)
        return "terminal", self.card_text


def use(monkeypatch: pytest.MonkeyPatch, reader: FakeReader) -> None:
    def build(settings: Any, org_settings: dict[str, Any]) -> Any:
        if org_settings.get("allow_external_llm", True) is False:
            return None
        return reader if settings.card_reader else None

    monkeypatch.setattr(card_reader, "build_card_reader", build)


async def run_job(env: Env, key: str, data: bytes) -> dict[str, Any]:
    r = await env.upload(key, data)
    assert r.status_code in (200, 202), r.text
    # Chờ rộng: hết giờ sớm thì monkeypatch bị gỡ trước, worker dùng bộ đọc thật.
    return await env.wait_done(key, r.json()["id"], max_wait=30)


async def stored(env: Env) -> list[ScreenCard]:
    async with env.sf() as s:
        return list((await s.execute(select(ScreenCard))).scalars())


async def test_correction_creates_card_used_by_next_image(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(**ON)
    reader = FakeReader()
    use(monkeypatch, reader)
    key = await env.make_key()

    first = await run_job(env, key, PNG)
    assert first["decision"] == "needs_review"
    assert first["screen"]["confirmation_reason"] == "unknown_screen"
    assert first["fields"]["out"]["value"] == 179850

    body = await review(env, key, first["id"], {"values": {"in": 5220, "out": 1798}})
    assert body["learning"]["outcome"] == "card_queued"
    [card] = await stored(env)
    assert card.slug == "terminal" and card.version == 1
    assert (
        card.rules["out"]
        == {"unit": "cent", "rounding": "drop_fraction", "modes": ["round_half_up", "truncate"]}
        or card.rules["out"]["unit"] == "cent"
    )

    second = await run_job(env, key, PNG2)
    assert reader.seen[-1] == ["terminal"]
    assert second["screen"]["confirmation_reason"] == "learning"
    assert second["decision"] == "needs_review"
    body = await review(env, key, second["id"], {"values": {"in": 5220, "out": 1798}})
    assert body["learning"]["outcome"] == "card_confirmed"
    assert len(reader.writes) == 1
    [card] = await stored(env)
    assert len(card.samples) == 2


async def test_card_containing_a_value_is_not_saved(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(**ON)
    reader = FakeReader()
    reader.card_text = "OUT shows 179850 cents."
    use(monkeypatch, reader)
    key = await env.make_key()
    job = await run_job(env, key, PNG)
    await review(env, key, job["id"], {"values": {"in": 5220, "out": 1798}})
    assert await stored(env) == []


async def test_revised_card_must_still_read_confirmed_images(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(**ON)
    reader = FakeReader()
    use(monkeypatch, reader)
    key = await env.make_key()
    first = await run_job(env, key, PNG)
    await review(env, key, first["id"], {"values": {"in": 5220, "out": 1798}})

    reader.answer = ("1.00", "2.00")
    second = await run_job(env, key, PNG2)
    reader.card_text = "Changed text."
    # Ảnh thứ hai bị đọc sai → viết lại thẻ; thẻ mới đọc ảnh cũ sai → giữ thẻ cũ.
    await review(env, key, second["id"], {"values": {"in": 9000, "out": 8000}})
    [card] = await stored(env)
    assert card.version == 1 and card.text != "Changed text."


async def test_cards_are_private_to_an_org(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(**ON)
    reader = FakeReader()
    use(monkeypatch, reader)
    key = await env.make_key()
    job = await run_job(env, key, PNG)
    await review(env, key, job["id"], {"values": {"in": 5220, "out": 1798}})
    await run_job(env, await env.make_key(), PNG2)
    assert reader.seen[-1] == []


async def test_reader_failure_falls_back(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(**ON)
    reader = FakeReader()
    reader.fail = True
    use(monkeypatch, reader)
    key = await env.make_key()
    job = await run_job(env, key, PNG)
    assert job["status"] == "completed"
    checks = {c["check"]: c for c in job["checks"]}
    assert checks["card_reader"]["passed"] is False


def test_fallback_never_auto_accepts(monkeypatch: pytest.MonkeyPatch) -> None:
    real = run_module.run_pipeline
    accepted = PipelineOutput(
        decision="accepted",
        fields={k: {"value": 1, "status": "accepted"} for k in ("in", "out")},
        confirmation_required=False,
        confirmation_reason=None,
        final={"in": 1, "out": 1, "source": "auto"},
    )
    monkeypatch.setattr(run_module, "run_pipeline", lambda *a, **k: accepted)
    reader = FakeReader()
    reader.fail = True
    out = real(PNG, None, cards=(reader, []))  # type: ignore[arg-type]
    assert (out.decision, out.confirmation_required, out.final) == ("needs_review", True, None)
    assert {f["status"] for f in out.fields.values()} == {"needs_review"}


def test_gate_is_off_by_default(env: Env) -> None:
    assert card_reader.build_card_reader(env.settings, {}) is None
    on = env.settings.model_copy(update=ON)
    assert card_reader.build_card_reader(on, {"allow_external_llm": False}) is None


def test_fields_without_a_card_keep_the_fraction() -> None:
    fields = card_fields(CardReading(None, "4884.10", None), None)
    assert fields["in"]["value"] == "4884.10"
    assert "rounding_unknown" in fields["in"]["reasons"]
    assert fields["out"]["status"] == "unreadable"


def test_rules_and_leak_check() -> None:
    rules, right = cards.learn_rules(
        {}, {"in": "200179", "out": "61110"}, {"in": 2001, "out": 61110}
    )
    assert right
    assert rules["in"] == {"unit": "cent", "rounding": "truncate", "modes": ["truncate"]}
    assert rules["out"]["unit"] == "dollar"
    assert cards.learn_rules({}, {"in": "7", "out": None}, {"in": 8, "out": 1})[1] is False
    assert cards.leaks("row shows $1,798.50", {"in": 5220, "out": 1798})
    assert not cards.leaks("column 2 of 1200", {"in": 5220, "out": 1798})


async def test_unreadable_photo_asks_for_a_retake(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(**ON)
    reader = FakeReader()
    reader.problem = "blurry"
    reader.answer = ("5220.00", None)
    use(monkeypatch, reader)
    key = await env.make_key()
    job = await run_job(env, key, PNG)
    assert job["retake"]["reasons"] == ["blurry", "low_resolution"]
    assert job["retake"]["required"] is True and job["retake"]["message"]
    assert "blurry" in job["fields"]["out"]["reasons"]
    assert "blurry" not in job["fields"]["in"]["reasons"]


async def test_no_retake_when_read_or_not_a_photo_problem(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(**ON)
    reader = FakeReader()
    reader.problem = "blurry"
    use(monkeypatch, reader)
    key = await env.make_key()
    assert (await run_job(env, key, PNG))["retake"] is None
    reader.problem, reader.answer = "value_not_shown", ("5220.00", None)
    job = await run_job(env, key, PNG2)
    assert job["retake"] is None and "value_not_shown" in job["fields"]["out"]["reasons"]


async def test_unsure_value_is_kept_and_only_asks_to_check(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(**ON)
    reader = FakeReader()
    reader.problem, reader.sure = "blurry", (True, False)
    use(monkeypatch, reader)
    job = await run_job(env, await env.make_key(), PNG)
    assert job["retake"]["required"] is False and job["retake"]["reasons"][0] == "blurry"
    assert job["fields"]["out"]["raw"] == "179850"
    assert "uncertain_digits" in job["fields"]["out"]["reasons"]
    assert "uncertain_digits" not in job["fields"]["in"]["reasons"]


def test_stickers_are_masked_only_when_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    import cv2
    import numpy as np

    from specsnap.pipeline import card_reader, stickers

    calls: list[int] = []

    def fake_detect(img: object) -> list[object]:
        calls.append(1)
        return []

    monkeypatch.setattr(stickers, "available", lambda: True)
    monkeypatch.setattr(stickers, "detect", fake_detect)
    ok, buf = cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))
    assert ok

    card_reader.prepare(buf.tobytes())
    assert calls == []
    card_reader.prepare(buf.tobytes(), mask_stickers=True)
    assert calls == [1]
