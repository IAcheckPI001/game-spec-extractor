"""Regression cases for damaged row labels, split titles and pixel tables (ADR-037)."""

import cv2
import numpy as np
import pytest

from specsnap.pipeline import ocr, run
from specsnap.pipeline import pixel_column as pc
from specsnap.pipeline.fingerprint import compute
from specsnap.pipeline.learned import TemplateInfo, lines_from_json, lines_to_json
from specsnap.pipeline.locators import row_anchor
from specsnap.pipeline.match import MatchResult
from tests.test_learning_api import tl


def gate(fields, source, reasons=()):
    return run.template_gate(
        fields, source=source, status="auto", use_vision=False, auto_reasons=reasons, audit_rate=0
    )


def bills(label="IQIAL BILLS", above="TOTAL DROP BOX", y=45):
    return [
        tl(above, 0, 20, 154),
        tl("123456", 200, 20),
        tl(label, 0, y, 120),
        tl("IN", 130, y, 24),
        tl("3210", 200, y),
        tl("TOTAL HANDPAYS", 0, 90, 154),
        tl("45001", 200, 90),
    ]


def test_suffix_recovers_only_the_adjacent_cell_and_prevents_auto():
    profile = run.load_profile("lol")
    fields = run.extract_fields(bills(), profile)
    assert fields["in"]["value"] == 3210
    assert fields["in"]["reasons"] == ["weak_row_anchor"]
    assert fields["out"]["value"] == 450
    assert gate(fields, "seed:lol") == "low_confidence"
    direct = run.extract_fields(bills("TOTAL BILLS", "UNRELATED"), profile)
    assert direct["in"]["value"] == 3210
    assert gate(direct, "seed:lol") == "accept"


def test_suffix_rejects_wrong_context_multiple_values_and_duplicate_hits():
    spec = run.load_profile("lol")["fields"]["in"]
    for lines in (
        bills(above="TOTAL HANDPAYS"),
        bills()[2:],
        bills(y=64),
        bills(label="IQIAL COINS"),
        [*bills(), tl("999", 310, 45)],
    ):
        assert row_anchor(lines, spec).line is None
    repeated = [
        *bills(),
        tl("TOTAL DROP BOX", 0, 130),
        tl("IQIAL BILLS IN", 0, 155),
        tl("4321", 200, 155),
    ]
    assert row_anchor(repeated, spec).reasons == ["ambiguous_row"]


def test_close_seed_requires_unique_title_and_clean_pair(monkeypatch):
    result = MatchResult(
        None, 0.8, "learned:x:1", 0.77, "ambiguous", {"learned:x:1": 0.8, "lol": 0.77, "keno": 0.65}
    )
    monkeypatch.setattr(run, "match", lambda *_: result)
    lines = [tl("ISC CREDIT METER", 0, -15), *bills("TOTAL BILLS")]
    profile, reasons, _, source = run.select_profile(lines, None)
    assert source == "seed:lol" and "title_anchor" in reasons
    assert gate(run.extract_fields(lines, profile), source, reasons) == "low_confidence"
    assert run.title_anchor_rescue(lines[:-1], result, {}, True) is None
    assert run.title_anchor_rescue([*lines, tl("TERMINAL AUDIT", 0, 180)], result, {}, True) is None
    result.scores["lol"] = 0.6
    assert run.title_anchor_rescue(lines, result, {}, True) is None


def test_split_title_and_clipped_title_need_distinct_evidence():
    result = MatchResult(None, 0.59, "keno", 0.3, "below_threshold", {"keno": 0.59})
    lines = [tl("VERSION", 0, 0), tl("TERNINAL", 175, 0), tl("AUDI", 260, 0), tl("MASTER", 120, 30)]
    assert run.title_anchor_rescue(lines, result, {}, False)[1] == "seed:keno"
    assert run.title_anchor_rescue(lines[:2] + lines[3:], result, {}, True) is None
    result.scores["keno"] = result.score = 0.41
    markers = [
        tl("HASTER", 120, 20),
        tl("LEISURE", 0, 50),
        tl("PRINT", 0, 80),
        tl("TICKET", 0, 110),
    ]
    assert run.title_anchor_rescue(markers, result, {}, False)[1] == "seed:keno"
    for n in range(len(markers)):
        assert run.title_anchor_rescue(markers[:n] + markers[n + 1 :], result, {}, True) is None


def table():
    image = np.zeros((180, 330, 3), dtype=np.uint8)
    for x in (84, 232):
        image[46:120, x : x + 4] = (0, 220, 0)
    for i in range(6):
        image[48 + 12 * i : 58 + 12 * i, 133:212] = (45, 200, 200)
    return image, [tl("MASTER", 120, 20, 80, 15)]


def read_batch(images):
    assert len(images) == 12
    return [("8123.00", 0.98)] * 6 + [("605.50", 0.99)] * 6


def test_column_requires_tagged_cells_and_independent_row_evidence(monkeypatch):
    profile = run.load_profile("keno")
    img, headers = table()
    monkeypatch.setattr(ocr, "recognize_cells", read_batch)
    cells = pc.recognize_column(img, headers, profile["fields"])
    assert [c.cell for c in cells] == [("MASTER", 0), ("MASTER", 1)]
    assert cells[0].cy < cells[1].cy
    lines = headers + cells
    stored = lines_to_json(lines)
    assert lines_to_json(lines_from_json(stored)) == stored
    assert compute(lines) == compute(headers)
    fields = run.extract_fields(lines, profile)
    assert fields["in"]["value"] == 8123
    assert fields["out"]["raw"] == "605.50"
    assert "rounding_unknown" in fields["out"]["reasons"]
    assert "column_position" in fields["in"]["reasons"]
    override = run.apply_overrides(profile, {"out": {"rounding": "none"}})
    assert gate(run.extract_fields(lines, override), "seed:keno") == "low_confidence"
    labels = [tl("CASH IN", 2, 48, 62, 10), tl("CASHOUT", 2, 60, 62, 10)]
    verified = run.extract_fields(lines + labels, override)
    assert gate(verified, "seed:keno") == "accept"
    assert run.extract_fields(labels + [tl("8123.00", 110, 48)], profile)["in"]["value"] is None
    duplicate = run.extract_fields(lines + cells, profile)
    assert "ambiguous_row" in duplicate["in"]["reasons"]


def test_incomplete_grid_or_conflict_discards_both_cells(monkeypatch):
    specs = run.load_profile("keno")["fields"]
    image, headers = table()
    monkeypatch.setattr(ocr, "recognize_cells", lambda _: pytest.fail("invalid geometry"))
    for bad in ([], headers * 2, [tl("PERIOD", 120, 20, 80, 15)]):
        assert not pc.recognize_column(image, bad, specs)
    for part in (np.s_[60:70, 133:212], np.s_[46:120, 84:88], np.s_[48:58, 133:212]):
        broken = image.copy()
        broken[part] = 0
        assert not pc.recognize_column(broken, headers, specs)
    monkeypatch.setattr(
        ocr, "recognize_cells", lambda images: read_batch(images)[:-1] + [("605.51", 0.91)]
    )
    assert not pc.recognize_column(image, headers, specs)


def test_consensus_requires_actual_repeated_valid_read_without_strong_rival():
    fmt = run.load_profile("keno")["fields"]["in"]["raw_format"]
    votes = [("50.20", 0.91)] * 3
    assert pc.consensus(votes + [("5O.20", 0.99)], fmt)[0] == "50.20"
    assert not pc.consensus(votes[:2], fmt)
    assert not pc.consensus(votes + [("50.25", 0.79)] * 2, fmt)
    assert not pc.consensus([("50.20", 0.75)] * 5, fmt)
    assert not pc.consensus([("5020", 0.99)] * 5, fmt)


@pytest.mark.parametrize("complete", [True, False])
def test_auto_never_uses_vision_for_uncertain_column(monkeypatch, complete):
    image, headers = table()
    monkeypatch.setattr(ocr, "read_text_lines", lambda _: headers)
    monkeypatch.setattr(ocr, "available", lambda: True)
    monkeypatch.setattr(ocr, "recognize_cells", read_batch if complete else lambda _: [])
    monkeypatch.setattr(run, "shadow_match", lambda *_: {"passed": True})
    result = run.run_pipeline(
        cv2.imencode(".png", image)[1].tobytes(),
        "keno",
        vision=object(),
        template_info={"seed:keno": TemplateInfo("k", "auto")},
    )
    assert result.decision == "needs_review"
    assert result.confirmation_reason == "low_confidence"
    assert bool(result.ocr_prediction["values"]) is complete
    assert not result.candidates
