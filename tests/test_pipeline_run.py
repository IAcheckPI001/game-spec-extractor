from pathlib import Path

import pytest

from specsnap.pipeline import ocr
from specsnap.pipeline.run import extract_fields, load_profile, run_pipeline
from specsnap.pipeline.textlines import TextLine

ROOT = Path(__file__).resolve().parents[1]


def tl(text: str, x: float, y: float) -> TextLine:
    return TextLine(text, 0.98, ((x, y), (x + 100, y), (x + 100, y + 10), (x, y + 10)))


def test_load_profile() -> None:
    assert load_profile("lol") is not None
    assert load_profile("nope") is None
    assert load_profile("../etc") is None


def test_extract_fields_lol_synthetic() -> None:
    profile = load_profile("lol")
    assert profile is not None
    lines = [
        tl("TOTAL BILLS IN $", 20, 100),
        tl("2917", 260, 100),
        tl("TOTAL HANDPAYS", 20, 200),
        tl("200179", 260, 200),
    ]
    f = extract_fields(lines, profile)
    assert f["in"]["value"] == 2917
    assert f["out"]["value"] == 2001 and f["out"]["raw"] == "200179"


def test_unknown_label_falls_back_to_stub() -> None:
    from tests.conftest import PNG

    out = run_pipeline(PNG, "unknown_label")
    assert out.decision == "needs_review"
    assert out.confirmation_reason == "unknown_screen"


@pytest.mark.skipif(not ocr.available(), reason="cần extra [ocr]")
def test_real_lol_image_if_present() -> None:
    img = ROOT / "datasets" / "lol" / "images" / "lol_m11_001.png"
    if not img.exists():
        pytest.skip("datasets/ không có trong repo")
    out = run_pipeline(img.read_bytes(), "lol")
    assert out.decision == "needs_review"  # v1 chưa chấm tin cậy nên không bao giờ accepted
    assert out.fields["in"]["value"] == 2917
    assert out.fields["out"]["value"] == 2001
