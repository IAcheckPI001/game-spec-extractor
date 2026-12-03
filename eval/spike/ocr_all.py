"""Spike (ROADMAP 2b): chạy OCR toàn ảnh cho mọi ảnh trong datasets/ và lưu text_lines.

    .venv/Scripts/python.exe eval/spike/ocr_all.py

Chưa cắt/nắn màn hình (đó là việc của pipeline thật): spike chạy trên ảnh gốc để xem
nhận dạng loại màn hình và định vị ngược có khả thi hay không.
Kết quả: eval/reports/spike/ocr/<thư mục>__<tên ảnh>.json (bị .gitignore).
"""

import json
import time
from pathlib import Path

import cv2
from rapidocr_onnxruntime import RapidOCR

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "eval" / "reports" / "spike" / "ocr"


def load_samples() -> list[dict]:
    samples = []
    for gt in sorted((ROOT / "datasets").glob("*/ground_truth.jsonl")):
        for line in gt.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            row["dir"] = gt.parent.name
            row["path"] = str(gt.parent / row["image"])
            row["key"] = f"{gt.parent.name}__{Path(row['image']).stem}"
            samples.append(row)
    return samples


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    engine = RapidOCR()
    for s in load_samples():
        img = cv2.imread(s["path"])
        if img is None:
            print("KHÔNG ĐỌC ĐƯỢC", s["path"])
            continue
        h, w = img.shape[:2]
        t0 = time.time()
        result, _ = engine(img)
        lines = [
            {
                "text": text,
                "conf": float(conf),
                "box": [[float(x), float(y)] for x, y in box],
            }
            for box, text, conf in (result or [])
        ]
        (OUT / f"{s['key']}.json").write_text(
            json.dumps({"size": [w, h], "lines": lines}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
        print(f"{s['key']:34s} {w}x{h} {len(lines):3d} dòng  {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
