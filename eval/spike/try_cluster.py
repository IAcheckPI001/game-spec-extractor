"""Kiểm tra main_cluster trên OCR cache: bỏ dòng nào? có mất ô đáp án không?"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ocr_all import OUT, load_samples  # noqa: E402

from specsnap.pipeline.textlines import TextLine, main_cluster  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
for s in load_samples():
    d = json.loads((OUT / f"{s['key']}.json").read_text(encoding="utf-8"))
    lines = [TextLine(x["text"], x["conf"], tuple(map(tuple, x["box"]))) for x in d["lines"]]
    keep, drop = main_cluster(lines)
    print(f"{s['key']:32s} giữ {len(keep):2d} bỏ {len(drop):2d}: {[t.text for t in drop]}")
