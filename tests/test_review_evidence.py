from hashlib import sha256
from typing import Any

import pytest
from eval.replay import replay

from specsnap.db.models import ExtractionJob
from specsnap.learning import disambiguate
from specsnap.learning.service import load_templates
from specsnap.pipeline.learned import lines_to_json
from specsnap.pipeline.run import extract_fields, select_profile
from specsnap.pipeline.textlines import TextLine
from tests.conftest import Env
from tests.test_learning_api import completed_job, review, tl


def counters(a: str, b: str, x: str, y: str) -> list[TextLine]:
    values = zip(("IN PAID", "IN OTHER", "OUT PAID", "OUT OTHER"), (a, b, x, y), strict=True)
    return [
        t
        for i, (label, raw) in enumerate(values)
        for t in (tl(label, 0, 30 * i), tl(raw, 200, 30 * i))
    ]


async def job_for(env: Env, org: str, lines: list[TextLine], image: str) -> str:
    job_id = await completed_job(env, org, lines, None)
    async with env.sf() as s:
        job = await s.get(ExtractionJob, job_id)
        assert job
        job.image_sha256 = sha256(image.encode()).hexdigest()
        await s.commit()
    return job_id


@pytest.mark.parametrize(
    "history", ["same_layout", "same_file", "other_org", "still_tied", "conflicting_pair"]
)
async def test_only_independent_reviews_can_resolve_duplicate_numbers(
    env: Env, history: str
) -> None:
    org = await env.make_org()
    old_org = await env.make_org() if history == "other_org" else org
    old = counters("100", "100" if history == "still_tied" else "200", "50", "50")
    if history == "conflicting_pair":
        # Two copies of 50, neither on the OUT PAID row implied by the next image.
        old = counters("100", "50", "88", "50")
    first = await job_for(env, old_org, old, "first")
    answer = await review(
        env, await env.make_key(old_org), first, {"values": {"in": 100, "out": 50}}
    )
    assert answer["learning"]["outcome"] == "ambiguous"
    assert answer["result"] == {"in": 100, "out": 50, "source": "human"}
    assert not answer["screen"]["confirmation_required"]

    new = counters("110", "110", "60", "70")
    second = await job_for(env, org, new, "first" if history == "same_file" else "next")
    answer = await review(env, await env.make_key(org), second, {"values": {"in": 110, "out": 60}})
    if history != "same_layout":
        assert answer["learning"]["outcome"] == "ambiguous"
        return
    assert (
        answer["learning"]["outcome"] == "learned"
        and answer["learning"]["evidence"] == "prior_reviews"
    )
    assert answer["learning"]["reprocessed"] and not answer["screen"]["confirmation_required"]
    async with env.sf() as s:
        store = await load_templates(s)
    fresh = counters("357", "930", "82", "619")
    profile, _, _, source = select_profile(
        fresh, None, store.learned, store.seed_fingerprints, store.info
    )
    assert profile and source and source.startswith("learned:")
    fields = extract_fields(fresh, profile)
    assert (fields["in"]["value"], fields["out"]["value"]) == (357, 82)


async def test_replay_after_121_interleaved_reviews() -> None:
    def record(
        name: str, lines: list[TextLine], expected_in: int, expected_out: int
    ) -> dict[str, Any]:
        return {
            "job_id": name,
            "filename": name,
            "text_lines": lines_to_json(lines),
            "truth": {"in": expected_in, "out": expected_out},
            "first_generic": False,
            "first_values": {"in": None, "out": None},
        }

    stream = [record("A1", counters("100", "200", "50", "50"), 100, 50)]
    for i in range(121):
        lines = [
            tl("PAYOUT LOG", 0, 0),
            tl(str(5000 + i), 300, 0),
            tl("BONUS COUNT", 0, 45),
            tl(str(8000 + i), 300, 45),
        ]
        stream.append(record(f"B{i}", lines, 5000 + i, 8000 + i))
    stream.extend(
        [
            record("A2", counters("110", "110", "60", "70"), 110, 60),
            record("A3", counters("357", "930", "82", "619"), 357, 82),
        ]
    )
    by_id = {r["job_id"]: r for r in await replay(stream) if "job_id" in r}
    observed = (by_id["A1"]["outcomes"], by_id["A2"]["outcomes"], by_id["A3"]["first"])
    assert observed == (["ambiguous"], ["learned"], {"in": 357, "out": 82})
    assert by_id["A3"]["path"] == "learned"


async def test_group_limit_counts_only_distinct_images_newest_first(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(disambiguate, "MAX_EXAMPLES", 2)
    org = await env.make_org()
    key = await env.make_key(org)
    for n in (31, 32, 33, 33):
        lines = counters(str(n), str(n + 100), "50", "50")
        job_id = await job_for(env, org, lines, f"photo-{n}")
        await review(env, key, job_id, {"values": {"in": n, "out": 50}})
    fresh = counters("34", "134", "50", "50")
    current = await job_for(env, org, fresh, "fresh")
    async with env.sf() as s:
        job = await s.get(ExtractionJob, current)
        assert job is not None
        examples = await disambiguate.prior_examples(s, job, fresh)
    assert [truth["in"] for _, truth in examples] == [33, 32]
