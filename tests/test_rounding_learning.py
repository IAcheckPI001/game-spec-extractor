"""ADR-020: học cách làm tròn theo template từ số người dùng sửa; lớp đè cho seed trong DB."""

import json
from decimal import Decimal
from typing import Any

from specsnap.db.models import ExtractionResult, ScreenTemplate
from specsnap.learning.rounding import (
    CONFLICT,
    MODES,
    classify,
    consistent_modes,
    decide,
    evidence,
    plan,
)
from specsnap.learning.service import known_templates, load_templates, relearn_rounding
from specsnap.pipeline.learned import apply_overrides
from specsnap.pipeline.normalize import normalize
from specsnap.pipeline.run import extract_fields, load_profile
from specsnap.pipeline.textlines import TextLine
from specsnap.pipeline.vision_rows import VisionRows, score_shadow
from tests.conftest import Env
from tests.test_learning_api import completed_job, review, screen, tl

D = Decimal


# ---------------------------------------------------------------- lõi thuần
def test_consistent_modes() -> None:
    assert consistent_modes(D("16960.99"), D("16960")) == {"truncate"}
    assert consistent_modes(D("16960.99"), D("16961")) == {"round_half_up"}
    assert consistent_modes(D("4684.10"), D("4684")) == {"truncate", "round_half_up"}
    assert consistent_modes(D("4684.10"), D("4684.10")) == {"none"}
    assert consistent_modes(D("6980"), D("6980")) == MODES  # số nguyên: không có thông tin
    assert consistent_modes(D("16960.99"), D("15000")) == frozenset()


def test_classify() -> None:
    f = {"raw": "16960.99", "unit": "dollar", "value": "16960.99"}
    assert classify(f, 16960) == "rounding_only"
    assert classify(f, "16960.99") == "exact"
    assert classify(f, 12345) == "different"
    cent = {"raw": "1914500", "unit": "cent", "value": "19145"}
    assert classify(cent, 19145) == "exact"
    assert classify({"raw": "2270", "unit": "dollar", "value": "2270"}, 2271) == "different"


def test_decide_and_plan() -> None:
    assert decide(MODES) is None
    assert decide(frozenset({"truncate"})) == "truncate"
    assert decide(frozenset({"truncate", "round_half_up"})) == "drop_fraction"
    assert decide(frozenset()) == CONFLICT

    def fields(r: str) -> dict[str, dict[str, Any]]:
        return {"in": {"rounding": r}, "out": {"rounding": r}}

    ev = {"in": MODES, "out": frozenset({"truncate"})}
    assert plan(fields("unknown"), ev) == ({"out": "truncate"}, [])
    assert plan(fields("TBD"), ev) == ({"out": "truncate"}, [])
    assert plan(fields("drop_fraction"), ev) == ({"out": "truncate"}, [])  # thu hẹp
    # Đã chốt truncate, bằng chứng chỉ nói "bỏ phần lẻ" → giữ truncate (không nới)
    loose = {"in": MODES, "out": frozenset({"truncate", "round_half_up"})}
    assert plan(fields("truncate"), loose) == ({}, [])
    # Trái cách đã chốt (YAML/rule cũ) → mâu thuẫn, không tự sửa
    assert plan(fields("none"), ev) == ({}, ["out"])
    assert plan(fields("unknown"), {"in": MODES, "out": frozenset()}) == ({}, ["out"])


def test_normalize_drop_fraction() -> None:
    fmt = r"^\d{1,9}(\.\d{2})?$"
    n = normalize("4684.10", raw_format=fmt, unit="dollar", rounding="drop_fraction")
    assert n.value == D("4684") and "rounding_unknown" not in n.reasons
    n = normalize("4684.60", raw_format=fmt, unit="dollar", rounding="drop_fraction")
    assert n.value == D("4684.60") and "rounding_unknown" in n.reasons


def test_apply_overrides_only_rounding() -> None:
    p = load_profile("meters")
    assert p is not None
    ov = {"out": {"rounding": "truncate", "locator": "evil"}, "zzz": {"rounding": "none"}}
    q = apply_overrides(p, ov)
    assert q["fields"]["out"]["rounding"] == "truncate"
    assert q["fields"]["out"]["locator"] == "row_anchor"  # chỉ khóa cho phép
    assert p["fields"]["out"]["rounding"] == "unknown"  # profile gốc (cache) không bị sửa
    assert apply_overrides(p, None) is p


def test_evidence_intersects_samples() -> None:
    fields = {"in": _spec("CASH IN"), "out": _spec("CASHOUT")}
    s1 = (screen("100.00", "4684.10"), {"in": 100, "out": 4684})
    s2 = (screen("100.00", "16960.99"), {"in": 100, "out": 16960})
    ev = evidence(fields, [s1, s2])
    assert ev["out"] == {"truncate"} and ev["in"] == MODES


def test_shadow_ignores_unrounded_ocr() -> None:
    vr = VisionRows.from_json(
        {"rows": [], "in_guess": "6980.00", "out_guess": "16960.99", "screen": "x"}
    )
    ocr = {
        "in": {"value": "6980", "reasons": []},
        "out": {"value": "16960.99", "reasons": ["rounding_unknown"]},
    }
    sh = score_shadow(
        ocr_fields=ocr,
        vr=vr,
        spec=None,
        template_source="seed:x",
        template_status="auto",
        ocr_texts=[],
    )
    assert "B" not in sh["rules"] and not sh["agree"]


# ---------------------------------------------------------------- qua review API
def _spec(anchor: str) -> dict[str, Any]:
    return {
        "locator": "row_anchor",
        "row_anchor": [anchor],
        "parser": "decimal",
        "raw_format": r"^\d{1,9}(\.\d{2})?$",
        "unit": "dollar",
        "rounding": "unknown",
    }


async def _job_with_fields(
    env: Env, org: str, lines: list[TextLine], source: str, fields: dict[str, Any]
) -> str:
    job = await completed_job(env, org, lines, source)
    async with env.sf() as s:
        res = await s.get(ExtractionResult, job)
        assert res is not None
        res.fields = json.loads(json.dumps(extract_fields(lines, {"fields": fields}), default=str))
        await s.commit()
    return job


async def test_learned_template_learns_truncate_from_rounding_only_fix(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    # Mẫu đầu số nguyên → rule học được chưa biết cách làm tròn (unknown)
    job1 = await completed_job(env, org, screen("6980.00", "4684.00"), None)
    first = await review(env, key, job1, {"values": {"in": 6980, "out": 4684}})
    tpl_id = first["learning"]["template_id"]
    async with env.sf() as s:
        known = {k.source: k for k in await known_templates(s)}
    fields = known[f"learned:{tpl_id}:1"].fields
    assert fields["out"]["rounding"] == "unknown"

    # Ảnh sau: máy trả 16960.99, người dùng sửa 16960 → học truncate (phiên bản 2), xử lý lại
    job2 = await _job_with_fields(
        env, org, screen("7000.00", "16960.99"), f"learned:{tpl_id}:1", fields
    )
    body = await review(env, key, job2, {"values": {"in": 7000, "out": 16960}})
    assert body["learning"]["outcome"] == "learned"
    assert body["learning"]["reason"] == "rounding:out=truncate"
    assert body["learning"]["template_id"] == tpl_id and body["learning"]["template_version"] == 2
    assert body["learning"]["reprocessed"] is True
    assert body["fields"]["out"]["value"] == 16960
    # Gửi lại cùng số → đã đúng → xác nhận (không lặp học)
    again = await review(env, key, job2, {"values": {"in": 7000, "out": 16960}})
    assert again["learning"]["outcome"] == "reinforced"

    # Ảnh cùng loại về sau: rule v2 cắt phần lẻ
    async with env.sf() as s:
        known = {k.source: k for k in await known_templates(s)}
    v2 = known[f"learned:{tpl_id}:2"].fields
    got = extract_fields(screen("1.00", "500.75"), {"fields": v2})
    assert got["out"]["value"] == D("500")

    # Sửa ngược hướng (làm tròn lên) trái rule đã học → mâu thuẫn, không đổi rule
    job3 = await _job_with_fields(
        env, org, screen("7000.00", "300.99"), f"learned:{tpl_id}:2", fields
    )
    conflict = await review(env, key, job3, {"values": {"in": 7000, "out": 301}})
    assert conflict["learning"]["outcome"] == "rounding_conflict"
    async with env.sf() as s:
        assert f"learned:{tpl_id}:3" not in {k.source for k in await known_templates(s)}


def meters_screen(total_in: str, total_out: str) -> list[TextLine]:
    return [
        tl("Meters", 0, 0, 200),
        tl("Total In", 0, 40),
        tl(total_in, 300, 40),
        tl("Total Out", 0, 80),
        tl(total_out, 300, 80),
        tl("Total Games", 0, 120),
        tl("812", 300, 120),
    ]


async def test_seed_learns_rounding_as_db_override(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    p = load_profile("meters")
    assert p is not None
    lines = meters_screen("2270.00", "11921.95")
    job = await _job_with_fields(env, org, lines, "seed:meters", p["fields"])
    body = await review(env, key, job, {"values": {"in": 2270, "out": 11921}})
    assert body["learning"]["outcome"] == "learned"
    assert body["learning"]["reason"] == "rounding:out=truncate"
    assert body["learning"]["template_version"] is None
    assert body["fields"]["out"]["value"] == 11921
    assert p["fields"]["out"]["rounding"] == "unknown"  # YAML không bị sửa

    async with env.sf() as s:
        store = await load_templates(s)
        info = store.info["seed:meters"]
        assert info.overrides == {"out": {"rounding": "truncate"}}
        seed = next(k for k in await known_templates(s) if k.source == "seed:meters")
        assert seed.fields["out"]["rounding"] == "truncate"
        row = await s.get(ScreenTemplate, info.template_id)
        assert row is not None and row.origin == "seed"
    # Pipeline áp lớp đè: ảnh meters sau
    q = apply_overrides(p, info.overrides)
    assert extract_fields(meters_screen("1.00", "99.80"), q)["out"]["value"] == D("99")


async def test_relearn_rounding_from_old_confirmed_samples(env: Env) -> None:
    """Dữ liệu trước ADR-020: sửa chỉ khác làm tròn bị ghi như xác nhận → CLI học lại."""
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    p = load_profile("meters")
    assert p is not None
    # Xác nhận số 11921.95 (máy trả) với đáp án 11921 → trước đây là "reinforced"
    job = await completed_job(env, org, meters_screen("2270.00", "11921.95"), "seed:meters")
    async with env.sf() as s:
        res = await s.get(ExtractionResult, job)
        assert res is not None
        res.fields = {"in": {"value": 2270}, "out": {"value": 11921}}  # như thể đã làm tròn
        await s.commit()
    assert (await review(env, key, job, {"confirmed": True}))["learning"]["outcome"] == "reinforced"

    async with env.sf() as s:
        dry = await relearn_rounding(s, apply=False)
        row = next(r for r in dry if r["name"] == "meters")
        assert row["changes"] == {"out": "truncate"} and not row["applied"]
        done = await relearn_rounding(s, apply=True)
        assert next(r for r in done if r["name"] == "meters")["applied"]
        await s.commit()
    async with env.sf() as s:
        assert (await load_templates(s)).info["seed:meters"].overrides == {
            "out": {"rounding": "truncate"}
        }
        assert await relearn_rounding(s, apply=False) == []  # chạy lại: không còn gì
