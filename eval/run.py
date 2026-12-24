"""Eval harness: chạy pipeline trên datasets/ và so với ground_truth.jsonl.

    .venv/Scripts/python.exe eval/run.py [--with-label] [--vision] [--mask off|shadow|on]
                                        [--dir keno] [--no-select]

Mặc định là luồng CHỈ-CÓ-ẢNH (không gửi nhãn; `match` chọn profile — ADR-015), đúng như khách
gọi API. `--with-label` gửi nhãn thật của ảnh (đo kịch bản client có nhãn). `--no-select` tắt
`match` (hành vi cũ: không nhãn → bản giả). `--vision` bật Vision LLM thật nếu có
`SPECSNAP_ANTHROPIC_API_KEY` — ẢNH SẼ ĐƯỢC GỬI RA NGOÀI (ADR-013); in số ảnh đã gửi.
`status` ≠ confirmed chỉ là đáp án tham khảo.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from specsnap.core.config import Settings  # noqa: E402
from specsnap.pipeline.run import run_pipeline  # noqa: E402
from specsnap.pipeline.vision import AnthropicVisionReader, VisionReader  # noqa: E402

# Lỗi có cờ cảnh báo (người dùng sẽ thấy lý do); SILENT = sai mà không có cờ nào trong số này.
FLAGGED = {
    "field_not_found",
    "ambiguous_row",
    "mixed_row",
    "weak_row_anchor",
    "column_position",
    "title_anchor",
    "structure_mismatch",
    "vision_disagree",
    "vision_null",
    "vision_bad_format",
    "vision_unavailable",
}


def verdict_of(truth: object, f: dict[str, object]) -> str:
    got = f["value"]
    reasons = set(f["reasons"])  # type: ignore[call-overload]
    if truth is None:
        return "NO_TRUTH"
    if got is None and "pipeline_stub" in reasons:
        return "NOT_RUN"  # bản giả: pipeline thật không chạy (không phải lỗi im lặng)
    if got == truth:
        return "OK"
    if (
        isinstance(got, str)
        and "rounding_unknown" in reasons
        and isinstance(truth, int)
        and int(float(got)) == truth
    ):
        return "OK_ROUNDING_PENDING"  # số đúng, quy tắc làm tròn chưa chốt (Q-001)
    return "XX_FLAGGED" if FLAGGED & reasons else "XX_SILENT"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", help="chỉ chạy thư mục datasets/<dir>")
    ap.add_argument("--with-label", action="store_true", help="gửi nhãn thật của ảnh")
    ap.add_argument("--no-select", action="store_true", help="tắt match chọn profile")
    ap.add_argument("--vision", action="store_true", help="bật Vision LLM thật (gửi ảnh ra ngoài)")
    ap.add_argument("--mask", default="off", choices=["off", "shadow", "on"])
    args = ap.parse_args()

    vision: VisionReader | None = None
    if args.vision:
        s = Settings()
        if not s.anthropic_api_key:
            sys.exit("--vision cần SPECSNAP_ANTHROPIC_API_KEY (trong .env hoặc môi trường)")
        vision = AnthropicVisionReader(
            s.anthropic_api_key,
            s.vision_model,
            timeout_s=s.vision_timeout_s,
            effort=s.vision_effort,
        )

    tally: Counter[str] = Counter()
    match_tally: Counter[str] = Counter()
    sent = 0
    for gt in sorted((ROOT / "datasets").glob("*/ground_truth.jsonl")):
        if args.dir and gt.parent.name != args.dir:
            continue
        for line in gt.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            expected = row.get("profile") or row.get("label") or gt.parent.name
            label = (row.get("label") or None) if args.with_label else None
            if args.with_label and row.get("profile"):
                label = row["profile"]
            out = run_pipeline(
                (gt.parent / row["image"]).read_bytes(),
                label,
                vision=vision,
                sticker_mask=args.mask,
                match_select=not args.no_select,
            )
            if vision is not None and any(c["check"] == "vision_reads" for c in out.checks):
                sent += 1
            sm = next((c["detail"] for c in out.checks if c["check"] == "screen_match"), "")
            picked = sm.split()[0].removeprefix("template=") if sm else "-"
            m = (
                "MATCH_NA"
                if not sm
                else (
                    "MATCH_OK"
                    if picked == expected
                    else "MATCH_UNKNOWN"
                    if picked == "None"
                    else "MATCH_WRONG"
                )
            )
            match_tally[m] += 1
            print(f"{expected:12s} {row['image']:28s} {m} ({picked})")
            for fld in ("in", "out"):
                truth, f = row[fld], out.fields[fld]
                v = verdict_of(truth, f)
                tally[f"{row['status']}:{v}"] += 1
                print(f"   {fld:3s} truth={truth} got={f['value']} {v} {f['reasons']}")
    print("\nNhận dạng loại:", dict(match_tally))
    print("Tổng hợp trường:", dict(tally))
    if args.vision:
        print(f"Ảnh đã gửi ra ngoài cho Vision: {sent}")


if __name__ == "__main__":
    main()
