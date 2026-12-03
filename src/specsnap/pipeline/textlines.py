"""Dòng chữ OCR (`text_lines`) và gom thành hàng theo trục y."""

import re
from dataclasses import dataclass

Point = tuple[float, float]


@dataclass(frozen=True)
class TextLine:
    text: str
    conf: float
    box: tuple[Point, Point, Point, Point]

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
