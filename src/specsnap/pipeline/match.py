"""So khớp dấu vân tay với kho template → `match_score` (docs/PIPELINE.md Bước 4).

Nguyên tắc: nhiều tín hiệu độc lập, tín hiệu không có thông tin thì bỏ và chia lại trọng số;
nhận nhầm nặng hơn bỏ sót nên không chắc → `unknown` (đi tiếp Bước 4c, luôn needs_review).
"""

import difflib
from collections.abc import Mapping
from dataclasses import dataclass, field

from specsnap.pipeline.fingerprint import MIN_TRIGRAMS, Fingerprint

WEIGHTS = {"text": 0.35, "struct": 0.25, "geom": 0.25, "rows": 0.15}
DEFAULT_ACCEPT = 0.7  # tạm thời, từ 12 ảnh: cùng loại (trừ keno) ≥0.76, khác loại ≤0.65
DEFAULT_MARGIN = 0.08  # hai template đầu chênh dưới mức này → coi là không rõ


@dataclass
class Signals:
    text: float | None
    struct: float | None
    geom: float | None
    rows: float | None

    def score(self) -> float:
        vals: dict[str, float] = {}
        for k, v in (
            ("text", self.text),
            ("struct", self.struct),
            ("geom", self.geom),
            ("rows", self.rows),
        ):
            if v is not None:
                vals[k] = v
        if not vals:
            return 0.0
        wsum = sum(WEIGHTS[k] for k in vals)
        return sum(WEIGHTS[k] * v for k, v in vals.items()) / wsum


@dataclass
class MatchResult:
    template: str | None  # None = màn hình lạ
    score: float
    runner_up: str | None
    runner_up_score: float
    reason: str  # matched | no_templates | below_threshold | ambiguous
    scores: dict[str, float] = field(default_factory=dict)


def signals(a: Fingerprint, b: Fingerprint) -> Signals:
    text: float | None = None
    if sum(a.trigrams.values()) >= MIN_TRIGRAMS and sum(b.trigrams.values()) >= MIN_TRIGRAMS:
        inter = sum((a.trigrams & b.trigrams).values())
        union = sum((a.trigrams | b.trigrams).values())
        text = inter / union if union else 0.0
    struct: float | None = None
    if a.kinds and b.kinds:
        struct = difflib.SequenceMatcher(None, a.kinds, b.kinds).ratio()
    geom = (
        sum(min(x, y) for x, y in zip(a.x_hist, b.x_hist, strict=True))
        if a.n_lines and b.n_lines
        else None
    )
    rows = (
        1 - abs(a.n_lines - b.n_lines) / max(a.n_lines, b.n_lines)
        if a.n_lines and b.n_lines
        else None
    )
    return Signals(text, struct, geom, rows)


def match(
    fp: Fingerprint,
    templates: Mapping[str, list[Fingerprint]],
    *,
    accept: float = DEFAULT_ACCEPT,
    margin: float = DEFAULT_MARGIN,
) -> MatchResult:
    """`templates`: tên → các dấu vân tay mẫu của template (lấy điểm cao nhất trên các mẫu)."""
    if not templates:
        return MatchResult(None, 0.0, None, 0.0, "no_templates")
    scores = {
        name: max((signals(fp, s).score() for s in samples), default=0.0)
        for name, samples in templates.items()
    }
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    best, best_s = ranked[0]
    second, second_s = ranked[1] if len(ranked) > 1 else (None, 0.0)
    if best_s < accept:
        return MatchResult(None, best_s, best, second_s, "below_threshold", scores)
    if second is not None and best_s - second_s < margin:
        return MatchResult(None, best_s, best, second_s, "ambiguous", scores)
    return MatchResult(best, best_s, second, second_s, "matched", scores)
