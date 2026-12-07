"""ADR-017: gỡ mơ hồ khi học — khớp trọn nhãn, exclude_rows ngang điểm, tự sinh exclude_rows,
người dùng chọn ô qua `cells`. Dựng lại màn hình "RECORD > CURRENT DATA" (ảnh khách 2026-12-04)."""

from typing import Any

from specsnap.learning.derive import derive_field
from specsnap.learning.localize import localize
from specsnap.pipeline.locators import row_anchor
from specsnap.pipeline.run import extract_fields
from specsnap.pipeline.textlines import TextLine
from tests.conftest import Env
from tests.test_learning_api import completed_job, review


def tl(text: str, x: float, y: float, w: float = 120, h: float = 20) -> TextLine:
    return TextLine(text, 0.95, ((x, y), (x + w, y), (x + w, y + h), (x, y + h)))


def record_screen(
    total_in: str = "1906500", total_out: str = "1035600", coin_in: str = "19065"
) -> list[TextLine]:
    return [
        tl("RECORD > CURRENT DATA", 0, 0, 300),
        tl("CURRENT RECORD", 300, 60, 160),
        tl("TOTAL IN", 40, 100),
        tl(total_in, 320, 100),
        tl("TOTAL OUT", 40, 130),
        tl(total_out, 320, 130),
        tl("PERCENTAGE (%)", 40, 160),
        tl("54.31", 320, 160),
        tl("TOTAL IN COIN", 40, 210),
        tl(coin_in, 320, 210),
        tl("TOTAL OUT COIN", 40, 240),
        tl("0", 320, 240),
        tl("TOTAL ADD POINTS", 40, 290),
        tl("0", 320, 290),
        tl("TOTAL DROP POINTS", 40, 320),
        tl(total_out, 320, 320),
        tl("TOTAL TICKET OUT", 40, 370),
        tl("0", 320, 370),
    ]


def idx(lines: list[TextLine], text: str, y: float) -> int:
    return next(i for i, t in enumerate(lines) if t.text == text and t.y0 == y)


# ---------- locator ----------
def test_full_label_beats_substring_match() -> None:
    lines = record_screen()
    loc = row_anchor(lines, {"row_anchor": ["TOTAL IN"]})
    assert loc.line is not None and loc.line.text == "1906500"
    assert "ambiguous_row" not in loc.reasons
    loc = row_anchor(lines, {"row_anchor": ["TOTAL OUT"]})
    assert loc.line is not None and loc.line.text == "1035600" and loc.line.y0 == 130
    assert loc.reasons == []


def test_exclude_rows_wins_on_tie() -> None:
    lines = record_screen()
    spec = {"row_anchor": ["TOTAL IN COIN"], "exclude_rows": ["TOTAL IN"]}
    loc = row_anchor(lines, spec)
    assert loc.line is not None and loc.line.text == "19065"  # cụm loại trừ ngắn hơn: không loại
    spec = {"row_anchor": ["TOTAL IN"], "exclude_rows": ["TOTAL IN COIN"]}
    loc = row_anchor(lines, spec)
    assert loc.line is not None and loc.line.text == "1906500" and loc.reasons == []


def test_still_ambiguous_without_clear_full_match() -> None:
    # Hai dòng nhãn gần như nhau, giá trị khác: không có dòng khớp trọn nhãn rõ rệt → vẫn gắn cờ.
    lines = [
        tl("CASH IN A", 0, 0),
        tl("10.00", 300, 0),
        tl("CASH IN B", 0, 40),
        tl("20.00", 300, 40),
    ]
    loc = row_anchor(lines, {"row_anchor": ["CASH IN"]})
    assert "ambiguous_row" in loc.reasons


# ---------- localize / derive ----------
def test_localize_restricted_to_selected_line() -> None:
    lines = record_screen()
    assert localize(lines, 19065).status == "ambiguous"  # TOTAL IN ÷100 và TOTAL IN COIN
    r = localize(lines, 19065, line=idx(lines, "1906500", 100))
    assert r.status == "unique" and r.unit == "cent" and r.cell is not None
    assert localize(lines, 19065, line=idx(lines, "54.31", 160)).status == "none"


def test_derive_adds_rival_rows_to_exclude() -> None:
    lines = record_screen()
    cell = lines[idx(lines, "1906500", 100)]
    spec = derive_field(lines, cell, "unknown", "cent")
    assert spec is not None and spec["locator"] == "row_anchor"
    assert spec["row_anchor"] == ["TOTAL IN"] and "TOTAL IN COIN" in spec["exclude_rows"]
    assert "TOTAL OUT" not in spec["exclude_rows"]  # chỉ đối thủ vượt ngưỡng neo
    out_cell = lines[idx(lines, "1035600", 130)]
    out = derive_field(lines, out_cell, "unknown", "cent")
    assert out is not None and out["exclude_rows"] == ["TOTAL OUT COIN"]
    # Rule học áp sang màn hình cùng loại với số khác
    other = record_screen("2000000", "500000", "20000")
    got = extract_fields(other, {"fields": {"in": spec, "out": out}})
    assert (got["in"]["value"], got["out"]["value"]) == (20000, 5000)


# ---------- API: review với cells ----------
async def test_record_screen_learns_after_user_picks_cells(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    lines = record_screen()
    job1 = await completed_job(env, org, lines, None)

    first = await review(env, key, job1, {"values": {"in": 19065, "out": 10356}})
    assert first["learning"]["outcome"] == "ambiguous"
    cands = first["learning"]["candidates"]
    assert {c["row"] for c in cands["in"]} == {"TOTAL IN", "TOTAL IN COIN"}
    assert {c["row"] for c in cands["out"]} == {"TOTAL OUT", "TOTAL DROP POINTS"}
    pick_in = next(c for c in cands["in"] if c["row"] == "TOTAL IN")
    pick_out = next(c for c in cands["out"] if c["row"] == "TOTAL OUT")
    assert pick_in["units"] == ["cent"] and pick_in["text"] == "1906500"

    body: dict[str, Any] = {
        "values": {"in": 19065, "out": 10356},
        "cells": {"in": pick_in["line"], "out": pick_out["line"]},
    }
    second = await review(env, key, job1, body)
    assert second["learning"]["outcome"] == "learned"
    assert second["learning"]["reprocessed"] is True
    assert (second["fields"]["in"]["value"], second["fields"]["out"]["value"]) == (19065, 10356)
    tpl_id = second["learning"]["template_id"]

    # Ảnh sau cùng loại (worker match chọn template học) → xác nhận = củng cố
    job2 = await completed_job(env, org, record_screen(), f"learned:{tpl_id}:1")
    async with env.sf() as s:
        from specsnap.db.models import ExtractionResult

        res = await s.get(ExtractionResult, job2)
        assert res is not None
        res.fields = {"in": {"value": 19065}, "out": {"value": 10356}}
        await s.commit()
    third = await review(env, key, job2, {"confirmed": True})
    assert third["learning"]["outcome"] == "reinforced"


async def test_invalid_cells_are_rejected_without_recording(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    lines = record_screen()
    job = await completed_job(env, org, lines, None)
    url, h = f"/v1/extractions/{job}/review", env.auth(key)
    vals = {"in": 19065, "out": 10356}

    pct = idx(lines, "54.31", 160)
    r = await env.client.post(url, json={"values": vals, "cells": {"in": pct}}, headers=h)
    assert r.status_code == 400 and r.json()["error"]["param"] == "cells.in"
    r = await env.client.post(url, json={"values": vals, "cells": {"out": 999}}, headers=h)
    assert r.status_code == 400 and r.json()["error"]["param"] == "cells.out"
    same = idx(lines, "1906500", 100)
    r = await env.client.post(
        url, json={"values": vals, "cells": {"in": same, "out": same}}, headers=h
    )
    assert r.status_code == 400
    r = await env.client.post(url, json={"values": vals, "cells": {"x": 1}}, headers=h)
    assert r.status_code == 400 and r.json()["error"]["param"] == "cells"

    got = (await env.client.get(f"/v1/extractions/{job}", headers=h)).json()
    assert got["review"]["status"] != "done"  # không ghi review khi cells sai
