import numpy as np
import pytest

from specsnap.pipeline import stickers
from specsnap.pipeline.run import _sticker_step

pytestmark = pytest.mark.skipif(not stickers.available(), reason="cần zxing-cpp")


def _qr_image() -> np.ndarray:
    import cv2
    import zxingcpp

    bc = zxingcpp.create_barcode("SPECSNAP-12", zxingcpp.BarcodeFormat.QRCode)
    qr = np.array(bc.to_image(scale=4), dtype=np.uint8)
    qr = cv2.cvtColor(qr, cv2.COLOR_GRAY2BGR) if qr.ndim == 2 else qr
    img = np.full((400, 600, 3), 90, np.uint8)
    h, w = qr.shape[:2]
    img[20 : 20 + h, 300 : 300 + w] = qr
    cv2.putText(img, "9999", (60, 300), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 3)
    return img


def test_detect_and_mask_keeps_other_content() -> None:
    img = _qr_image()
    dets = stickers.detect(img)
    assert len(dets) == 1
    masked = stickers.apply_mask(img, dets)
    x0, y0, x1, y1 = dets[0].qr
    assert masked[y0:y1, x0:x1].max() == 0
    assert (masked[250:320, 40:300] == img[250:320, 40:300]).all()  # chữ số không bị đụng
    assert not stickers.detect(masked)


def test_no_qr_no_detection() -> None:
    assert stickers.detect(np.full((300, 300, 3), 120, np.uint8)) == []


def test_step_modes() -> None:
    img = _qr_image()
    raw = stickers.encode(img)
    w_off, c_off = _sticker_step(raw, img, "off")
    assert w_off is raw and c_off == []
    w_sh, c_sh = _sticker_step(raw, img, "shadow")
    assert w_sh is raw and "qr=1" in c_sh[0]["detail"] and "masked=False" in c_sh[0]["detail"]
    w_on, c_on = _sticker_step(raw, img, "on")
    assert w_on is not raw and "masked=True" in c_on[0]["detail"]
