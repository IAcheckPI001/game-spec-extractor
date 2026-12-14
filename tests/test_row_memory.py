"""Mức 0: nhánh Vision tổng quát dò các dòng Vision đọc trong bộ nhớ tên dòng của mọi template."""

from decimal import Decimal
from typing import Any

from specsnap.pipeline import run
from specsnap.pipeline.learned import TemplateInfo
from specsnap.pipeline.vision import VisionReading
from specsnap.pipeline.vision_rows import VisionRows, predict, predict_any
from tests.test_confidence_shadow import rows
from tests.test_learning_api import tl

ALL_COMBOS = [[u, r] for u in ("cent", "dollar") for r in ("keep", "round_half_up", "truncate")]
# Bộ nhớ kiểu lol: IN nhớ hai dòng (DROP BOX hiện cent, BILLS IN hiện đô la), OUT hiện cent.
LOL = {
    "in": {"keys": [["total drop box", "", 0], ["total bills in", "", 0]], "combos": ALL_COMBOS},
    "out": {"keys": [["total handpays", "", 0]], "combos": [["cent", "truncate"]]},
}
LOL_ROWS = rows(
    ("TOTAL HANDPAYS", None, "268179"),
    ("TOTAL DROP BOX", None, "356200"),
    ("TOTAL BILLS IN $", None, "3562"),
    guess=("356200", "268179"),
)


def test_predict_keeps_value_all_remembered_rows_agree_on() -> None:
    assert predict(LOL, LOL_ROWS, "in") == ("3562", Decimal(3562), "ok")
    assert predict(LOL, LOL_ROWS, "out") == ("268179", Decimal(2681), "ok")
    # Hai dòng đã nhớ không cùng ra một giá trị → vẫn mơ hồ
    off = rows(("TOTAL DROP BOX", None, "356200"), ("TOTAL BILLS IN", None, "3561"))
    assert predict(LOL, off, "in") == (None, None, "row_ambiguous")


def test_predict_any_requires_templates_to_agree() -> None:
    other = {"in": {"keys": [["total bills in", "", 0]], "combos": [["dollar", "keep"]]}}
    raw, val, why, sources = predict_any({"seed:lol": LOL, "learned:x:1": other}, LOL_ROWS, "in")
    assert (raw, val, why, sources) == ("3562", Decimal(3562), "ok", ["learned:x:1", "seed:lol"])
    cents = {"in": {"keys": [["total bills in", "", 0]], "combos": [["cent", "keep"]]}}
    assert predict_any({"seed:lol": LOL, "learned:y:1": cents}, LOL_ROWS, "in")[2:] == (
        "memory_conflict",
        ["learned:y:1", "seed:lol"],
    )
    assert predict_any({"seed:lol": LOL}, rows(("CASH IN", None, "1")), "in")[2] == "no_memory"
    assert predict_any({}, LOL_ROWS, "in")[2] == "no_memory"


def _generic_fields() -> dict[str, dict[str, Any]]:
    return {
        "in": {"value": 356200, "raw": "356200", "reasons": ["vision_proposed"], "bbox": None},
        "out": {"value": 268179, "raw": "268179", "reasons": ["vision_proposed"], "bbox": None},
    }


def test_apply_row_memory_replaces_generic_proposal() -> None:
    fields = _generic_fields()
    info = {"seed:lol": TemplateInfo("t", "auto", LOL), "learned:z:1": TemplateInfo("z", "auto")}
    check = run.apply_row_memory(fields, LOL_ROWS, info, ["3562", "268179"])
    assert (fields["in"]["value"], fields["out"]["value"]) == (3562, 2681)
    assert fields["in"]["reasons"] == ["vision_proposed", "vision_row_memory", "ocr_corroborated"]
    assert (fields["in"]["unit"], fields["in"]["rounding"]) == ("dollar", "none")
    assert (fields["out"]["unit"], fields["out"]["rounding"]) == ("cent", "truncate")
    assert check["check"] == "vision_row_memory" and check["passed"]
    assert check["detail"].startswith("1 template có bộ nhớ dòng; in=ok[seed:lol]")


def test_apply_row_memory_conflict_keeps_proposal() -> None:
    fields = _generic_fields()
    cents = {"in": {"keys": [["total bills in", "", 0]], "combos": [["cent", "keep"]]}}
    info = {
        "seed:lol": TemplateInfo("t", "auto", LOL),
        "learned:y:1": TemplateInfo("y", "x", cents),
    }
    check = run.apply_row_memory(fields, LOL_ROWS, info, [])
    assert fields["in"]["value"] == 356200 and "vision_memory_conflict" in fields["in"]["reasons"]
    assert fields["out"]["value"] == 2681 and "ocr_not_corroborated" in fields["out"]["reasons"]
    assert not check["passed"]


def test_row_memory_ignores_templates_of_other_screens() -> None:
    """ADR-039 (job RSTZNZ): bộ nhớ `CASH IN` của meters (giống 0,37) từng thay 7380.00 bằng 0."""
    info = {"seed:lol": TemplateInfo("t", "auto", LOL)}
    far = _generic_fields()
    check = run.apply_row_memory(far, LOL_ROWS, info, [], {"seed:lol": 0.37})
    assert (far["in"]["value"], far["out"]["value"]) == (356200, 268179)  # giữ đề xuất Vision
    assert "vision_row_memory" not in far["in"]["reasons"]
    assert "bỏ 1 template khác loại màn hình" in check["detail"] and not check["passed"]
    near = _generic_fields()
    run.apply_row_memory(near, LOL_ROWS, info, [], {"seed:lol": run.ROW_MEMORY_MIN_SIM})
    assert (near["in"]["value"], near["out"]["value"]) == (3562, 2681)
    unknown = _generic_fields()  # không đo được điểm → không được cấp bộ nhớ
    run.apply_row_memory(unknown, LOL_ROWS, info, [], {})
    assert unknown["in"]["value"] == 356200


def test_memory_similarity_scores_vision_only_templates(monkeypatch: Any) -> None:
    from specsnap.pipeline.fingerprint import compute

    lines = [tl("TOTAL DROP BOX", 0, 0), tl("356200", 300, 0), tl("TOTAL HANDPAYS", 0, 40)]
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {})
    info = {
        "vision:a": TemplateInfo("a", "learning", LOL, fingerprint=compute(lines)),
        "vision:b": TemplateInfo("b", "learning", LOL),  # thiếu dấu vân tay
        "vision:c": TemplateInfo("c", "learning", None, fingerprint=compute(lines)),  # không nhớ
    }
    sims = run.memory_similarity(lines, info)
    assert sims == {"vision:a": 1.0}


class GenericVision:
    """Vision giả: đọc tổng quát trả số cent, đọc mọi dòng trả các dòng lol."""

    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> VisionReading:
        return VisionReading("356200", "268179", variant)

    def read_rows(self, image: bytes) -> VisionRows:
        return LOL_ROWS


def test_generic_path_uses_row_memory_without_shadow(monkeypatch: Any) -> None:
    lines = [tl("TOTAL DROP BOX", 0, 0), tl("356200", 300, 0), tl("3562", 300, 40)]
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {})
    # Kho rỗng để ảnh rơi về Vision tổng quát; điểm giống của seed:lol cho cổng ADR-039 đặt tay.
    monkeypatch.setattr(run, "memory_similarity", lambda *a, **k: {"seed:lol": 0.6})
    monkeypatch.setattr(run.ocr, "available", lambda: True)
    monkeypatch.setattr(run.ocr, "read_text_lines", lambda image: lines)
    monkeypatch.setattr(run.screen, "decode", lambda image: object())
    monkeypatch.setattr(run.screen, "assess_quality", lambda _: run.screen.Quality(100, 0))
    out = run.run_pipeline(
        b"image",
        None,
        match_select=True,
        template_info={"seed:lol": TemplateInfo("t", "auto", LOL)},
        vision=GenericVision(),
        shadow=False,
    )
    assert out.profile_source == "generic" and out.decision == "needs_review"
    assert (out.fields["in"]["value"], out.fields["out"]["value"]) == (3562, 2681)
    assert "vision_row_memory" in out.fields["in"]["reasons"]
    assert "screen_unknown" in out.fields["in"]["reasons"]
    assert any(c["check"] == "vision_row_memory" and c["passed"] for c in out.checks)
    assert out.vision is not None and len(out.vision["rows"]) == 3  # review dạy được bộ nhớ dòng
