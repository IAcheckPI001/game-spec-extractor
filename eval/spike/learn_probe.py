"""Thử vòng học trên ảnh thật (OCR cache của spike): định vị ngược đáp án → suy ra rule → áp sang
ảnh khác cùng loại. Đo: bao nhiêu ảnh học được, rule học từ ảnh A có trích đúng ảnh B không.

    .venv/Scripts/python.exe eval/spike/learn_probe.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ocr_all import OUT as OCR_OUT  # noqa: E402
from ocr_all import load_samples  # noqa: E402

from specsnap.learning.derive import derive_field, spec_reproduces  # noqa: E402
from specsnap.learning.localize import localize  # noqa: E402
from specsnap.pipeline.run import extract_fields  # noqa: E402
from specsnap.pipeline.textlines import TextLine, main_cluster  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]


def lines_of(key: str) -> list[TextLine]:
    d = json.loads((OCR_OUT / f"{key}.json").read_text(encoding="utf-8"))
    raw = [TextLine(x["text"], x["conf"], tuple(map(tuple, x["box"]))) for x in d["lines"]]
    return main_cluster(raw)[0]


def main() -> None:
    learned: dict[str, dict] = {}
    rows = []
    for s in load_samples():
        truth = {"in": s.get("in"), "out": s.get("out")}
        rows.append((s, truth))
    print("== học từ từng ảnh (cần cả IN và OUT có đáp án) ==")
    for s, truth in rows:
        key = s["key"]
        if truth["in"] is None or truth["out"] is None:
            print(f"{key:34s} bỏ qua (thiếu đáp án)")
            continue
        lines = lines_of(key)
        loc = {k: localize(lines, truth[k]) for k in ("in", "out")}
        st = {k: v.status for k, v in loc.items()}
        if any(v.status != "unique" for v in loc.values()):
            print(f"{key:34s} KHÔNG HỌC được: {st}")
            continue
        specs = {k: derive_field(lines, loc[k].cell, loc[k].rounding, loc[k].unit) for k in loc}  # type: ignore[arg-type]
        if any(v is None for v in specs.values()):
            print(f"{key:34s} không suy ra được rule")
            continue
        kinds = {k: v["locator"] for k, v in specs.items()}  # type: ignore[index]
        learned[key] = specs  # type: ignore[assignment]
        print(f"{key:34s} học được {kinds}")
    print("\n== áp rule học từ ảnh A sang ảnh B cùng thư mục ==")
    ok = bad = flagged = 0
    for a, specs in learned.items():
        for s, truth in rows:
            b = s["key"]
            if b == a or b.split("__")[0] != a.split("__")[0] or truth["in"] is None:
                continue
            got = extract_fields(lines_of(b), {"fields": specs})
            good = spec_reproduces(lines_of(b), specs, truth) if truth["out"] is not None else None
            has_flag = any(
                set(f["reasons"])
                & {"field_not_found", "structure_mismatch", "ambiguous_row", "mixed_row"}
                for f in got.values()
            )
            if good:
                ok += 1
            elif has_flag or any(f["value"] is None for f in got.values()):
                flagged += 1
            else:
                bad += 1
                print(
                    f"  SAI IM LẶNG: học từ {a} → {b}: {[f['value'] for f in got.values()]} vs {truth}"
                )
    print(f"đúng={ok}  có cờ/không đọc được={flagged}  sai im lặng={bad}")


if __name__ == "__main__":
    main()
