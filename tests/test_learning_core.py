from specsnap.learning.derive import derive_field, spec_reproduces
from specsnap.learning.localize import localize
from specsnap.pipeline.textlines import TextLine


def tl(text: str, x: float, y: float, w: float = 80, h: float = 20) -> TextLine:
    return TextLine(text, 0.95, ((x, y), (x + w, y), (x + w, y + h), (x, y + h)))


def screen(in_v: str = "6980.00", out_v: str = "4684.10") -> list[TextLine]:
    return [
        tl("TERMINAL AUDIT", 0, 0, 200),
        tl("CASH IN", 0, 40),
        tl(in_v, 300, 40),
        tl("CASHOUT", 0, 80),
        tl(out_v, 300, 80),
        tl("NETHOLD", 0, 120),
        tl("2295.90", 300, 120),
    ]


def test_localize_unique_and_rounding_evidence() -> None:
    r = localize(screen(), 6980)
    assert r.status == "unique" and r.cell is not None and r.cell.text == "6980.00"
    assert r.rounding == "unknown"  # phần lẻ .00, chưa phân biệt được
    r = localize(screen(out_v="4684.60"), 4684)
    assert r.status == "unique" and r.rounding == "truncate"  # .60: chỉ truncate cho ra 4684
    r = localize(screen(out_v="4684.60"), 4685)
    assert r.rounding == "round_half_up"
    r = localize(screen(out_v="417.60"), "417.6")
    assert r.status == "unique" and r.rounding == "none"


def test_localize_none_and_ambiguous() -> None:
    assert localize(screen(), 123456).status == "none"
    lines = screen() + [tl("6980.00", 500, 40)]  # cùng số ở hai ô
    assert localize(lines, 6980).status == "ambiguous"


def test_derive_row_anchor_and_reproduce() -> None:
    lines = screen()
    cell = localize(lines, 6980).cell
    assert cell is not None
    spec_in = derive_field(lines, cell, "unknown")
    assert spec_in is not None and spec_in["locator"] == "row_anchor"
    assert spec_in["row_anchor"] == ["CASH IN"]
    out_cell = localize(lines, 4684).cell
    assert out_cell is not None
    spec_out = derive_field(lines, out_cell, "unknown")
    assert spec_out is not None
    fields = {"in": spec_in, "out": spec_out}
    assert spec_reproduces(lines, fields, {"in": 6980, "out": 4684})
    # ảnh khác cùng loại, số khác → trích đúng số mới, không phải số cũ (không điền số của ảnh khác)
    other = screen("1500.00", "700.00")
    assert spec_reproduces(other, fields, {"in": 1500, "out": 700})
    assert not spec_reproduces(other, fields, {"in": 6980, "out": 4684})


def test_derive_positional_when_no_label() -> None:
    lines = [tl("$100.00", 0, 0), tl("$250.00", 0, 40), tl("0.00", 0, 80)]
    cell = localize(lines, 250).cell
    assert cell is not None
    spec = derive_field(lines, cell, "unknown")
    assert spec is not None and spec["locator"] == "positional"
    assert spec["structure_signature"]  # bắt buộc (ADR-012)
    assert spec_reproduces(lines, {"in": spec, "out": spec}, {"in": 250, "out": 250})
