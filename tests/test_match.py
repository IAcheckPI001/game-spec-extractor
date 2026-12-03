from specsnap.pipeline.fingerprint import Fingerprint, compute
from specsnap.pipeline.match import match
from specsnap.pipeline.textlines import TextLine


def tl(text: str, x: float, y: float, w: float = 80) -> TextLine:
    return TextLine(text, 0.99, ((x, y), (x + w, y), (x + w, y + 10), (x, y + 10)))


def screen(labels: list[str], values: list[str], dx: float = 0, dy: float = 0) -> list[TextLine]:
    out: list[TextLine] = []
    for i, (lab, val) in enumerate(zip(labels, values, strict=True)):
        out += [tl(lab, 20 + dx, 100 + dy + 20 * i), tl(val, 220 + dx, 100 + dy + 20 * i, 40)]
    return out


A_LABELS = ["TOTAL HANDPAYS", "CASHOUT HANDPAYS", "JACKPOT HANDPAYS", "TOTAL BILLS IN"]
B_LABELS = ["Total Profit", "Actual Profit", "Add Credits", "Refund Credits", "Insert Coin"]


def test_fingerprint_roundtrip() -> None:
    fp = compute(screen(A_LABELS, ["200179", "200179", "0", "2917"]))
    assert Fingerprint.from_dict(fp.to_dict()).to_dict() == fp.to_dict()


def test_translation_invariance() -> None:
    a = compute(screen(A_LABELS, ["1", "2", "3", "4"]))
    b = compute(screen(A_LABELS, ["1", "2", "3", "4"], dx=300, dy=400))
    assert a.to_dict() == b.to_dict()


def test_same_type_matches_and_other_type_does_not() -> None:
    a1 = compute(screen(A_LABELS, ["200179", "200179", "0", "2917"]))
    a2 = compute(screen(A_LABELS, ["210679", "210679", "0", "3157"], dx=40, dy=30))
    b1 = compute(screen(B_LABELS, ["1287", "1287", "0", "5490", "6777"]))
    tpl = {"a": [a1], "b": [b1]}
    r = match(a2, tpl)
    assert r.template == "a" and r.reason == "matched"
    assert match(compute(screen(["ZZZ QQQ WWW"] * 3, ["9", "9", "9"])), tpl).template is None


def test_empty_store_and_unknown() -> None:
    fp = compute(screen(A_LABELS, ["1", "2", "3", "4"]))
    assert match(fp, {}).reason == "no_templates"


def test_ambiguous_when_two_templates_equal() -> None:
    fp = compute(screen(A_LABELS, ["1", "2", "3", "4"]))
    r = match(fp, {"x": [fp], "y": [fp]})
    assert r.template is None and r.reason == "ambiguous"
