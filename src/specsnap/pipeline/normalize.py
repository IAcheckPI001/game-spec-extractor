"""Bước 7 — parse & chuẩn hóa giá trị (docs/PIPELINE.md). Không dùng float."""

import re
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

_CONFUSABLE = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "S": "5", "B": "8"})
RAW_FORMAT = r"^\d{1,9}(\.\d{1,2})?$"


@dataclass
class Normalized:
    value: Decimal | None
    raw: str
    reasons: list[str] = field(default_factory=list)


def clean_numeric(raw: str) -> str:
    """Bỏ ký hiệu tiền/khoảng trắng; sửa ký tự dễ nhầm (chỉ dùng khi trường là số)."""
    s = raw.strip().replace(" ", "")
    s = re.sub(r"^[$S](?=[\d.,])", "", s).replace("$", "")  # 'S824.31' = '$824.31' bị đọc nhầm
    s = s.translate(_CONFUSABLE)
    # Dấu phân cách hàng nghìn hay bị đọc thành '.' ("$2.250.00", "16.960.99"): nhóm 3 chữ số là
    # hàng nghìn, nhóm cuối đúng 2 chữ số là phần lẻ.
    m = re.fullmatch(r"(\d{1,3})((?:[.,]\d{3})+)([.,]\d{2})?", s)
    if m:
        thousands = re.sub(r"[.,]", "", m.group(2))
        frac = "." + m.group(3)[1:] if m.group(3) else ""
        return m.group(1) + thousands + frac
    return s.replace(",", "")


def normalize(
    raw: str,
    *,
    raw_format: str,
    unit: str,
    rounding: str,
) -> Normalized:
    """raw → value. `rounding`: none | truncate | round_half_up | drop_fraction | unknown | TBD.

    `drop_fraction` (ADR-020): đã biết phải bỏ phần lẻ nhưng chưa biết hướng — phần lẻ < .50 thì
    cắt hay làm tròn đều ra cùng số nên trả số nguyên; ≥ .50 thì giữ số lẻ + `rounding_unknown`.
    """
    cleaned = clean_numeric(raw)
    if not re.fullmatch(raw_format, cleaned):
        return Normalized(None, raw, ["raw_format_mismatch"])
    value = Decimal(cleaned)
    if unit == "cent":
        value = value / Decimal(100)

    reasons: list[str] = []
    if value != value.to_integral_value():
        if rounding == "truncate":
            value = value.to_integral_value(rounding=ROUND_DOWN)
        elif rounding == "round_half_up":
            value = value.to_integral_value(rounding=ROUND_HALF_UP)
        elif rounding == "drop_fraction":
            down = value.to_integral_value(rounding=ROUND_DOWN)
            if down == value.to_integral_value(rounding=ROUND_HALF_UP):
                value = down
            else:
                reasons.append("rounding_unknown")
        elif rounding in ("unknown", "TBD"):
            # Không tự chọn cách làm tròn: giữ nguyên số lẻ và buộc duyệt tay.
            reasons.append("rounding_unknown")
    return Normalized(value, raw, reasons)
