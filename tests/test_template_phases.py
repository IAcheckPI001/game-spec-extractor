"""ADR-035: `learning` có Vision, `auto` chỉ OCR và tự duyệt; sửa khi `auto` → `relearning`."""

from typing import Any

from specsnap.db.models import ExtractionResult, ScreenTemplate
from specsnap.learning import service
from specsnap.pipeline import run
from specsnap.pipeline.learned import TemplateInfo
from specsnap.pipeline.vision_rows import VisionRows
from tests.conftest import Env
from tests.test_learning_api import completed_job, review, screen, tl
from tests.test_row_memory import LOL_ROWS


class RowsVision:
    """Vision giả chỉ đọc mọi dòng; đếm số lần gọi."""

    def __init__(self, vr: VisionRows) -> None:
        self.vr = vr
        self.calls = 0

    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> Any:
        raise AssertionError("template OCR không gọi Vision đọc IN/OUT")

    def read_rows(self, image: bytes) -> VisionRows:
        self.calls += 1
        return self.vr


LOL_LINES = [
    tl("TOTAL BILLS IN $", 20, 100),
    tl("2917", 260, 100),
    tl("TOTAL HANDPAYS", 20, 200),
    tl("200179", 260, 200),
]


def _clean() -> dict[str, dict[str, Any]]:
    return {
        "in": {"value": 1, "reasons": [], "bbox": [0, 0, 1, 1]},
        "out": {"value": 2, "reasons": [], "bbox": [0, 5, 1, 6]},
    }


def _gate(fields: dict[str, dict[str, Any]], **kw: Any) -> str | None:
    args: dict[str, Any] = {
        "source": "learned:t:1",
        "use_vision": False,
        "status": "auto",
        "auto_reasons": ["screen_auto_matched"],
        "audit_rate": 0.0,
    }
    return run.template_gate(fields, **{**args, **kw})


def test_gate_by_template_status() -> None:
    assert _gate(_clean()) == "accept"
    assert _gate(_clean(), auto_reasons=[]) == "accept"  # theo label client gửi
    assert _gate(_clean(), status="learning") == "learning"
    assert _gate(_clean(), status="relearning") == "learning"
    assert _gate(_clean(), status=None, source="seed:lol") == "learning"  # seed chưa có bản ghi
    assert _gate(_clean(), use_vision=True) is None  # keno: số do Vision đọc
    assert _gate(_clean(), source="generic") is None
    assert _gate(_clean(), source="shared_labels") is None


def test_auto_gate_requires_clean_direct_extraction() -> None:
    rounding = _clean()
    rounding["out"]["reasons"] = ["rounding_unknown"]
    assert _gate(rounding) == "low_confidence"
    missing = _clean()
    missing["in"]["value"] = None
    assert _gate(missing) == "low_confidence"
    same_cell = _clean()
    same_cell["out"]["bbox"] = same_cell["in"]["bbox"]
    assert _gate(same_cell) == "low_confidence"
    assert _gate(_clean(), auto_reasons=["screen_auto_matched", "title_anchor"]) == (
        "low_confidence"
    )
    assert run.template_gate(
        _clean(),
        source="learned:t:1",
        use_vision=False,
        status="auto",
        auto_reasons=[],
        audit_rate=0.05,
        rng=lambda: 0.01,
    ) == ("audit")


def _patch_ocr(monkeypatch: Any) -> None:
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {"lol": [run.compute(LOL_LINES)]})
    monkeypatch.setattr(run.ocr, "available", lambda: True)
    monkeypatch.setattr(run.ocr, "read_text_lines", lambda image: LOL_LINES)
    monkeypatch.setattr(run.screen, "decode", lambda image: object())
    monkeypatch.setattr(run.screen, "assess_quality", lambda _: run.screen.Quality(100, 0))


def test_auto_template_accepts_with_ocr_only(monkeypatch: Any) -> None:
    _patch_ocr(monkeypatch)
    vision = RowsVision(LOL_ROWS)
    out = run.run_pipeline(
        b"img", "lol", vision=vision, template_info={"seed:lol": TemplateInfo("t", "auto")}
    )
    assert out.decision == "accepted" and out.confirmation_required is False
    assert out.confirmation_reason is None
    assert out.final == {"in": 2917, "out": 2001, "source": "auto"}
    assert {f["status"] for f in out.fields.values()} == {"accepted"}
    assert "pipeline_v1_unscored" not in out.fields["in"]["reasons"]
    assert out.vision is None and vision.calls == 0  # auto: không gọi Vision
    assert any(c["check"] == "template_gate" and c["passed"] for c in out.checks)


def test_hint_cannot_bypass_disagreeing_matcher(monkeypatch: Any) -> None:
    _patch_ocr(monkeypatch)
    monkeypatch.setattr(run, "load_fingerprint_store", lambda: {"other": [run.compute(LOL_LINES)]})
    vision = RowsVision(LOL_ROWS)
    out = run.run_pipeline(
        b"img",
        "lol",
        vision=vision,
        shadow=True,
        template_info={"seed:lol": TemplateInfo("t", "auto")},
        audit_rate=1,
    )
    assert out.decision == "needs_review" and out.confirmation_reason == "low_confidence"
    assert "label_mismatch" in out.fields["out"]["reasons"] and vision.calls == 0


def test_learning_template_adds_vision_and_needs_review(monkeypatch: Any) -> None:
    _patch_ocr(monkeypatch)
    vision = RowsVision(LOL_ROWS)
    out = run.run_pipeline(
        b"img", "lol", vision=vision, template_info={"seed:lol": TemplateInfo("t", "learning")}
    )
    assert out.decision == "needs_review" and out.confirmation_reason == "learning"
    assert out.fields["in"]["value"] == 2917  # số vẫn do OCR template đọc
    assert out.vision is not None and vision.calls == 1
    assert out.final is None


def test_audit_sample_keeps_review_and_reads_vision(monkeypatch: Any) -> None:
    _patch_ocr(monkeypatch)
    monkeypatch.setattr(run.random, "random", lambda: 0.0)
    vision = RowsVision(LOL_ROWS)
    out = run.run_pipeline(
        b"img",
        "lol",
        vision=vision,
        template_info={"seed:lol": TemplateInfo("t", "auto")},
        audit_rate=0.05,
    )
    assert out.decision == "needs_review" and out.confirmation_reason == "audit_sample"
    assert out.vision is not None and vision.calls == 1


def _tpl(status: str, outcomes: list[str] | None = None) -> ScreenTemplate:
    return ScreenTemplate(
        id="tpl_x",
        origin="learned",
        status=status,
        fingerprint={},
        settings={"n": service.DEFAULT_N, "k": service.DEFAULT_K},
        recent_outcomes=outcomes or [],
    )


def test_promote_needs_ten_confirms_then_relearn_three() -> None:
    tpl = _tpl("learning", ["correct"])
    for _ in range(9):
        service._push(tpl, "confirm")
        service._maybe_promote(tpl)
    assert tpl.status == "learning"
    service._push(tpl, "confirm")
    service._maybe_promote(tpl)
    assert tpl.status == "auto"
    # Người dùng sửa khi đã auto → relearning, chỉ cần 3/3 để quay lại auto
    service._push(tpl, "correct")
    service._demote(tpl)
    assert tpl.status == "relearning"
    for _ in range(2):
        service._push(tpl, "confirm")
        service._maybe_promote(tpl)
    assert tpl.status == "relearning"
    service._push(tpl, "confirm")
    service._maybe_promote(tpl)
    assert tpl.status == "auto"
    learning = _tpl("learning")
    service._demote(learning)
    assert learning.status == "learning"


async def test_confirming_vision_proposal_is_not_counted(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job1 = await completed_job(env, org, screen("6980.00", "4684.10"), None)
    tid = (await review(env, key, job1, {"values": {"in": 6980, "out": 4684}}))["learning"][
        "template_id"
    ]
    job2 = await completed_job(env, org, screen("7000.00", "4700.10"), f"learned:{tid}:1")
    async with env.sf() as s:
        res = await s.get(ExtractionResult, job2)
        assert res is not None
        res.fields = {
            "in": {"value": 7000, "reasons": ["vision_proposed"]},
            "out": {"value": 4700, "reasons": []},
        }
        await s.commit()
    body = await review(env, key, job2, {"confirmed": True})
    assert body["learning"]["outcome"] == "reinforced"
    async with env.sf() as s:
        tpl = await s.get(ScreenTemplate, tid)
        assert tpl is not None and tpl.recent_outcomes == []
        assert body["learning"]["reason"] == "not_ocr_prediction"
