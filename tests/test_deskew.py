"""Ghép nhãn–số trên ảnh chụp nghiêng (ADR-044)."""

from specsnap.pipeline.locators import row_anchor
from specsnap.pipeline.textlines import TextLine, deskew


def _line(text: str, x: float, y: float, width: float, slope: float) -> TextLine:
    top, bottom = y + slope * x, y + slope * (x + width)
    return TextLine(
        text, 0.99, ((x, top), (x + width, bottom), (x + width, bottom + 20), (x, top + 20))
    )


def _meters(slope: float) -> list[TextLine]:
    rows = [("Total Games Played", "11544"), ("Total Out", "13357"), ("Total In", "18135")]
    return [
        line
        for i, (label, value) in enumerate(rows)
        for line in (
            _line(label, 100, 100 + 34 * i, 160, slope),
            _line(value, 500, 100 + 34 * i, 80, slope),
        )
    ]


def test_tilted_rows_pair_label_with_its_own_value() -> None:
    lines = _meters(0.08)

    found = row_anchor(lines, {"row_anchor": ["Total In"]})

    assert found.line is not None
    assert found.line.text == "18135"
    assert found.line.box == lines[5].box  # khung gốc, không phải khung đã trượt


def test_straight_rows_are_left_untouched() -> None:
    lines = _meters(0.0)

    assert deskew(lines) is lines


def test_too_few_long_lines_do_not_set_an_angle() -> None:
    lines = _meters(0.08)[:2]

    assert deskew(lines) is lines
