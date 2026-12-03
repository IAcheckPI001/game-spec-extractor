"""Leave-one-out cho fingerprint+match trên OCR cache. Loại = profile (red_labeled ≠ red_numeric).

.venv/Scripts/python.exe eval/spike/loo_match.py
"""

import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ocr_all import OUT, load_samples  # noqa: E402

from specsnap.pipeline.fingerprint import compute  # noqa: E402
from specsnap.pipeline.match import match, signals  # noqa: E402
from specsnap.pipeline.textlines import TextLine, main_cluster  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]

samples = load_samples()
for s in samples:
    d = json.loads((OUT / f"{s['key']}.json").read_text(encoding="utf-8"))
    lines = [TextLine(x["text"], x["conf"], tuple(map(tuple, x["box"]))) for x in d["lines"]]
    s["fp"] = compute(main_cluster(lines)[0])
    s["type"] = s.get("profile") or s.get("label") or s["dir"]

same, diff = [], []
for a, b in itertools.combinations(samples, 2):
    sc = signals(a["fp"], b["fp"]).score()
    (same if a["type"] == b["type"] else diff).append((sc, a["key"], b["key"]))
print(f"cùng loại: min={min(x[0] for x in same):.2f}  khác loại: max={max(x[0] for x in diff):.2f}")
for sc, ka, kb in sorted(same):
    print(f"  cùng  {sc:.2f} {ka} <-> {kb}")
for sc, ka, kb in sorted(diff, reverse=True)[:6]:
    print(f"  khác  {sc:.2f} {ka} <-> {kb}")

print("\nLeave-one-out theo ngưỡng (đúng / nhầm / lạ; 'lạ' đúng khi loại không có ảnh khác):")
for accept in (0.5, 0.6, 0.7, 0.8):
    ok = wrong = unk = unk_good = 0
    for s in samples:
        rest = [o for o in samples if o is not s]
        tpl: dict[str, list] = {}
        for o in rest:
            tpl.setdefault(o["type"], []).append(o["fp"])
        r = match(s["fp"], tpl, accept=accept)
        has_peer = s["type"] in tpl
        if r.template is None:
            unk += 1
            unk_good += not has_peer
        elif r.template == s["type"]:
            ok += 1
        else:
            wrong += 1
    print(f"  accept={accept}: đúng={ok} NHẦM={wrong} lạ={unk} (trong đó lạ hợp lý={unk_good})")

print("\nChi tiết accept=0.6:")
for s in samples:
    tpl: dict[str, list] = {}
    for o in samples:
        if o is not s:
            tpl.setdefault(o["type"], []).append(o["fp"])
    r = match(s["fp"], tpl, accept=0.6)
    print(
        f"  {s['key']:32s} type={s['type']:12s} -> {r.template} ({r.reason}) {r.score:.2f} vs {r.runner_up} {r.runner_up_score:.2f}"
    )
