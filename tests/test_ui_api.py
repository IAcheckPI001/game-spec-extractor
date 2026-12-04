"""API phát sinh cho giao diện kiểm thử /ui: offset/total, review_status, label=other, artifacts."""

from typing import Any

from sqlalchemy import update

from specsnap.core.ids import new_id
from specsnap.db.models import ExtractionJob, ExtractionResult, Review
from tests.conftest import PNG, Env, MakeEnv


async def _seed(
    env: Env,
    org_id: str,
    *,
    label: str | None = None,
    profile_source: str | None = None,
    decision: str = "needs_review",
    confirmation_required: bool = True,
    reviewed: bool = False,
) -> str:
    job_id = await env.insert_job(
        org_id,
        label=label,
        status="completed",
        decision=decision,
        confirmation_required=confirmation_required,
    )
    async with env.sf() as s:
        s.add(ExtractionResult(job_id=job_id, profile_source=profile_source))
        if reviewed:
            s.add(
                Review(id=new_id("rev"), job_id=job_id, kind="confirm", values={"in": 1, "out": 2})
            )
        await s.commit()
    return job_id


async def _list(env: Env, key: str, query: str = "") -> dict[str, Any]:
    r = await env.client.get(f"/v1/extractions?{query}", headers=env.auth(key))
    assert r.status_code == 200, r.text
    body: dict[str, Any] = r.json()
    return body


async def test_offset_and_total(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    org = await env.make_org()
    key = await env.make_key(org)
    ids = [await _seed(env, org) for _ in range(5)]
    newest_first = ids[::-1]

    page1 = await _list(env, key, "limit=2")
    assert page1["total"] == 5 and [j["id"] for j in page1["data"]] == newest_first[:2]
    page2 = await _list(env, key, "limit=2&offset=2")
    assert page2["total"] == 5 and [j["id"] for j in page2["data"]] == newest_first[2:4]
    assert page2["has_more"] is True
    page3 = await _list(env, key, "limit=2&offset=4")
    assert [j["id"] for j in page3["data"]] == newest_first[4:] and page3["has_more"] is False

    r = await env.client.get("/v1/extractions?offset=1&after=ext_x", headers=env.auth(key))
    assert (r.status_code, r.json()["error"]["param"]) == (400, "offset")
    r = await env.client.get("/v1/extractions?offset=-1", headers=env.auth(key))
    assert r.status_code == 400


async def test_review_status_filter(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    org = await env.make_org()
    key = await env.make_key(org)
    pending = await _seed(env, org)
    auto = await _seed(env, org, decision="accepted", confirmation_required=False)
    human = await _seed(env, org, confirmation_required=False, reviewed=True)

    async def ids(query: str) -> set[str]:
        return {j["id"] for j in (await _list(env, key, query))["data"]}

    assert await ids("review_status=pending") == {pending}
    assert await ids("review_status=done") == {human}
    assert await ids("review_status=not_required") == {auto}
    assert await ids("decision=accepted&review_status=not_required") == {auto}
    assert (await _list(env, key, "review_status=pending"))["total"] == 1
    r = await env.client.get("/v1/extractions?review_status=zzz", headers=env.auth(key))
    assert (r.status_code, r.json()["error"]["param"]) == (400, "review_status")


async def test_label_filter_uses_effective_label(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    org = await env.make_org()
    key = await env.make_key(org)
    hinted = await _seed(env, org, label="keno")
    matched = await _seed(env, org, profile_source="seed:lol")  # image-only: pipeline chọn
    learned = await _seed(env, org, profile_source="learned:tpl_1:2")
    unknown = await _seed(env, org)

    async def ids(query: str) -> set[str]:
        return {j["id"] for j in (await _list(env, key, query))["data"]}

    assert await ids("label=keno") == {hinted}
    assert await ids("label=lol") == {matched}
    assert await ids("label=other") == {learned, unknown}
    body = await _list(env, key, "label=lol")
    assert body["data"][0]["label"] == "lol"  # API hiển thị nhãn hiệu lực, không chỉ gợi ý client
    assert (await _list(env, key, "label=other"))["total"] == 2


async def test_artifact_original(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    key = await env.make_key()
    job_id = (await env.upload(key)).json()["id"]
    url = f"/v1/extractions/{job_id}/artifacts"

    r = await env.client.get(f"{url}/original", headers=env.auth(key))
    assert r.status_code == 200 and r.content == PNG
    assert r.headers["content-type"] == "image/png"

    r = await env.client.get(f"{url}/screen", headers=env.auth(key))
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    r = await env.client.get(f"{url}/original")
    assert r.status_code == 401
    stranger = await env.make_key()
    assert (await env.client.get(f"{url}/original", headers=env.auth(stranger))).status_code == 404

    async with env.sf() as s:  # janitor đã xóa ảnh
        await s.execute(
            update(ExtractionJob).where(ExtractionJob.id == job_id).values(original_object_key=None)
        )
        await s.commit()
    r = await env.client.get(f"{url}/original", headers=env.auth(key))
    assert (r.status_code, r.json()["error"]["code"]) == (410, "artifact_expired")


async def test_ui_page_served_and_switchable(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    r = await env.client.get("/ui")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "SpecSnap" in r.text
    off = await make_env(run_worker=False, enable_ui=False)
    assert (await off.client.get("/ui")).status_code == 404
