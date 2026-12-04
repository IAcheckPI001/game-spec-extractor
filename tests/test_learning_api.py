from datetime import timedelta
from typing import Any

from sqlalchemy import select

from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionResult, TemplateSample
from specsnap.pipeline.learned import lines_to_json
from specsnap.pipeline.textlines import TextLine
from tests.conftest import Env


def tl(text: str, x: float, y: float, w: float = 80, h: float = 20) -> TextLine:
    return TextLine(text, 0.95, ((x, y), (x + w, y), (x + w, y + h), (x, y + h)))


def screen(
    in_v: str, out_v: str, in_label: str = "CASH IN", out_label: str = "CASHOUT"
) -> list[TextLine]:
    return [
        tl("TERMINAL AUDIT", 0, 0, 200),
        tl(in_label, 0, 40),
        tl(in_v, 300, 40),
        tl(out_label, 0, 80),
        tl(out_v, 300, 80),
        tl("NETHOLD", 0, 120),
        tl("2295.90", 300, 120),
    ]


async def completed_job(
    env: Env, org_id: str, lines: list[TextLine] | None, source: str | None
) -> str:
    job_id = await env.insert_job(
        org_id,
        status="completed",
        decision="needs_review",
        confirmation_required=True,
        expires_at=utcnow() + timedelta(days=1),
    )
    async with env.sf() as s:
        s.add(
            ExtractionResult(
                job_id=job_id,
                fields={},
                text_lines=lines_to_json(lines) if lines is not None else None,
                profile_source=source,
            )
        )
        await s.commit()
    return job_id


async def review(env: Env, key: str, job_id: str, body: dict[str, Any]) -> dict[str, Any]:
    r = await env.client.post(f"/v1/extractions/{job_id}/review", json=body, headers=env.auth(key))
    assert r.status_code == 200, r.text
    out: dict[str, Any] = r.json()
    return out


async def test_unknown_screen_learns_template_then_reinforces_to_auto(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job1 = await completed_job(env, org, screen("6980.00", "4684.10"), None)
    body = await review(env, key, job1, {"values": {"in": 6980, "out": 4684}})
    assert body["learning"]["outcome"] == "learned"
    tpl_id = body["learning"]["template_id"]
    assert body["screen"]["template_status"] == "learning"

    # Xử lý lại cùng ảnh bằng template vừa học: revision 2, số máy đọc == số đã xác nhận
    assert body["learning"]["reprocessed"] is True and body["revision"] == 2
    assert body["fields"]["in"]["value"] == 6980
    # 4684.10: phần lẻ < .50 chưa phân biệt được truncate/round → giữ số lẻ + cờ, không tự chọn
    assert body["fields"]["out"]["value"] == "4684.10"
    assert "rounding_unknown" in body["fields"]["out"]["reasons"]
    assert "reprocessed_after_learning" in body["fields"]["in"]["reasons"]
    assert body["screen"]["confirmation_required"] is True  # cần xác nhận lại kết quả mới
    assert any(c["check"] == "reprocessed" for c in body["checks"])
    # Gửi lại đúng số cũ (4684 ≈ 4684.10 sau làm tròn) = xác nhận, không học lại / lặp xử lý lại
    again = await review(env, key, job1, {"values": {"in": 6980, "out": 4684}})
    assert again["learning"]["outcome"] == "reinforced" and again["revision"] == 2

    # 5 lần xác nhận đúng liên tiếp → auto
    last: dict[str, Any] = {}
    for i in range(5):
        job = await completed_job(
            env, org, screen(f"{1000 + i}.00", f"{500 + i}.20"), f"learned:{tpl_id}:1"
        )
        # số hệ thống trả trong fields để xác nhận
        async with env.sf() as s:
            res = await s.get(ExtractionResult, job)
            assert res is not None
            res.fields = {"in": {"value": 1000 + i}, "out": {"value": 500 + i}}
            await s.commit()
        last = await review(env, key, job, {"confirmed": True})
        assert last["learning"]["outcome"] == "reinforced"
    assert last["screen"]["template_status"] == "auto"

    listing = (await env.client.get("/v1/admin/templates", headers=env.auth(key))).json()
    t = next(x for x in listing["data"] if x["id"] == tpl_id)
    assert t["status"] == "auto" and t["origin"] == "learned"


async def test_value_not_on_screen_is_not_learned(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job = await completed_job(env, org, screen("6980.00", "4684.10"), None)
    body = await review(
        env, key, job, {"values": {"in": 6980, "out": 99999}}
    )  # 99999 không có trên màn
    assert body["learning"]["outcome"] == "unlocalized"
    assert body["learning"]["template_id"] is None
    async with env.sf() as s:
        samples = (await s.execute(select(TemplateSample))).scalars().all()
    assert [x.status for x in samples] == ["unlocalized"]


async def test_no_text_lines_is_unlocalized(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job = await completed_job(env, org, None, None)
    body = await review(env, key, job, {"values": {"in": 1, "out": 2}})
    assert body["learning"]["outcome"] == "unlocalized"


async def test_ambiguous_value_is_not_learned(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    lines = screen("6980.00", "4684.10") + [tl("6980.00", 500, 40)]  # cùng số hai ô
    job = await completed_job(env, org, lines, None)
    body = await review(env, key, job, {"values": {"in": 6980, "out": 4684}})
    assert body["learning"]["outcome"] == "ambiguous"


async def test_correction_failing_regression_is_conflict(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job1 = await completed_job(env, org, screen("6980.00", "4684.10"), None)
    tpl_id = (await review(env, key, job1, {"values": {"in": 6980, "out": 4684}}))["learning"][
        "template_id"
    ]
    # Ảnh cùng template nhưng nhãn dòng khác → quy tắc mới (neo "TOTAL IN") không giải thích mẫu cũ
    job2 = await completed_job(
        env, org, screen("100.00", "50.00", "TOTAL IN", "TOTAL OUT"), f"learned:{tpl_id}:1"
    )
    body = await review(env, key, job2, {"values": {"in": 100, "out": 50}})
    assert body["learning"]["outcome"] == "conflict"
    async with env.sf() as s:
        statuses = {x.job_id: x.status for x in (await s.execute(select(TemplateSample))).scalars()}
    assert statuses[job2] == "conflict"


async def test_seed_template_confirm_counts_but_is_not_edited(env: Env) -> None:
    org = await env.make_org()
    key = await env.make_key(org_id=org)
    job = await completed_job(env, org, screen("6980.00", "4684.10"), "seed:keno")
    async with env.sf() as s:
        res = await s.get(ExtractionResult, job)
        assert res is not None
        res.fields = {"in": {"value": 6980}, "out": {"value": 4684}}
        await s.commit()
    assert (await review(env, key, job, {"confirmed": True}))["learning"]["outcome"] == "reinforced"
    job2 = await completed_job(env, org, screen("6980.00", "4684.10"), "seed:keno")
    body = await review(env, key, job2, {"values": {"in": 6980, "out": 4684}})
    assert body["learning"]["outcome"] == "recorded"
