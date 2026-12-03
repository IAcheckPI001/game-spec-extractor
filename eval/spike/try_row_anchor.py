"""Thử locator row_anchor trên OCR đã cache của ảnh LoL (dùng profile lol.yaml)."""

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from ocr_all import OUT, ROOT, load_samples  # noqa: E402

from specsnap.pipeline.locators import row_anchor  # noqa: E402
from specsnap.pipeline.normalize import normalize  # noqa: E402
from specsnap.pipeline.textlines import TextLine  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
prof = yaml.safe_load((ROOT / "src/specsnap/labels/lol.yaml").read_text(encoding="utf-8"))
for s in load_samples():
    if s["dir"] != "lol":
        continue
    data = json.loads((OUT / f"{s['key']}.json").read_text(encoding="utf-8"))
    lines = [TextLine(d["text"], d["conf"], tuple(map(tuple, d["box"]))) for d in data["lines"]]
    for fld in ("in", "out"):
        spec = prof["fields"][fld]
        loc = row_anchor(lines, spec)
        n = (
            normalize(
                loc.line.text,
                raw_format=spec["raw_format"],
                unit=spec["unit"],
                rounding=spec["rounding"],
            )
            if loc.line
            else None
        )
        print(
            s["key"],
            fld,
            "truth",
            s[fld],
            "->",
            loc.line and loc.line.text,
            n and n.value,
            loc.reasons,
            n and n.reasons,
            "| row:",
            loc.row_text,
        )
