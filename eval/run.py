"""Eval harness v0: chạy pipeline trên datasets/ và so với ground_truth.jsonl.

    .venv/Scripts/python.exe eval/run.py [--label lol]

Chỉ chấm ảnh có `label` thuộc profile đã cài locator (hiện: lol). Ảnh khác bị bỏ qua và
được đếm riêng, để số liệu không bị phình. `status` ≠ confirmed chỉ là đáp án tham khảo.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from specsnap.pipeline.run import _supported, load_profile, run_pipeline  # noqa: E402


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("--label")
    args = ap.parse_args()
    tally: Counter[str] = Counter()
    for gt in sorted((ROOT / "datasets").glob("*/ground_truth.jsonl")):
        for line in gt.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            # ORACLE: chọn profile theo ground truth (nhãn/`profile`/thư mục) vì chưa có bước
            # nhận dạng loại màn hình — số liệu này chỉ đo locator + chuẩn hóa.
            label = row.get("profile") or row.get("label") or gt.parent.name
            profile = load_profile(label)
            if args.label and label != args.label:
                continue
            if profile is None or not _supported(profile):
                tally["skipped"] += 1
                continue
            out = run_pipeline((gt.parent / row["image"]).read_bytes(), label)
            for fld in ("in", "out"):
                truth, f = row[fld], out.fields[fld]
                got = f["value"]
                if truth is None:
                    verdict = "NO_TRUTH"
                elif got == truth:
                    verdict = "OK"
                elif (
                    isinstance(got, str)
                    and int(float(got)) == truth
                    and "rounding_unknown" in f["reasons"]
                ):
                    verdict = "OK_ROUNDING_PENDING"  # số đúng, quy tắc làm tròn chưa chốt (Q-001)
                else:
                    flagged = {
                        "field_not_found",
                        "ambiguous_row",
                        "mixed_row",
                        "structure_mismatch",
                    }
                    # SILENT = sai mà không có cờ cảnh báo: loại lỗi nguy hiểm nhất
                    verdict = "XX_FLAGGED" if flagged & set(f["reasons"]) else "XX_SILENT"
                tally[f"{row['status']}:{verdict}"] += 1
                print(f"{label:12s} {row['image']:28s} {fld:3s} truth={truth} got={got} {verdict}")
    print("\nTổng hợp:", dict(tally))


if __name__ == "__main__":
    main()
