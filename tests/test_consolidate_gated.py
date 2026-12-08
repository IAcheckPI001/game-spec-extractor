"""ADR-032: dọn kho template có cổng "không tệ đi" — gộp về seed, tắt rule hỏng, hoàn tác."""

from typing import Any

import pytest

from specsnap.core.ids import new_id
from specsnap.db.models import Review, ScreenTemplate, TemplateSample, TemplateVersion
from specsnap.learning import service
from specsnap.learning.consolidate import gated_cleanup, plan_retire, plan_seed_merges
from specsnap.pipeline import run
from specsnap.pipeline.fingerprint import compute
from specsnap.pipeline.learned import lines_to_json
from specsnap.pipeline.textlines import TextLine
from tests.conftest import Env
from tests.test_learning_api import completed_job, screen, tl
from tests.test_template_store import SPEC

TOTALS = {
    k: {**v, "row_anchor": [label]}
    for (k, v), label in zip(SPEC.items(), ("TOTAL IN", "TOTAL OUT"), strict=True)
}


def totals_screen(in_v: str, out_v: str) -> list[TextLine]:
    return [
        tl("METER TOTALS", 0, 0, 200),
        tl("TOTAL IN", 0, 40),
        tl(in_v, 300, 40),
        tl("TOTAL OUT", 0, 80),
        tl(out_v, 300, 80),
        tl("GAMES", 0, 120),
        tl("42", 300, 120),
    ]


@pytest.fixture
def audit_seed(monkeypatch: Any) -> None:
    """Seed giả `audit` (rule CASH IN / CASHOUT) thay cho các seed đóng gói."""
    fps = {"audit": [compute(screen("6980.00", "4684.10"))]}
    profile = {"label": "audit", "fields": SPEC}
    for mod in (run, service):
        monkeypatch.setattr(mod, "load_fingerprint_store", lambda: fps)
        monkeypatch.setattr(mod, "load_profile", lambda name: profile if name == "audit" else None)


async def _seed_row(env: Env) -> str:
    async with env.sf() as s:
        s.add(
            ScreenTemplate(
                id="tpl_seed_audit",
                name="audit",
                origin="seed",
                status="auto",
                fingerprint={},
                settings={},
                recent_outcomes=[],
            )
        )
        await s.commit()
    return "tpl_seed_audit"


async def _learned(
    env: Env, tid: str, fields: dict[str, Any], fp_lines: list[TextLine], samples: list[Any]
) -> None:
    async with env.sf() as s:
        s.add(
            ScreenTemplate(
                id=tid,
                origin="learned",
                status="learning",
                fingerprint=compute(fp_lines).to_dict(),
                settings={},
                recent_outcomes=[],
            )
        )
        await s.flush()
        s.add(TemplateVersion(template_id=tid, version=1, spec={"fields": fields}))
        for job, lines, truth in samples:
            s.add(
                TemplateSample(
                    id=new_id("smp"),
                    template_id=tid,
                    job_id=job,
                    status="corrected",
                    truth=truth,
                    text_lines=lines_to_json(lines),
                )
            )
        await s.commit()


async def _reviewed(env: Env, org: str, lines: list[TextLine], truth: dict[str, Any]) -> str:
    job = await completed_job(env, org, lines, None)
    async with env.sf() as s:
        s.add(Review(id=new_id("rev"), job_id=job, kind="correct", values=truth))
        await s.commit()
    return job


async def test_fork_explained_by_seed_is_merged_back(env: Env, audit_seed: None) -> None:
    org = await env.make_org()
    seed = await _seed_row(env)
    lines = screen("7000.00", "5000.00")
    job = await _reviewed(env, org, lines, {"in": 7000, "out": 5000})
    await _learned(env, "tpl_fork", SPEC, lines, [(job, lines, {"in": 7000, "out": 5000})])
    async with env.sf() as s:
        assert [(p.source, p.target) for p in await plan_seed_merges(s)] == [("tpl_fork", seed)]
        rep = await gated_cleanup(s)
        await s.commit()
    assert [(c.kind, c.source, c.target_name) for c in rep.applied] == [
        ("merge_seed", "tpl_fork", "audit")
    ]
    assert rep.before["ok"] == rep.after["ok"] == 1
    async with env.sf() as s:
        fork = await s.get(ScreenTemplate, "tpl_fork")
        assert fork is not None and fork.status == "disabled"
        assert fork.settings["merged_into"] == seed and len(fork.settings["merged_samples"]) == 1
        store = await service.load_templates(s)
    assert not store.learned
    assert "audit" in store.seed_fingerprints  # mẫu chuyển sang seed → dấu vân tay cộng thêm


async def test_gate_rejects_merge_that_breaks_a_reviewed_image(env: Env, audit_seed: None) -> None:
    """Mẫu của template học có cả hai cặp nhãn (seed trích đúng) nhưng template đó còn là template
    duy nhất đọc được màn TOTAL IN/OUT → gộp về seed làm hỏng ảnh đã review → bị chặn."""
    org = await env.make_org()
    await _seed_row(env)
    both = screen("7000.00", "5000.00") + [
        tl("TOTAL IN", 0, 160),
        tl("7000.00", 300, 160),
        tl("TOTAL OUT", 0, 200),
        tl("5000.00", 300, 200),
    ]
    j1 = await _reviewed(env, org, both, {"in": 7000, "out": 5000})
    totals = totals_screen("8000.00", "6000.00")
    j2 = await _reviewed(env, org, totals, {"in": 8000, "out": 6000})
    await _learned(env, "tpl_totals", TOTALS, totals, [(j1, both, {"in": 7000, "out": 5000})])
    async with env.sf() as s:
        assert [p.source for p in await plan_seed_merges(s)] == ["tpl_totals"]
        rep = await gated_cleanup(s)
        await s.commit()
    assert not rep.applied
    [(ch, broken)] = rep.rejected
    assert ch.kind == "merge_seed" and broken == [j2]
    async with env.sf() as s:  # hoàn tác đầy đủ
        tpl = await s.get(ScreenTemplate, "tpl_totals")
        assert tpl is not None and tpl.status == "learning" and "merged_into" not in tpl.settings
        samples = (await s.execute(TemplateSample.__table__.select())).all()
        assert {r.template_id for r in samples} == {"tpl_totals"}


async def test_rule_that_fails_its_own_samples_is_retired(env: Env, audit_seed: None) -> None:
    org = await env.make_org()
    lines = screen("7000.00", "5000.00")
    job = await _reviewed(env, org, lines, {"in": 7000, "out": 5000})
    broken = {k: {**v, "row_anchor": ["NOTHING HERE"]} for k, v in SPEC.items()}
    await _learned(env, "tpl_broken", broken, lines, [(job, lines, {"in": 7000, "out": 5000})])
    async with env.sf() as s:
        assert await plan_retire(s) == ["tpl_broken"]
        rep = await gated_cleanup(s)
        await s.commit()
    assert [(c.kind, c.source) for c in rep.applied] == [("retire", "tpl_broken")]
    async with env.sf() as s:
        tpl = await s.get(ScreenTemplate, "tpl_broken")
        assert tpl is not None and tpl.status == "disabled"
        assert tpl.settings["retired"] == "rule_fails_own_samples"


async def test_dry_run_rolls_back(env: Env, audit_seed: None) -> None:
    org = await env.make_org()
    await _seed_row(env)
    lines = screen("7000.00", "5000.00")
    job = await _reviewed(env, org, lines, {"in": 7000, "out": 5000})
    await _learned(env, "tpl_fork", SPEC, lines, [(job, lines, {"in": 7000, "out": 5000})])
    async with env.sf() as s:
        rep = await gated_cleanup(s)
        await s.rollback()
    assert rep.applied
    async with env.sf() as s:
        fork = await s.get(ScreenTemplate, "tpl_fork")
        assert fork is not None and fork.status == "learning"
