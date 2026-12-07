from typing import Any

import pytest

from specsnap.pipeline import run
from specsnap.pipeline.fingerprint import compute
from specsnap.pipeline.generic_vision import GENERIC_VISION_PROFILE
from specsnap.pipeline.learned import LearnedTemplate, TemplateInfo
from specsnap.pipeline.locators import next_to_label
from specsnap.pipeline.textlines import TextLine
from specsnap.pipeline.vision_rows import VisionRows
from tests.test_confidence_shadow import RowsVision
from tests.test_learning_api import tl


def bill_lines(out: str = "4403") -> list[TextLine]:
    return [
        tl("ACI", 0, 10),
        tl("0", 100, 10),
        tl("Coinin", 200, 10),
        tl("4612", 300, 10),
        tl("A", 400, 10),
        tl("15819", 500, 10),
        tl("ACO", 0, 50),
        tl(out, 100, 50),
        tl("Ticket out", 200, 50),
        tl("0", 300, 50),
        tl("B", 400, 50),
        tl("15610", 500, 50),
    ]


def mapping(out: str = "aco") -> dict[str, Any]:
    return {
        f: {
            "keys": [[label, "", 0]],
            "combos": [["dollar", "keep"], ["dollar", "truncate"]],
        }
        for f, label in (("in", "coin in"), ("out", out))
    }


def tied_templates(
    lines: list[TextLine], memories: list[dict[str, Any] | None]
) -> tuple[list[LearnedTemplate], dict[str, TemplateInfo]]:
    templates = [LearnedTemplate(str(i), 1, (compute(lines),), {}) for i in range(len(memories))]
    info = {
        t.key: TemplateInfo(t.id, "auto", mem) for t, mem in zip(templates, memories, strict=True)
    }
    return templates, info


def test_first_pass_uses_shared_labels_without_assigning_a_template(monkeypatch: Any) -> None:
    lines = bill_lines()
    templates, info = tied_templates(lines, [mapping(), mapping(), mapping()])
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {})
    monkeypatch.setattr(run.ocr, "available", lambda: True)
    monkeypatch.setattr(run.ocr, "read_text_lines", lambda image: lines)
    monkeypatch.setattr(run.screen, "decode", lambda image: object())
    monkeypatch.setattr(run.screen, "assess_quality", lambda _: run.screen.Quality(100, 0))
    out = run.run_pipeline(
        b"image",
        None,
        match_select=True,
        learned=templates,
        template_info=info,
        vision=RowsVision(VisionRows(in_guess="4612", out_guess="4403")),
        shadow=True,
    )
    assert (out.fields["in"]["value"], out.fields["out"]["value"]) == (4612, 4403)
    assert out.fields["out"]["bbox"] == [100, 50, 180, 70]
    assert out.profile_source == "shared_labels" and out.decision == "needs_review"
    assert out.shadow and not out.shadow["would_accept"] and not out.shadow["agree"]
    assert [c["check"] for c in out.checks][-3:] == [
        "screen_match",
        "shared_labels",
        "confidence_shadow",
    ]


@pytest.mark.parametrize(
    "obstacle",
    [
        "other_label",
        "missing_memory",
        "column",
        "occurrence",
        "two_keys",
        "unit",
        "rounding",
        "missing_cell",
        "duplicate_label",
    ],
)
def test_incomplete_agreement_falls_back(monkeypatch: Any, obstacle: str) -> None:
    lines = bill_lines("4403.70" if obstacle == "rounding" else "4403")
    if obstacle == "missing_cell":
        lines.pop(7)  # the next token after ACO is now Ticket out
    if obstacle == "duplicate_label":
        lines += [tl("ACO", 0, 100), tl("4403", 100, 100)]
    other = mapping("ticket out" if obstacle == "other_label" else "aco")
    if obstacle == "column":
        other["out"]["keys"][0][1] = "master"
    if obstacle == "occurrence":
        other["out"]["keys"][0][2] = 1
    if obstacle == "two_keys":
        other["out"]["keys"].append(["ticket out", "", 0])
    if obstacle == "unit":
        other["out"]["combos"] = [["cent", "keep"]]
    memories = [mapping(), mapping(), None if obstacle == "missing_memory" else other]
    templates, info = tied_templates(lines, memories)
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {})
    profile, _, _, source = run.select_profile(lines, None, templates, template_info=info)
    assert profile is source is None
    profile, _, _, source = run.select_profile(
        lines, RowsVision(VisionRows()), templates, template_info=info
    )
    assert profile is GENERIC_VISION_PROFILE and source == "generic"


def test_next_to_label_handles_split_and_inline_labels_without_partial_matches() -> None:
    lines = [tl("Coin", 0, 0, 35), tl("in: 123", 40, 0), tl("A", 300, 0), tl("456", 400, 0)]
    loc = next_to_label(lines, {"label": "coin in"})
    assert loc.line and loc.line.text == "123" and loc.line.box == lines[1].box
    assert next_to_label(lines, {"label": "in"}).line is None
    assert next_to_label([tl("ACO", 0, 0), tl("999", 90, 50)], {"label": "aco"}).line is None
    assert next_to_label([tl("ACO", 0, 0), tl("B15610", 90, 0)], {"label": "aco"}).line is None
