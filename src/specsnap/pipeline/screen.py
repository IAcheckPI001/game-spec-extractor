"""Bước 2–3: quality gate toàn ảnh và cắt & nắn màn hình (docs/PIPELINE.md).

Mọi pixel ngoài tứ giác màn hình phải bị bỏ (QR, nhãn dán số máy, viền LED — ADR-005).
CHƯA có bộ dò tứ giác: thử mặt nạ độ sáng và biên Canny trên 12 ảnh mẫu đều thất bại (màn hình
bị cắt bởi mép ảnh, viền LED sáng, overlay chỉ phủ một phần) — xem nhật ký phiên 2026-12-03.
Ở đây chỉ có `crop_screen` (nắn theo 4 góc đã biết: từ detector học máy v2 hoặc người dùng) và
quality gate. Pipeline chạy trên ảnh gốc và gắn lý do `screen_not_cropped`.
"""

import math
from dataclasses import dataclass, field
from statistics import median
from typing import Any

import cv2
import numpy as np

from specsnap.pipeline.textlines import TextLine

WORK_SIDE = 640  # cạnh dài khi dò khung màn hình
OUT_WIDTH = 1600  # chiều rộng ảnh sau khi nắn (spec: chuẩn hóa ~1600 px)


@dataclass
class Quality:
    blur: float  # variance of Laplacian trên ảnh đã chuẩn hóa cạnh dài 640
    glare: float  # tỷ lệ pixel V > 250
    reject_reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        # Do not round a rejected measurement onto the passing boundary.
        blur, glare = round(self.blur, 1), round(self.glare, 4)
        return {
            "blur": self.blur if blur == 5 else blur,
            "glare": self.glare if glare == 0.6 else glare,
        }


@dataclass
class ScreenCrop:
    image: np.ndarray[Any, Any]
    quad: list[tuple[float, float]]  # 4 góc trên ảnh gốc: TL, TR, BR, BL
    scale: float  # px ảnh nắn / px ảnh gốc theo chiều rộng
    matrix: np.ndarray[Any, Any]  # gốc → nắn (3x3)


def decode(image: bytes) -> np.ndarray[Any, Any] | None:
    try:
        return cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        return None


def _resized(img: np.ndarray[Any, Any]) -> tuple[np.ndarray[Any, Any], float]:
    h, w = img.shape[:2]
    s = WORK_SIDE / max(h, w)
    size = (max(1, round(w * s)), max(1, round(h * s)))
    return (cv2.resize(img, size, interpolation=cv2.INTER_AREA) if s < 1 else img), min(s, 1.0)


def assess_quality(img: np.ndarray[Any, Any]) -> Quality:
    """Ngưỡng `rejected` toàn ảnh để RỘNG: chỉ loại ảnh hỏng hẳn (PIPELINE Bước 2)."""
    small, _ = _resized(img)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    glare = float((hsv[:, :, 2] > 250).mean())
    q = Quality(blur, glare)
    if min(small.shape[:2]) < 2:
        q.reject_reasons.append("low_resolution")
    if blur < 5.0:
        q.reject_reasons.append("too_blurry")
    if glare > 0.6:
        q.reject_reasons.append("too_much_glare")
    return q


def excessive_tilt(lines: list[TextLine]) -> bool:
    """Strong text rotation is a reason to review, not to discard a photo."""
    angles = []
    for line in lines:
        (x0, y0), (x1, y1), _, _ = line.box
        if x1 > x0:
            angles.append(math.degrees(math.atan2(abs(y1 - y0), x1 - x0)))
    return len(angles) >= 3 and median(angles) > 15


def crop_screen(img: np.ndarray[Any, Any], quad: list[tuple[float, float]]) -> ScreenCrop:
    src = np.array(quad, np.float32)
    w = max(np.linalg.norm(src[1] - src[0]), np.linalg.norm(src[2] - src[3]))
    h = max(np.linalg.norm(src[3] - src[0]), np.linalg.norm(src[2] - src[1]))
    out_w = OUT_WIDTH
    out_h = max(int(round(out_w * h / max(w, 1.0))), 1)
    dst = np.array([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]], np.float32)
    m = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(img, m, (out_w, out_h), flags=cv2.INTER_CUBIC)
    return ScreenCrop(warped, quad, out_w / max(w, 1.0), m)
