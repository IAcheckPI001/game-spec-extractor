import sqlite3
from datetime import datetime, timedelta

import pytest

from specsnap.core.security import generate_api_key, hash_api_key, verify_api_key
from specsnap.db.base import utcnow
from specsnap.db.models import ExtractionJob, ExtractionResult
from specsnap.storage.local import LocalObjectStore
from specsnap.worker import janitor
from tests.conftest import MakeEnv


async def test_delete_expired_artifacts(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    store = env.app.state.store
    org = await env.make_org()
    await store.put("a/old.png", b"x")
    await store.put("a/new.png", b"y")
    old = await env.insert_job(
        org, original_object_key="a/old.png", expires_at=utcnow() - timedelta(hours=1)
    )
    new = await env.insert_job(
        org, original_object_key="a/new.png", expires_at=utcnow() + timedelta(days=1)
    )

    assert await janitor.delete_expired_artifacts(env.sf, store, utcnow()) == 1
    assert not await store.exists("a/old.png") and await store.exists("a/new.png")
    async with env.sf() as s:
        o, n = await s.get(ExtractionJob, old), await s.get(ExtractionJob, new)
        assert o is not None and n is not None
        assert o.original_object_key is None and n.original_object_key == "a/new.png"


async def test_expire_idempotency(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    org = await env.make_org()
    old = await env.insert_job(
        org,
        idempotency_key="k1",
        request_fingerprint="f",
        created_at=utcnow() - timedelta(hours=25),
    )
    new = await env.insert_job(org, idempotency_key="k2", request_fingerprint="f")
    assert await janitor.expire_idempotency(env.sf, utcnow()) == 1
    async with env.sf() as s:
        o, n = await s.get(ExtractionJob, old), await s.get(ExtractionJob, new)
        assert o is not None and n is not None
        assert o.idempotency_key is None and n.idempotency_key == "k2"


async def test_purge_debug_data_keeps_fields(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    org = await env.make_org()
    old = await env.insert_job(org, completed_at=utcnow() - timedelta(days=100))
    async with env.sf() as s:
        s.add(
            ExtractionResult(
                job_id=old,
                fields={"in": {"value": 1}},
                candidates={"c": 1},
                timings_ms={"t": 1},
                final={"in": 1, "out": 2, "source": "human"},
            )
        )
        await s.commit()
    assert await janitor.purge_debug_data(env.sf, utcnow()) == 1
    async with env.sf() as s:
        r = await s.get(ExtractionResult, old)
        assert r is not None
        assert r.candidates is None and r.timings_ms is None
        assert r.fields == {"in": {"value": 1}} and r.final is not None


def test_backup_keeps_latest_and_is_readable(tmp_path) -> None:  # type: ignore[no-untyped-def]
    db = tmp_path / "specsnap.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE t (x)")
    conn.execute("INSERT INTO t VALUES (42)")
    conn.commit()
    conn.close()

    base = datetime(2026, 12, 3, 3, 0, 0)
    for i in range(4):
        janitor.backup_database(db, tmp_path / "bk", keep=2, now=base + timedelta(days=i))
    files = sorted((tmp_path / "bk").glob("specsnap-*.db"))
    assert [f.name for f in files] == ["specsnap-20261205-030000.db", "specsnap-20261206-030000.db"]
    assert sqlite3.connect(files[-1]).execute("SELECT x FROM t").fetchone() == (42,)


def test_integrity_and_vacuum(tmp_path) -> None:  # type: ignore[no-untyped-def]
    db = tmp_path / "x.db"
    sqlite3.connect(db).close()
    assert janitor.integrity_and_vacuum(db) == "ok"


async def test_local_store_roundtrip_and_traversal(tmp_path) -> None:  # type: ignore[no-untyped-def]
    store = LocalObjectStore(tmp_path / "objs")
    await store.put("orgs/o/x/original.png", b"abc")
    assert await store.get("orgs/o/x/original.png") == b"abc"
    assert await store.exists("orgs/o/x/original.png")
    await store.delete("orgs/o/x/original.png")
    await store.delete("orgs/o/x/original.png")  # xóa lần hai không lỗi
    assert not await store.exists("orgs/o/x/original.png")
    for bad in ("../evil.png", "a/../../evil.png"):
        with pytest.raises(ValueError):
            await store.put(bad, b"x")


def test_api_key_hashing() -> None:
    key, prefix = generate_api_key("live")
    assert key.startswith("sk-live-") and key.startswith(prefix) and len(prefix) == 12
    h = hash_api_key(key, "pepper")
    assert verify_api_key(key, h, "pepper")
    assert not verify_api_key(key, h, "other-pepper")
    assert not verify_api_key(key + "x", h, "pepper")
    with pytest.raises(ValueError):
        generate_api_key("prod")
