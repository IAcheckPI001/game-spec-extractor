from decimal import Decimal

from specsnap.pipeline.locators import positional, row_anchor
from specsnap.pipeline.normalize import normalize
from specsnap.pipeline.textlines import TextLine


def tl(text: str, x: float, y: float) -> TextLine:
    return TextLine(text, 0.99, ((x, y), (x + 100, y), (x + 100, y + 10), (x, y + 10)))


def test_clean_numeric_thousands_and_s_prefix() -> None:
    fmt = r"^\d{1,9}(\.\d{2})?$"
    for raw, want in [
        ("$2.250.00", "2250.00"),
        ("S824.31", "824.31"),
        ("$17,158.52", "17158.52"),
        ("16.960.99", "16960.99"),
        ("$0.00", "0.00"),
    ]:
        n = normalize(raw, raw_format=fmt, unit="dollar", rounding="unknown")
        assert n.value == Decimal(want), raw


def test_row_anchor_embedded_value() -> None:
    lines = [tl("InsertCoin:6777token(s)", 100, 100), tl("Refund Coin:Otoken(s)", 100, 130)]
    res = row_anchor(lines, {"row_anchor": ["Insert Coin"], "exclude_rows": ["Refund Coin"]})
    assert res.line is not None and res.line.text == "6777"


def test_positional_index_and_signature() -> None:
    vals = ["10416", "10416", "0", "7580", "17996", "0", "0", "N/A"]
    lines = [tl(v, 190, 230 + 20 * i) for i, v in enumerate(vals)]
    spec = {"position": {"index": 4}, "structure_signature": "NNNNNNNN"}
    ok = positional(lines, spec)
    assert ok.line is not None and ok.line.text == "17996" and not ok.reasons
    bad = positional(lines[:-1], spec)
    assert bad.reasons == ["structure_mismatch"]


def test_positional_after_run_and_skip() -> None:
    vals = ["$3,585.00", "39.00%", "61.00%", "88.27%", "$2,250.00"]
    vals += ["$0.00"] * 5 + ["S824.31"]
    lines = [tl(v, 200, 40 + 20 * i) for i, v in enumerate(vals)]
    in_ = positional(lines, {"position": {"after": ["P", "P", "P"], "index": 0}})
    assert in_.line is not None and in_.line.text == "$2,250.00"
    out = positional(lines, {"position": {"after": ["Z"] * 4, "skip": ["Z"], "index": 0}})
    assert out.line is not None and out.line.text == "S824.31"
    miss = positional(lines, {"position": {"after": ["Z"] * 9}})
    assert miss.line is None and "structure_mismatch" in miss.reasons
