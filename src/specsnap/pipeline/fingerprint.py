"""Dấu vân tay của một màn hình, tính từ `text_lines` (docs/PIPELINE.md Bước 4, ADR-010).

Chỉ dùng thông tin hình học TƯƠNG ĐỐI trong cụm chữ (chưa cắt màn hình — ADR-012), không dùng
tọa độ tuyệt đối trong ảnh. Dấu vân tay tuần tự hóa được (JSON) để lưu cùng template.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from specsnap.pipeline.locators import kind_of
from specsnap.pipeline.textlines import TextLine

X_BINS = 8
MIN_TRIGRAMS = 8  # ít hơn → coi tín hiệu chữ là không có thông tin (vd bảng chỉ có số)


@dataclass
class Fingerprint:
    trigrams: Counter[str] = field(default_factory=Counter)  # tam-gram chữ cái của mọi dòng
    kinds: str = ""  # chuỗi kiểu ô số theo thứ tự đọc (bỏ ô chữ thuần)
    x_hist: list[float] = field(default_factory=lambda: [0.0] * X_BINS)  # phân bố cột x chuẩn hóa
    n_lines: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "trigrams": dict(self.trigrams),
            "kinds": self.kinds,
            "x_hist": [round(v, 4) for v in self.x_hist],
            "n_lines": self.n_lines,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Fingerprint":
        return cls(Counter(d["trigrams"]), d["kinds"], list(d["x_hist"]), int(d["n_lines"]))


def compute(lines: list[TextLine]) -> Fingerprint:
    # Second-pass cells do not exist at matching time.
    lines = [t for t in lines if t.cell is None]
    if not lines:
        return Fingerprint()
    ordered = sorted(lines, key=lambda t: (t.cy, t.x0))
    letters = "".join(re.sub(r"[^A-Z]", "", t.text.upper()) for t in ordered)
    tri = Counter(letters[i : i + 3] for i in range(len(letters) - 2))
    kinds = "".join(k for k in (kind_of(t.text) for t in ordered) if k != "T")

    x_lo = min(t.x0 for t in lines)
    x_hi = max(t.x1 for t in lines)
    span = max(x_hi - x_lo, 1.0)
    hist = [0.0] * X_BINS
    for t in lines:
        # chuẩn hóa theo hộp bao cụm chữ, nên không phụ thuộc vị trí/độ phóng đại trong ảnh
        b = min(int((t.x0 + t.x1) / 2 - x_lo) * X_BINS // int(span + 1), X_BINS - 1)
        hist[b] += 1.0
    total = sum(hist) or 1.0
    return Fingerprint(tri, kinds, [h / total for h in hist], len(lines))
