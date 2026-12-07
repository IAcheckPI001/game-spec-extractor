"""ADR-018: template nhiều dấu vân tay, gắn mẫu vào template sẵn có, gộp template gần giống."""

from typing import Any

from sqlalchemy import select

from specsnap.db.models import ExtractionResult, ScreenTemplate, TemplateSample, TemplateVersion
from specsnap.learning.consolidate import apply_consolidation, plan_consolidation
from specsnap.learning.service import KnownTemplate, find_link, known_templates, load_templates
from specsnap.pipeline import run
from specsnap.pipeline.fingerprint import compute
from specsnap.pipeline.learned import LearnedTemplate, lines_to_json
from specsnap.pipeline.textlines import TextLine
from tests.conftest import Env
from tests.test_learning_api import completed_job, review, screen, tl


def other_screen() -> list[TextLine]:
    return [
        tl("BONUS HISTORY", 0, 0, 220),
        tl("GAME 1", 0, 40),
        tl("WIN", 120, 40),
        tl("12", 300, 40),
        tl("GAME 2", 0, 80),
        tl("LOSE", 120, 80),
        tl("7", 300, 80),
    ]


SPEC = {
    "in": {
        "locator": "row_anchor",
        "row_anchor": ["CASH IN"],
        "raw_format": r"^\d+(\.\d+)?$",
        "unit": "dollar",
        "rounding": "truncate",
    },
    "out": {
        "locator": "row_anchor",
        "row_anchor": ["CASHOUT"],
        "raw_format": r"^\d+(\.\d+)?$",
        "unit": "dollar",
        "rounding": "truncate",
    },
}


# ---------- chọn profile: mọi dấu vân tay của template đều được so ----------
def test_select_profile_uses_every_fingerprint() -> None:
    lines = screen("6980.00", "4684.10")
    only_other = LearnedTemplate("tpl_x", 1, (compute(other_screen()),), SPEC)
    _, _, checks, source = run.select_profile(lines, None, [only_other])
    assert source != only_other.key
    both = LearnedTemplate("tpl_x", 1, (compute(other_screen()), compute(lines)), SPEC)
    profile, reasons, _, source = run.select_profile(lines, None, [both])
    assert source == both.key and reasons == ["screen_auto_matched"]
    assert profile is not None and profile["fields"] == SPEC


def test_seed_extra_fingerprints_join_the_seed(monkeypatch: Any) -> None:
    lines = other_screen()
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {"lol": [compute(screen("1", "2"))]})
    _, _, _, source = run.select_profile(lines, None)
    assert source is None
    _, _, _, source = run.select_profile(lines, None, seed_extra={"lol": [compute(lines)]})
    assert source == "seed:lol"


# ---------- gắn mẫu (linked) ----------
def test_equal_totals_in_different_rows_do_not_identify_a_template() -> None:
    lines = screen("7000.00", "5000.00") + [tl("ALTERNATE", 0, 240), tl("5000.00", 500, 240)]
    other = {**SPEC, "out": {**SPEC["out"], "row_anchor": ["ALTERNATE"]}}
    known = [
        KnownTemplate("seed:first", SPEC, [compute(lines)], None),
        KnownTemplate("seed:other", other, [compute(lines)], None),
    ]
    values = {"in": 7000, "out": 5000}
    assert all(find_link(lines, values, [template]) for template in known)
    assert find_link(lines, values, known) is None


async def _learn_first(env: Env, org: str, key: str) -> str:
    job = await completed_job(env, org, screen("6980.00", "4684.10"), None)
    body = await review(env, key, job, {"values": {"in": 6980, "out": 4684}})
    assert body["learning"]["outcome"] == "learned"
    tpl_id: str = body["learning"]["template_id"]
    return tpl_id


async def test_unrecognized_known_screen_links_instead_of_new_template(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    tpl_id = await _learn_first(env, org, key)
    # Ảnh sau cùng loại nhưng không được nhận ra (Vision tổng quát), người dùng sửa số
    job = await completed_job(env, org, screen("7000.00", "5000.00"), "generic")
    body = await review(env, key, job, {"values": {"in": 7000, "out": 5000}})
    assert body["learning"]["outcome"] == "linked"
    assert body["learning"]["template_id"] == tpl_id
    assert body["learning"]["reprocessed"] is True
    assert (body["fields"]["in"]["value"], body["fields"]["out"]["value"]) == (7000, 5000)
    async with env.sf() as s:
        n_learned = len(
            (await s.execute(select(ScreenTemplate).where(ScreenTemplate.origin == "learned")))
            .scalars()
            .all()
        )
        store = await load_templates(s)
    assert n_learned == 1  # không sinh template trùng
    lt = next(t for t in store.learned if t.id == tpl_id)
    assert len(lt.fingerprints) == 3  # lúc tạo + mẫu học + mẫu gắn


async def test_link_requires_exact_values_and_selected_cells(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    await _learn_first(env, org, key)
    lines = screen("7000.50", "5000.00")
    async with env.sf() as s:
        known = await known_templates(s)
    # Rule trích 7000.50 (truncate → 7000) — chỉ "đúng sau làm tròn" không đủ để gắn
    assert find_link(lines, {"in": 7000, "out": 5000}, known) is None
    lines = screen("7000.00", "5000.00")
    assert find_link(lines, {"in": 7000, "out": 5000}, known) is not None
    netto = next(i for i, t in enumerate(lines) if t.text == "2295.90")
    assert find_link(lines, {"in": 7000, "out": 5000}, known, cells={"in": netto}) is None


async def test_corrected_sample_not_explained_does_not_add_fingerprint(env: Env) -> None:
    """Mẫu `corrected` mà rule không trích đúng (seed bị nhận nhầm) không được cộng dấu vân tay."""
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    lines = screen("6980.00", "4684.10")
    job = await completed_job(env, org, lines, "seed:lol")
    async with env.sf() as s:
        res = await s.get(ExtractionResult, job)
        assert res is not None
        res.fields = {"in": {"value": 1}, "out": {"value": 2}}
        await s.commit()
    body = await review(env, key, job, {"values": {"in": 6980, "out": 4684}})
    assert body["learning"]["reason"] == "forked_from_seed:lol"
    async with env.sf() as s:
        store = await load_templates(s)
        statuses = [x.status for x in (await s.execute(select(TemplateSample))).scalars()]
    assert "lol" not in store.seed_fingerprints
    assert statuses == ["corrected"]  # mẫu thuộc template tách ra, không thuộc seed


async def test_near_duplicate_gets_new_version_instead_of_new_template(env: Env) -> None:
    """Template học gần giống mà rule cũ không trích được ảnh mới → thêm phiên bản (nếu rule mới
    vẫn đúng mọi mẫu cũ) thay vì tạo template trùng."""
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    old_lines = screen("6980.00", "4684.10")
    old_job = await completed_job(env, org, old_lines, None)
    # Rule cũ hỏng (vd neo học từ chữ OCR đọc sai) nên không trích được ảnh mới
    broken = {k: {**v, "row_anchor": ["NOTHING HERE"]} for k, v in SPEC.items()}
    async with env.sf() as s:
        s.add(
            ScreenTemplate(
                id="tpl_old",
                origin="learned",
                status="learning",
                fingerprint=compute(old_lines).to_dict(),
                settings={},
                recent_outcomes=[],
            )
        )
        await s.flush()
        s.add(TemplateVersion(template_id="tpl_old", version=1, spec={"fields": broken}))
        s.add(
            TemplateSample(
                id="smp_old",
                template_id="tpl_old",
                job_id=old_job,
                status="corrected",
                truth={"in": 6980, "out": 4684},
                text_lines=lines_to_json(old_lines),
            )
        )
        await s.commit()
    job = await completed_job(env, org, screen("7000.00", "5000.00"), "generic")
    body = await review(env, key, job, {"values": {"in": 7000, "out": 5000}})
    assert body["learning"]["outcome"] == "learned"
    assert body["learning"]["template_id"] == "tpl_old"
    assert body["learning"]["template_version"] == 2
    assert body["learning"]["reason"] == "merged_into_similar"


async def test_consolidate_merges_duplicate_learned_templates(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    keep = await _learn_first(env, org, key)
    dup_lines = screen("7000.00", "5000.00")
    dup_job = await completed_job(env, org, dup_lines, None)
    async with env.sf() as s:  # template trùng sinh trước ADR-018 (rule tương đương)
        s.add(
            ScreenTemplate(
                id="tpl_dup",
                origin="learned",
                status="learning",
                fingerprint=compute(dup_lines).to_dict(),
                settings={},
                recent_outcomes=[],
            )
        )
        await s.flush()
        s.add(TemplateVersion(template_id="tpl_dup", version=1, spec={"fields": SPEC}))
        s.add(
            TemplateSample(
                id="smp_dup",
                template_id="tpl_dup",
                job_id=dup_job,
                status="corrected",
                truth={"in": 7000, "out": 5000},
                text_lines=lines_to_json(dup_lines),
            )
        )
        await s.commit()
    async with env.sf() as s:
        plans = await plan_consolidation(s)
        assert [(p.source, p.target) for p in plans] == [("tpl_dup", keep)]
        await apply_consolidation(s, plans)
        await s.commit()
    async with env.sf() as s:
        dup = await s.get(ScreenTemplate, "tpl_dup")
        smp = await s.get(TemplateSample, "smp_dup")
        assert dup is not None and dup.status == "disabled"
        assert dup.settings["merged_into"] == keep
        assert smp is not None and smp.template_id == keep
        assert await plan_consolidation(s) == []
