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


def test_row_anchor_mixed_row_is_flagged() -> None:
    """Khung chữ cao làm hàng 'DROP BOX' dính hàng 'BILLS IN' (OCR mất số thật) → phải có cờ."""
    lines = [
        TextLine("TOTALDROP BOX", 0.9, ((50, 222), (150, 222), (150, 243), (50, 243))),
        TextLine("270700", 0.9, ((350, 228), (400, 228), (400, 247), (350, 247))),
        TextLine("TOTAL", 0.9, ((50, 233), (100, 233), (100, 249), (50, 249))),
        TextLine("BILLS IN", 0.9, ((110, 235), (170, 235), (170, 253), (110, 253))),
    ]
    res = row_anchor(lines, {"row_anchor": ["TOTAL BILLS IN $", "TOTAL BILLS IN"]})
    assert "mixed_row" in res.reasons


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
    sig = "MP{3}MZ{5}M"
    in_ = positional(
        lines, {"position": {"after": ["P", "P", "P"], "index": 0}, "structure_signature": sig}
    )
    assert in_.line is not None and in_.line.text == "$2,250.00"
    spec = {"position": {"after": ["Z"] * 4, "skip": ["Z"], "index": 0}, "structure_signature": sig}
    out = positional(lines, spec)
    assert out.line is not None and out.line.text == "S824.31" and not out.reasons
    miss = positional(lines, {"position": {"after": ["Z"] * 9}, "structure_signature": sig})
    assert miss.line is None and "structure_mismatch" in miss.reasons


def test_positional_requires_signature() -> None:
    res = positional([tl("1", 0, 0)], {"position": {"index": 0}})
    assert res.line is None and res.reasons == ["missing_structure_signature"]


def test_positional_stray_number_is_caught() -> None:
    """Số lạ chen vào (vd nhãn số máy) làm lệch chỉ số → phải ra structure_mismatch."""
    vals = ["10416", "10416", "0", "7580", "17996", "0", "0", "N/A"]
    lines = [tl(v, 190, 230 + 20 * i) for i, v in enumerate(vals)]
    lines.append(tl("11", 20, 100))  # số máy ở phía trên bảng
    res = positional(lines, {"position": {"index": 4}, "structure_signature": "N{8}"})
    assert "structure_mismatch" in res.reasons


def test_main_cluster_drops_only_small_far_clusters() -> None:
    from specsnap.pipeline.textlines import main_cluster

    block_a = [tl(f"LINE NUMBER {i}", 50, 100 + 12 * i) for i in range(10)]
    block_b = [tl(f"OTHER BLOCK {i}", 50, 400 + 12 * i) for i in range(8)]  # khối lớn tách rời
    stray = [tl("12/2/2026", 300, 900)]
    keep, drop = main_cluster(block_a + block_b + stray)
    assert [t.text for t in drop] == ["12/2/2026"]
    assert len(keep) == 18
