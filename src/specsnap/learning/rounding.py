"""Học cách làm tròn theo template từ số người dùng xác nhận/sửa (ADR-020).

Bằng chứng của MỘT mẫu = tập cách làm tròn cho ra đúng số người dùng từ giá trị máy đọc được
(sau quy đổi đơn vị, TRƯỚC khi làm tròn). Lấy giao qua mọi mẫu tốt của template:

| giao                          | quyết định      |
|-------------------------------|-----------------|
| {none, truncate, round}       | chưa có thông tin (giữ nguyên) |
| {truncate} / {round_half_up}  | chốt cách đó    |
| {none}                        | giữ phần lẻ     |
| {truncate, round_half_up}     | `drop_fraction` (bỏ phần lẻ, chưa rõ hướng) |
| rỗng                          | mâu thuẫn (không sửa rule) |

Không bao giờ tạo số: chỉ chọn cách làm tròn cho chuỗi mà máy đã đọc được.
"""

from collections.abc import Iterable
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from specsnap.pipeline.locators import REGISTRY
from specsnap.pipeline.normalize import clean_numeric
from specsnap.pipeline.textlines import TextLine

FIELDS = ("in", "out")
MODES = frozenset({"none", "truncate", "round_half_up"})
CONFLICT = "conflict"
# Cách làm tròn "đã chốt" → tập cách tương thích (để so với bằng chứng mới)
COMPATIBLE: dict[str, frozenset[str]] = {
    "none": frozenset({"none"}),
    "truncate": frozenset({"truncate"}),
    "round_half_up": frozenset({"round_half_up"}),
    "drop_fraction": frozenset({"truncate", "round_half_up"}),
}


def _dec(v: Any) -> Decimal | None:
    if v is None:
        return None
    try:
        return Decimal(str(v))
    except InvalidOperation:
        return None


def unrounded(raw: str | None, unit: str | None) -> Decimal | None:
    """Giá trị máy đọc (chuỗi OCR/Vision) sau quy đổi đơn vị, chưa làm tròn."""
    if not raw:
        return None
    d = _dec(clean_numeric(raw))
    if d is None:
        return None
    return d / 100 if unit == "cent" else d


def consistent_modes(value: Decimal, truth: Decimal) -> frozenset[str]:
    """Các cách làm tròn biến `value` thành `truth`. Số nguyên = không có thông tin."""
    if value == value.to_integral_value():
        return MODES if value == truth else frozenset()
    out = set()
    if value == truth:
        out.add("none")
    if value.to_integral_value(rounding=ROUND_DOWN) == truth:
        out.add("truncate")
    if value.to_integral_value(rounding=ROUND_HALF_UP) == truth:
        out.add("round_half_up")
    return frozenset(out)


def classify(field: dict[str, Any], truth: Any) -> str:
    """So kết quả máy trả với số người dùng: `exact` | `rounding_only` | `different`.

    `rounding_only` = cùng chuỗi chữ số máy đọc, chỉ khác cách làm tròn (vd 16960.99 → 16960).
    """
    t = _dec(truth)
    got = _dec(field.get("value"))
    if t is None:
        return "different"
    if got is not None and got == t:
        return "exact"
    v = unrounded(field.get("raw"), field.get("unit"))
    if v is not None and v != v.to_integral_value() and consistent_modes(v, t):
        return "rounding_only"
    return "different"


def decide(modes: frozenset[str]) -> str | None:
    """Giao bằng chứng → cách làm tròn; None = chưa có thông tin; `CONFLICT` = mâu thuẫn."""
    if not modes:
        return CONFLICT
    if modes == MODES:
        return None
    if len(modes) == 1:
        return next(iter(modes))
    if modes == {"truncate", "round_half_up"}:
        return "drop_fraction"
    return None  # tổ hợp khác không xảy ra (none loại trừ truncate/round trên số lẻ)


def sample_value(lines: list[TextLine], spec: dict[str, Any]) -> Decimal | None:
    """Chạy locator của trường trên mẫu cũ → giá trị chưa làm tròn (None nếu không định vị được)."""
    locator = REGISTRY.get(str(spec.get("locator")))
    if locator is None:
        return None
    loc = locator(lines, spec)
    if loc.line is None:
        return None
    return unrounded(loc.line.text, spec.get("unit"))


def evidence(
    fields: dict[str, dict[str, Any]],
    samples: Iterable[tuple[list[TextLine], dict[str, Any]]],
    extra: dict[str, Decimal | None] | None = None,
    extra_truth: dict[str, Any] | None = None,
) -> dict[str, frozenset[str]]:
    """Giao bằng chứng làm tròn của từng trường qua các mẫu (+ mẫu hiện tại `extra`)."""
    out: dict[str, frozenset[str]] = {f: MODES for f in FIELDS}
    for lines, truth in samples:
        for f in FIELDS:
            t = _dec(truth.get(f))
            v = sample_value(lines, fields[f]) if f in fields else None
            if t is not None and v is not None:
                out[f] = out[f] & consistent_modes(v, t)
    for f in FIELDS:
        v = (extra or {}).get(f)
        t = _dec((extra_truth or {}).get(f))
        if v is not None and t is not None:
            out[f] = out[f] & consistent_modes(v, t)
    return out


def plan(
    fields: dict[str, dict[str, Any]], ev: dict[str, frozenset[str]]
) -> tuple[dict[str, str], list[str]]:
    """(trường → cách làm tròn mới nếu khác hiện tại, danh sách trường mâu thuẫn)."""
    changes: dict[str, str] = {}
    conflicts: list[str] = []
    for f in FIELDS:
        d = decide(ev[f])
        cur = str(fields.get(f, {}).get("rounding", "unknown"))
        if d is None:
            continue
        if d == CONFLICT:
            conflicts.append(f)
            continue
        if d == cur:
            continue
        if cur not in COMPATIBLE or (cur == "drop_fraction" and d in ("truncate", "round_half_up")):
            changes[f] = d  # chưa chốt (unknown/TBD) hoặc thu hẹp drop_fraction → một hướng
        elif COMPATIBLE[cur] < COMPATIBLE[d]:
            continue  # đã chốt chặt hơn bằng chứng (vd truncate, bằng chứng {truncate, round})
        else:
            # Trái với cách đã chốt (YAML seed do khách xác nhận, hoặc rule học trước) → không tự
            # sửa; ghi nhận để người nội bộ xem (có thể người dùng gõ nhầm).
            conflicts.append(f)
    return changes, conflicts


def with_rounding(
    fields: dict[str, dict[str, Any]], changes: dict[str, str]
) -> dict[str, dict[str, Any]]:
    return {
        f: ({**spec, "rounding": changes[f]} if f in changes else spec)
        for f, spec in fields.items()
    }
