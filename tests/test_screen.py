import cv2
import numpy as np

from specsnap.pipeline import run as run_mod
from specsnap.pipeline.screen import assess_quality, crop_screen, decode


def _png(img: np.ndarray) -> bytes:  # type: ignore[type-arg]
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_quality_flat_image_is_rejected_as_blurry() -> None:
    flat = np.full((600, 800, 3), 120, np.uint8)
    q = assess_quality(flat)
    assert "too_blurry" in q.reject_reasons


def test_quality_textured_image_ok() -> None:
    rng = np.random.default_rng(0)
    noisy = rng.integers(0, 255, (600, 800, 3), dtype=np.uint8)
    assert assess_quality(noisy).reject_reasons == []


def test_crop_screen_warps_to_target_width() -> None:
    img = np.zeros((600, 800, 3), np.uint8)
    img[100:500, 200:700] = (0, 0, 255)  # "màn hình" đỏ, các góc đã biết
    quad = [(200.0, 100.0), (699.0, 100.0), (699.0, 499.0), (200.0, 499.0)]
    crop = crop_screen(img, quad)
    assert crop.image.shape[1] == 1600
    assert crop.image[10:-10, 10:-10, 2].min() > 200  # chỉ còn vùng đỏ, không lẫn nền đen


def test_decode_garbage_returns_none() -> None:
    assert decode(b"not an image") is None


def test_pipeline_rejects_blurry_image() -> None:
    flat = np.full((600, 800, 3), 120, np.uint8)
    out = run_mod.run_pipeline(_png(flat), "lol")
    assert out.decision == "rejected" and "too_blurry" in out.reject_reasons


def test_quality_gate_runs_before_stub_fallbacks() -> None:
    """Không nhãn + tắt match_select, hoặc nhãn cần Vision mà cổng đóng: vẫn loại ảnh hỏng."""
    flat = _png(np.full((600, 800, 3), 120, np.uint8))
    for label, select in ((None, False), ("keno", False), (None, True)):
        out = run_mod.run_pipeline(flat, label, match_select=select)
        assert out.decision == "rejected", (label, select)
        assert out.reject_reasons == ["too_blurry"]
        assert out.confirmation_required is False


def test_quality_gate_rejects_undecodable_bytes() -> None:
    out = run_mod.run_pipeline(b"not an image", None)
    assert out.decision == "rejected" and out.reject_reasons == ["unreadable_image"]


def test_stub_fallback_reports_quality_for_good_image() -> None:
    rng = np.random.default_rng(0)
    noisy = _png(rng.integers(0, 255, (600, 800, 3), dtype=np.uint8))
    out = run_mod.run_pipeline(noisy, None, match_select=False)
    assert out.decision != "rejected"
    assert set(out.quality) == {"blur", "glare"}
