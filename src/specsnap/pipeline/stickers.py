"""Dò và tô đen tem định danh (mã QR + số máy) — chặn dữ liệu ngoài màn hình (ADR-005, ADR-014).

CHỈ dùng mã QR làm mốc (zxing-cpp): spike 24 ảnh cho thấy đây là bộ dò duy nhất không bao giờ
lấn vào ô đáp án. Không dò theo "mảng trắng" hay "chữ lẻ gần mép" vì sẽ xóa nhầm giá trị thật.
Thiếu `zxing-cpp` (extra `ocr`) hoặc không thấy QR → trả danh sách rỗng, ảnh giữ nguyên.
"""

import importlib
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

zxingcpp: Any
try:
    zxingcpp = importlib.import_module("zxingcpp")
except ImportError:  # extra `ocr` chưa cài
    zxingcpp = None

Box = tuple[int, int, int, int]  # x0, y0, x1, y1

MODES = ("off", "shadow", "on")
MAX_STICKER_FRAC = 0.05  # QR chiếm quá 5% diện tích ảnh → nghi ngờ, bỏ qua
LABEL_EXTEND = 1.0  # nới sang hai bên theo bề rộng QR để phủ số máy ghi cạnh QR
MARGIN = 0.15


def available() -> bool:
    return zxingcpp is not None


@dataclass(frozen=True)
class Detection:
    qr: Box
    mask: Box


def _expand(b: Box, w: int, h: int) -> Box:
    bw, bh = b[2] - b[0], b[3] - b[1]
    mx, my = int(bw * MARGIN), int(bh * MARGIN)
    ex = int(bw * LABEL_EXTEND)
    return (
        max(0, b[0] - ex - mx),
        max(0, b[1] - my),
        min(w, b[2] + ex + mx),
        min(h, b[3] + my),
    )


def detect(img: np.ndarray[Any, Any]) -> list[Detection]:
    if zxingcpp is None:
        return []
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    for scale in (1, 2, 3):
        im = (
            gray
            if scale == 1
            else cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        )
        for variant in (im, cv2.createCLAHE(3.0, (8, 8)).apply(im)):
            found = zxingcpp.read_barcodes(
                variant, formats=zxingcpp.BarcodeFormat.QRCode, try_rotate=True
            )
            out: list[Detection] = []
            for r in found:
                p = r.position
                xs = [q.x / scale for q in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)]
                ys = [q.y / scale for q in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)]
                qr: Box = (int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys)))
                if (qr[2] - qr[0]) * (qr[3] - qr[1]) > MAX_STICKER_FRAC * w * h:
                    continue
                out.append(Detection(qr, _expand(qr, w, h)))
            if out:
                return out
    return []


def apply_mask(img: np.ndarray[Any, Any], detections: list[Detection]) -> np.ndarray[Any, Any]:
    out = img.copy()
    for d in detections:
        x0, y0, x1, y1 = d.mask
        out[y0:y1, x0:x1] = 0
    return out


def encode(img: np.ndarray[Any, Any]) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise ValueError("không mã hóa được ảnh đã tô đen")
    return bytes(buf.tobytes())
