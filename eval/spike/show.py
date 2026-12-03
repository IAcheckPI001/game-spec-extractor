"""In text_lines đã OCR của một hoặc mọi ảnh (đọc cache từ ocr_all.py)."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "eval" / "reports" / "spike" / "ocr"

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
wanted = sys.argv[1:]
for f in sorted(OUT.glob("*.json")):
    if wanted and not any(w in f.stem for w in wanted):
        continue
    data = json.loads(f.read_text(encoding="utf-8"))
    print(f"\n== {f.stem} {data['size']}")
    for ln in sorted(data["lines"], key=lambda r: (r["box"][0][1], r["box"][0][0])):
        x, y = ln["box"][0]
        print(f"  y={y:5.0f} x={x:5.0f} c={ln['conf']:.2f} {ln['text']!r}")
