"""ADR-031: bộ nhớ vị trí trong cột — dự phòng khi Vision không đọc được nhãn dòng (keno)."""

from typing import Any

from specsnap.pipeline import run
from specsnap.pipeline.learned import TemplateInfo
from specsnap.pipeline.vision import VisionReading
from specsnap.pipeline.vision_rows import VisionRows, learn_spec, predict_position
from tests.test_learning_api import tl


def keno(cash_in: str, cash_out: str, *, labels: bool = True, cut_top: bool = False) -> VisionRows:
    """Màn TERMINAL AUDIT: cột MASTER (6 số + giờ + ngày) và cột PERIOD lặp lại CASH IN/CASHOUT."""
    names = ["CASH IN", "CASHOUT", "CASHPLA", "CASHWON", "NETHOLD", "ADJ NET", "TIME", "DATE"]
    raws = [cash_in, cash_out, "14748.90", "10507.40", "4241.50", "4241.50", "15:21:08", "04/11/26"]
    master = list(zip(names, raws, strict=True))
    if cut_top:
        master = master[1:]
    items = [(n if labels else None, "MASTER", r) for n, r in master]
    items += [(n if labels else None, "PERIOD", r) for n, r in master[:2]]
    return VisionRows.from_json(
        {"rows": [{"label": lab, "column": col, "raw": raw} for lab, col, raw in items]}
    )


def learned(*samples: tuple[str, str, int, int]) -> dict[str, Any]:
    spec: dict[str, Any] | None = None
    for cash_in, cash_out, t_in, t_out in samples:
        spec, _ = learn_spec(spec, keno(cash_in, cash_out), {"in": t_in, "out": t_out})
    assert spec is not None
    return spec


TWO = (("6825.00", "2583.50", 6825, 2583), ("7380.00", "4884.10", 7380, 4884))


def test_learns_set_of_positions_across_columns() -> None:
    spec = learned(*TWO)
    pos_in, pos_out = spec["in"]["pos"], spec["out"]["pos"]
    # CASH IN có ở cả MASTER lẫn PERIOD với cùng số → giữ cả hai vị trí
    assert pos_in["keys"] == [["master", 0], ["period", 0]] and pos_in["n"] == 2
    assert pos_out["keys"] == [["master", 1], ["period", 1]]
    assert pos_in["sizes"] == {"master": [8], "period": [2]}
    assert ["dollar", "truncate"] in pos_out["combos"]


def test_predicts_unlabelled_rows_after_two_samples() -> None:
    vr = keno("6480.00", "4480.10", labels=False)
    one = learned(TWO[0])
    assert predict_position(one, vr, "in")[2] == "position_unconfirmed"
    spec = learned(*TWO)
    assert predict_position(spec, vr, "in")[1:] == (6480, "ok")
    raw, value, why = predict_position(spec, vr, "out")
    assert (raw, value, why) == ("4480.10", 4480, "ok")


def test_never_from_unlabelled_or_unnamed_columns() -> None:
    # Mẫu không nhãn không dạy vị trí
    spec: dict[str, Any] | None = None
    for _ in range(3):
        spec, _ = learn_spec(
            spec, keno("6480.00", "4480.10", labels=False), {"in": 6480, "out": 4480}
        )
    assert predict_position(spec, keno("1.00", "2.00", labels=False), "in")[2] == "no_position"
    # Cột không tên không có vị trí
    flat = VisionRows.from_json({"rows": [{"label": "TOTAL IN", "raw": "5.00"}]})
    spec2, _ = learn_spec(None, flat, {"in": 5, "out": 1})
    assert "pos" not in spec2["in"]


def test_cropped_column_is_refused() -> None:
    """Ảnh cắt mất dòng đầu cột: thứ tự lệch → không đề xuất (không trỏ nhầm sang CASHOUT)."""
    spec = learned(*TWO)
    vr = keno("6480.00", "4480.10", labels=False, cut_top=True)
    assert predict_position(spec, vr, "in")[2] == "column_size_changed"


def test_column_sizes_seen_in_confirmed_samples_are_allowed() -> None:
    """Vision có khi gộp giờ + ngày làm một dòng (8 → 7 dòng MASTER) mà vị trí vẫn đúng."""
    spec = learned(*TWO)
    rows = [r for r in keno("15225.00", "8168.55").rows if r["raw"] != "04/11/26"]
    spec, _ = learn_spec(spec, VisionRows(rows=rows), {"in": 15225, "out": 8168})
    assert spec["in"]["pos"]["sizes"]["master"] == [7, 8]
    assert predict_position(spec, keno("6480.00", "4480.10", labels=False), "in")[1] == 6480


def test_positions_must_agree() -> None:
    spec = learned(*TWO)
    rows = keno("6480.00", "4480.10", labels=False).rows
    rows[-2] = {**rows[-2], "raw": "6488.00"}  # PERIOD đọc khác MASTER
    assert predict_position(spec, VisionRows(rows=rows), "in")[2] == "position_conflict"


def test_conflicting_sample_relearns() -> None:
    spec = learned(*TWO)
    # Mẫu mới: IN nằm ở dòng 3 của MASTER (màn khác cùng template) → học lại, chưa đủ xác nhận
    vr = keno("1.00", "2583.50")
    spec2, _ = learn_spec(spec, vr, {"in": 14748, "out": 2583})
    assert spec2["in"]["pos"]["n"] == 1 and spec2["in"]["pos"]["keys"] == [["master", 2]]
    assert spec2["out"]["pos"]["n"] == 3


def test_apply_only_fills_missing_fields() -> None:
    spec = learned(*TWO)
    vr = keno("6480.00", "4480.10", labels=False)
    fields: dict[str, dict[str, Any]] = {
        "in": {"raw": None, "value": None, "status": "unreadable", "reasons": ["vision_null"]},
        "out": {"raw": "4480.10", "value": 4480, "status": "needs_review", "reasons": []},
    }
    check = run.apply_position_memory(fields, vr, spec, ["junk"])
    assert fields["in"]["value"] == 6480 and fields["in"]["status"] == "needs_review"
    assert fields["in"]["reasons"] == [
        "vision_proposed",
        "vision_position_memory",
        "ocr_not_corroborated",
    ]
    assert fields["out"]["reasons"] == []  # Vision đã đọc → không đụng tới
    assert check["passed"] and "out=vision_read" in check["detail"]


class KenoVision:
    """Vision giả: đọc trực tiếp không ra IN/OUT; đọc mọi dòng ra cột MASTER không nhãn."""

    def __init__(self) -> None:
        self.rows_calls = 0

    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> VisionReading:
        return VisionReading(None, None, variant)

    def read_rows(self, image: bytes) -> VisionRows:
        self.rows_calls += 1
        return keno("6480.00", "4480.10", labels=False)


def _pipeline(monkeypatch: Any, info: dict[str, TemplateInfo], vision: KenoVision) -> Any:
    lines = [tl("TERMINAL AUDIT", 0, 0, 200), tl("CASH IN", 0, 40)]
    monkeypatch.setattr(run.ocr, "available", lambda: True)
    monkeypatch.setattr(run.ocr, "read_text_lines", lambda image: lines)
    monkeypatch.setattr(run.screen, "decode", lambda image: object())
    monkeypatch.setattr(run.screen, "assess_quality", lambda _: run.screen.Quality(100, 0))
    return run.run_pipeline(b"image", "keno", vision=vision, template_info=info, shadow=False)


def test_seed_vision_path_uses_position_memory(monkeypatch: Any) -> None:
    vision = KenoVision()
    out = _pipeline(
        monkeypatch, {"seed:keno": TemplateInfo("t", "learning", learned(*TWO))}, vision
    )
    assert vision.rows_calls == 1
    assert out.decision == "needs_review"
    assert (out.fields["in"]["value"], out.fields["out"]["value"]) == (6480, 4480)
    assert "vision_position_memory" in out.fields["out"]["reasons"]
    assert any(c["check"] == "vision_position_memory" and c["passed"] for c in out.checks)
    assert out.vision is not None  # review dạy tiếp được vị trí


def test_seed_vision_path_without_memory_still_stores_rows(monkeypatch: Any) -> None:
    out = _pipeline(monkeypatch, {}, KenoVision())
    assert out.fields["in"]["value"] is None
    assert not any(c["check"] == "vision_position_memory" and c["passed"] for c in out.checks)
    assert out.vision is not None and len(out.vision["rows"]) == 10
