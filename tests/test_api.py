import json

from tests.conftest import PNG, Env, MakeEnv


async def test_healthz(env: Env) -> None:
    r = await env.client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert "x-request-id" in r.headers


async def test_requires_auth(env: Env) -> None:
    r = await env.client.get("/v1/extractions")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_api_key"
    r = await env.client.get("/v1/extractions", headers={"Authorization": "Bearer sk-live-nope"})
    assert r.status_code == 401


async def test_scope_enforced(env: Env) -> None:
    key = await env.make_key(scopes=["extractions:read"])
    r = await env.upload(key)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "insufficient_scope"


async def test_create_and_complete(env: Env) -> None:
    key = await env.make_key()
    r = await env.upload(key, machine_id="M-008", metadata=json.dumps({"x": 1}))
    assert r.status_code == 202
    body = r.json()
    assert body["id"].startswith("ext_") and body["status"] == "queued"
    assert body["label"] is None  # nhãn là tùy chọn (ADR-010)

    done = await env.wait_done(key, body["id"])
    assert done["status"] == "completed"
    assert done["decision"] == "needs_review"
    assert done["machine_id"] == "M-008" and done["metadata"] == {"x": 1}
    assert done["screen"]["confirmation_required"] is True
    assert done["result"] is None
    assert done["fields"]["in"]["status"] == "needs_review"
    assert done["artifacts_expire_at"] is not None


async def test_wait_returns_200(env: Env) -> None:
    key = await env.make_key()
    r = await env.upload(key, wait="5")
    assert r.status_code == 200
    assert r.json()["status"] == "completed"


async def test_input_validation(make_env: MakeEnv) -> None:
    env = await make_env(max_upload_mb=1)
    key = await env.make_key()

    r = await env.upload(key, b"not an image")
    assert (r.status_code, r.json()["error"]["code"]) == (400, "unsupported_image")

    r = await env.upload(key, PNG + b"\x00" * (1024 * 1024))
    assert (r.status_code, r.json()["error"]["code"]) == (413, "file_too_large")

    r = await env.client.post("/v1/extractions", headers=env.auth(key))
    assert (r.status_code, r.json()["error"]["code"]) == (400, "missing_param")

    r = await env.upload(key, label="khong-co")
    assert (r.status_code, r.json()["error"]["code"]) == (400, "unknown_label")

    r = await env.upload(key, metadata="{not json")
    assert r.json()["error"]["param"] == "metadata"

    r = await env.upload(key, wait="99")
    assert r.json()["error"]["param"] == "wait"

    r = await env.upload(key, label="keno")  # nhãn seed hợp lệ
    assert r.status_code == 202 and r.json()["label"] == "keno"


async def test_idempotency(env: Env) -> None:
    key = await env.make_key()
    h = {"Idempotency-Key": "upload-1"}
    first = await env.upload(key, headers=h)
    assert first.status_code == 202
    again = await env.upload(key, headers=h)
    assert again.status_code == 200 and again.json()["id"] == first.json()["id"]
    other = await env.upload(key, PNG + b"\x01", headers=h)
    assert (other.status_code, other.json()["error"]["code"]) == (409, "idempotency_conflict")


async def test_cancel(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)  # không worker → job ở lại `queued`
    key = await env.make_key()
    job_id = (await env.upload(key)).json()["id"]
    r = await env.client.post(f"/v1/extractions/{job_id}/cancel", headers=env.auth(key))
    assert r.status_code == 200 and r.json()["status"] == "canceled"
    again = await env.client.post(f"/v1/extractions/{job_id}/cancel", headers=env.auth(key))
    assert (again.status_code, again.json()["error"]["code"]) == (409, "invalid_state")


async def test_list_pagination_and_isolation(env: Env) -> None:
    key = await env.make_key()
    ids = [(await env.upload(key)).json()["id"] for _ in range(3)]
    page1 = (await env.client.get("/v1/extractions?limit=2", headers=env.auth(key))).json()
    assert [j["id"] for j in page1["data"]] == ids[::-1][:2]
    assert page1["has_more"] and page1["next_cursor"] == ids[::-1][1]
    page2 = (
        await env.client.get(
            f"/v1/extractions?limit=2&after={page1['next_cursor']}", headers=env.auth(key)
        )
    ).json()
    assert [j["id"] for j in page2["data"]] == [ids[0]] and not page2["has_more"]

    stranger = await env.make_key()  # org khác
    assert (
        await env.client.get(f"/v1/extractions/{ids[0]}", headers=env.auth(stranger))
    ).status_code == 404
    assert (await env.client.get("/v1/extractions", headers=env.auth(stranger))).json()[
        "data"
    ] == []


async def test_review(env: Env) -> None:
    key = await env.make_key()
    job_id = (await env.upload(key)).json()["id"]
    await env.wait_done(key, job_id)
    url = f"/v1/extractions/{job_id}/review"

    # stub không có số để xác nhận
    r = await env.client.post(url, json={"confirmed": True}, headers=env.auth(key))
    assert r.status_code == 400
    # gửi cả hai / không gửi gì
    r = await env.client.post(
        url, json={"confirmed": True, "values": {"in": 1, "out": 2}}, headers=env.auth(key)
    )
    assert r.status_code == 400
    r = await env.client.post(url, json={}, headers=env.auth(key))
    assert r.status_code == 400
    r = await env.client.post(url, json={"values": {"in": 1}}, headers=env.auth(key))
    assert r.status_code == 400

    r = await env.client.post(
        url, json={"values": {"in": 2250, "out": 824}, "reviewer": "nv.an"}, headers=env.auth(key)
    )
    assert r.status_code == 200
    body = r.json()
    assert body["result"] == {"in": 2250, "out": 824, "source": "human"}
    assert body["review"]["status"] == "done" and body["review"]["reviewer"] == "nv.an"
    assert body["screen"]["confirmation_required"] is False
    assert body["learning"]["outcome"] == "unlocalized"  # bản giả không có text_lines để học

    # sau đó xác nhận được giá trị đã có? (job đã có result.final nhưng fields vẫn rỗng → vẫn 400)
    r = await env.client.post(url, json={"confirmed": True}, headers=env.auth(key))
    assert r.status_code == 400


async def test_review_requires_completed(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    key = await env.make_key()
    job_id = (await env.upload(key)).json()["id"]
    r = await env.client.post(
        f"/v1/extractions/{job_id}/review",
        json={"values": {"in": 1, "out": 2}},
        headers=env.auth(key),
    )
    assert (r.status_code, r.json()["error"]["code"]) == (409, "invalid_state")


async def test_rate_limit(env: Env) -> None:
    key = await env.make_key(rate=2)
    assert (await env.client.get("/v1/extractions", headers=env.auth(key))).status_code == 200
    ok = await env.client.get("/v1/extractions", headers=env.auth(key))
    assert ok.status_code == 200 and ok.headers["x-ratelimit-remaining-requests"] == "0"
    r = await env.client.get("/v1/extractions", headers=env.auth(key))
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
    assert r.json()["error"]["code"] == "rate_limit_exceeded"


async def test_admin_keys(env: Env) -> None:
    admin = await env.make_key()
    r = await env.client.post(
        "/v1/admin/api-keys",
        json={"name": "web", "env": "test", "scopes": ["extractions:read"]},
        headers=env.auth(admin),
    )
    assert r.status_code == 201
    created = r.json()
    assert created["key"].startswith("sk-test-") and "hash" not in created

    assert (
        await env.client.get("/v1/extractions", headers=env.auth(created["key"]))
    ).status_code == 200
    listed = (await env.client.get("/v1/admin/api-keys", headers=env.auth(admin))).json()
    assert created["id"] in [k["id"] for k in listed["data"]]
    assert all("key" not in k for k in listed["data"])

    r = await env.client.delete(f"/v1/admin/api-keys/{created['id']}", headers=env.auth(admin))
    assert r.json()["status"] == "revoked"
    assert (
        await env.client.get("/v1/extractions", headers=env.auth(created["key"]))
    ).status_code == 401

    bad = await env.client.post(
        "/v1/admin/api-keys", json={"name": "x", "scopes": ["root"]}, headers=env.auth(admin)
    )
    assert bad.status_code == 400
    # key không có scope admin
    plain = await env.make_key(scopes=["extractions:read"])
    assert (await env.client.get("/v1/admin/api-keys", headers=env.auth(plain))).status_code == 403


async def test_labels_visibility(env: Env) -> None:
    live = await env.make_key(env="live")
    test = await env.make_key(env="test")
    assert (await env.client.get("/v1/labels", headers=env.auth(live))).json()[
        "data"
    ] == []  # đều draft
    names = {
        x["label"]
        for x in (await env.client.get("/v1/labels", headers=env.auth(test))).json()["data"]
    }
    assert names == {"keno", "lol", "meters", "red_table", "red_numeric", "slot_audit"}
    assert (await env.client.get("/v1/labels/keno", headers=env.auth(live))).status_code == 404
    assert (await env.client.get("/v1/labels/lol", headers=env.auth(test))).json()["fields"] == [
        "in",
        "out",
    ]
