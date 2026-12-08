"""ADR-030: OCR không học được rule (không đọc ra số, hoặc mơ hồ) nhưng Vision đọc đúng ở dòng có
tên → vẫn nhớ màn hình bằng bộ nhớ dòng Vision, để ảnh sau cùng loại được Mức 0 đề xuất."""

from typing import Any

from sqlalchemy import func, select

from specsnap.db.models import ExtractionResult, ScreenTemplate
from specsnap.learning.service import load_templates
from specsnap.pipeline import run
from tests.conftest import Env
from tests.test_confidence_shadow import rows
from tests.test_learning_api import completed_job, review, tl

# Màn kiểu keno: OCR đọc được nhãn nhưng không đọc được số (font điểm ảnh).
LABELS_ONLY = [tl("TERHINAL AUDIT", 0, 0, 200), tl("CASH IN", 0, 40), tl("CASHOUT", 0, 80)]


def audit(cash_in: str, cash_out: str) -> dict[str, Any]:
    return rows(
        ("CASH IN", None, cash_in), ("CASHOUT", None, cash_out), ("NETHOLD", None, "2295.90")
    ).to_json()


async def generic_job(env: Env, org: str, vision: dict[str, Any], shown: tuple[Any, Any]) -> str:
    job = await completed_job(env, org, LABELS_ONLY, "generic")
    async with env.sf() as s:
        res = await s.get(ExtractionResult, job)
        assert res is not None
        res.vision = vision
        res.fields = {"in": {"value": shown[0]}, "out": {"value": shown[1]}}
        await s.commit()
    return job


async def vision_only_count(env: Env) -> int:
    async with env.sf() as s:
        tpls = (await s.execute(select(ScreenTemplate))).scalars().all()
        return sum(1 for t in tpls if t.settings.get("vision_only"))


async def test_unlocalized_generic_review_creates_vision_only_memory(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job = await generic_job(env, org, audit("7380.00", "4884.10"), (7380, "4884.10"))
    body = await review(env, key, job, {"values": {"in": 7380, "out": 4884}})
    assert body["learning"]["outcome"] == "unlocalized"
    assert body["learning"]["vision"] == "vision_only:learned"
    assert await vision_only_count(env) == 1

    # Ảnh sau cùng loại rơi về Vision tổng quát → Mức 0 dùng tên dòng + làm tròn đã học
    store = await _store(env)
    assert any(k.startswith("vision:") for k in store.info)
    assert not store.learned  # không vào matcher: không có rule OCR
    assert _memory(store, "15225.00", "8168.35") == (15225, 8168)
    # Một mẫu 4884.10 → 4884 chưa phân biệt cắt / làm tròn: phần lẻ ≥ .50 thì chưa đề xuất
    assert _memory(store, "15225.00", "8168.55")[1] == "8168.55"

    # Review ảnh thứ hai cùng màn hình → thu hẹp template cũ (chốt cắt phần lẻ), không tạo trùng
    job2 = await generic_job(env, org, audit("15225.00", "8168.55"), (15225, "8168.55"))
    body = await review(env, key, job2, {"values": {"in": 15225, "out": 8168}})
    assert body["learning"]["vision"] == "vision_only:narrowed"
    assert await vision_only_count(env) == 1
    assert _memory(await _store(env), "6825.00", "2583.50") == (6825, 2583)


async def _store(env: Env) -> Any:
    async with env.sf() as s:
        return await load_templates(s)


def _memory(store: Any, cash_in: str, cash_out: str) -> tuple[Any, Any]:
    """Nhánh Vision tổng quát của ảnh mới cùng màn hình, sau Mức 0."""
    fields: dict[str, dict[str, Any]] = {
        f: {"value": raw, "raw": raw, "reasons": ["vision_proposed"], "bbox": None}
        for f, raw in (("in", cash_in), ("out", cash_out))
    }
    vr = rows(("CASH IN", None, cash_in), ("CASHOUT", None, cash_out))
    run.apply_row_memory(fields, vr, store.info, [])
    return fields["in"]["value"], fields["out"]["value"]


async def test_vision_only_needs_both_fields_read_at_named_rows(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    # Vision không có dòng nào ra OUT đúng → không tạo template chỉ-Vision
    job = await generic_job(env, org, audit("7380.00", "1111.00"), (7380, 1111))
    body = await review(env, key, job, {"values": {"in": 7380, "out": 4884}})
    assert "vision" not in body["learning"]
    assert await vision_only_count(env) == 0


async def test_ambiguous_review_never_resets_template_memory(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    memory = {"in": {"keys": [["coin in", "", 0]], "combos": [["dollar", "keep"]]}, "samples": 3}
    async with env.sf() as s:
        tpl = ScreenTemplate(
            id="tpl_existing",
            origin="learned",
            status="learning",
            fingerprint={},
            settings={"vision_spec": memory},
            recent_outcomes=[],
        )
        s.add(tpl)
        await s.commit()
    # OCR: 50 ở hai dòng cùng gọi tên OUT → ambiguous (ADR-022/029)
    lines = [tl("IN", 0, 0), tl("7", 300, 0), tl("OUT PAID", 0, 40), tl("50", 300, 40)]
    lines += [tl("OUT OTHER", 0, 80), tl("50", 300, 80)]
    job = await completed_job(env, org, lines, "learned:tpl_existing:1")
    async with env.sf() as s:
        res = await s.get(ExtractionResult, job)
        assert res is not None
        res.vision = rows(("IN", None, "7"), ("OUT PAID", None, "50")).to_json()
        res.fields = {"in": {"value": 7}, "out": {"value": 0}}
        await s.commit()
    body = await review(env, key, job, {"values": {"in": 7, "out": 50}})
    assert body["learning"]["outcome"] == "ambiguous"
    assert body["learning"]["vision"] == "kept"
    async with env.sf() as s:
        got = await s.get(ScreenTemplate, "tpl_existing")
        assert got is not None and got.settings["vision_spec"] == memory
        n = (await s.execute(select(func.count()).select_from(ScreenTemplate))).scalar_one()
        assert n == 1
