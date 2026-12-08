"""Luật cặp ô (ADR-025): màn hình in lặp cùng một số ở hai ô cố định."""

import re
from typing import Any

import pytest

from specsnap.learning.derive import derive_field, pair_location
from specsnap.learning.localize import localize, pair_up
from specsnap.pipeline.locators import kind_of, loose_signature
from specsnap.pipeline.run import _check_pair, extract_fields, rivals_agree
from specsnap.pipeline.textlines import TextLine


def tl(text: str, y: float, x: float = 300) -> TextLine:
    return TextLine(text, 0.95, ((x, y), (x + 80, y), (x + 80, y + 20), (x, y + 20)))


def accounting(in_a: str, in_b: str, out_a: str, out_b: str, zero: str = "$0.00") -> list[TextLine]:
    """Một cột số không nhãn: tổng, 0, %, IN, 0, IN lặp, 0..., OUT, 0..., OUT lặp, 0."""
    texts = ["$3,876.50", zero, "$0.00", "36.00%", "64.00%", in_a, "$0.00", in_b, "$0.00"]
    texts += ["$0.00", out_a, "$0.00", zero, "$0.00", out_b, "$0.00"]
    return [tl(t, 40 * i) for i, t in enumerate(texts)]


@pytest.mark.parametrize(
    "text", ["$0.00", "S0.00", "$O.00", "$O.0O", "吉典S0.00", "00'05", "00'0S", "00.OS", "0.00"]
)
def test_misread_zero_money_is_zero(text: str) -> None:
    assert kind_of(text) == "Z"


@pytest.mark.parametrize(("text", "kind"), [("10.00", "N"), ("$0.10", "M"), ("$10.00", "M")])
def test_non_zero_money_is_not_zero(text: str, kind: str) -> None:
    assert kind_of(text) == kind


def test_pair_up_two_equal_cells() -> None:
    lines = accounting("$2,550.00", "$2,550.00", "$1,125.14", "$1,125.14")
    loc = pair_up(localize(lines, 2550), lines)
    assert loc.status == "unique" and loc.cell is not None and loc.twin is not None
    assert loc.cell.cy < loc.twin.cell.cy  # ô đứng trước là ô chính
    out = pair_up(localize(lines, 1125), lines)
    assert out.status == "unique" and out.twin is not None
    assert out.rounding == "drop_fraction"


def test_pair_up_leaves_other_ambiguity() -> None:
    lines = accounting("$2,550.00", "$2,550.00", "$1,125.14", "$1,125.14")
    lines.append(tl("$2,550.00", 2000))  # ba ô cùng số → không phải cặp
    assert pair_up(localize(lines, 2550), lines).status == "ambiguous"
    # Khớp số nhưng khác cách hiểu (một ô cần cắt phần lẻ) → không ghép cặp
    mixed = accounting("$2,550.00", "$2,550.40", "$1,125.14", "$1,125.14")
    assert pair_up(localize(mixed, 2550), mixed).status == "ambiguous"
    # Hai dòng có nhãn khác nhau chỉ trùng số (OUT PAID / OUT OTHER) → không phải cặp
    labeled = [
        tl("OUT PAID", 0, 0),
        tl("50", 0),
        tl("OUT OTHER", 40, 0),
        tl("50", 40),
    ]
    assert pair_up(localize(labeled, 50), labeled).status == "ambiguous"


def _learn(lines: list[TextLine], truth: dict[str, int]) -> dict[str, dict[str, object]]:
    fields: dict[str, dict[str, object]] = {}
    for k, v in truth.items():
        loc = pair_up(localize(lines, v), lines)
        assert loc.cell is not None and loc.twin is not None
        spec = derive_field(lines, loc.cell, loc.rounding, loc.unit)
        twin = derive_field(lines, loc.twin.cell, loc.rounding, loc.unit)
        assert spec is not None and twin is not None
        fields[k] = {**spec, "pair": pair_location(twin)}
    return fields


def test_extract_pair_agree_disagree_missing() -> None:
    fields = _learn(
        accounting("$2,550.00", "$2,550.00", "$1,125.14", "$1,125.14"), {"in": 2550, "out": 1125}
    )
    assert "rounding" not in fields["in"]["pair"]  # ô cặp chỉ mang vị trí
    got = extract_fields(
        accounting("$9,445.00", "$9,445.00", "$4,525.49", "$4,525.49"), {"fields": fields}
    )
    assert got["in"]["value"] == 9445 and "pair_disagree" not in got["in"]["reasons"]
    assert got["out"]["value"] == 4525 and "pair_disagree" not in got["out"]["reasons"]

    # OCR đọc sai một ô của cặp → không chọn hộ, gắn cờ
    bad = extract_fields(
        accounting("$15,052.00", "$15,852.00", "$5,995.94", "$5,995.94"), {"fields": fields}
    )
    assert bad["in"]["value"] == 15052 and "pair_disagree" in bad["in"]["reasons"]
    assert "pair_disagree" not in bad["out"]["reasons"]

    # Ô chính không đọc ra số → dùng ô cặp (ô OCR đọc thật) kèm cờ
    main, twin = _field(None), _field(2550)
    lost = _check_pair(main, twin)
    assert lost["value"] == 2550 and "pair_missing" in lost["reasons"]
    one = _check_pair(_field(2550), _field(None))
    assert one["value"] == 2550 and "pair_missing" in one["reasons"]


def _field(value: int | None) -> dict[str, object]:
    return {"value": value, "reasons": []}


def test_misread_zero_keeps_structure() -> None:
    fields = _learn(
        accounting("$2,550.00", "$2,550.00", "$1,125.14", "$1,125.14"), {"in": 2550, "out": 1125}
    )
    got = extract_fields(
        accounting("$1,546.00", "$1,546.00", "$864.20", "$864.20", zero="$O.00"),
        {"fields": fields},
    )
    assert got["in"]["value"] == 1546 and "structure_mismatch" not in got["in"]["reasons"]
    assert got["out"]["value"] == 864 and "pair_disagree" not in got["out"]["reasons"]


def test_main_column_ignores_stray_badge_number() -> None:
    fields = _learn(
        accounting("$2,550.00", "$2,550.00", "$1,125.14", "$1,125.14"), {"in": 2550, "out": 1125}
    )
    assert fields["in"]["column"] == "main"
    lines = accounting("$24,162.00", "$24,162.00", "$10,051.15", "$10,051.15")
    lines.append(tl("28", 40 * 6, x=800))  # số huy hiệu cạnh dòng IN, ngoài cột
    got = extract_fields(lines, {"fields": fields})
    assert got["in"]["value"] == 24162 and got["in"]["reasons"] == []
    assert got["out"]["value"] == 10051 and "pair_disagree" not in got["out"]["reasons"]


class _Learned:
    def __init__(self, key: str, fields: dict[str, Any]) -> None:
        self.key, self.fields = key, fields

    def profile(self) -> dict[str, Any]:
        return {"fields": self.fields}


def test_rivals_agree_only_when_every_rival_is_clean_and_equal() -> None:
    a = _learn(
        accounting("$2,550.00", "$2,550.00", "$1,125.14", "$1,125.14"), {"in": 2550, "out": 1125}
    )
    b = {k: {**v, "pair": None} for k, v in a.items()}  # cùng vị trí, không có ô cặp
    store: dict[str, Any] = {"learned:a:1": _Learned("learned:a:1", a)}
    store["learned:b:1"] = _Learned("learned:b:1", b)
    lines = accounting("$9,445.00", "$9,445.00", "$4,525.49", "$4,525.49")
    got = rivals_agree(lines, list(store), store)
    assert got is not None and got[1] == "learned:a:1"
    assert rivals_agree(lines, ["learned:a:1"], store) is None  # một template: không phải đối thủ
    other = {k: {**v, "position": {"index": 0}} for k, v in b.items()}  # đọc ô khác
    store["learned:b:1"] = _Learned("learned:b:1", other)
    assert rivals_agree(lines, list(store), store) is None


def test_loose_signature_tolerates_zero_and_percent_runs() -> None:
    sig = loose_signature("MZZZMPPMZ")
    assert sig == "[ZP]*M{1}Z{2,4}M{1}P{1,3}M{1}Z{0,2}[ZP]*"
    assert re.fullmatch(sig, "MZZZZMPPMZ") and re.fullmatch(sig, "MZZMPMZZ")
    assert re.fullmatch(sig, "ZMZZZMPPM")  # thêm ô 0 phía trên, mất ô 0 cuối
    assert not re.fullmatch(sig, "MZZZMMPPMZ")  # thêm ô tiền → lệch hạng → không khớp
    assert not re.fullmatch(sig, "ZZZMPPMZ")  # mất ô tiền đầu (ảnh cắt) → không khớp


def test_rank_position_survives_extra_zero() -> None:
    fields = _learn(
        accounting("$2,550.00", "$2,550.00", "$1,125.14", "$1,125.14"), {"in": 2550, "out": 1125}
    )
    assert fields["in"]["position"] == {"kind": "M", "rank": 1}
    lines = accounting("$14,480.00", "$14,480.00", "$8,064.11", "$8,064.11")
    lines.insert(2, tl("$0.00", 40 * 1.5))  # thêm một ô 0 phía trên IN
    got = extract_fields(lines, {"fields": fields})
    assert (got["in"]["value"], got["out"]["value"]) == (14480, 8064)
    assert got["in"]["reasons"] == [] and got["out"]["reasons"] == []


def test_rank_position_flags_unrelated_structure() -> None:
    fields = _learn(
        accounting("$2,550.00", "$2,550.00", "$1,125.14", "$1,125.14"), {"in": 2550, "out": 1125}
    )
    other = [tl(t, 40 * i) for i, t in enumerate(["12", "34", "$5.00", "78", "90", "11", "$2.00"])]
    got = extract_fields(other, {"fields": fields})
    assert got["in"]["value"] is None or "structure_mismatch" in got["in"]["reasons"]
