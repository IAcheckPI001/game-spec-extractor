"""Profile Vision tổng quát cho màn hình lạ (chưa có template) — dự phòng của luồng chỉ-có-ảnh.

Không phải nhãn seed (không nằm trong `labels/`, không hiện ở GET /v1/labels). Kết quả luôn
`needs_review` với lý do `screen_unknown`; người dùng xác nhận số thì mới học template (ADR-010).
"""

from typing import Any

GENERIC_VISION_PROFILE: dict[str, Any] = {
    "label": "generic_vision",
    "fields": {
        "in": {"raw_format": r"^\d{1,9}(\.\d{1,2})?$", "unit": "dollar", "rounding": "unknown"},
        "out": {"raw_format": r"^\d{1,9}(\.\d{1,2})?$", "unit": "dollar", "rounding": "unknown"},
    },
    "vision": {
        "reads": ["original", "enhanced"],
        "prompt": (
            "This is a photo of the screen of a gaming machine (casino/arcade accounting or "
            "audit screen), possibly at an angle, with glare or partly cut off. Read ONLY text "
            "shown on the machine's screen; ignore stickers, QR codes, machine-number labels, "
            "bezels and anything outside the screen. Find the total money IN (e.g. CASH IN, "
            "TOTAL IN, BILLS IN, COIN IN) and the total money OUT (e.g. CASHOUT, TOTAL OUT, "
            "HANDPAYS, COIN OUT), preferring lifetime/master/total columns over daily or period "
            'ones. Return JSON {"in_raw": <value for IN>, "out_raw": <value for OUT>, '
            '"notes": <very short remark naming the row labels you used>}. Values are digits '
            "with an optional dot and at most two decimals; no currency sign or thousand "
            "separators. If you cannot tell which number is IN or OUT, or a value is not clearly "
            "legible, use null for it. Never compute or guess a number."
        ),
    },
}
