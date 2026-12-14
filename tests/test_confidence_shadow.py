"""ADR-019: chấm tin cậy v1 chạy bóng — Vision đọc mọi dòng, bộ nhớ theo tên dòng, đồng thuận."""

from decimal import Decimal
from typing import Any

from sqlalchemy import update

from specsnap.db.models import ExtractionResult, ScreenTemplate
from specsnap.learning.shadow_report import build_report, upper_bound
from specsnap.pipeline import run
from specsnap.pipeline.learned import TemplateInfo
from specsnap.pipeline.stub import PipelineOutput
from specsnap.pipeline.vision_rows import (
    VisionRows,
    apply_combo,
    combos_for,
    learn_spec,
    ocr_has,
    parse_raw,
    predict,
    score_shadow,
)
from tests.conftest import Env
from tests.test_learning_api import completed_job, review, screen


def rows(
    *items: tuple[str | None, str | None, str], guess: tuple[str, str] | None = None
) -> VisionRows:
    return VisionRows.from_json(
        {
            "rows": [{"label": lab, "column": col, "raw": raw} for lab, col, raw in items],
            "in_guess": guess[0] if guess else None,
            "out_guess": guess[1] if guess else None,
        }
    )


AUDIT = (("CASH IN", None, "6980.00"), ("CASHOUT", None, "4684.10"), ("NETHOLD", None, "2295.90"))


# ---------- số ----------
def test_parse_and_combos() -> None:
    assert parse_raw("4,684.10") == Decimal("4684.10")
    assert parse_raw("$6,520.00") == Decimal("6520.00")
    assert parse_raw("1.234.567") == Decimal("1234567")
    assert parse_raw("15:21:08") is None and parse_raw("abc") is None
    assert apply_combo("1914500", "cent", "keep") == Decimal("19145")
    assert apply_combo("4684.10", "cent", "keep") is None  # có phần lẻ thì không phải cent
    assert combos_for("4,684.10", Decimal(4684)) == {
        ("dollar", "truncate"),
        ("dollar", "round_half_up"),
    }
    assert ocr_has("$6,980.00", ["CASH IN 6980.00"]) and not ocr_has("698", ["6980.00"])


# ---------- bộ nhớ theo tên dòng ----------
def test_learn_spec_learns_then_narrows_and_predicts() -> None:
    truth = {"in": 6980, "out": 4684}
    spec, st = learn_spec(None, rows(*AUDIT), truth)
    assert st == "learned" and spec["samples"] == 1
    assert spec["in"]["keys"] == [["cash in", "", 0]]
    # Mẫu 2: Vision chép lệch chữ ("CASH lN"), đáp án .60 → chỉ còn cách cắt phần lẻ
    spec, st = learn_spec(
        spec,
        rows(("CASH lN", None, "7000.00"), ("CASHOUT", None, "5000.60")),
        {"in": 7000, "out": 5000},
    )
    assert st == "narrowed" and spec["out"]["combos"] == [["dollar", "truncate"]]
    raw, val, why = predict(
        spec, rows(("CASH IN", None, "7100.00"), ("CASHOUT", None, "5100.90")), "out"
    )
    assert (raw, val, why) == ("5100.90", Decimal(5100), "ok")


def test_learn_spec_ignores_unlabeled_rows_and_flags_ambiguity() -> None:
    spec, st = learn_spec(
        None, rows((None, None, "6980.00"), (None, None, "4684.10")), {"in": 6980, "out": 4684}
    )
    assert st == "unreadable" and "keys" not in (spec.get("in") or {})
    spec, _ = learn_spec(None, rows(*AUDIT), {"in": 6980, "out": 4684})
    dup = rows(("CASH IN", None, "1.00"), ("CASH IN", None, "2.00"), ("CASHOUT", None, "3.00"))
    assert predict(spec, dup, "in")[0] == "1.00"  # thứ tự trùng tên phân biệt được
    spec2 = {
        **spec,
        "in": {"keys": [["cash in", "", 0], ["cash in", "", 1]], "combos": [["dollar", "keep"]]},
    }
    assert predict(spec2, dup, "in")[2] == "row_ambiguous"


# ---------- luật đồng thuận ----------
def _ocr(i: Any, o: Any) -> dict[str, dict[str, Any]]:
    return {"in": {"value": i}, "out": {"value": o}}


def test_score_shadow_rules() -> None:
    spec, _ = learn_spec(None, rows(*AUDIT), {"in": 6980, "out": 4684})
    vr = rows(
        ("CASH IN", None, "7000.00"), ("CASHOUT", None, "5000.10"), guess=("7000.00", "5000.10")
    )
    texts = ["CASH IN", "7000.00", "CASHOUT", "5000.10"]
    sh = score_shadow(
        ocr_fields=_ocr(7000, 5000),
        vr=vr,
        spec=spec,
        template_source="learned:t:1",
        template_status="auto",
        ocr_texts=texts,
    )
    assert (
        sh["rules"] == ["A", "B", "S"]
        and sh["would_accept"]
        and sh["values"] == {"in": 7000, "out": 5000}
    )
    # OCR template trả sai → A/B trượt; S vẫn đạt (Vision theo tên dòng + token OCR)
    sh = score_shadow(
        ocr_fields=_ocr(7000, 2295),
        vr=vr,
        spec=spec,
        template_source="learned:t:1",
        template_status="learning",
        ocr_texts=texts,
    )
    assert (
        sh["rules"] == ["S"]
        and not sh["would_accept"]
        and sh["values"] == {"in": 7000, "out": 5000}
    )
    # Hai nguồn lệch nhau và OCR không có token của Vision → không đồng thuận
    sh = score_shadow(
        ocr_fields=_ocr(7000, 2295),
        vr=vr,
        spec=spec,
        template_source="learned:t:1",
        template_status="auto",
        ocr_texts=["7000.00", "2295.90"],
    )
    assert not sh["agree"] and sh["values"] is None
    # Số 0 không phải bằng chứng
    sh = score_shadow(
        ocr_fields=_ocr(0, 0),
        vr=rows(guess=("0", "0")),
        spec=None,
        template_source="seed:x",
        template_status="auto",
        ocr_texts=["0"],
    )
    assert not sh["agree"]
    # Màn hình lạ: không có template → chỉ ghi Vision, không chấm
    sh = score_shadow(
        ocr_fields=None,
        vr=vr,
        spec=None,
        template_source=None,
        template_status=None,
        ocr_texts=texts,
    )
    assert not sh["agree"] and sh["vision"] == "ok"


def test_report_bounds() -> None:
    assert upper_bound(0, 600) == 0.005
    ub = upper_bound(1, 100)
    assert ub is not None and 0.01 < ub < 0.06
    good = {
        "agree": True,
        "would_accept": True,
        "rules": ["A"],
        "values": {"in": 1, "out": 2},
        "vision": "ok",
    }
    rep = build_report(
        [("j1", good, {"in": 1, "out": 2}), ("j2", good, {"in": 1, "out": 3}), ("j3", good, None)]
    )
    assert (rep.with_shadow, rep.reviewed, rep.agree.n, rep.agree.wrong) == (3, 2, 2, 1)
    assert rep.agree.wrong_jobs == ["j2"]


# ---------- pipeline: chạy bóng không đổi quyết định ----------
class RowsVision:
    def __init__(self, vr: VisionRows | Exception) -> None:
        self.vr = vr

    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> Any:
        raise AssertionError("không dùng")

    def read_rows(self, image: bytes) -> VisionRows:
        if isinstance(self.vr, Exception):
            raise self.vr
        return self.vr


def test_finish_shadow_records_without_changing_decision() -> None:
    from concurrent.futures import Future

    spec, _ = learn_spec(None, rows(*AUDIT), {"in": 6980, "out": 4684})
    lines = screen("7000.00", "5000.10")
    fut: Future[VisionRows] = Future()
    fut.set_result(rows(("CASH IN", None, "7000.00"), ("CASHOUT", None, "5000.10")))
    out = PipelineOutput(decision="needs_review", fields=_ocr(7000, 5000))
    info = {"learned:t:1": TemplateInfo("t", "auto", spec)}
    run._finish_shadow(
        out, fut, None, ocr_fields=_ocr(7000, 5000), source="learned:t:1", info=info, lines=lines
    )
    assert out.decision == "needs_review"
    assert out.shadow is not None and out.shadow["would_accept"] is True
    assert out.vision is not None and len(out.vision["rows"]) == 2
    assert out.checks[-1]["check"] == "confidence_shadow" and out.checks[-1]["passed"] is True
    # Vision lỗi → chỉ ghi lại, job không hỏng
    fut2: Future[VisionRows] = Future()
    fut2.set_exception(RuntimeError("boom"))
    out2 = PipelineOutput(decision="needs_review", fields={})
    run._finish_shadow(out2, fut2, None, ocr_fields=None, source=None, info=None, lines=lines)
    assert out2.shadow is not None and out2.shadow["vision"] == "error:RuntimeError"
    assert out2.vision is None


def test_start_rows_skips_reader_without_read_rows() -> None:
    class Plain:
        def read(self, image: bytes, instructions: str, *, variant: str = "original") -> Any: ...

    assert run._start_rows(b"x", Plain()) is None
    fut = run._start_rows(b"x", RowsVision(rows(*AUDIT)))
    assert fut is not None and len(fut.result(timeout=5).rows) == 3


# ---------- học phía Vision qua review ----------
async def _job_with_vision(env: Env, org: str, vr: VisionRows, source: str | None) -> str:
    job = await completed_job(env, org, screen("6980.00", "4684.10"), source)
    async with env.sf() as s:
        await s.execute(
            update(ExtractionResult)
            .where(ExtractionResult.job_id == job)
            .values(vision=vr.to_json())
        )
        await s.commit()
    return job


async def test_review_learns_vision_spec_on_template(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job = await _job_with_vision(env, org, rows(*AUDIT), None)
    body = await review(env, key, job, {"values": {"in": 6980, "out": 4684}})
    assert body["learning"]["outcome"] == "learned" and body["learning"]["vision"] == "learned"
    async with env.sf() as s:
        tpl = await s.get(ScreenTemplate, body["learning"]["template_id"])
        assert tpl is not None
        assert tpl.settings["vision_spec"]["in"]["keys"] == [["cash in", "", 0]]
        assert tpl.settings["n"] == 10  # các khóa settings khác giữ nguyên (ADR-035: 10/10)


async def test_review_without_vision_rows_does_not_touch_spec(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job = await completed_job(env, org, screen("6980.00", "4684.10"), None)
    body = await review(env, key, job, {"values": {"in": 6980, "out": 4684}})
    assert "vision" not in body["learning"]
