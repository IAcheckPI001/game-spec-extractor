"""ADR-040: nhận dạng màn hình từ chữ phụ OCR gần đúng và từ tiêu đề do Vision đọc."""

from typing import Any

from specsnap.pipeline import run
from specsnap.pipeline.match import MatchResult
from specsnap.pipeline.vision import VisionReading
from specsnap.pipeline.vision_rows import VisionRows
from tests.test_learning_api import tl

# Dòng OCR thật của ảnh Keno chụp nguyên khung (job T08XQG/EW52YK, rút gọn).
KENO_OCR = [
    tl("TERHINAL", 40, 20),
    tl("1986-99 LE1SURE", 40, 60, 160),
    tl("PRINT", 40, 100),
    tl("TIOKET", 140, 100),
    tl("ANDCLR", 240, 100),
    tl("MASTER", 300, 160, 90, 20),
    tl("PERIOD", 420, 160, 90, 20),
]


def test_marker_present_tolerates_ocr_confusions() -> None:
    texts = [run._ocr_norm(t.text) for t in KENO_OCR]
    assert run.marker_present("LEISURE", texts)  # LE1SURE
    assert run.marker_present("TICKET", texts)  # TIOKET
    assert run.marker_present("PRINT", texts)
    assert not run.marker_present("QUANTITY", texts)
    assert not run.marker_present("", texts)


def test_markers_rescue_keno_even_when_not_runner_up() -> None:
    res = MatchResult(
        None, 0.66, "red_numeric", 0.54, "below_threshold", {"red_numeric": 0.66, "keno": 0.31}
    )
    hit = run.title_anchor_rescue(KENO_OCR, res, {}, vision_open=False)
    assert hit is not None
    profile, source, title = hit
    assert source == "seed:keno" and title.startswith("MASTER + LEISURE")
    # Thiếu một chữ phụ → không cứu
    partial = [t for t in KENO_OCR if t.text != "PRINT"]
    assert run.title_anchor_rescue(partial, res, {}, vision_open=False) is None


def test_vision_title_routes_to_unique_seed() -> None:
    def pick(title: str | None) -> str | None:
        hit = run.vision_title_profile(title, True, KENO_OCR)
        return hit[1] if hit else None

    assert pick("TERMINAL AUDIT") == "keno"
    assert pick("TERMINAL A") == "keno"
    assert pick("TERMINAL") == "keno"
    assert pick("TERMIN... (header partially cut off; top-left shows R510P0G2)") == "keno"
    assert pick("MISC CREDIT METER") == "lol"
    # `METER` cũng nằm trong tiêu đề LoL bị cắt → mơ hồ (job XKJ4EB là LoL)
    assert pick("METER (partially cut off)") is None
    assert pick("COUNTER") is None
    assert pick("TERM") is None  # quá ngắn
    assert pick(None) is None


class TitleVision:
    """Vision giả: đọc mọi dòng ra tiêu đề Keno; đọc IN/OUT theo lời nhắc."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> VisionReading:
        self.prompts.append(instructions)
        if "TERMINAL AUDIT" in instructions:
            return VisionReading("7380.00", "4884.10", variant)
        return VisionReading("780.00", "4884.10", variant)  # đọc tổng quát nhầm như job PXDAM3

    def read_rows(self, image: bytes) -> VisionRows:
        return VisionRows.from_json({"screen_title": "TERMINAL A", "rows": []})


def test_generic_path_switches_to_seed_by_vision_title(monkeypatch: Any) -> None:
    lines = [tl("10C/R510F0G2", 0, 0), tl("QURNTITY", 0, 40)]  # OCR không đủ dấu hiệu Keno
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {})
    monkeypatch.setattr(run.ocr, "available", lambda: True)
    monkeypatch.setattr(run.ocr, "read_text_lines", lambda image: lines)
    monkeypatch.setattr(run.screen, "decode", lambda image: object())
    monkeypatch.setattr(run.screen, "assess_quality", lambda _: run.screen.Quality(100, 0))
    monkeypatch.setattr(run.pixel_column, "recognize_column", lambda *a, **k: [])
    vision = TitleVision()
    out = run.run_pipeline(b"img", None, match_select=True, vision=vision)
    assert out.profile_source == "seed:keno" and out.decision == "needs_review"
    assert out.fields["in"]["raw"] == "7380.00"
    assert "vision_title" in out.fields["in"]["reasons"]
    assert any(c["check"] == "vision_title" and c["passed"] for c in out.checks)
    assert any("TERMINAL AUDIT" in p for p in vision.prompts)  # dùng lời nhắc của Keno


def test_generic_path_keeps_generic_without_title(monkeypatch: Any) -> None:
    class NoTitle(TitleVision):
        def read_rows(self, image: bytes) -> VisionRows:
            return VisionRows.from_json({"screen_title": "COUNTER", "rows": []})

    lines = [tl("10C/R510F0G2", 0, 0)]
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {})
    monkeypatch.setattr(run.ocr, "available", lambda: True)
    monkeypatch.setattr(run.ocr, "read_text_lines", lambda image: lines)
    monkeypatch.setattr(run.screen, "decode", lambda image: object())
    monkeypatch.setattr(run.screen, "assess_quality", lambda _: run.screen.Quality(100, 0))
    out = run.run_pipeline(b"img", None, match_select=True, vision=NoTitle())
    assert out.profile_source == "generic"
    assert out.fields["in"]["raw"] == "780.00"  # giữ kết quả đọc tổng quát đã chạy song song
