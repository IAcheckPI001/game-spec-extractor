"""Hạn chót hợp tác, Vision đọc song song, cache template tự học (nghẽn worker 2026-12-04)."""

import threading
import time

import cv2
import numpy as np
import pytest

from specsnap.db.models import ScreenTemplate, TemplateVersion
from specsnap.learning import service
from specsnap.learning.service import TemplateStoreCache, load_templates
from specsnap.pipeline import ocr
from specsnap.pipeline import run as run_mod
from specsnap.pipeline.deadline import Deadline, PipelineTimeout
from specsnap.pipeline.fingerprint import compute
from specsnap.pipeline.generic_vision import GENERIC_VISION_PROFILE
from specsnap.pipeline.textlines import TextLine
from specsnap.pipeline.vision import VisionReading
from tests.conftest import MakeEnv


def test_deadline_check() -> None:
    Deadline.after(10).check("x")
    with pytest.raises(PipelineTimeout) as ei:
        Deadline(0.0).check("ocr")
    assert ei.value.args == ("ocr",)


@pytest.mark.skipif(not ocr.available(), reason="cần extra [ocr]")
def test_expired_deadline_stops_before_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[bytes] = []
    monkeypatch.setattr(run_mod.ocr, "read_text_lines", lambda b: called.append(b) or [])
    rng = np.random.default_rng(0)
    ok, buf = cv2.imencode(".png", rng.integers(0, 255, (600, 800, 3), dtype=np.uint8))
    assert ok
    with pytest.raises(PipelineTimeout):
        run_mod.run_pipeline(buf.tobytes(), "lol", deadline=Deadline(0.0))
    assert called == []  # không OCR sau khi đã quá hạn


class SlowReader:
    def __init__(self, delay: float) -> None:
        self.delay = delay
        self.threads: set[int] = set()
        self.lock = threading.Lock()

    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> VisionReading:
        with self.lock:
            self.threads.add(threading.get_ident())
        time.sleep(self.delay)
        if variant == "enhanced":
            return VisionReading("12.00", "3.00", variant)
        return VisionReading("12.00", "3.50", variant)


def test_vision_reads_run_in_parallel_and_keep_order() -> None:
    reader = SlowReader(0.3)
    t0 = time.perf_counter()
    fields, candidates, checks = run_mod.vision_fields(b"img", [], GENERIC_VISION_PROFILE, reader)
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.55  # 2 lần × 0.3 s tuần tự sẽ ≥ 0.6 s
    assert len(reader.threads) == 2
    assert candidates["out"] == ["3.50", "3.00"]  # thứ tự theo variants: original, enhanced
    assert "vision_disagree" in fields["out"]["reasons"]
    assert checks[0]["passed"] is True


def test_vision_not_called_after_deadline() -> None:
    reader = SlowReader(0.0)
    with pytest.raises(PipelineTimeout):
        run_mod.vision_fields(b"img", [], GENERIC_VISION_PROFILE, reader, Deadline(0.0))
    assert reader.threads == set()


def _fp() -> dict[str, object]:
    box = ((0.0, 0.0), (50.0, 0.0), (50.0, 10.0), (0.0, 10.0))
    return compute([TextLine("TOTAL IN", 0.9, box), TextLine("123.00", 0.9, box)]).to_dict()


SPEC = {"fields": {"in": {"locator": "row_anchor"}, "out": {"locator": "row_anchor"}}}


async def test_load_templates_takes_latest_active_version(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    async with env.sf() as s, s.begin():
        s.add_all(
            [
                ScreenTemplate(id="tpl_a", origin="learned", status="learning", fingerprint=_fp()),
                ScreenTemplate(id="tpl_b", origin="learned", status="disabled", fingerprint=_fp()),
                ScreenTemplate(id="tpl_c", origin="learned", status="auto", fingerprint={}),
            ]
        )
        await s.flush()
        s.add_all(
            [
                TemplateVersion(template_id="tpl_a", version=1, spec=SPEC),
                TemplateVersion(template_id="tpl_a", version=2, spec=SPEC),
                TemplateVersion(template_id="tpl_b", version=1, spec=SPEC),
                TemplateVersion(template_id="tpl_c", version=1, spec=SPEC),
            ]
        )
    async with env.sf() as s:
        got = await load_templates(s)
    assert [(t.id, t.version) for t in got.learned] == [("tpl_a", 2)]
    assert len(got.learned[0].fingerprints) == 1  # chưa có mẫu → chỉ dấu vân tay lúc tạo


async def test_cache_reloads_only_when_store_changes(
    make_env: MakeEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = await make_env(run_worker=False)
    loads = 0
    real = service.load_templates

    async def counting(session):  # type: ignore[no-untyped-def]
        nonlocal loads
        loads += 1
        return await real(session)

    monkeypatch.setattr(service, "load_templates", counting)
    cache = TemplateStoreCache()
    async with env.sf() as s:
        assert (await cache.get(s)).learned == ()
        assert (await cache.get(s)).learned == ()
    assert loads == 1

    async with env.sf() as s, s.begin():
        s.add(ScreenTemplate(id="tpl_a", origin="learned", status="learning", fingerprint=_fp()))
        await s.flush()
        s.add(TemplateVersion(template_id="tpl_a", version=1, spec=SPEC))
    async with env.sf() as s:
        assert [t.version for t in (await cache.get(s)).learned] == [1]
        assert [t.version for t in (await cache.get(s)).learned] == [1]
    assert loads == 2

    async with env.sf() as s, s.begin():  # phiên bản mới → nạp lại
        s.add(TemplateVersion(template_id="tpl_a", version=2, spec=SPEC))
    async with env.sf() as s:
        assert [t.version for t in (await cache.get(s)).learned] == [2]
    assert loads == 3

    async with env.sf() as s, s.begin():  # đổi trạng thái → nạp lại
        tpl = await s.get(ScreenTemplate, "tpl_a")
        assert tpl is not None
        tpl.status = "disabled"
    async with env.sf() as s:
        assert (await cache.get(s)).learned == ()
    assert loads == 4
