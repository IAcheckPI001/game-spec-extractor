from pathlib import Path

import pytest

from specsnap.pipeline import ocr, run
from specsnap.pipeline.fingerprint import compute
from specsnap.pipeline.textlines import TextLine

ROOT = Path(__file__).resolve().parents[1]


def tl(text: str, x: float, y: float) -> TextLine:
    return TextLine(text, 0.99, ((x, y), (x + 80, y), (x + 80, y + 10), (x, y + 10)))


def test_shadow_with_empty_store_records_no_templates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {})
    chk = run.shadow_match([tl("TOTAL HANDPAYS", 10, 10), tl("1", 200, 10)], "lol")
    assert chk["check"] == "screen_match_shadow"
    assert chk["passed"] is False and "no_templates" in chk["detail"]


def test_shadow_agrees_when_template_equals_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    labels = ["TOTAL HANDPAYS", "CASHOUT HANDPAYS", "JACKPOT HANDPAYS", "TOTAL BILLS IN"]
    lines = [
        t
        for i, lab in enumerate(labels)
        for t in (tl(lab, 20, 100 + 20 * i), tl("5", 220, 100 + 20 * i))
    ]
    other = [tl(f"Zzz Qqq {c}", 20, 100 + 20 * i) for i, c in enumerate("abcd")]
    store = {"lol": [compute(lines)], "other": [compute(other)]}
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: store)
    assert run.shadow_match(lines, "lol")["passed"] is True
    assert run.shadow_match(lines, "meters")["passed"] is False  # nhãn client gửi khác


@pytest.mark.skipif(not ocr.available(), reason="cần extra [ocr]")
def test_shadow_does_not_change_result(monkeypatch: pytest.MonkeyPatch) -> None:
    img = ROOT / "datasets" / "lol" / "images" / "lol_m11_001.png"
    if not img.exists():
        pytest.skip("datasets/ không có trong repo")
    data = img.read_bytes()
    with_store = run.run_pipeline(data, "lol")
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {})
    without = run.run_pipeline(data, "lol")
    assert with_store.fields == without.fields
    assert with_store.decision == without.decision == "needs_review"
    assert any(c["check"] == "screen_match_shadow" for c in with_store.checks)


def test_seed_store_loads() -> None:
    store = run.load_fingerprint_store()
    assert store == {} or "lol" in store
