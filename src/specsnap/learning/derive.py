"""Suy ra FieldSpec từ ô đã định vị (ADR-010 mục 4) và kiểm tra lại bằng chính locator.

Ưu tiên `row_anchor` (có chữ nhãn dòng bên trái); không có thì `positional` kèm chữ ký cấu trúc
bắt buộc (ADR-012). Spec chỉ được trả về nếu locator thật, chạy lại trên chính mẫu, tìm đúng ô.
"""

import re
from collections.abc import Collection
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any

from specsnap.pipeline.locators import (
    _CELL_KINDS,
    ANCHOR_MIN,
    NUMERIC,
    REGISTRY,
    _row_score,
    _value_cells,
    kind_of,
)
from specsnap.pipeline.normalize import RAW_FORMAT
from specsnap.pipeline.textlines import TextLine, group_rows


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
        return _clean_label(parts)
    return None


def _clean_label(parts: list[str]) -> str | None:
    text = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z ]", " ", " ".join(parts))).strip().upper()
    return text if len(re.sub(r"[^A-Z]", "", text)) >= 3 else None


def _rival_labels(lines: list[TextLine], cell: TextLine, anchor: str) -> list[str]:
    """Nhãn của các dòng KHÁC cũng khớp neo (VD `TOTAL IN COIN` với neo `TOTAL IN`) — ADR-017."""
    out: list[str] = []
    for row in group_rows(lines):
        if any(t.box == cell.box for t in row) or not _value_cells(row):
            continue
        if _row_score(row, [anchor]) < ANCHOR_MIN:
            continue
        label = _clean_label([t.text for t in row if not NUMERIC.fullmatch(t.text.strip())])
        if label and label != anchor and label not in out:
            out.append(label)
    return out


def derive_field(
    lines: list[TextLine], cell: TextLine, rounding: str, unit: str = "dollar"
) -> dict[str, Any] | None:
    base: dict[str, Any] = {"raw_format": RAW_FORMAT, "unit": unit, "rounding": rounding}
    anchor = _anchor_for(lines, cell)
    if anchor:
        plain: dict[str, Any] = {**base, "locator": "row_anchor", "row_anchor": [anchor]}
        rivals = _rival_labels(lines, cell, anchor)
        tries = [{**plain, "exclude_rows": rivals}, plain] if rivals else [plain]
        for spec in tries:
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
    lines: list[TextLine],
    fields: dict[str, dict[str, Any]],
    truth: dict[str, Any],
    strict: Collection[str] = (),
) -> bool:
    """Kiểm tra hồi quy không dùng LLM: spec trích đúng số đã xác nhận trên mẫu cũ.

    Trường trong `strict` phải ra ĐÚNG số (không nới "đúng sau khi làm tròn") — dùng khi đổi
    cách làm tròn (ADR-020).
    """
    from specsnap.pipeline.run import extract_fields

    got = extract_fields(lines, {"fields": fields})
    return all(
        same_value(got[k]["value"], truth[k]) if k in strict else agrees(got[k]["value"], truth[k])
        for k in ("in", "out")
    )


def same_value(got: Any, truth: Any) -> bool:
    if got is None or truth is None:
        return False
    return Decimal(str(got)) == Decimal(str(truth))


def agrees(got: Any, truth: Any) -> bool:
    """Số máy đọc khớp đáp án (số lẻ: chấp nhận nếu một cách làm tròn cho ra đáp án)."""
    if got is None or truth is None:
        return False
    got_d, want = Decimal(str(got)), Decimal(str(truth))
    return got_d == want or (
        got_d != got_d.to_integral_value()
        and want in (got_d.to_integral_value(ROUND_DOWN), got_d.to_integral_value(ROUND_HALF_UP))
    )
