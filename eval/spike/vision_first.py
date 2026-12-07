"""Spike: Vision LLM đọc trước, OCR kiểm chứng, template nhớ theo nghĩa (tên dòng).

Hai bước:
  1. ``--fetch``: gọi Vision một lần / ảnh, lưu JSON vào ``datasets/spike/vision_first/``
     (cần API key trong cấu hình dịch vụ; ảnh gửi ra ngoài theo ADR-013).
  2. Phân tích (mặc định, không gọi mạng): đọc cache + ``datasets/replay/*.jsonl`` (text_lines OCR
     đã lưu + đáp án), phát lại theo thứ tự upload với bộ nhớ template theo nghĩa.

Đo:
  - Vision đọc được đáp án (có dòng nào ra đúng đáp án với một cách đơn vị/làm tròn);
  - OCR xác nhận chuỗi số Vision đọc (cùng chuỗi chữ số có trong một token OCR);
  - Vision đoán thẳng IN/OUT (zero-shot);
  - phát lại tuần tự: template = tập tên dòng; học (tên dòng, cột) + đơn vị/làm tròn từ đáp án,
    thu hẹp qua nhiều mẫu; "đủ điều kiện tự duyệt" = template đã có ≥ N mẫu, chọn được đúng một
    dòng, ra đúng một giá trị, OCR xác nhận cả hai số. Đo precision / coverage của nhóm đó.

Chạy:
  python eval/spike/vision_first.py --fetch [--limit 3] [--workers 4]
  python eval/spike/vision_first.py [--min-samples 1] [-v]
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
REPLAY = ROOT / "datasets" / "replay" / "2026-12-04-test-ui.jsonl"
CACHE = ROOT / "datasets" / "spike" / "vision_first"
OBJECTS = ROOT / "data" / "objects"

SYSTEM = (
    "You transcribe numbers from photos of gaming-machine service/accounting screens. "
    "Answer ONLY with one JSON object. Copy every number exactly as shown, digit by digit, "
    "keeping separators and decimal parts. Never compute, infer or correct values. "
    'If a number is not clearly legible, give your best reading and set "legible": false.'
)

PROMPT = """Transcribe the machine's screen (ignore stickers, QR codes, labels on the cabinet,
anything outside the display).

Return JSON:
{
  "screen_title": "title/header text of the screen as shown, or null",
  "rows": [
    {"label": "row label text exactly as shown (e.g. 'TOTAL IN')",
     "column": "column header this number sits under, or null",
     "raw": "the number exactly as shown (e.g. '4,684.10')",
     "legible": true}
  ],
  "in_guess": "raw text of the value you believe is the machine's total IN (money/credits in), or null",
  "out_guess": "raw text of the value you believe is the machine's total OUT (money/credits out), or null"
}
List every numeric value on the screen as its own row (one entry per number, in reading order)."""


# ---------- fetch ----------
def _image_path(job_id: str) -> Path | None:
    hits = list(OBJECTS.glob(f"orgs/*/extractions/{job_id}/original.*"))
    return hits[0] if hits else None


def fetch(records: list[dict[str, Any]], limit: int | None, workers: int, force: bool) -> None:
    import anthropic

    from specsnap.core.config import Settings
    from specsnap.pipeline.vision import parse_json_object, prepare_image

    s = Settings()
    if not s.anthropic_api_key:
        sys.exit("Thiếu API key Vision trong cấu hình dịch vụ.")
    client = anthropic.Anthropic(api_key=s.anthropic_api_key, timeout=90, max_retries=2)
    CACHE.mkdir(parents=True, exist_ok=True)
    todo = [r for r in records if force or not (CACHE / f"{r['job_id']}.json").exists()]
    if limit:
        todo = todo[:limit]
    print(f"Gọi Vision cho {len(todo)} ảnh (model {s.vision_model})")

    def one(r: dict[str, Any]) -> str:
        p = _image_path(r["job_id"])
        if p is None:
            return f"{r['job_id']}: không thấy ảnh"
        data, media = prepare_image(p.read_bytes())
        content = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": media,
                    "data": base64.b64encode(data).decode(),
                },
            },
            {"type": "text", "text": PROMPT},
        ]
        try:
            resp = client.messages.create(
                model=s.vision_model,
                max_tokens=4000,
                system=SYSTEM,
                messages=[{"role": "user", "content": content}],  # type: ignore[typeddict-item]
            )
            text = "".join(getattr(b, "text", "") for b in resp.content)
            obj = parse_json_object(text)
        except Exception as e:  # noqa: BLE001 — spike: ghi lỗi rồi chạy tiếp
            return f"{r['job_id']}: lỗi {type(e).__name__}: {e}"
        obj["_usage"] = {"in": resp.usage.input_tokens, "out": resp.usage.output_tokens}
        (CACHE / f"{r['job_id']}.json").write_text(
            json.dumps(obj, ensure_ascii=False, indent=1), "utf-8"
        )
        return f"{r['job_id']}: {len(obj.get('rows') or [])} dòng"

    with ThreadPoolExecutor(workers) as ex:
        for msg in ex.map(one, todo):
            print(msg)


# ---------- chuẩn hóa ----------
COMBOS = [(u, rd) for u in ("dollar", "cent") for rd in ("keep", "truncate", "round_half_up")]


def parse_raw(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    s = str(raw).strip().replace("$", "").replace(" ", "")
    if not re.fullmatch(r"-?[\d,\.]+", s) or not re.search(r"\d", s):
        return None
    # "1.234.567" / "1,234,567" → bỏ dấu nhóm; dấu cuối cùng là thập phân nếu sau nó có 1–2 chữ số
    m = re.fullmatch(r"(-?[\d,\.]*?)[\.,](\d{1,2})", s)
    if m and s.count(".") + s.count(",") >= 1:
        intpart = re.sub(r"[,\.]", "", m.group(1)) or "0"
        s = f"{intpart}.{m.group(2)}"
    else:
        s = re.sub(r"[,\.]", "", s)
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def apply(raw: str | None, unit: str, rounding: str) -> Decimal | None:
    d = parse_raw(raw)
    if d is None:
        return None
    if unit == "cent":
        if re.search(r"[\.,]\d{1,2}$", str(raw).strip()):
            return None  # đã có phần thập phân thì không phải cent
        d = d / 100
    if rounding == "truncate":
        d = d.quantize(Decimal(1), rounding=ROUND_DOWN)
    elif rounding == "round_half_up":
        d = d.quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return d


def combos_for(raw: str | None, truth: Decimal) -> set[tuple[str, str]]:
    return {c for c in COMBOS if (v := apply(raw, *c)) is not None and v == truth}


def digits(s: str | None) -> str:
    return re.sub(r"\D", "", s or "")


def ocr_has(raw: str | None, lines: list[dict[str, Any]]) -> bool:
    want = digits(raw)
    if not want:
        return False
    for ln in lines:
        for tok in re.findall(r"[\d][\d,\.]*", ln.get("text", "")):
            if digits(tok) == want:
                return True
    return False


def norm_label(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def row_key(row: dict[str, Any]) -> tuple[str, str]:
    """(tên dòng, cột#thứ tự): thứ tự xuất hiện tách các dòng trùng tên (vd hai dòng 'Credit')."""
    return (norm_label(row.get("label")), f"{norm_label(row.get('column'))}#{row.get('_nth', 0)}")


def with_nth(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: dict[tuple[str, str], int] = {}
    out = []
    for r in rows:
        k = (norm_label(r.get("label")), norm_label(r.get("column")))
        out.append({**r, "_nth": seen.get(k, 0)})
        seen[k] = seen.get(k, 0) + 1
    return out


def key_sim(a: tuple[str, str], b: tuple[str, str]) -> float:
    (ca, na), (cb, nb) = a[1].rsplit("#", 1), b[1].rsplit("#", 1)
    if na != nb:
        return 0.0
    return min(SequenceMatcher(None, a[0], b[0]).ratio(), SequenceMatcher(None, ca, cb).ratio())


def label_set(rows: list[dict[str, Any]]) -> set[str]:
    return {norm_label(r.get("label")) for r in rows if norm_label(r.get("label"))}


def jaccard(a: set[str], b: set[str]) -> float:
    """Jaccard mềm: một tên dòng khớp nếu giống ≥ 0.8 một tên bên kia (Vision chép lệch vài ký tự)."""
    if not a or not b:
        return 0.0

    def hits(x: set[str], y: set[str]) -> int:
        return sum(
            1 for u in x if any(u == v or SequenceMatcher(None, u, v).ratio() >= 0.8 for v in y)
        )

    m = (hits(a, b) + hits(b, a)) / 2
    return m / (len(a) + len(b) - m)


# ---------- phát lại ----------
@dataclass
class FieldMem:
    keys: set[tuple[str, str]] = field(default_factory=set)
    combos: set[tuple[str, str]] = field(default_factory=set)


@dataclass
class Template:
    id: int
    label_sets: list[set[str]]
    fields: dict[str, FieldMem]
    samples: int = 0


def sim_to(t: Template, ls: set[str]) -> float:
    return max((jaccard(ls, x) for x in t.label_sets), default=0.0)


def predict(
    t: Template, rows: list[dict[str, Any]], f: str
) -> tuple[str | None, Decimal | None, str]:
    mem = t.fields[f]
    if not mem.keys:
        return None, None, "no_rule"
    hits = [r for r in rows if any(key_sim(row_key(r), k) >= 0.85 for k in mem.keys)]
    raws = {r.get("raw") for r in hits}
    if not hits:
        return None, None, "row_missing"
    if len({digits(x) for x in raws}) > 1:
        return None, None, "row_ambiguous"
    raw = hits[0].get("raw")
    vals = {apply(raw, *c) for c in mem.combos} - {None}
    if len(vals) != 1:
        return raw, None, "unit_unresolved"
    return raw, vals.pop(), "ok"


def learn(t: Template, rows: list[dict[str, Any]], truth: dict[str, Decimal]) -> str:
    """Thu hẹp (tên dòng, cột) + đơn vị/làm tròn bằng đáp án. Trả 'ok'/'unreadable'/'conflict'."""
    status = "ok"
    for f in ("in", "out"):
        cand: dict[tuple[str, str], set[tuple[str, str]]] = {}
        for r in rows:
            c = combos_for(r.get("raw"), truth[f])
            if c:
                cand.setdefault(row_key(r), set()).update(c)
        if not cand:
            status = "unreadable"
            continue
        mem = t.fields[f]
        if not mem.keys:
            mem.keys = set(cand)
            mem.combos = set().union(*cand.values())
            continue
        keys = {k for k in mem.keys if any(key_sim(k, c) >= 0.85 for c in cand)}
        combos = mem.combos & set().union(*cand.values())
        if keys and combos:
            mem.keys, mem.combos = keys, combos
        else:
            status = "conflict"
    return status


PER: list[dict[str, Any]] = []


def analyze(
    records: list[dict[str, Any]], min_samples: int, match_min: float, verbose: bool
) -> None:
    n = read_ok = 0
    ocr_ok = {"in": 0, "out": 0}
    ocr_ok_truth = {"in": 0, "out": 0}
    read_f = {"in": 0, "out": 0}
    zs_val = zs_dig = 0
    templates: list[Template] = []
    elig = elig_ok = pred_both = 0
    reasons: dict[str, int] = {}
    learn_st: dict[str, int] = {}
    missing = 0
    tokens_in = tokens_out = 0
    groups: list[list[int]] = []
    for i, r in enumerate(records):
        p = CACHE / f"{r['job_id']}.json"
        if not p.exists():
            missing += 1
            continue
        v = json.loads(p.read_text("utf-8"))
        tokens_in += v.get("_usage", {}).get("in", 0)
        tokens_out += v.get("_usage", {}).get("out", 0)
        rows = with_nth([x for x in (v.get("rows") or []) if isinstance(x, dict)])
        truth = {f: Decimal(str(r["truth"][f])) for f in ("in", "out")}
        lines = r["text_lines"]
        n += 1
        # đọc
        both = True
        for f in ("in", "out"):
            ok_rows = [x for x in rows if combos_for(x.get("raw"), truth[f])]
            if ok_rows:
                read_f[f] += 1
                if any(ocr_has(x.get("raw"), lines) for x in ok_rows):
                    ocr_ok_truth[f] += 1
            else:
                both = False
        read_ok += both
        # zero-shot
        zg = {f: v.get(f"{f}_guess") for f in ("in", "out")}
        zs_val += all(apply(zg[f], "dollar", "keep") == truth[f] for f in ("in", "out"))
        zs_dig += all(combos_for(zg[f], truth[f]) for f in ("in", "out"))
        # phát lại tuần tự
        ls = label_set(rows)
        best = max(templates, key=lambda t: sim_to(t, ls), default=None)
        t = best if best and sim_to(best, ls) >= match_min else None
        status = "new"
        correct = False
        preds = {}
        if t is not None:
            preds = {f: predict(t, rows, f) for f in ("in", "out")}
            correct = all(preds[f][1] == truth[f] for f in ("in", "out"))
            pred_both += correct
            corro = all(ocr_has(preds[f][0], lines) for f in ("in", "out"))
            for f in ("in", "out"):
                ocr_ok[f] += ocr_has(preds[f][0], lines)
            ok_all = all(preds[f][2] == "ok" for f in ("in", "out"))
            if t.samples >= min_samples and ok_all and corro:
                elig += 1
                elig_ok += correct
                status = "ELIGIBLE" + ("" if correct else " WRONG")
            else:
                why = next((preds[f][2] for f in ("in", "out") if preds[f][2] != "ok"), None)
                why = why or ("ocr_not_corroborated" if not corro else f"samples<{min_samples}")
                reasons[why] = reasons.get(why, 0) + 1
                status = f"review:{why}"
        else:
            reasons["unknown_screen"] = reasons.get("unknown_screen", 0) + 1
        groups.append([i, int(correct)])
        PER.append(
            {
                "job_id": r["job_id"],
                "template": None if t is None else t.id,
                "samples": 0 if t is None else t.samples,
                "pred": {
                    f: [x[0], None if x[1] is None else str(x[1]), x[2]] for f, x in preds.items()
                },
                "zs": zg,
                "status": status,
            }
        )
        # học
        if t is None:
            t = Template(len(templates), [ls], {"in": FieldMem(), "out": FieldMem()})
            templates.append(t)
        ls_status = learn(t, rows, truth)
        if ls_status == "conflict":
            # tách template riêng cho ảnh này
            t = Template(len(templates), [ls], {"in": FieldMem(), "out": FieldMem()})
            templates.append(t)
            learn(t, rows, truth)
        learn_st[ls_status] = learn_st.get(ls_status, 0) + 1
        if ls_status != "unreadable":
            t.samples += 1
            if ls not in t.label_sets:
                t.label_sets.append(ls)
        if verbose:
            print(
                f"{i:3} {r['job_id'][-6:]} tpl={t.id:2} {status:32} truth={truth['in']}/{truth['out']} "
                f"zs={zg['in']}/{zg['out']}"
            )
    print(f"\nẢnh có cache Vision: {n} (thiếu {missing})")
    print(
        f"Vision có dòng ra đúng đáp án (theo trường): IN {read_f['in']}, OUT {read_f['out']}; cả hai {read_ok}"
    )
    print(f"  ...và OCR có cùng chuỗi chữ số: IN {ocr_ok_truth['in']}, OUT {ocr_ok_truth['out']}")
    print(
        f"Vision đoán thẳng IN/OUT: đúng giá trị {zs_val}, đúng chữ số (sai đơn vị/làm tròn) {zs_dig}"
    )
    print(f"Phát lại: template {len(templates)}; dự đoán đúng cả hai {pred_both}")
    print(
        f"Đủ điều kiện tự duyệt (≥{min_samples} mẫu, một dòng, một giá trị, OCR xác nhận): {elig}, "
        f"đúng {elig_ok}, SAI {elig - elig_ok}"
    )
    print("Lý do phải review:", dict(sorted(reasons.items(), key=lambda x: -x[1])))
    print("Kết quả học:", learn_st)
    per20 = [sum(c for _, c in groups[k : k + 20]) for k in range(0, len(groups), 20)]
    print("Đúng theo nhóm 20 ảnh:", per20)
    print(f"Token: vào {tokens_in}, ra {tokens_out}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", type=Path, default=REPLAY)
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--min-samples", type=int, default=1)
    ap.add_argument("--match-min", type=float, default=0.5)
    ap.add_argument("-v", action="store_true")
    ap.add_argument("--export", type=Path, help="ghi dự đoán từng ảnh (JSON)")
    a = ap.parse_args()
    records = [json.loads(x) for x in a.jsonl.read_text("utf-8").splitlines() if x.strip()]
    records.sort(key=lambda r: r["created_at"])
    if a.fetch:
        fetch(records, a.limit, a.workers, a.force)
    else:
        analyze(records, a.min_samples, a.match_min, a.v)
        if a.export:
            a.export.write_text(json.dumps(PER, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
