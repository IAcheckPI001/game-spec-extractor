"""Phân tích spike đặc trưng nhận dạng màn hình bằng Vision (2026-12-07).

Dùng: python eval/spike/vision_identity_analyze.py <thư mục spike>
Thư mục spike cần: vfeat/<job_id>.json (từ vision_identity_fetch.py), vcache/ và
results/first__<thư mục game>__<tệp>.json (ánh xạ job → thư mục game của đợt upload thật).
DB: data/eval-20261207/specsnap.db. Ghi báo cáo vào <thư mục spike>/vfeat_report.txt.
"""

import collections
import json
import re
import sqlite3
import sys
from pathlib import Path

from specsnap.pipeline.fingerprint import compute
from specsnap.pipeline.learned import lines_from_json
from specsnap.pipeline.match import signals

S = Path(sys.argv[1])
con = sqlite3.connect("data/eval-20261207/specsnap.db")
folder: dict[str, str] = {}
for f in (S / "results").glob("first__*.json"):
    d = json.loads(f.read_text("utf-8"))
    folder[d.get("id") or d.get("job_id")] = f.stem.split("__")[1]

feat = {p.stem: json.loads(p.read_text("utf-8")) for p in (S / "vfeat").glob("*.json")}
meta = {}
for jid, created, sha, lines, src, md in con.execute(
    "select j.id, j.created_at, j.image_sha256, r.text_lines, r.profile_source, j.metadata "
    "from extraction_jobs j join extraction_results r on r.job_id=j.id"
):
    if jid in feat:
        fn = json.loads(md or "{}").get("filename")
        meta[jid] = {
            "t": created,
            "sha": sha,
            "lines": lines_from_json(json.loads(lines or "[]")),
            "src": src,
            "fn": fn,
        }
ids = sorted(feat, key=lambda i: meta[i]["t"])
fps = {i: compute(meta[i]["lines"]) for i in ids}
out: list[str] = []
P = out.append


def toks(s: object) -> set[str]:
    if isinstance(s, list):
        s = " ".join(str(x) for x in s)
    return set(re.findall(r"[a-z0-9]+", str(s or "").lower())) - {"null", "none"}


def jac(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def vsim(a: dict, b: dict) -> float:
    title = jac(
        toks([a.get("screen_title"), a.get("menu_path")]),
        toks([b.get("screen_title"), b.get("menu_path")]),
    )
    rows = jac(toks(a.get("row_labels")), toks(b.get("row_labels")))
    cols = jac(toks(a.get("column_headers")), toks(b.get("column_headers")))
    layout = 1.0 if a.get("layout") == b.get("layout") else 0.0
    colors = jac(toks(a.get("dominant_colors")), toks(b.get("dominant_colors")))
    va = toks(a.get("vendor") or a.get("vendor_style_guess"))
    vb = toks(b.get("vendor") or b.get("vendor_style_guess"))
    vendor = jac(va, vb)
    game = jac(toks(a.get("game_name")), toks(b.get("game_name")))
    return (
        0.25 * title
        + 0.3 * rows
        + 0.1 * cols
        + 0.1 * layout
        + 0.1 * colors
        + 0.1 * vendor
        + 0.05 * game
    )


def osim(a: str, b: str) -> float:
    return signals(fps[a], fps[b]).score()


# ---------- A: Vision tự nhận diện ----------
usage = [feat[i].get("_usage", {}) for i in ids]
P(f"ảnh: {len(ids)}; có nhãn thư mục: {sum(i in folder for i in ids)}")
P(
    f"token TB: in {sum(u.get('in', 0) for u in usage) / len(usage):.0f}, out {sum(u.get('out', 0) for u in usage) / len(usage):.0f}"
)
P("\n== A. Theo thư mục game (38 ảnh mới) ==")
by = collections.defaultdict(list)
for i in ids:
    if i in folder:
        by[folder[i]].append(i)
for g, js in sorted(by.items()):
    P(f"-- {g} ({len(js)})")
    for i in js:
        f = feat[i]
        P(
            f"   {meta[i]['fn']}: game={f.get('game_name')!r}({f.get('game_name_evidence')}) "
            f"vendor={f.get('vendor')!r} style={f.get('vendor_style_guess')!r}/{f.get('vendor_style_confidence')} "
            f"layout={f.get('layout')} title={f.get('screen_title')!r} menu={f.get('menu_path')!r} "
            f"overlay={f.get('overlay_on_game_art')} colors={f.get('dominant_colors')}"
        )

P("\n== A2. Tổng hợp tên game / hãng (88 ảnh) ==")
P("game_name_evidence: " + str(collections.Counter(feat[i].get("game_name_evidence") for i in ids)))
P(
    "game_name có giá trị: "
    + str(collections.Counter(str(feat[i].get("game_name")) for i in ids).most_common(15))
)
P(
    "vendor (trên màn hình): "
    + str(collections.Counter(str(feat[i].get("vendor")) for i in ids).most_common(10))
)
P(
    "vendor_style_guess: "
    + str(
        collections.Counter(
            f"{feat[i].get('vendor_style_guess')}/{feat[i].get('vendor_style_confidence')}"
            for i in ids
        ).most_common(12)
    )
)
P("layout: " + str(collections.Counter(feat[i].get("layout") for i in ids)))

# ---------- B: leave-one-out kNN trên 38 ảnh có nhãn ----------
lab = [i for i in ids if i in folder]


def knn(pool_fn, simf) -> tuple[int, int, list[str]]:
    ok = n = 0
    miss: list[str] = []
    for i in lab:
        pool = [j for j in pool_fn(i) if j != i and meta[j]["sha"] != meta[i]["sha"]]
        if not pool:
            continue
        best = max(pool, key=lambda j: simf(i, j))
        n += 1
        if folder[best] == folder[i]:
            ok += 1
        else:
            miss.append(
                f"{meta[i]['fn']}[{folder[i]}]→{meta[best]['fn']}[{folder[best]}] {simf(i, best):.2f}"
            )
    return ok, n, miss


sims = {
    "OCR fingerprint (matcher hiện tại)": lambda a, b: osim(a, b),
    "Vision đặc trưng": lambda a, b: vsim(feat[a], feat[b]),
    "OCR + Vision (TB)": lambda a, b: 0.5 * osim(a, b) + 0.5 * vsim(feat[a], feat[b]),
}
P(
    "\n== B. Leave-one-out: ảnh gần nhất cùng thư mục game? (pool = 37 ảnh có nhãn còn lại, bỏ ảnh trùng SHA) =="
)
for name, f in sims.items():
    ok, n, miss = knn(lambda i: lab, f)
    P(f"{name}: {ok}/{n}")
    for m in miss:
        P(f"     sai: {m}")

P("\n== C. Theo thứ tự upload: chỉ dùng ảnh có nhãn đã upload TRƯỚC ==")
order = {i: k for k, i in enumerate(ids)}
for name, f in sims.items():
    ok, n, miss = knn(lambda i: [j for j in lab if order[j] < order[i]], f)
    P(f"{name}: {ok}/{n}")
    for m in miss:
        P(f"     sai: {m}")

# ---------- D: 18 ảnh rơi về Vision trong đợt chạy thật ----------
P(
    "\n== D. Ảnh mới rơi về Vision tổng quát (source=generic) — ảnh gần nhất đã upload trước (mọi ảnh, kể cả 50 ảnh cũ) =="
)
gen = [i for i in lab if meta[i]["src"] == "generic"]
for i in gen:
    pool = [j for j in ids if order[j] < order[i] and meta[j]["sha"] != meta[i]["sha"]]
    bo = max(pool, key=lambda j: osim(i, j))
    bv = max(pool, key=lambda j: vsim(feat[i], feat[j]))

    def lbl(j: str) -> str:
        return folder.get(j) or (meta[j]["src"] or "")[:30]

    P(
        f"{meta[i]['fn']}[{folder[i]}]: OCR→{meta[bo]['fn']}[{lbl(bo)}] {osim(i, bo):.2f} | "
        f"Vision→{meta[bv]['fn']}[{lbl(bv)}] {vsim(feat[i], feat[bv]):.2f}"
    )

(S / "vfeat_report.txt").write_text("\n".join(out), "utf-8")
print("ok", len(out))
