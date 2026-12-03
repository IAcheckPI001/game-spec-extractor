"""Spike: dò tem định danh (QR + số máy) để tô đen — 4 bộ dò, đo số tem dò được và lấn vào đáp án.

    .venv/Scripts/python.exe eval/spike/sticker_spike.py
Ảnh trực quan: eval/reports/spike/sticker/<key>__<detector>.jpg (chỉ vẽ khi có dò được).
"""

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import zxingcpp

sys.path.insert(0, str(Path(__file__).parent))
from ocr_all import OUT as OCR_OUT  # noqa: E402
from ocr_all import ROOT, load_samples  # noqa: E402

from specsnap.pipeline.run import _supported, extract_fields, load_profile  # noqa: E402
from specsnap.pipeline.textlines import TextLine  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
VIS = ROOT / "eval" / "reports" / "spike" / "sticker"
VIS.mkdir(parents=True, exist_ok=True)


def box_of(pts) -> tuple[int, int, int, int]:
    p = np.array(pts, np.float32).reshape(-1, 2)
    return int(p[:, 0].min()), int(p[:, 1].min()), int(p[:, 0].max()), int(p[:, 1].max())


def d_opencv(img):
    det = cv2.QRCodeDetector()
    for s in (1, 2, 3):
        im = img if s == 1 else cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
        ok, pts = det.detect(im)
        if ok and pts is not None:
            return [box_of(pts / s)]
    return []


def d_opencv_multi(img):
    det = cv2.QRCodeDetector()
    out = []
    for s in (1, 2):
        im = img if s == 1 else cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
        try:
            ok, pts = det.detectMulti(im)
        except cv2.error:
            continue
        if ok and pts is not None:
            out += [box_of(p / s) for p in pts]
        if out:
            break
    return out


def d_zxing(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    for s in (1, 2, 3):
        im = g if s == 1 else cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
        for variant in (im, cv2.createCLAHE(3.0, (8, 8)).apply(im)):
            res = zxingcpp.read_barcodes(
                variant, formats=zxingcpp.BarcodeFormat.QRCode, try_rotate=True, try_downscale=True
            )
            if res:
                return [
                    box_of(
                        [
                            (p.x / s, p.y / s)
                            for p in (
                                r.position.top_left,
                                r.position.top_right,
                                r.position.bottom_right,
                                r.position.bottom_left,
                            )
                        ]
                    )
                    for r in res
                ]
    return []


def d_white_sticker(img):
    """Tem trắng: vùng gần trắng, hình chữ nhật, có kết cấu tương phản cao bên trong (mã QR/chữ)."""
    h, w = img.shape[:2]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    white = ((hsv[:, :, 2] > 170) & (hsv[:, :, 1] < 60)).astype(np.uint8) * 255
    white = cv2.morphologyEx(
        white, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    )
    cnts, _ = cv2.findContours(white, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    out = []
    for c in cnts:
        x, y, bw, bh = cv2.boundingRect(c)
        area = bw * bh
        if not (0.004 * w * h <= area <= 0.08 * w * h):
            continue
        if not (0.5 <= bw / bh <= 3.0):
            continue
        if cv2.contourArea(c) / area < 0.7:
            continue
        roi = gray[y : y + bh, x : x + bw]
        if roi.std() < 45:  # tem có QR/chữ đen → độ lệch chuẩn cao; mảng trắng trơn thì thấp
            continue
        out.append((x, y, x + bw, y + bh))
    return out


DETECTORS = {
    "opencv": d_opencv,
    "opencv_multi": d_opencv_multi,
    "zxing": d_zxing,
    "white_sticker": d_white_sticker,
}


def answer_boxes(key: str, label: str) -> list[tuple[int, int, int, int]]:
    """Khung ô giá trị đáp án (từ locator, theo profile oracle) + mọi dòng OCR có chữ số."""
    d = json.loads((OCR_OUT / f"{key}.json").read_text(encoding="utf-8"))
    lines = [TextLine(x["text"], x["conf"], tuple(map(tuple, x["box"]))) for x in d["lines"]]
    boxes: list[tuple[int, int, int, int]] = []
    prof = load_profile(label)
    if prof and _supported(prof):
        for f in extract_fields(lines, prof).values():
            if f["bbox"]:
                boxes.append(tuple(int(v) for v in f["bbox"]))  # type: ignore[arg-type]
    return boxes


def overlap(a, b) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def main() -> None:
    samples = load_samples()
    totals = {k: {"found": 0, "hit_answer": 0} for k in DETECTORS}
    print(f"{'ảnh':32s} " + " ".join(f"{k:>13s}" for k in DETECTORS))
    for s in samples:
        img = cv2.imread(s["path"])
        label = s.get("profile") or s.get("label") or s["dir"]
        ans = answer_boxes(s["key"], label)
        cells = []
        for name, fn in DETECTORS.items():
            boxes = fn(img)
            hit = sum(1 for b in boxes for a in ans if overlap(b, a))
            totals[name]["found"] += bool(boxes)
            totals[name]["hit_answer"] += hit
            cells.append(f"{len(boxes)}{'!' * hit:<3s}".rjust(13))
            if boxes:
                vis = img.copy()
                for b in boxes:
                    cv2.rectangle(vis, (b[0], b[1]), (b[2], b[3]), (0, 255, 0), 2)
                for a in ans:
                    cv2.rectangle(vis, (a[0], a[1]), (a[2], a[3]), (0, 0, 255), 1)
                cv2.imwrite(str(VIS / f"{s['key']}__{name}.jpg"), vis)
        print(f"{s['key']:32s} " + " ".join(cells))
    print("\n(số = tem dò được; '!' = lấn vào khung ô đáp án)\n")
    for k, v in totals.items():
        print(f"{k:14s} ảnh có dò được: {v['found']}/{len(samples)}  lấn đáp án: {v['hit_answer']}")


if __name__ == "__main__":
    main()
