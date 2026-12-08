from sqlalchemy import func, select

from specsnap.db.models import ExtractionResult, Organization, ScreenTemplate, TemplateSample
from tests.conftest import Env
from tests.test_learning_api import completed_job, review, screen


async def test_shared_threshold_requires_operator_and_applies_on_next_confirm(env: Env) -> None:
    org = await env.make_org()
    admin = await env.make_key(org_id=org)
    operator = await env.make_key(org_id=org, scopes=["templates:configure"])
    job = await completed_job(env, org, screen("6980.00", "4684.10"), None)
    first = await review(env, admin, job, {"values": {"in": 6980, "out": 4684}})
    tid = first["learning"]["template_id"]
    url = f"/v1/admin/templates/{tid}/settings"
    policy = {"k": 1, "n": 2}
    assert (await env.client.put(url, headers=env.auth(admin), json=policy)).status_code == 403
    grant = await env.client.post(
        "/v1/admin/api-keys",
        headers=env.auth(admin),
        json={"name": "test", "scopes": ["templates:configure"]},
    )
    assert grant.status_code == 403
    for bad in [
        {"k": 0, "n": 1},
        {"k": 2, "n": 1},
        {"k": 1, "n": 51},
        {"k": True, "n": 2},
        {"k": 1},
        {"k": 1, "n": 2, "status": "auto"},
    ]:
        assert (await env.client.put(url, headers=env.auth(operator), json=bad)).status_code == 400
    missing = await env.client.put(
        "/v1/admin/templates/missing/settings", headers=env.auth(operator), json=policy
    )
    assert missing.status_code == 404
    async with env.sf() as session:
        tpl = await session.get(ScreenTemplate, tid)
        assert tpl is not None
        tpl.settings = {**tpl.settings, "vision_spec": {}}
        await session.commit()
    for _ in range(2):
        r = await env.client.put(url, headers=env.auth(operator), json=policy)
        assert r.status_code == 200 and r.json() == {"template_id": tid, **policy}
    async with env.sf() as session:
        tpl = await session.get(ScreenTemplate, tid)
        assert tpl is not None and tpl.status == "learning" and "vision_spec" in tpl.settings
    updated = await review(env, admin, job, {"confirmed": True})
    assert (
        updated["learning"]["template_status"] == "auto" and updated["decision"] == "needs_review"
    )


async def test_pause_is_org_scoped_and_preserves_human_review(env: Env) -> None:
    org = await env.make_org()
    admin = await env.make_key(org_id=org)
    client = await env.make_key(org_id=org, scopes=["reviews:write"])
    other_org = await env.make_org("other")
    other = await env.make_key(org_id=other_org)
    async with env.sf() as session:
        organization = await session.get(Organization, org)
        assert organization is not None
        organization.settings = {"allow_external_llm": False}
        await session.commit()
    path = "/v1/admin/learning"
    assert (
        await env.client.patch(path, headers=env.auth(client), json={"enabled": False})
    ).status_code == 403
    for bad in [{}, {"enabled": "false"}, {"enabled": False, "org_id": other_org}]:
        assert (await env.client.patch(path, headers=env.auth(admin), json=bad)).status_code == 400
    lines = screen("6980.00", "4684.10")
    job = await completed_job(env, org, lines, None)
    values = {"in": 6980, "out": 4684}
    first = await review(env, client, job, {"values": values})
    for _ in range(2):
        r = await env.client.patch(path, headers=env.auth(admin), json={"enabled": False})
        assert r.status_code == 200 and r.json() == {"org_id": org, "enabled": False}
    paused = await review(env, client, job, {"values": {"in": 7000, "out": 4684}})
    assert paused["learning"]["outcome"] == "learning_disabled"
    assert paused["review"]["status"] == "done" and not paused["screen"]["confirmation_required"]
    assert paused["result"] == {"in": 7000, "out": 4684, "source": "human"}
    async with env.sf() as session:
        res = await session.get(ExtractionResult, job)
        assert res is not None and res.screen_group_key is None
        tpl = await session.get(ScreenTemplate, first["learning"]["template_id"])
        assert tpl is not None and tpl.recent_outcomes == ["correct"]
        assert await session.scalar(select(func.count()).select_from(TemplateSample)) == 1
        organization = await session.get(Organization, org)
        assert organization is not None and organization.settings == {
            "allow_external_llm": False,
            "learning_enabled": False,
        }
    other_job = await completed_job(env, other_org, lines, None)
    assert (await review(env, other, other_job, {"values": values}))["learning"][
        "outcome"
    ] == "linked"
    assert (
        await env.client.patch(path, headers=env.auth(admin), json={"enabled": True})
    ).status_code == 200
    assert (await review(env, client, job, {"confirmed": True}))["learning"][
        "outcome"
    ] == "reinforced"
