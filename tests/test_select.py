import pytest

from specsnap.pipeline import run
from specsnap.pipeline.generic_vision import GENERIC_VISION_PROFILE
from specsnap.pipeline.match import MatchResult
from specsnap.pipeline.vision import VisionReading


class FakeVision:
    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> VisionReading:
        return VisionReading("1", "2", variant, None)


def _patch_match(monkeypatch: pytest.MonkeyPatch, template: str | None, reason: str) -> None:
    res = MatchResult(template, 0.9 if template else 0.3, None, 0.1, reason)
    monkeypatch.setattr(run, "match", lambda fp, store: res)


def test_matched_locator_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_match(monkeypatch, "lol", "matched")
    profile, reasons, checks, source = run._select_profile([], None)
    assert profile is not None and profile["label"] == "lol" and source == "seed:lol"
    assert reasons == ["screen_auto_matched"] and checks[0]["passed"] is True


def test_unknown_falls_back_to_generic_vision(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_match(monkeypatch, None, "below_threshold")
    profile, reasons, checks, _ = run._select_profile([], FakeVision())
    assert profile is GENERIC_VISION_PROFILE
    assert reasons == ["screen_unknown"] and checks[0]["passed"] is False


def test_unknown_without_vision_is_unresolved(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_match(monkeypatch, None, "ambiguous")
    profile, reasons, checks, _ = run._select_profile([], None)
    assert profile is None and reasons == []
    assert [c["check"] for c in checks] == ["screen_match", "vision_gate"]


def test_matched_without_profile_uses_generic(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_match(monkeypatch, "bill", "matched")  # có dấu vân tay nhưng không có profile
    profile, _, checks, _ = run._select_profile([], FakeVision())
    assert profile is GENERIC_VISION_PROFILE
    assert "template không dùng được" in checks[0]["detail"]


def test_matched_vision_profile_needs_gate_open(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_match(monkeypatch, "keno", "matched")  # keno cần Vision
    profile, _, _, _ = run._select_profile([], FakeVision())
    assert profile is not None and profile["label"] == "keno"
    profile2, _, checks, _ = run._select_profile([], None)
    assert profile2 is None and checks[-1]["check"] == "vision_gate"
