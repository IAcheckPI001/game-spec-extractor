import argparse
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from specsnap.cli import _load_cards
from specsnap.core.config import Settings
from specsnap.db.base import Base
from specsnap.db.models import Organization, ScreenCard
from specsnap.db.session import create_engine, create_session_factory


async def test_load_cards_adds_then_keeps_then_replaces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPECSNAP_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("SPECSNAP_DATABASE_URL", raising=False)
    engine = create_engine(Settings())
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = create_session_factory(engine)
    async with sessions() as session:
        session.add(Organization(id="org_1", name="default"))
        await session.commit()

    path = tmp_path / "cards.json"
    args = argparse.Namespace(file=str(path), org="default", replace=False)

    async def card() -> ScreenCard:
        async with sessions() as session:
            row = await session.scalar(select(ScreenCard))
            assert row is not None
            return row

    path.write_text(json.dumps({"a": {"text": "first", "rules": {}}}), encoding="utf-8")
    await _load_cards(args)
    path.write_text(json.dumps({"a": {"text": "second", "rules": {}}}), encoding="utf-8")
    await _load_cards(args)
    assert ((await card()).text, (await card()).version) == ("first", 1)
    args.replace = True
    await _load_cards(args)
    assert ((await card()).text, (await card()).version) == ("second", 2)
    await engine.dispose()
