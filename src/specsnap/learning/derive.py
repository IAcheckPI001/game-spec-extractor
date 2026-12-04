"""Suy ra FieldSpec từ ô đã định vị (ADR-010 mục 4) và kiểm tra lại bằng chính locator.

Ưu tiên `row_anchor` (có chữ nhãn dòng bên trái); không có thì `positional` kèm chữ ký cấu trúc
bắt buộc (ADR-012). Spec chỉ được trả về nếu locator thật, chạy lại trên chính mẫu, tìm đúng ô.
"""

import re
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any

from specsnap.pipeline.locators import _CELL_KINDS, NUMERIC, REGISTRY, kind_of
from specsnap.pipeline.textlines import TextLine, group_rows

RAW_FORMAT = r"^\d{1,9}(\.\d{1,2})?$"


def _same(a: TextLine, b: TextLine) -> bool:
    return a.box == b.box and a.text == b.text


def _anchor_for(lines: list[TextLine], cell: TextLine) -> str | None:
    for row in group_rows(lines):
        if not any(t.box == cell.box for t in row):
            continue
        parts: list[str] = []
        for t in row:
            if t.box == cell.box:
                if t.text.strip() != cell.text.strip() and ":" in t.text:  # ô nhúng "Nhãn:giá trị"
                    parts.append(t.text.split(":", 1)[0])
                continue
            if t.x1 <= cell.x0 + 1 and not NUMERIC.fullmatch(t.text.strip()):
                parts.append(t.text)
        text = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z ]", " ", " ".join(parts))).strip().upper()
        return text if len(re.sub(r"[^A-Z]", "", text)) >= 3 else None
    return None


def derive_field(
    lines: list[TextLine], cell: TextLine, rounding: str, unit: str = "dollar"
) -> dict[str, Any] | None:
    base: dict[str, Any] = {"raw_format": RAW_FORMAT, "unit": unit, "rounding": rounding}
    anchor = _anchor_for(lines, cell)
    if anchor:
        spec = {**base, "locator": "row_anchor", "row_anchor": [anchor]}
        loc = REGISTRY["row_anchor"](lines, spec)
        if loc.line is not None and _same(loc.line, cell) and not loc.reasons:
            return spec
    cells = [t for t in sorted(lines, key=lambda t: (t.cy, t.x0)) if kind_of(t.text) in _CELL_KINDS]
    for i, t in enumerate(cells):
        if _same(t, cell):
            kinds = "".join(kind_of(c.text) for c in cells)
            spec = {
                **base,
                "locator": "positional",
                "position": {"after": [], "skip": [], "index": i},
                "structure_signature": re.escape(kinds),
            }
            loc = REGISTRY["positional"](lines, spec)
            if loc.line is not None and _same(loc.line, cell) and not loc.reasons:
                return spec
            break
    return None


def spec_reproduces(
    lines: list[TextLine], fields: dict[str, dict[str, Any]], truth: dict[str, Any]
) -> bool:
    """Kiểm tra hồi quy không dùng LLM: spec trích đúng số đã xác nhận trên mẫu cũ."""
    from specsnap.pipeline.run import extract_fields

    got = extract_fields(lines, {"fields": fields})
    return all(agrees(got[k]["value"], truth[k]) for k in ("in", "out"))


def agrees(got: Any, truth: Any) -> bool:
    """Số máy đọc khớp đáp án (số lẻ: chấp nhận nếu một cách làm tròn cho ra đáp án)."""
    if got is None or truth is None:
        return False
    got_d, want = Decimal(str(got)), Decimal(str(truth))
    return got_d == want or (
        got_d != got_d.to_integral_value()
        and want in (got_d.to_integral_value(ROUND_DOWN), got_d.to_integral_value(ROUND_HALF_UP))
    )
