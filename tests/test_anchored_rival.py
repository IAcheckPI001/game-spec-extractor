"""ADR-043: matcher mơ hồ → chọn đối thủ đọc sạch theo chữ nhãn khi không ai đọc ra số khác."""

from typing import Any

import pytest

from specsnap.pipeline import run
from specsnap.pipeline.match import MatchResult
from specsnap.pipeline.run import anchored_rival, select_profile, template_gate
from specsnap.pipeline.textlines import TextLine

FMT = r"^\$?[\d,]+(\.\d{2})?$"


def tl(text: str, y: float, x: float = 300) -> TextLine:
    return TextLine(text, 0.95, ((x, y), (x + 80, y), (x + 80, y + 20), (x, y + 20)))


def screen(total_in: str = "2550", total_out: str = "1125") -> list[TextLine]:
    return [
        tl("TOTAL IN", 0, 0),
        tl(total_in, 0),
        tl("TOTAL OUT", 40, 0),
        tl(total_out, 40),
        tl("GAMES", 80, 0),
        tl("77", 80),
    ]


def anchored(label_in: str, label_out: str) -> dict[str, Any]:
    base = {"locator": "row_anchor", "raw_format": FMT, "unit": "dollar", "rounding": "none"}
    return {"in": {**base, "row_anchor": [label_in]}, "out": {**base, "row_anchor": [label_out]}}


class _Learned:
    def __init__(self, key: str, fields: dict[str, Any]) -> None:
        self.key, self.fields = key, fields
        self.fingerprints: tuple[Any, ...] = ()

    def profile(self) -> dict[str, Any]:
        return {"fields": self.fields}


GOOD = _Learned("learned:good:1", anchored("TOTAL IN", "TOTAL OUT"))
SILENT = _Learned("learned:silent:1", anchored("COIN DROP", "HANDPAY"))  # không có dòng nào khớp
CONFLICT = _Learned("learned:conflict:1", anchored("GAMES", "TOTAL OUT"))  # đọc IN = 77


def pick(
    *rivals: _Learned, scores: dict[str, float] | None = None, lines: list[TextLine] | None = None
) -> str | None:
    by_key: dict[str, Any] = {r.key: r for r in rivals}
    got = anchored_rival(
        lines or screen(), list(by_key), by_key, scores or dict.fromkeys(by_key, 0.9)
    )
    return got[1] if got else None


def test_rival_that_reads_nothing_does_not_veto() -> None:
    assert pick(SILENT, GOOD) == GOOD.key
    assert pick(SILENT) is None


def test_rival_that_reads_another_number_vetoes() -> None:
    assert pick(GOOD, CONFLICT) is None
    # Chỉ đọc được một trường, có cờ thiếu trường kia: vẫn là bằng chứng ngược lại.
    partial = _Learned("learned:partial:1", anchored("GAMES", "HANDPAY"))
    assert pick(GOOD, partial) is None


def test_chosen_rival_must_reach_the_accept_threshold() -> None:
    assert pick(SILENT, GOOD, scores={SILENT.key: 0.72, GOOD.key: 0.66}) is None


def _positional(monkeypatch: pytest.MonkeyPatch, reading: dict[str, Any]) -> _Learned:
    """Rule theo vị trí trích sạch ra `reading`; các rule khác vẫn chạy code thật."""
    rival = _Learned("learned:pos:1", {k: {"locator": "positional"} for k in ("in", "out")})
    real = run.extract_fields

    def fake(lines: list[TextLine], profile: dict[str, Any]) -> dict[str, dict[str, Any]]:
        if profile["fields"] is not rival.fields:
            return real(lines, profile)
        return {
            k: {"value": v, "reasons": [], "bbox": [i, 0, i + 1, 1]}
            for i, (k, v) in enumerate(reading.items())
        }

    monkeypatch.setattr(run, "extract_fields", fake)
    return rival


def test_position_only_rule_is_never_chosen_but_can_veto(monkeypatch: pytest.MonkeyPatch) -> None:
    rival = _positional(monkeypatch, {"in": 0, "out": 1125})
    assert pick(SILENT, rival) is None
    assert pick(GOOD, rival) is None


def test_position_only_rule_that_agrees_is_fine(monkeypatch: pytest.MonkeyPatch) -> None:
    rival = _positional(monkeypatch, {"in": 2550, "out": 1125})
    assert pick(rival, GOOD) == GOOD.key


def test_select_profile_uses_it_and_never_auto_accepts(monkeypatch: pytest.MonkeyPatch) -> None:
    scores = {SILENT.key: 0.95, GOOD.key: 0.93}
    ambiguous = MatchResult(None, 0.95, GOOD.key, 0.93, "ambiguous", scores)
    monkeypatch.setattr(run, "match", lambda *_a, **_k: ambiguous)
    learned: Any = (SILENT, GOOD)
    profile, reasons, checks, source = select_profile(screen(), None, learned)
    assert source == GOOD.key and profile is not None
    assert "anchored_rival" in reasons
    assert [c["check"] for c in checks] == ["screen_match", "anchored_rival"]
    fields = run.extract_fields(screen(), profile)
    assert (fields["in"]["value"], fields["out"]["value"]) == (2550, 1125)
    gate = template_gate(
        fields, source=source, use_vision=False, status="auto", auto_reasons=reasons, audit_rate=0
    )
    assert gate == "low_confidence"
