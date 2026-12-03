"""Spike: font điểm ảnh của keno — tiền xử lý (phóng to, CLAHE, nhị phân) có giúp RapidOCR đọc số không?"""

import re
import sys
from pathlib import Path

import cv2
from rapidocr_onnxruntime import RapidOCR

sys.path.insert(0, str(Path(__file__).parent))
from ocr_all import ROOT  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]

TRUTH = {
    "keno_m08_001.png": ["6980", "4684"],
    "keno_m09_001.png": [],
}


def variants(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    yield "raw", img
    for k in (2, 3, 4):
        up = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        yield f"x{k}", up
        ug = cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        clahe = cv2.createCLAHE(3.0, (8, 8)).apply(ug)
        yield f"x{k}+clahe", cv2.cvtColor(clahe, cv2.COLOR_GRAY2BGR)
        _, otsu = cv2.threshold(ug, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        yield f"x{k}+otsu", cv2.cvtColor(otsu, cv2.COLOR_GRAY2BGR)
        yield f"x{k}+otsu_inv", cv2.cvtColor(255 - otsu, cv2.COLOR_GRAY2BGR)


def main() -> None:
    engine = RapidOCR()
    for p in sorted((ROOT / "datasets" / "keno" / "images").glob("*")):
        if p.suffix.lower() not in {".png", ".webp", ".jpg"}:
            continue
        img = cv2.imread(str(p))
        print(f"\n== {p.name} {img.shape[1]}x{img.shape[0]}  (đáp án: {TRUTH.get(p.name)})")
        for name, v in variants(img):
            res, _ = engine(v)
            texts = [t for _, t, _ in (res or [])]
            nums = [t for t in texts if re.search(r"\d{3,}", t)]
            print(f"  {name:14s} {len(texts):3d} dòng, số≥3 chữ số: {nums[:8]}")


if __name__ == "__main__":
    main()
