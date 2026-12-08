"""Luật đa ô (ADR-029): một đại lượng in ở hai dòng có nhãn, có thể khác đơn vị."""

import pytest

from specsnap.learning.derive import derive_field, pair_location
from specsnap.learning.localize import localize, names_field, pair_up
from specsnap.learning.service import load_templates
from specsnap.pipeline.run import _same_quantity, extract_fields, select_profile
from specsnap.pipeline.textlines import TextLine
from tests.conftest import Env
from tests.test_learning_api import completed_job, review, tl


def meters(total_in: str, total_out: str, drop: str) -> list[TextLine]:
    """Màn kiểu monster: TOTAL OUT và TOTAL DROP POINTS luôn bằng nhau (cent)."""
    rows = [("TOTAL IN", total_in), ("TOTAL OUT", total_out), ("TOTAL DROP POINTS", drop)]
    return [tl("METER INFO", 0, 0, 200)] + [
        t
        for i, (label, v) in enumerate(rows, 1)
        for t in (tl(label, 0, 40 * i, 200), tl(v, 300, 40 * i))
    ]


def bills(drop_box: str, bills_in: str, out: str) -> list[TextLine]:
    """Màn kiểu lol: TOTAL DROP BOX (cent) = BILLS IN (đô) — cùng đại lượng, khác đơn vị."""
    rows = [("TOTAL DROP BOX", drop_box), ("TOTAL BILLS IN", bills_in), ("CASHOUT HANDPAYS", out)]
    return [tl("MISC CREDIT METER", 0, 0, 200)] + [
        t
        for i, (label, v) in enumerate(rows, 1)
        for t in (tl(label, 0, 40 * i, 200), tl(v, 300, 40 * i))
    ]


@pytest.mark.parametrize(
    ("label", "field", "hit"),
    [
        ("TOTAL OUT", "out", True),
        ("TOTALOUT", "out", True),
        ("TOTAL BILLS IN", "in", True),
        ("BILLSIN", "in", True),
        ("TOTAL DROP POINTS", "in", False),
        ("COIN", "in", False),
        ("TOTAL WIN", "in", False),
        ("OUT TOTAL", "in", False),
        (None, "in", False),
    ],
)
def test_names_field(label: str | None, field: str, hit: bool) -> None:
    assert names_field(label, field) is hit


def test_labelled_pair_prefers_row_naming_the_field() -> None:
    lines = meters("1914500", "1035600", "1035600")
    loc = pair_up(localize(lines, 10356), lines, field="out")
    assert loc.status == "unique" and loc.cell is not None and loc.twin is not None
    assert loc.cell.cy < loc.twin.cell.cy  # TOTAL OUT là ô chính, DROP POINTS là ô cặp
    assert loc.unit == "cent" and loc.twin.unit == "cent"
    # Không biết trường → giữ hành vi ADR-025 (chỉ ghép ô không nhãn)
    assert pair_up(localize(lines, 10356), lines).status == "ambiguous"


def test_cross_unit_pair_keeps_each_unit() -> None:
    lines = bills("243700", "2437", "102531")
    loc = pair_up(localize(lines, 2437), lines, field="in")
    assert loc.status == "unique" and loc.cell is not None and loc.twin is not None
    assert loc.cell.text == "2437" and loc.unit == "dollar"  # BILLS IN gọi tên trường
    assert loc.twin.cell.text == "243700" and loc.twin.unit == "cent"


def test_rows_both_naming_the_field_stay_ambiguous() -> None:
    lines = [tl("OUT PAID", 0, 0), tl("50", 300, 0), tl("OUT OTHER", 0, 40), tl("50", 300, 40)]
    assert pair_up(localize(lines, 50), lines, field="out").status == "ambiguous"
    # Một dòng gọi tên trường kia (IN OTHER) → không phải bản in lại của OUT
    mixed = [tl("IN OTHER", 0, 0), tl("50", 300, 0), tl("OUT OTHER", 0, 40), tl("50", 300, 40)]
    assert pair_up(localize(mixed, 50), mixed, field="out").status == "ambiguous"


def _learn(lines: list[TextLine], truth: dict[str, int]) -> dict[str, dict[str, object]]:
    fields: dict[str, dict[str, object]] = {}
    for k, v in truth.items():
        loc = pair_up(localize(lines, v), lines, field=k)
        assert loc.cell is not None
        spec = derive_field(lines, loc.cell, loc.rounding, loc.unit)
        assert spec is not None
        if loc.twin is not None:
            twin = derive_field(lines, loc.twin.cell, loc.rounding, loc.twin.unit)
            assert twin is not None
            spec = {**spec, "pair": pair_location(twin)}
        fields[k] = spec
    return fields


def test_extract_cross_unit_pair() -> None:
    fields = _learn(bills("243700", "2437", "102531"), {"in": 2437, "out": 1025})
    assert fields["in"]["pair"]["unit"] == "cent"  # type: ignore[index]
    got = extract_fields(bills("151000", "1510", "140712"), {"fields": fields})
    assert got["in"]["value"] == 1510 and "pair_disagree" not in got["in"]["reasons"]
    # Hai ô lệch nhau → không chọn hộ, gắn cờ
    bad = extract_fields(bills("151000", "1610", "140712"), {"fields": fields})
    assert bad["in"]["value"] == 1610 and "pair_disagree" in bad["in"]["reasons"]
    # Ô chính mất → dùng ô cặp theo đơn vị của chính nó
    lost = [t for t in bills("151000", "1510", "140712") if t.text != "1510"]
    one = extract_fields(lost, {"fields": fields})
    assert one["in"]["value"] == 1510 and "pair_missing" in one["in"]["reasons"]


def test_legacy_pair_without_unit_uses_main_unit() -> None:
    fields = _learn(meters("1914500", "1035600", "1035600"), {"in": 19145, "out": 10356})
    fields["out"]["pair"].pop("unit")  # type: ignore[attr-defined]  # template ADR-025 cũ
    got = extract_fields(meters("1906500", "1035600", "1035600"), {"fields": fields})
    assert got["out"]["value"] == 10356 and got["out"]["reasons"] == []


@pytest.mark.parametrize(
    ("a", "b", "same"),
    [
        (1025, "1025.31", True),
        ("1025.31", 1025, True),
        (1025, "1026.80", False),
        (1025, 1026, False),
    ],
)
def test_same_quantity(a: object, b: object, same: bool) -> None:
    assert _same_quantity(a, b) is same


async def test_review_learns_labelled_pair_and_next_image_extracts(env: Env) -> None:
    """Trước ADR-029 review này luôn `ambiguous` (OUT ở hai ô có nhãn) nên không học gì."""
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job = await completed_job(env, org, meters("1914500", "1035600", "1035600"), None)
    body = await review(env, key, job, {"values": {"in": 19145, "out": 10356}})
    assert body["learning"]["outcome"] == "learned", body["learning"]
    async with env.sf() as s:
        store = await load_templates(s)
    fresh = meters("1906500", "1036100", "1036100")
    profile, _, _, source = select_profile(
        fresh, None, store.learned, store.seed_fingerprints, store.info
    )
    assert profile is not None and source is not None and source.startswith("learned:")
    got = extract_fields(fresh, profile)
    assert (got["in"]["value"], got["out"]["value"]) == (19065, 10361)
    assert "pair_disagree" not in got["out"]["reasons"]
