"""OCR toàn ảnh → `text_lines`. Engine nạp lười; thiếu thư viện thì `available()` là False."""

import threading
from typing import Any

from specsnap.pipeline.textlines import TextLine

_engine: Any = None
_lock = threading.RLock()  # reentrant: read_text_lines giữ khóa rồi gọi _get_engine


def available() -> bool:
    try:
        import cv2  # noqa: F401
        import rapidocr_onnxruntime  # noqa: F401
    except ImportError:
        return False
    return True


def recognize_cells(images: list[Any]) -> list[tuple[str, float]]:
    """Run the same RapidOCR recognizer on pre-segmented cells, without detection."""
    if not images:
        return []
    with _lock:
        predictions, _ = _get_engine().text_rec(images)
    return [(str(item[0]), float(item[1])) for item in predictions]


def _get_engine() -> Any:
    global _engine
    with _lock:
        if _engine is None:
            from rapidocr_onnxruntime import RapidOCR

            _engine = RapidOCR()
        return _engine


def read_text_lines(image: bytes) -> list[TextLine]:
    import cv2
    import numpy as np

    img = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return []
    with _lock:  # onnxruntime session dùng chung: tuần tự hóa cho an toàn
        result, _ = _get_engine()(img)
    lines: list[TextLine] = []
    for box, text, conf in result or []:
        pts = tuple((float(x), float(y)) for x, y in box)
        assert len(pts) == 4
        lines.append(TextLine(str(text), float(conf), (pts[0], pts[1], pts[2], pts[3])))
    return lines
