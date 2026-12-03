"""Spike (ROADMAP 2b): hai câu hỏi trên OCR thô của 12 ảnh mẫu.

(A) Nhận dạng loại màn hình: dấu vân tay = tập trigram ký tự của chữ + chữ ký cấu trúc
    (chuỗi kiểu ô theo thứ tự đọc). Leave-one-out: ảnh X so với mọi ảnh khác; có tách được
    "cùng loại" khỏi "khác loại" bằng một ngưỡng không?
(B) Định vị ngược: với số đáp án, tìm ô OCR đọc được khớp số đó (có xét cent, truncate, round)
    — duy nhất / nhiều ô / không có?

    .venv/Scripts/python.exe eval/spike/ocr_all.py   # trước
    .venv/Scripts/python.exe eval/spike/analyze.py
"""

import difflib
import itertools
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ocr_all import OUT, load_samples  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]


# ---------- chuẩn hóa số ----------
def parse_numbers(text: str) -> list[tuple[str, float]]:
    """Trích mọi số trong một dòng OCR, sửa lỗi dấu phân cách và ký tự dễ nhầm.

    Trả [(chuỗi gốc, giá trị)]. Dấu '.' có thể là dấu ',' bị nhận nhầm ('$16.960.99').
    """
    t = text.replace("S", "$") if re.fullmatch(r"S\d[\d.,]*", text.strip()) else text
    t = re.sub(r"(?<=[\d:])O(?=\s*token|\b)", "0", t)  # 'Otoken' -> '0token'
    out = []
    for m in re.finditer(r"\d[\d.,]*\d|\d", t):
        raw = m.group(0)
        digits = raw
        # dạng 1.234.567.89 / 16.960.99: nhóm cuối 2 chữ số = phần lẻ, còn lại là hàng nghìn
        parts = re.split(r"[.,]", raw)
        if len(parts) > 1:
            if len(parts[-1]) == 2 and all(len(p) == 3 for p in parts[1:-1]):
                digits = "".join(parts[:-1]) + "." + parts[-1]
            elif all(len(p) == 3 for p in parts[1:]):
                digits = "".join(parts)  # 13,160 / 2.250 -> hàng nghìn
            else:
                digits = raw.replace(",", "")
        try:
            out.append((raw, float(digits)))
        except ValueError:
            pass
    return out


def match_kinds(cell_value: float, truth: int) -> list[str]:
    """Giá trị ô khớp đáp án theo cách nào? (dollar nguyên, truncate, round, cent→dollar)."""
    kinds = []
    if cell_value == truth:
        kinds.append("exact")
    if int(cell_value) == truth and cell_value != truth:
        kinds.append("truncate")
    if int(cell_value + 0.5) == truth and int(cell_value) != truth:
        kinds.append("round")
    if int(cell_value / 100) == truth and cell_value / 100 != truth:
        kinds.append("cent→trunc")
    return kinds


# ---------- (B) định vị ngược ----------
def reverse_localize(lines: list[dict], truth: int) -> list[dict]:
    hits = []
    for idx, ln in enumerate(sorted(lines, key=lambda r: (r["box"][0][1], r["box"][0][0]))):
        for raw, val in parse_numbers(ln["text"]):
            kinds = match_kinds(val, truth)
            if kinds:
                hits.append(
                    {
                        "line": idx,
                        "text": ln["text"],
                        "raw": raw,
                        "kinds": kinds,
                        "y": round(ln["box"][0][1]),
                    }
                )
    return hits


# ---------- (A) dấu vân tay ----------
def kind_of(text: str) -> str:
    t = text.strip()
    if re.search(r"\d+(\.\d+)?%", t):
        return "P"
    if re.search(r"[$S]\s?\d", t):
        return "M"
    if re.fullmatch(r"[\d.,\- ]+|N/A", t):
        return "N"
    if re.search(r"\d", t) and re.search(r"[A-Za-z]", t):
        return "X"  # chữ lẫn số (nhãn + giá trị trong một dòng)
    return "T"


def fingerprint(lines: list[dict]) -> dict:
    ordered = sorted(lines, key=lambda r: (r["box"][0][1], r["box"][0][0]))
    text = " ".join(re.sub(r"[^A-Z]", "", ln["text"].upper()) for ln in ordered)
    text = re.sub(r"\s+", " ", text)
    joined = text.replace(" ", "")
    tri = Counter(joined[i : i + 3] for i in range(len(joined) - 2))
    return {"tri": tri, "struct": "".join(kind_of(ln["text"]) for ln in ordered)}


def similarity(a: dict, b: dict) -> tuple[float, float, float]:
    """(tổng, text Jaccard-trigram, cấu trúc)."""
    ta, tb = a["tri"], b["tri"]
    inter = sum((ta & tb).values())
    union = sum((ta | tb).values())
    text_sim = inter / union if union else 0.0
    # cấu trúc: chỉ xét các ô số/tiền/% (bỏ T) để chống nhiễu do chữ đọc sót
    sa = a["struct"].replace("T", "")
    sb = b["struct"].replace("T", "")
    struct_sim = difflib.SequenceMatcher(None, sa, sb).ratio() if sa and sb else 0.0
    return 0.6 * text_sim + 0.4 * struct_sim, text_sim, struct_sim


def main() -> None:
    samples = load_samples()
    for s in samples:
        data = json.loads((OUT / f"{s['key']}.json").read_text(encoding="utf-8"))
        s["lines"] = data["lines"]
        s["fp"] = fingerprint(s["lines"])
        s["type"] = s.get("screen_type") or s["dir"]

    print("=" * 78)
    print("(B) ĐỊNH VỊ NGƯỢC — số đáp án có tìm được đúng một ô OCR không?")
    print("=" * 78)
    tally = Counter()
    for s in samples:
        for fld in ("in", "out"):
            truth = s[fld]
            if truth is None:
                continue
            hits = reverse_localize(s["lines"], truth)
            if not hits:
                verdict = "KHÔNG THẤY"
            elif len(hits) == 1:
                verdict = "DUY NHẤT"
            else:
                verdict = f"{len(hits)} Ô"
            tally[(s["status"], verdict.split()[0] if "Ô" not in verdict else "NHIỀU")] += 1
            detail = "; ".join(f"{h['text']!r}[{','.join(h['kinds'])}]@y{h['y']}" for h in hits)
            print(f"{s['key']:32s} {s['status']:9s} {fld:3s}={truth:<6} {verdict:11s} {detail}")
    print("\nTổng hợp (status, kết quả):", dict(tally))

    print()
    print("=" * 78)
    print("(A) NHẬN DẠNG LOẠI — similarity giữa các cặp ảnh (tổng | text | cấu trúc)")
    print("=" * 78)
    same, diff = [], []
    for a, b in itertools.combinations(samples, 2):
        tot, tx, st = similarity(a["fp"], b["fp"])
        (same if a["type"] == b["type"] else diff).append((tot, a["key"], b["key"], tx, st))
    for tot, ka, kb, tx, st in sorted(same, reverse=True):
        print(f"CÙNG LOẠI  {tot:.2f} (text {tx:.2f}, cấu trúc {st:.2f})  {ka}  <->  {kb}")
    print(
        f"\n  cùng loại: min={min(x[0] for x in same):.2f}  khác loại: max={max(x[0] for x in diff):.2f}"
    )
    print("\n  10 cặp KHÁC loại giống nhau nhất:")
    for tot, ka, kb, tx, st in sorted(diff, reverse=True)[:10]:
        print(f"    {tot:.2f} (text {tx:.2f}, cấu trúc {st:.2f})  {ka}  <->  {kb}")

    print("\n  Leave-one-out (ảnh X → loại của ảnh giống nhất còn lại):")
    ok = total = 0
    for s in samples:
        others = [o for o in samples if o is not s]
        best = max(others, key=lambda o: similarity(s["fp"], o["fp"])[0])
        sim = similarity(s["fp"], best["fp"])[0]
        has_peer = any(o["type"] == s["type"] for o in others)
        correct = best["type"] == s["type"] if has_peer else None
        if has_peer:
            total += 1
            ok += bool(correct)
        mark = (
            "—(loại chỉ có 1 ảnh: nên là 'lạ')" if not has_peer else ("ĐÚNG" if correct else "SAI")
        )
        print(f"    {s['key']:32s} -> {best['type']:11s} sim={sim:.2f} {mark}")
    print(f"\n  Đúng {ok}/{total} ảnh có ảnh cùng loại để so.")


if __name__ == "__main__":
    main()
