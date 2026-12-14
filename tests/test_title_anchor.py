"""ADR-027: tiêu đề màn hình trong profile seed cứu ca matcher bỏ cuộc sát ngưỡng."""

from specsnap.pipeline.match import MatchResult
from specsnap.pipeline.run import title_anchor_rescue
from specsnap.pipeline.textlines import TextLine


def tl(text: str, y: float = 0) -> TextLine:
    return TextLine(text, 0.9, ((0, y), (200, y), (200, y + 20), (0, y + 20)))


def below(best: str, score: float, scores: dict[str, float] | None = None) -> MatchResult:
    return MatchResult(None, score, best, 0.4, "below_threshold", scores or {best: score})


KENO_OCR = [tl("VER:FOG."), tl("TERHINAL AUDIT", 20), tl("1986-99LEISURE TIME TECH", 40)]


def test_title_rescues_top_seed_when_title_read() -> None:
    got = title_anchor_rescue(KENO_OCR, below("keno", 0.63), {}, vision_open=True)
    assert got is not None and got[1] == "seed:keno" and got[2] == "TERMINAL AUDIT"


def test_title_rescue_needs_title_floor_and_vision() -> None:
    assert title_anchor_rescue(KENO_OCR[:1], below("keno", 0.63), {}, True) is None
    assert title_anchor_rescue(KENO_OCR, below("keno", 0.45), {}, True) is None
    # Không đọc được tiêu đề cột để dùng OCR, cổng Vision cũng đóng.
    assert title_anchor_rescue(KENO_OCR, below("keno", 0.63), {}, False) is None


def test_title_rescue_requires_whole_line_match() -> None:
    # "MISC CREDIT METER" của lol không được khớp chỉ vì một dòng có chữ METER
    lines = [tl("METER"), tl("CREDIT", 20)]
    assert title_anchor_rescue(lines, below("lol", 0.6), {}, True) is None


def test_title_rescue_skips_when_matcher_matched() -> None:
    res = MatchResult("keno", 0.8, "lol", 0.5, "matched", {"keno": 0.8})
    assert title_anchor_rescue(KENO_OCR, res, {}, True) is None
