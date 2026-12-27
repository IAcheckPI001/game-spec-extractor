"""Bước 5 — locator tìm ô IN/OUT trên `text_lines`.

Registry: thêm chiến lược mới bằng `@register("tên")`, KHÔNG viết `if label == ...` trong pipeline.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from typing import Any

from specsnap.pipeline.textlines import TextLine, compact, deskew, group_rows

NUMERIC = re.compile(r"[\d$.,OIlSB]*\d[\d.,]*|N/A")
ANCHOR_MIN = 0.85
AMBIGUOUS_GAP = 0.05
FULL_MIN = 0.85  # ADR-017: khớp "trọn nhãn" (toàn bộ nhãn dòng, không chỉ chuỗi con)
FULL_GAP = 0.10  # dòng khớp trọn nhãn phải hơn đối thủ ít nhất mức này mới thắng


@dataclass
class Located:
    line: TextLine | None
    score: float
    row_text: str = ""
    reasons: list[str] = field(default_factory=list)


Locator = Callable[[list[TextLine], dict[str, Any]], Located]
REGISTRY: dict[str, Locator] = {}


def register(name: str) -> Callable[[Locator], Locator]:
    def deco(fn: Locator) -> Locator:
        REGISTRY[name] = fn
        return fn

    return deco


def partial_ratio(needle: str, hay: str) -> float:
    """Điểm khớp mờ tốt nhất của `needle` trên mọi đoạn con của `hay` (đã compact)."""
    if not needle or not hay:
        return 0.0
    if needle in hay:
        return 1.0
    n = len(needle)
    best = 0.0
    for size in {max(n - 1, 1), n, n + 1}:
        for i in range(max(len(hay) - size, 0) + 1):
            best = max(best, SequenceMatcher(None, needle, hay[i : i + size]).ratio())
    return best


def _label_part(row: list[TextLine]) -> str:
    return compact(" ".join(t.text for t in row if not NUMERIC.fullmatch(t.text.strip())))


def _row_score(row: list[TextLine], anchors: list[str]) -> float:
    label = _label_part(row)
    return max((partial_ratio(compact(a), label) for a in anchors), default=0.0)


def _full_score(row: list[TextLine], anchors: list[str]) -> float:
    """Độ khớp trên TOÀN BỘ nhãn dòng: `TOTAL IN` vs dòng `TOTAL IN COIN` = 0.78 (ADR-017)."""
    label = _label_part(row)
    if not label:
        return 0.0
    return max((SequenceMatcher(None, compact(a), label).ratio() for a in anchors), default=0.0)


def _excluded(row: list[TextLine], anchors: list[str], excludes: list[str], score: float) -> bool:
    """Dòng thuộc `exclude_rows`: khớp loại trừ tốt hơn hẳn, hoặc ngang điểm chuỗi con nhưng nhãn
    dòng giống cụm loại trừ hơn giống neo (`TOTAL IN COIN` với neo `TOTAL IN`) — ADR-017."""
    if not excludes:
        return False
    ex = _row_score(row, excludes)
    if ex > score:
        return True
    return ex >= ANCHOR_MIN and _full_score(row, excludes) > _full_score(row, anchors)


EMBEDDED = re.compile(r"[:：]\s*([0-9Oo][\d.,]*)")


def _value_cells(row: list[TextLine]) -> list[TextLine]:
    """Ô giá trị của hàng: ô chỉ có số; nếu không có thì số nằm sau dấu ':' trong cùng dòng
    ("Insert Coin:6777 token(s)") — tách thành TextLine mới, giữ nguyên khung của dòng gốc."""
    cells = [t for t in row if NUMERIC.fullmatch(t.text.strip())]
    if cells:
        return cells
    out: list[TextLine] = []
    for t in row:
        m = EMBEDDED.search(t.text)
        if m:
            out.append(TextLine(m.group(1), t.conf, t.box))
    return out


_ADJACENT_NUMBER = re.compile(r"\$?\s*\d[\d.,]*")
_LABEL_VALUE = re.compile(rf"(.+?)(?:\s*[:：]\s*|\s+)({_ADJACENT_NUMBER.pattern})")


def _adjacent_words(left: TextLine, right: TextLine) -> bool:
    return left.text.strip().isalpha() and right.x0 - left.x1 <= min(left.height, right.height)


@register("next_to_label")
def next_to_label(lines: list[TextLine], spec: dict[str, Any]) -> Located:
    """Read the immediate value of one complete OCR label, within its row."""
    target = compact(spec["label"])
    hits: list[Located] = []
    for row in group_rows(lines):
        for start, first in enumerate(row):
            if start and _adjacent_words(row[start - 1], first):
                continue  # A suffix of a split label (e.g. TOTAL / COIN / IN).
            prefix = ""
            for end in range(start, len(row)):
                token = row[end]
                if end > start and not _adjacent_words(row[end - 1], token):
                    break
                inline = _LABEL_VALUE.fullmatch(token.text.strip())
                prefix += compact(inline[1] if inline else token.text)
                if not prefix or not target.startswith(prefix):
                    break
                if prefix != target:
                    if inline:
                        break
                    continue
                cell = None
                if inline:
                    cell = TextLine(inline[2], token.conf, token.box)
                elif end + 1 < len(row):
                    neighbor = row[end + 1]
                    if neighbor.x0 >= token.x1 and _ADJACENT_NUMBER.fullmatch(
                        neighbor.text.strip()
                    ):
                        cell = neighbor
                hits.append(Located(cell, 1.0, " ".join(t.text for t in row)))
                break
    if len(hits) == 1 and hits[0].line is not None:
        return hits[0]
    return Located(None, 0.0, reasons=["ambiguous_row" if len(hits) > 1 else "field_not_found"])


def _suffix_fallback(rows: list[list[TextLine]], spec: dict[str, Any]) -> Located:
    """Recover a damaged prefix only with a distinctive suffix and the preceding row."""
    suffix = compact(spec.get("fallback_suffix", ""))
    previous = compact(spec.get("preceding_anchor", ""))
    hits = []
    if suffix and previous:
        for above, row in zip(rows, rows[1:], strict=False):
            if _label_part(above) != previous or not _label_part(row).endswith(suffix):
                continue
            anchors = spec["row_anchor"]
            score = _full_score(row, anchors)
            cells = _value_cells(row)
            if (
                len(cells) == 1
                and cells[0] is row[-1]
                and score >= 0.75
                and not _excluded(row, anchors, spec.get("exclude_rows", []), score)
                and 0 < cells[0].cy - above[0].cy <= 2 * max(t.height for t in row)
            ):
                hits.append(
                    Located(cells[0], score, " ".join(t.text for t in row), ["weak_row_anchor"])
                )
    if len(hits) == 1:
        return hits[0]
    return Located(None, 0.0, reasons=["ambiguous_row" if hits else "field_not_found"])


@register("pixel_column")
def pixel_column(lines: list[TextLine], spec: dict[str, Any]) -> Located:
    """Only cells produced by local recognition of the specified column are eligible."""
    key = (spec["column_header"], spec["row_index"])
    matches = [t for t in lines if t.cell == key]
    if len(matches) != 1:
        return Located(None, 0.0, reasons=["ambiguous_row" if matches else "field_not_found"])
    cell = matches[0]
    # The geometry suffices for review. Require independent row text before auto.
    neighbors = [
        t
        for t in lines
        if t.cell is None and t.x1 < cell.x0 and abs(t.cy - cell.cy) < 0.55 * cell.height
    ]
    neighbors.sort(key=lambda t: t.x0)
    score = _full_score(neighbors, spec["row_anchor"])
    verified = (
        score >= ANCHOR_MIN
        and any(compact(t.text) == compact(key[0]) and t.y1 < cell.y0 for t in lines)
        and not _excluded(neighbors, spec["row_anchor"], spec.get("exclude_rows", []), score)
    )
    return Located(
        cell,
        score if verified else 0.8,
        " ".join(t.text for t in neighbors),
        [] if verified else ["column_position"],
    )


@register("row_anchor")
def row_anchor(lines: list[TextLine], spec: dict[str, Any]) -> Located:
    """Ghép nhãn–số trên tọa độ đã khử nghiêng; khung trả về là khung gốc trên ảnh."""
    straight = deskew(lines)
    original = {s.box: o.box for s, o in zip(straight, lines, strict=True)}
    found = _row_anchor(straight, spec)
    if found.line is not None:
        found.line = replace(found.line, box=original[found.line.box])
    return found


def _row_anchor(lines: list[TextLine], spec: dict[str, Any]) -> Located:
    anchors: list[str] = spec["row_anchor"]
    excludes: list[str] = spec.get("exclude_rows", [])
    scored: list[tuple[float, float, list[TextLine]]] = []
    rows = group_rows(lines)
    for row in rows:
        score = _row_score(row, anchors)
        if score < ANCHOR_MIN:
            continue
        if _excluded(row, anchors, excludes, score):
            continue
        if _value_cells(row):
            scored.append((score, _full_score(row, anchors), row))
    if not scored:
        return _suffix_fallback(rows, spec)
    scored.sort(key=lambda s: (-s[0], -s[1]))
    reasons: list[str] = []
    contenders = [s for s in scored if scored[0][0] - s[0] < AMBIGUOUS_GAP]
    pick = scored[0]
    if len(contenders) > 1:
        # Nhiều hàng khớp ngang nhau. Dòng khớp TRỌN nhãn rõ rệt thắng (ADR-017); còn lại giữ
        # hàng điểm cao nhất và chỉ chấp nhận nếu cùng giá trị với hàng kế, khác thì cần duyệt.
        best = max(contenders, key=lambda s: s[1])
        runner = max(s[1] for s in contenders if s is not best)
        if best[1] >= FULL_MIN and best[1] - runner >= FULL_GAP:
            pick = best
        elif _value_cells(contenders[0][2])[-1].text != _value_cells(contenders[1][2])[-1].text:
            reasons.append("ambiguous_row")
    score, _, row = pick
    cell = _value_cells(row)[-1]  # ô số ngoài cùng bên phải
    if (
        _has_foreign_label(row, cell, anchors)
        or sum(len(EMBEDDED.findall(t.text)) for t in row) > 1
    ):
        # Dòng chữ lạ nằm giữa cùng "hàng" với nhãn: có thể ô số thuộc hàng liền kề
        # (OCR cho khung cao/ảnh nghiêng) — không chắc thì buộc duyệt, không im lặng.
        reasons.append("mixed_row")
    return Located(cell, score, " ".join(t.text for t in row), reasons)


def _has_foreign_label(row: list[TextLine], cell: TextLine, anchors: list[str]) -> bool:
    for t in row:
        c = compact(t.text)
        if t is cell or NUMERIC.fullmatch(t.text.strip()) or len(c) < 4 or t.x1 > cell.x0:
            continue
        belongs = any(
            partial_ratio(c, compact(a)) >= ANCHOR_MIN or partial_ratio(compact(a), c) >= ANCHOR_MIN
            for a in anchors
        )
        if not belongs:
            return True
    return False


# ---------- positional ----------
# "$0.00" bị OCR đọc lệch (ADR-025): `O` thay `0`, rác không-ASCII dính phía trước
# ("吉典S0.00"), hoặc đọc ngược ký tự khi chữ nghiêng ("00'05", "00'0S", "00.OS").
_ZERO_MONEY = re.compile(r"[^\x00-\x7f]*[$S]?\s?[0O][.,][0O]{2}")
_ZERO_MONEY_REVERSED = re.compile(r"[0O]{2}[.,'][0O][$S5]")


def is_zero_money(text: str) -> bool:
    t = text.strip()
    return bool(_ZERO_MONEY.fullmatch(t) or _ZERO_MONEY_REVERSED.fullmatch(t))


def kind_of(text: str) -> str:
    """Kiểu ô: P phần trăm, Z tiền bằng 0, M tiền, N số/N/A, X chữ lẫn số, T chữ."""
    t = text.strip()
    if re.search(r"\d+(\.\d+)?%", t):
        return "P"
    if is_zero_money(t):
        return "Z"
    if re.match(r"[$S]\s?\d", t):
        return "M"
    if re.fullmatch(r"[\d.,\- ]+|N/A", t):
        return "N"
    if re.search(r"\d", t) and re.search(r"[A-Za-z]", t):
        return "X"
    return "T"


_CELL_KINDS = set("PZMN")


def _find_run(kinds: list[str], pattern: list[str]) -> int | None:
    """Chỉ số ngay sau lần xuất hiện đầu tiên của dãy kiểu `pattern`, hoặc None."""
    n = len(pattern)
    for i in range(len(kinds) - n + 1):
        if kinds[i : i + n] == pattern:
            return i + n
    return None


def main_column(cells: list[TextLine]) -> list[TextLine]:
    """Cột chính (ADR-025): nhóm ô chồng nhau theo chiều ngang, giữ nhóm đông nhất.

    Bỏ số lẻ ngoài cột (VD số huy hiệu `24` ở mép phải) vốn làm lệch chỉ số/chữ ký cấu trúc.
    Giữ nguyên thứ tự đọc của `cells`.
    """
    groups: list[tuple[float, float, list[TextLine]]] = []
    for c in sorted(cells, key=lambda t: t.x0):
        if groups and c.x0 <= groups[-1][1]:
            lo, hi, members = groups[-1]
            groups[-1] = (lo, max(hi, c.x1), [*members, c])
        else:
            groups.append((c.x0, c.x1, [c]))
    if not groups:
        return []
    keep = {id(t) for t in max(groups, key=lambda g: len(g[2]))[2]}
    return [t for t in cells if id(t) in keep]


# Kiểu ô mà số lượng hay dao động giữa các ảnh cùng loại (OCR đọc lệch/sót ô 0 và ô %).
_LOOSE_KINDS = frozenset("ZP")


def loose_signature(kinds: str) -> str:
    """Chữ ký cấu trúc nới (ADR-026) từ chuỗi kiểu ô của một ảnh mẫu.

    Mỗi đoạn Z/P liên tiếp dài n → `K{max(1,n-1),n+1}` (chịu lệch ±1 ô); đoạn M/N giữ đúng số
    lượng, nên ô tiền thừa/thiếu (thứ làm lệch hạng) vẫn ra `structure_mismatch`. Ở hai đầu
    chuỗi cho phép thêm/bớt ô Z/P (ảnh chụp rộng/hẹp hơn mẫu một chút), không bao giờ ô M/N.
    """
    runs = [(m.group(1), len(m.group(0))) for m in re.finditer(r"(.)\1*", kinds)]
    out: list[str] = []
    for i, (k, n) in enumerate(runs):
        if k in _LOOSE_KINDS:
            edge = i in (0, len(runs) - 1)
            out.append(f"{k}{{{0 if edge else max(1, n - 1)},{n + 1}}}")
        else:
            out.append(f"{re.escape(k)}{{{n}}}")
    return "[ZP]*" + "".join(out) + "[ZP]*"


def position_cells(lines: list[TextLine], spec: dict[str, Any]) -> list[TextLine]:
    """Ô số theo thứ tự đọc mà locator positional đếm; `column: main` → chỉ cột chính."""
    cells = [t for t in sorted(lines, key=lambda t: (t.cy, t.x0)) if kind_of(t.text) in _CELL_KINDS]
    return main_column(cells) if spec.get("column") == "main" else cells


@register("positional")
def positional(lines: list[TextLine], spec: dict[str, Any]) -> Located:
    """Ô theo vị trí/cấu trúc khi không thấy chữ nhãn (docs/LABELS.md).

    spec.position = {after: [kind...], skip: [kind...], index: n} hoặc {kind: K, rank: r} (ô
    kiểu K thứ r, đếm từ 0 — ADR-026); spec.structure_signature (BẮT BUỘC, ADR-012) = regex khớp
    toàn bộ chuỗi kiểu của MỌI ô số trên màn hình; sai → `structure_mismatch`. Chữ lạ chen vào
    làm đổi chuỗi nên bị bắt, thay vì lệch chỉ số âm thầm.
    """
    if not spec.get("structure_signature"):
        return Located(None, 0.0, reasons=["missing_structure_signature"])
    pos = spec["position"]
    cells = position_cells(lines, spec)
    kinds = [kind_of(t.text) for t in cells]
    reasons: list[str] = []
    if not re.fullmatch(spec["structure_signature"], "".join(kinds)):
        reasons.append("structure_mismatch")
    if "rank" in pos:
        same = [c for c, k in zip(cells, kinds, strict=True) if k == pos["kind"]]
        if int(pos["rank"]) >= len(same):
            return Located(None, 0.0, reasons=["field_not_found", *reasons])
        return Located(same[int(pos["rank"])], 0.8 if not reasons else 0.5, "", reasons)
    start = 0
    if pos.get("after"):
        found = _find_run(kinds, list(pos["after"]))
        if found is None:
            return Located(None, 0.0, reasons=["field_not_found", "structure_mismatch"])
        start = found
    skip = set(pos.get("skip", []))
    while start < len(cells) and kinds[start] in skip:
        start += 1
    idx = start + int(pos.get("index", 0))
    if idx >= len(cells):
        return Located(None, 0.0, reasons=["field_not_found"])
    # Điểm thấp hơn row_anchor vì không có chữ nhãn xác nhận hàng.
    return Located(cells[idx], 0.8 if not reasons else 0.5, "", reasons)
