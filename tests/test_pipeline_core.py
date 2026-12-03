from decimal import Decimal

from specsnap.pipeline.locators import REGISTRY, row_anchor
from specsnap.pipeline.normalize import normalize
from specsnap.pipeline.textlines import TextLine, group_rows


def tl(text: str, x: float, y: float, w: float = 100, h: float = 10) -> TextLine:
    return TextLine(text, 0.99, ((x, y), (x + w, y), (x + w, y + h), (x, y + h)))


def test_registry_has_row_anchor() -> None:
    assert REGISTRY["row_anchor"] is row_anchor


def test_group_rows_by_y() -> None:
    rows = group_rows([tl("B", 200, 101), tl("A", 10, 100), tl("C", 10, 130)])
    assert [[t.text for t in r] for r in rows] == [["A", "B"], ["C"]]


def test_normalize_lol_out_truncate() -> None:
    n = normalize("200179", raw_format=r"^\d{1,11}$", unit="cent", rounding="truncate")
    assert n.value == Decimal(2001) and not n.reasons


def test_normalize_confusable_and_format() -> None:
    n = normalize("29l7", raw_format=r"^\d{1,9}$", unit="dollar", rounding="none")
    assert n.value == Decimal(2917)
    bad = normalize("12ab", raw_format=r"^\d{1,9}$", unit="dollar", rounding="none")
    assert bad.value is None and bad.reasons == ["raw_format_mismatch"]


def test_normalize_unknown_rounding_needs_review() -> None:
    n = normalize("4684.10", raw_format=r"^\d{1,9}\.\d{2}$", unit="dollar", rounding="unknown")
    assert n.value == Decimal("4684.10") and n.reasons == ["rounding_unknown"]


def test_row_anchor_split_label_and_exclude() -> None:
    lines = [
        tl("TOTAL HANDPAYS", 40, 296),
        tl("200179", 260, 296),
        tl("CASHOUT HANDPAYS", 40, 320),
        tl("999999", 260, 320),
    ]
    spec = {"row_anchor": ["TOTAL HANDPAYS"], "exclude_rows": ["CASHOUT HANDPAYS"]}
    res = row_anchor(lines, spec)
    assert res.line is not None and res.line.text == "200179" and not res.reasons


def test_row_anchor_not_found() -> None:
    res = row_anchor([tl("FOO", 0, 0), tl("12", 200, 0)], {"row_anchor": ["BAR BAZ"]})
    assert res.line is None and res.reasons == ["field_not_found"]
