"""Vision đọc mọi số trên màn hình + bộ nhớ theo tên dòng + chấm đồng thuận chạy bóng (ADR-019).

- `VisionRows`: một lần gọi Vision trả mọi số trên màn hình kèm tên dòng/cột, và đoán thẳng IN/OUT.
- Bộ nhớ theo tên dòng (`vision_spec` của template): (tên dòng, cột, thứ tự trùng tên) + cách quy
  đổi (đơn vị, làm tròn) cho IN/OUT, học từ số người dùng xác nhận/sửa, thu hẹp qua nhiều mẫu.
- Bộ nhớ vị trí trong cột (`vision_spec[f]["pos"]`, ADR-031): (cột có tên, thứ tự trong cột), dự
  phòng khi Vision không đọc được nhãn dòng.
- `score_shadow`: luật tự duyệt v1 — hai nguồn độc lập (OCR template, Vision) ra CÙNG giá trị.
  Chạy bóng: chỉ ghi lại "lẽ ra tự duyệt", quyết định vẫn `needs_review`.

Không bao giờ tự suy ra số: mọi giá trị là chuỗi một nguồn thật sự đọc được, chỉ đổi đơn vị /
làm tròn.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation
from difflib import SequenceMatcher
from typing import Any

FIELDS = ("in", "out")
COMBOS: tuple[tuple[str, str], ...] = tuple(
    (u, r) for u in ("dollar", "cent") for r in ("keep", "truncate", "round_half_up")
)
KEY_MIN = 0.85  # độ giống tối thiểu của tên dòng / tên cột (Vision chép lệch vài ký tự)

ROWS_SYSTEM = (
    "You transcribe numbers from photos of gaming-machine service/accounting screens. "
    "Answer ONLY with one JSON object. Copy every number exactly as shown, digit by digit, "
    "keeping separators and decimal parts. Never compute, infer or correct values. "
    'If a number is not clearly legible, give your best reading and set "legible": false.'
)

ROWS_PROMPT = """Transcribe the machine's screen (ignore stickers, QR codes, labels on the cabinet,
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
  "in_guess": "raw text of the machine's total IN (money/credits in), or null",
  "out_guess": "raw text of the machine's total OUT (money/credits out), or null"
}
List every numeric value on the screen as its own row (one entry per number, in reading order)."""


@dataclass
class VisionRows:
    screen_title: str | None = None
    rows: list[dict[str, Any]] = field(default_factory=list)
    in_guess: str | None = None
    out_guess: str | None = None

    @classmethod
    def from_json(cls, obj: dict[str, Any]) -> "VisionRows":
        rows = [
            {
                "label": _s(r.get("label")),
                "column": _s(r.get("column")),
                "raw": _s(r.get("raw")),
                "legible": r.get("legible", True) is not False,
            }
            for r in (obj.get("rows") or [])
            if isinstance(r, dict) and _s(r.get("raw"))
        ]
        return cls(
            _s(obj.get("screen_title")), rows, _s(obj.get("in_guess")), _s(obj.get("out_guess"))
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "screen_title": self.screen_title,
            "rows": self.rows,
            "in_guess": self.in_guess,
            "out_guess": self.out_guess,
        }

    def guess(self, f: str) -> str | None:
        return self.in_guess if f == "in" else self.out_guess


def _s(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


# ---------------------------------------------------------------- số
def parse_raw(raw: str | None) -> Decimal | None:
    """Chuỗi số như màn hình hiển thị → Decimal.

    Dấu cuối cùng là thập phân nếu sau nó có 1–2 chữ số; các dấu còn lại là dấu nhóm.
    Không phải số thuần (giờ, ngày, chữ) → None.
    """
    if raw is None:
        return None
    s = str(raw).strip().replace("$", "").replace(" ", "")
    if not re.fullmatch(r"-?[\d,\.]+", s) or not re.search(r"\d", s):
        return None
    m = re.fullmatch(r"(-?[\d,\.]*?)[\.,](\d{1,2})", s)
    s = f"{re.sub(r'[,.]', '', m.group(1)) or '0'}.{m.group(2)}" if m else re.sub(r"[,.]", "", s)
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def apply_combo(raw: str | None, unit: str, rounding: str) -> Decimal | None:
    d = parse_raw(raw)
    if d is None:
        return None
    if unit == "cent":
        if re.search(r"[.,]\d{1,2}$", str(raw).strip()):
            return None  # đã có phần thập phân thì không phải đơn vị cent
        d = d / 100
    if rounding == "truncate":
        d = d.quantize(Decimal(1), rounding=ROUND_DOWN)
    elif rounding == "round_half_up":
        d = d.quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return d


def to_decimal(v: Any) -> Decimal | None:
    if v is None:
        return None
    try:
        return Decimal(str(v))
    except InvalidOperation:
        return None


def combos_for(raw: str | None, truth: Decimal) -> set[tuple[str, str]]:
    return {c for c in COMBOS if apply_combo(raw, *c) == truth}


def digits(s: str | None) -> str:
    return re.sub(r"\D", "", s or "")


def ocr_has(raw: str | None, ocr_texts: list[str]) -> bool:
    """Có token OCR mang ĐÚNG chuỗi chữ số này (không tính chuỗi con)."""
    want = digits(raw)
    if not want:
        return False
    return any(digits(tok) == want for t in ocr_texts for tok in re.findall(r"\d[\d,.]*", t))


# ---------------------------------------------------------------- dòng
def norm_label(s: str | None) -> str:
    return re.sub(r"[^\w]+", " ", (s or "").lower()).strip()


def keyed_rows(rows: list[dict[str, Any]]) -> list[tuple[list[Any], dict[str, Any]]]:
    """(khóa, dòng): khóa = [tên dòng, cột, thứ tự xuất hiện của cặp (tên, cột) này]."""
    seen: dict[tuple[str, str], int] = {}
    out: list[tuple[list[Any], dict[str, Any]]] = []
    for r in rows:
        k = (norm_label(r.get("label")), norm_label(r.get("column")))
        out.append(([k[0], k[1], seen.get(k, 0)], r))
        seen[k] = seen.get(k, 0) + 1
    return out


def key_match(a: list[Any], b: list[Any]) -> bool:
    if a[2] != b[2]:
        return False
    return all(
        x == y or SequenceMatcher(None, x, y).ratio() >= KEY_MIN
        for x, y in zip(a[:2], b[:2], strict=True)
    )


def predict(
    spec: dict[str, Any] | None, vr: VisionRows, f: str
) -> tuple[str | None, Decimal | None, str]:
    """(raw, giá trị, lý do) cho trường `f` theo bộ nhớ tên dòng của template."""
    mem = (spec or {}).get(f) or {}
    keys, combos = mem.get("keys") or [], mem.get("combos") or []
    if not keys:
        return None, None, "no_vision_rule"
    hits = [r for k, r in keyed_rows(vr.rows) if any(key_match(k, x) for x in keys)]
    if not hits:
        return None, None, "row_missing"
    # Nhiều dòng đã nhớ có thể hiện cùng một số ở đơn vị khác nhau (lol: TOTAL DROP BOX 356200
    # cent = TOTAL BILLS IN 3562 đô la). Chỉ giữ giá trị mọi dòng cùng cho ra theo các cách quy
    # đổi đã học; giá trị vẫn là số Vision thật sự đọc được, không suy ra.
    common: set[Decimal] | None = None
    for r in hits:
        vals = {v for c in combos if (v := apply_combo(r.get("raw"), *c)) is not None}
        common = vals if common is None else common & vals
    agreed = common or set()
    if len({digits(r.get("raw")) for r in hits}) > 1 and len(agreed) != 1:
        return None, None, "row_ambiguous"
    if len(agreed) != 1:
        return hits[0].get("raw"), None, "unit_unresolved"
    value = agreed.pop()
    # `raw` báo về: ưu tiên dòng hiển thị đúng giá trị (BILLS IN 3562).
    raw = next((r.get("raw") for r in hits if parse_raw(r.get("raw")) == value), None)
    return raw or hits[0].get("raw"), value, "ok"


def predict_any(
    specs: Mapping[str, dict[str, Any] | None], vr: VisionRows, f: str
) -> tuple[str | None, Decimal | None, str, list[str]]:
    """Mức 0: dò trường `f` trong bộ nhớ tên dòng của MỌI template → (raw, giá trị, lý do, nguồn).

    Dùng khi không nhận ra template (nhánh Vision tổng quát): các dòng Vision đọc được đem so với
    điều review đã dạy từng template. Các template phải cho cùng một giá trị, nếu không →
    `memory_conflict`; không template nào khớp → `no_memory`. Chỉ là đề xuất — không bao giờ là
    nguồn duy nhất cho `accepted`.
    """
    found: dict[str, tuple[str | None, Decimal]] = {}
    for key, spec in specs.items():
        raw, val, why = predict(spec, vr, f)
        if why == "ok" and val is not None:
            found[key] = (raw, val)
    if not found:
        return None, None, "no_memory", []
    values = {v for _, v in found.values()}
    sources = sorted(found)
    if len(values) != 1:
        return None, None, "memory_conflict", sources
    return found[sources[0]][0], values.pop(), "ok", sources


# ---------------------------------------------------------------- vị trí trong cột (ADR-031)
POS_MIN = 2  # số mẫu có nhãn tối thiểu cùng chỉ ra một vị trí trước khi dùng


def column_positions(rows: list[dict[str, Any]]) -> list[tuple[str, int, dict[str, Any]]]:
    """(cột, thứ tự trong cột, dòng) cho các dòng thuộc cột CÓ TÊN, theo thứ tự Vision liệt kê.

    Cột không tên không có vị trí: thứ tự dòng không tên không ổn định giữa các ảnh (replay
    Meters / BILL TOTALBILL: khớp nhầm).
    """
    seen: dict[str, int] = {}
    out: list[tuple[str, int, dict[str, Any]]] = []
    for r in rows:
        col = norm_label(r.get("column"))
        if not col:
            continue
        out.append((col, seen.get(col, 0), r))
        seen[col] = seen.get(col, 0) + 1
    return out


def column_sizes(rows: list[dict[str, Any]]) -> dict[str, int]:
    sizes: dict[str, int] = {}
    for col, _, _ in column_positions(rows):
        sizes[col] = sizes.get(col, 0) + 1
    return sizes


def _learn_position(
    old: dict[str, Any] | None, vr: VisionRows, t: Decimal
) -> dict[str, Any] | None:
    """Thu hẹp bộ nhớ vị trí của một trường bằng đáp án.

    Chỉ học từ dòng CÓ NHÃN ra đúng số (nhãn xác nhận vị trí); giữ GIAO các vị trí qua các mẫu
    (keno: `CASH IN` có ở cả cột MASTER lẫn PERIOD). Mâu thuẫn → học lại từ mẫu này (n = 1).
    Không có dòng nào để học → giữ nguyên.
    """
    hits = [
        ((col, i), c)
        for col, i, r in column_positions(vr.rows)
        if norm_label(r.get("label")) and (c := combos_for(r.get("raw"), t))
    ]
    if not hits:
        return old
    sizes = column_sizes(vr.rows)
    keys = {k for k, _ in hits}
    combos = set().union(*(c for _, c in hits))
    old_keys = {(str(c), int(i)) for c, i in (old or {}).get("keys") or []}
    old_combos = {(str(u), str(r)) for u, r in (old or {}).get("combos") or []}
    inter, cc = keys & old_keys, combos & old_combos
    seen: dict[str, set[int]] = {}
    if inter and cc:
        keys, combos, n = inter, cc, int((old or {}).get("n", 0)) + 1
        seen = {c: set(v) for c, v in ((old or {}).get("sizes") or {}).items()}
    else:
        n = 1
    # Số dòng của cột ở mọi mẫu có nhãn xác nhận vị trí (Vision có khi gộp giờ + ngày làm một
    # dòng: 8 → 7 dòng mà vị trí vẫn đúng).
    cols = sorted({col for col, _ in keys})
    for col in cols:
        seen.setdefault(col, set()).add(sizes[col])
    return {
        "keys": sorted([col, i] for col, i in keys),
        "combos": sorted(map(list, combos)),
        "sizes": {col: sorted(seen[col]) for col in cols},
        "n": n,
    }


def predict_position(
    spec: dict[str, Any] | None, vr: VisionRows, f: str
) -> tuple[str | None, Decimal | None, str]:
    """(raw, giá trị, lý do) cho trường `f` theo bộ nhớ vị trí trong cột (ADR-031).

    Dự phòng khi Vision không trả được IN/OUT (thường vì không đọc được nhãn dòng). Chỉ dùng
    khi vị trí đã được ≥ POS_MIN mẫu xác nhận, mỗi cột đã học có số dòng từng gặp ở các mẫu xác
    nhận (ảnh cắt mất dòng thì thứ tự lệch), và mọi vị trí cho cùng một giá trị. Giá trị luôn là
    số Vision đọc được, chỉ quy đổi theo cách đã học.
    """
    pos = ((spec or {}).get(f) or {}).get("pos") or {}
    keys = pos.get("keys") or []
    if not keys:
        return None, None, "no_position"
    if int(pos.get("n", 0)) < POS_MIN:
        return None, None, "position_unconfirmed"
    sizes = column_sizes(vr.rows)
    for col, allowed in (pos.get("sizes") or {}).items():
        if sizes.get(col) not in allowed:
            return None, None, "column_size_changed"
    want = {(str(c), int(i)) for c, i in keys}
    rows = [r for col, i, r in column_positions(vr.rows) if (col, i) in want]
    if len(rows) != len(want):
        return None, None, "row_missing"
    combos = [tuple(c) for c in pos.get("combos") or []]
    common: set[Decimal] | None = None
    for r in rows:
        vals = {v for c in combos if (v := apply_combo(r.get("raw"), *c)) is not None}
        common = vals if common is None else common & vals
    if not common:
        return None, None, "position_conflict"
    if len(common) != 1:
        return rows[0].get("raw"), None, "unit_unresolved"
    value = common.pop()
    raw = next((r.get("raw") for r in rows if parse_raw(r.get("raw")) == value), None)
    return raw or rows[0].get("raw"), value, "ok"


def learn_spec(
    spec: dict[str, Any] | None, vr: VisionRows, truth: dict[str, Any]
) -> tuple[dict[str, Any], str]:
    """Thu hẹp bộ nhớ tên dòng bằng đáp án. Trả (spec mới, trạng thái).

    Trạng thái: `learned` (lần đầu), `narrowed` (khớp mẫu cũ), `reset` (mâu thuẫn mẫu cũ → giữ theo
    mẫu mới nhất), `unreadable` (Vision không có dòng nào ra đúng số; spec giữ nguyên).
    Chỉ học dòng mà Vision thực sự đọc ra đúng số — không bao giờ ghi số người dùng vào spec.
    """
    old = spec or {}
    new: dict[str, Any] = {"samples": int(old.get("samples", 0))}
    states: list[str] = []
    for f in FIELDS:
        t = to_decimal(truth.get(f))
        cand: list[tuple[list[Any], set[tuple[str, str]]]] = []
        if t is not None:
            for k, r in keyed_rows(vr.rows):
                c = combos_for(r.get("raw"), t)
                # Dòng không có tên (ảnh cắt mất nhãn) không làm mốc: thứ tự dòng không tên không ổn
                # định giữa các ảnh (replay: dòng "$0.00" thứ n khớp nhầm).
                if c and k[0]:
                    cand.append((k, c))
        mem = old.get(f) or {}
        if not cand:
            new[f] = mem
            states.append("unreadable")
            continue
        all_combos = set().union(*(c for _, c in cand))
        old_keys = mem.get("keys") or []
        if not old_keys:
            new[f] = {"keys": [k for k, _ in cand], "combos": sorted(map(list, all_combos))}
            states.append("learned")
            continue
        keys = [k for k in old_keys if any(key_match(k, c) for c, _ in cand)]
        combos = {tuple(c) for c in mem.get("combos") or []} & all_combos
        if keys and combos:
            new[f] = {"keys": keys, "combos": sorted(map(list, combos))}
            states.append("narrowed")
        else:
            new[f] = {"keys": [k for k, _ in cand], "combos": sorted(map(list, all_combos))}
            states.append("reset")
    for f in FIELDS:  # bộ nhớ vị trí (ADR-031) đi kèm, không đổi trạng thái học tên dòng
        t = to_decimal(truth.get(f))
        old_pos = (old.get(f) or {}).get("pos")
        pos = _learn_position(old_pos, vr, t) if t is not None else old_pos
        if pos:
            new[f] = {**new[f], "pos": pos}
    if all(s == "unreadable" for s in states):
        return new, "unreadable"
    new["samples"] += 1
    if "unreadable" in states:
        return new, "partial"
    for s in ("reset", "learned"):
        if s in states:
            return new, s
    return new, "narrowed"


# ---------------------------------------------------------------- chấm chạy bóng
def score_shadow(
    *,
    ocr_fields: dict[str, dict[str, Any]] | None,
    vr: VisionRows | None,
    spec: dict[str, Any] | None,
    template_source: str | None,
    template_status: str | None,
    ocr_texts: list[str],
    vision_error: str | None = None,
) -> dict[str, Any]:
    """Luật tự duyệt v1 (ADR-019), áp cho cả ảnh (IN và OUT cùng một luật):

    - A: OCR template = Vision theo tên dòng đã học;
    - B: OCR template = Vision đoán thẳng (một cách đơn vị/làm tròn quy về đúng số OCR);
    - S: Vision theo tên dòng + có token OCR mang đúng chuỗi chữ số.
    `ocr_fields` None khi số trên ảnh không do OCR template trích (Vision profile / màn hình lạ).
    `would_accept` = template `auto` và đạt một luật. Không đổi quyết định của job.
    """
    rules = {"A": False, "B": False, "S": False}
    values: dict[str, Any] | None = None
    preds: dict[str, Any] = {}
    if vr is not None and template_source is not None:
        p = {f: predict(spec, vr, f) for f in FIELDS}
        preds = {f: {"raw": p[f][0], "value": _num(p[f][1]), "why": p[f][2]} for f in FIELDS}
        ocr = {f: to_decimal((ocr_fields or {}).get(f, {}).get("value")) for f in FIELDS}
        # Số OCR còn phần lẻ chưa rõ cách làm tròn (`rounding_unknown`) chưa phải số trả khách →
        # không tính đồng thuận A/B, dù Vision "đoán" trùng một cách làm tròn (ADR-020).
        has_ocr = ocr_fields is not None and all(
            ocr[f] is not None
            and "rounding_unknown" not in (ocr_fields.get(f, {}).get("reasons") or [])
            for f in FIELDS
        )
        rules["A"] = has_ocr and all(p[f][1] is not None and p[f][1] == ocr[f] for f in FIELDS)
        rules["B"] = has_ocr and all(
            any(apply_combo(vr.guess(f), *c) == ocr[f] for c in COMBOS) for f in FIELDS
        )
        rules["S"] = all(p[f][2] == "ok" and ocr_has(p[f][0], ocr_texts) for f in FIELDS)
        # Số 0 không phải bằng chứng: "0" có ở khắp màn hình, token OCR "0.00" luôn khớp.
        for r, src in (("A", ocr), ("B", ocr), ("S", {f: p[f][1] for f in FIELDS})):
            if rules[r] and not all(src[f] for f in FIELDS):
                rules[r] = False
        if rules["A"] or rules["B"]:
            values = {f: _num(ocr[f]) for f in FIELDS}
        elif rules["S"]:
            values = {f: _num(p[f][1]) for f in FIELDS}
    agree = values is not None
    return {
        "version": 1,
        "template": template_source,
        "template_status": template_status,
        "vision": "error:" + vision_error if vision_error else ("ok" if vr is not None else "none"),
        "rules": [k for k, v in rules.items() if v],
        "agree": agree,
        "would_accept": agree and template_status == "auto",
        "values": values,
        "vision_pred": preds,
    }


def shadow_check(shadow: dict[str, Any]) -> dict[str, Any]:
    rules = ",".join(shadow["rules"]) or "-"
    return {
        "check": "confidence_shadow",
        "passed": bool(shadow["agree"]),
        "detail": (
            f"chạy bóng: đồng thuận={rules}; template={shadow['template']} "
            f"({shadow['template_status']}); lẽ ra tự duyệt={shadow['would_accept']}; "
            f"vision={shadow['vision']}"
        ),
    }


def _num(d: Decimal | None) -> int | str | None:
    if d is None:
        return None
    return int(d) if d == d.to_integral_value() else str(d)
