from pathlib import Path

import pytest

from specsnap.core.config import Settings
from specsnap.pipeline import ocr
from specsnap.pipeline.run import run_pipeline
from specsnap.pipeline.vision import VisionReading, parse_json_object, verify_reads
from specsnap.worker.runner import Worker

ROOT = Path(__file__).resolve().parents[1]
FMT = r"^\d{1,9}\.\d{2}$"


class FakeReader:
    def __init__(self, reads: list[VisionReading] | Exception) -> None:
        self.reads = reads
        self.calls = 0

    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> VisionReading:
        self.calls += 1
        if isinstance(self.reads, Exception):
            raise self.reads
        return self.reads[(self.calls - 1) % len(self.reads)]


def _verify(reads: list[VisionReading], ocr_texts: list[str] | None = None):  # type: ignore[no-untyped-def]
    return verify_reads(
        reads, "in_raw", raw_format=FMT, unit="dollar", rounding="TBD", ocr_texts=ocr_texts or []
    )


def test_parse_json_object_with_noise() -> None:
    assert parse_json_object('Here: {"in_raw": "1.00", "out_raw": null} ok') == {
        "in_raw": "1.00",
        "out_raw": None,
    }
    with pytest.raises(ValueError):
        parse_json_object("no json")


def test_verify_agreement() -> None:
    v = _verify([VisionReading("5120.00", None), VisionReading("5120.00", None, "enhanced")])
    assert v.raw == "5120.00"
    assert "vision_disagree" not in v.reasons and "ocr_not_corroborated" in v.reasons


def test_verify_disagreement_flagged() -> None:
    v = _verify([VisionReading("5120.00", None), VisionReading("5128.00", None)])
    assert "vision_disagree" in v.reasons


def test_verify_bad_format_and_null() -> None:
    v = _verify([VisionReading("12abc", None), VisionReading(None, None)])
    assert v.raw is None and "vision_bad_format" in v.reasons and "vision_null" in v.reasons


def test_verify_ocr_corroboration() -> None:
    v = _verify([VisionReading("5120.00", None)], ["junk 512000 x"])
    assert "ocr_corroborated" in v.reasons


def test_gate_closed_without_flag_or_key_or_org_optout() -> None:
    def worker(**kw: object) -> Worker:
        # _env_file=None: không đọc .env thật của người dùng (có thể đã bật vision)
        return Worker(Settings(_env_file=None, **kw), None, None, None)  # type: ignore[arg-type]

    assert worker()._vision_for({}) is None  # công tắc tổng tắt
    assert worker(allow_external_llm=True)._vision_for({}) is None  # thiếu key
    w = worker(allow_external_llm=True, anthropic_api_key="sk-test-x")
    assert w._vision_for({"allow_external_llm": False}) is None  # org từ chối
    assert w._vision_for({}) is not None


@pytest.mark.skipif(not ocr.available(), reason="cần extra [ocr]")
def test_keno_pipeline_with_fake_vision() -> None:
    img = ROOT / "datasets" / "keno" / "images" / "keno_m08_001.png"
    if not img.exists():
        pytest.skip("datasets/ không có trong repo")
    data = img.read_bytes()
    fake = FakeReader([VisionReading("6980.00", "4684.10")])
    out = run_pipeline(data, "keno", vision=fake)
    assert fake.calls == 2  # hai lần đọc độc lập
    assert out.decision == "needs_review"  # Vision LLM không bao giờ tự accepted
    assert out.fields["in"]["value"] == 6980
    assert out.fields["out"]["raw"] == "4684.10"
    assert "rounding_unknown" in out.fields["out"]["reasons"]  # Q-001 chưa chốt
    assert "vision_proposed" in out.fields["in"]["reasons"]
    assert out.candidates == {"in": ["6980.00", "6980.00"], "out": ["4684.10", "4684.10"]}


@pytest.mark.skipif(not ocr.available(), reason="cần extra [ocr]")
def test_keno_without_vision_falls_back_and_never_calls_out() -> None:
    img = ROOT / "datasets" / "keno" / "images" / "keno_m08_001.png"
    if not img.exists():
        pytest.skip("datasets/ không có trong repo")
    out = run_pipeline(img.read_bytes(), "keno", vision=None)
    assert out.fields["in"]["value"] is None
    assert any(c["check"] == "vision_gate" and not c["passed"] for c in out.checks)


@pytest.mark.skipif(not ocr.available(), reason="cần extra [ocr]")
def test_vision_error_is_contained() -> None:
    img = ROOT / "datasets" / "keno" / "images" / "keno_m08_001.png"
    if not img.exists():
        pytest.skip("datasets/ không có trong repo")
    out = run_pipeline(img.read_bytes(), "keno", vision=FakeReader(RuntimeError("boom")))
    assert out.decision == "needs_review"
    assert out.fields["in"]["status"] == "unreadable"
    assert "vision_unavailable" in out.fields["in"]["reasons"]
