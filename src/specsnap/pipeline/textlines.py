"""Dòng chữ OCR (`text_lines`) và gom thành hàng theo trục y."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from hashlib import sha256
from statistics import median

Point = tuple[float, float]


@dataclass(frozen=True)
class TextLine:
    text: str
    conf: float
    box: tuple[Point, Point, Point, Point]
    # Present only on separately recognized numeric cells, never on Vision proposals.
    cell: tuple[str, int] | None = None

    @property
    def x0(self) -> float:
        return min(p[0] for p in self.box)

    @property
    def x1(self) -> float:
        return max(p[0] for p in self.box)

    @property
    def y0(self) -> float:
        return min(p[1] for p in self.box)

    @property
    def y1(self) -> float:
        return max(p[1] for p in self.box)

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def height(self) -> float:
        return max(self.y1 - self.y0, 1.0)


def compact(text: str) -> str:
    """Chữ hoa, bỏ mọi ký tự không phải chữ/số (OCR hay nuốt hoặc thêm khoảng trắng)."""
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def screen_group_key(texts: Iterable[str]) -> str | None:
    """Stable key for the set of OCR anchors, independent of counter values and reading order."""
    anchors = {word for text in texts if (word := compact(text)).isalpha() and len(word) >= 3}
    if len(anchors) < 2:
        return None
    return sha256(" ".join(sorted(anchors)).encode("ascii")).hexdigest()


MIN_SKEW = 0.02  # khoảng 1°; nhỏ hơn thì giữ nguyên tọa độ


def deskew(lines: list[TextLine]) -> list[TextLine]:
    """Trượt khung chữ theo độ nghiêng chung để nhãn và số cùng hàng có cùng y (ADR-044).

    Độ nghiêng = trung vị cạnh trên của các dòng đủ dài (dòng ngắn đo góc không tin được).
    Trả cùng thứ tự; dưới 3 dòng dài hoặc nghiêng không đáng kể thì trả nguyên.
    """
    slopes = []
    for line in lines:
        (x0, y0), (x1, y1) = line.box[0], line.box[1]
        if x1 - x0 >= 3 * abs(line.box[3][1] - y0):
            slopes.append((y1 - y0) / (x1 - x0))
    if len(slopes) < 3 or abs(k := median(slopes)) < MIN_SKEW:
        return lines
    return [
        replace(
            line,
            box=(
                (line.box[0][0], line.box[0][1] - k * line.box[0][0]),
                (line.box[1][0], line.box[1][1] - k * line.box[1][0]),
                (line.box[2][0], line.box[2][1] - k * line.box[2][0]),
                (line.box[3][0], line.box[3][1] - k * line.box[3][0]),
            ),
        )
        for line in lines
    ]


def group_rows(lines: list[TextLine]) -> list[list[TextLine]]:
    """Gom các dòng có tâm y gần nhau thành một hàng; trong hàng sắp theo x."""
    rows: list[list[TextLine]] = []
    for ln in sorted(lines, key=lambda t: t.cy):
        if rows:
            ref = rows[-1]
            row_cy = sum(t.cy for t in ref) / len(ref)
            tol = 0.6 * min(min(t.height for t in ref), ln.height)
            if abs(ln.cy - row_cy) <= tol:
                ref.append(ln)
                continue
        rows.append([ln])
    return [sorted(r, key=lambda t: t.x0) for r in rows]


def main_cluster(lines: list[TextLine]) -> tuple[list[TextLine], list[TextLine]]:
    """Tách cụm chữ chính của màn hình khỏi chữ lẻ ở xa (nhãn số máy, biển hiệu, QR...).

    Hai dòng thuộc cùng cụm nếu khoảng cách dọc ≤ 3 chiều cao dòng trung vị và khoảng cách
    ngang ≤ 20 chiều cao (đủ rộng cho cặp "nhãn ... giá trị" cách xa nhau). Chọn cụm có nhiều
    ký tự nhất. Trả (giữ, bỏ). Đây là biện pháp giảm nhiễu, KHÔNG thay cho việc cắt màn hình.
    """
    if len(lines) < 2:
        return list(lines), []
    heights = sorted(t.height for t in lines)
    med = heights[len(heights) // 2]
    parent = list(range(len(lines)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, a in enumerate(lines):
        for j in range(i + 1, len(lines)):
            b = lines[j]
            dx = max(a.x0 - b.x1, b.x0 - a.x1, 0.0)
            dy = max(a.y0 - b.y1, b.y0 - a.y1, 0.0)
            if dy <= 3 * med and dx <= 20 * med:
                parent[find(i)] = find(j)
    weight: dict[int, int] = {}
    for i, t in enumerate(lines):
        weight[find(i)] = weight.get(find(i), 0) + max(len(compact(t.text)), 1)
    size: dict[int, int] = {}
    for i in range(len(lines)):
        size[find(i)] = size.get(find(i), 0) + 1
    top = max(weight.values())
    # Chỉ bỏ cụm NHỎ (≤ 3 dòng và < 25% ký tự cụm lớn nhất). Không chọn "một cụm duy nhất":
    # màn hình thật thường có nhiều khối chữ tách rời (vd LoL: khối tổng + khối voucher) và
    # chọn sai khối sẽ làm mất ô đáp án.
    dropped = {k for k in weight if size[k] <= 3 and weight[k] < 0.25 * top}
    keep = [t for i, t in enumerate(lines) if find(i) not in dropped]
    drop = [t for i, t in enumerate(lines) if find(i) in dropped]
    return keep, drop
