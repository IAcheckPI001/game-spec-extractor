"""Định vị ngược (ADR-010 mục 4): số khách gửi → ô mà OCR thực sự đọc được.

Chỉ chọn giữa các ô có thật trong `text_lines`; không bao giờ tạo ra con số. Số phải khớp
ĐÚNG MỘT cách hiểu của ĐÚNG MỘT ô (kể cả đơn vị dollar/cent) mới học; không khớp → `none`;
nhiều khả năng → `ambiguous` (không học).
"""

import re
from dataclasses import dataclass
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from specsnap.learning.derive import anchor_for
from specsnap.pipeline.locators import _value_cells
from specsnap.pipeline.normalize import clean_numeric
from specsnap.pipeline.textlines import TextLine

_PLAIN = re.compile(r"\d+(\.\d+)?")
_UNITS = (("dollar", Decimal(1)), ("cent", Decimal(100)))


@dataclass
class Candidate:
    cell: TextLine
    unit: str  # dollar | cent
    fits: set[str]  # exact | truncate | round_half_up (sau khi quy đổi đơn vị)
    value: Decimal  # giá trị sau quy đổi đơn vị
    line: int = -1  # chỉ số dòng trong `text_lines` chứa ô (ADR-017: người dùng chọn ô)

    def localized(self) -> "Localized":
        return Localized("unique", self.cell, self.unit, _rounding_evidence(self), [self])


@dataclass
class Localized:
    status: str  # unique | none | ambiguous
    cell: TextLine | None
    unit: str  # dollar | cent
    rounding: str  # none | truncate | round_half_up | unknown (suy ra từ bằng chứng)
    candidates: list[Candidate]
    twin: Candidate | None = None  # ô cặp in lặp cùng số (ADR-025), chỉ khi status = unique


def names_field(label: str | None, field: str) -> bool:
    """Nhãn dòng gọi đúng tên trường: có từ `IN`/`OUT` đứng riêng, hoặc dính sau một từ ≥ 3 chữ
    (OCR nuốt khoảng trắng: `TOTALOUT`, `BILLSIN`). `COIN`, `POINTS`, `WIN` không tính."""
    tok = field.upper()
    for word in (label or "").split():
        rest = word[: -len(tok)] if word.endswith(tok) else None
        if word == tok or (rest is not None and len(rest) >= 3 and rest.isalpha()):
            return True
    return False


def pair_up(loc: Localized, lines: list[TextLine], field: str | None = None) -> Localized:
    """ADR-025/ADR-029: số nằm ở ĐÚNG HAI ô, cùng giá trị sau quy đổi → học làm cặp ô.

    Màn hình in một đại lượng hai lần: màn Accounting lặp tổng không nhãn (ADR-025); hoặc hai dòng
    có nhãn, có thể khác đơn vị — `TOTAL OUT` = `TOTAL DROP POINTS`, `TOTAL DROP BOX` (cent) =
    `BILLS IN` (đô) (ADR-029). Hai ô luôn bằng nhau nên ảnh khác không bao giờ tách được. Khi
    trích, hai ô lệch nhau → `pair_disagree` (needs_review), không chọn hộ — đó cũng là ảnh phân
    biệt mà ADR-022 chờ.

    Giữ `ambiguous` khi CẢ HAI nhãn đều gọi tên trường (`OUT PAID 50` / `OUT OTHER 50`), hoặc một
    nhãn gọi tên trường kia (`IN OTHER 50` khi tìm OUT): hai đại lượng khác nhau chỉ trùng số, chờ
    ảnh phân biệt như ADR-022. Không biết `field` thì chỉ ghép
    hai ô không nhãn (hành vi ADR-025).
    Ô chính: ô có nhãn gọi tên trường; không có thì ô có nhãn; còn lại ô đứng trước.
    """
    if loc.status != "ambiguous" or len(loc.candidates) != 2:
        return loc
    a, b = sorted(loc.candidates, key=lambda c: (c.cell.cy, c.cell.x0))
    if a.cell.box == b.cell.box or (a.value, a.fits) != (b.value, b.fits):
        return loc
    labels = {id(c): anchor_for(lines, c.cell) for c in (a, b)}
    if any(labels.values()) or a.unit != b.unit:
        if field is None:
            return loc
        other = "out" if field == "in" else "in"
        if any(names_field(labels[id(c)], other) for c in (a, b)):
            return loc  # dòng `IN OTHER` không thể là bản in lại của OUT
        named = [c for c in (a, b) if names_field(labels[id(c)], field)]
        if len(named) == 2:
            return loc
        if named:
            a, b = (named[0], b if named[0] is a else a)
        elif labels[id(b)] and not labels[id(a)]:
            a, b = b, a
    single = a.localized()
    single.twin = b
    return single


def numeric_cells(lines: list[TextLine]) -> list[tuple[TextLine, Decimal, int]]:
    """(ô, giá trị đọc được, chỉ số dòng gốc trong `lines`)."""
    out: list[tuple[TextLine, Decimal, int]] = []
    for i, t in enumerate(lines):
        for c in _value_cells([t]):
            s = clean_numeric(c.text)
            if _PLAIN.fullmatch(s):
                out.append((c, Decimal(s), i))
    return out


def localize(
    lines: list[TextLine], truth: int | float | str | Decimal, line: int | None = None
) -> Localized:
    """`line`: chỉ xét ô thuộc dòng này (người dùng đã chọn ô — ADR-017)."""
    want = Decimal(str(truth))
    cands: list[Candidate] = []
    for cell, raw_value, idx in numeric_cells(lines):
        if line is not None and idx != line:
            continue
        for unit, div in _UNITS:
            value = raw_value / div
            fits: set[str] = set()
            if value == want:
                fits.add("exact")
            if value != value.to_integral_value():
                if value.to_integral_value(rounding=ROUND_DOWN) == want:
                    fits.add("truncate")
                if value.to_integral_value(rounding=ROUND_HALF_UP) == want:
                    fits.add("round_half_up")
            if fits:
                cands.append(Candidate(cell, unit, fits, value, idx))
    if not cands:
        return Localized("none", None, "dollar", "unknown", [])
    if len(cands) > 1:
        return Localized("ambiguous", None, "dollar", "unknown", cands)
    return cands[0].localized()


def _rounding_evidence(c: Candidate) -> str:
    fits = c.fits
    if fits == {"exact"}:
        # Bằng chứng "giữ số lẻ" chỉ có khi ô có phần lẻ thật (6980.00 không phân biệt gì)
        return "none" if c.value != c.value.to_integral_value() else "unknown"
    partial = fits - {"exact"}
    if partial == {"truncate"}:
        return "truncate"
    if partial == {"round_half_up"}:
        return "round_half_up"
    # Cả hai cùng khớp (phần lẻ < .50): chưa rõ hướng nhưng chắc chắn bỏ phần lẻ → `drop_fraction`
    # (ảnh sau có phần lẻ ≥ .50 vẫn giữ số lẻ + cờ cho tới khi có bằng chứng — ADR-020).
    return "drop_fraction"
