"""Đường nhanh: không phóng ảnh lớn khi dò tem; worker được đánh thức khi có job."""

from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from specsnap.pipeline import stickers
from tests.conftest import PNG, MakeEnv


@pytest.mark.parametrize(
    ("size", "widest"), [((4656, 3492), 4656), ((2000, 1500), 4000), ((1600, 1200), 4800)]
)
def test_sticker_search_upscaling_is_capped(
    monkeypatch: pytest.MonkeyPatch, size: tuple[int, int], widest: int
) -> None:
    seen: list[int] = []

    def read(img: Any, **_: Any) -> list[Any]:
        seen.append(max(img.shape[:2]))
        return []

    fake = SimpleNamespace(read_barcodes=read, BarcodeFormat=SimpleNamespace(QRCode=0))
    monkeypatch.setattr(stickers, "zxingcpp", fake)
    assert stickers.detect(np.zeros((*size, 3), np.uint8)) == []
    assert max(seen) == widest
    # Chỉ ảnh lớn mới dò thêm theo ô.
    tiled = len(seen) > 2 * sum(k == 1 or max(size) * k <= 4800 for k in (1, 2, 3))
    assert tiled is (max(size) > stickers.TILE_SIDE)


def test_sticker_missed_on_the_whole_image_is_found_in_a_tile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    img = np.zeros((4656, 3492, 3), np.uint8)
    img[2000:2100, 1500:1600] = 255

    def read(part: Any, **_: Any) -> list[Any]:
        # Bộ đọc giả: chỉ "thấy" tem khi vùng đang dò không lớn hơn một ô.
        ys, xs = np.nonzero(part == 255)
        if max(part.shape[:2]) > stickers.TILE_SIDE or not len(xs):
            return []
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        at = [SimpleNamespace(x=x, y=y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        names = ("top_left", "top_right", "bottom_right", "bottom_left")
        return [SimpleNamespace(position=SimpleNamespace(**dict(zip(names, at, strict=True))))]

    fake = SimpleNamespace(read_barcodes=read, BarcodeFormat=SimpleNamespace(QRCode=0))
    monkeypatch.setattr(stickers, "zxingcpp", fake)
    assert [d.qr for d in stickers.detect(img)] == [(1500, 2000, 1600, 2100)]


async def test_upload_wakes_the_worker(make_env: MakeEnv) -> None:
    # Chu kỳ poll dài: job chỉ xong kịp khi upload đánh thức worker.
    env = await make_env(worker_poll_s=60)
    key = await env.make_key()
    r = await env.upload(key, PNG)
    assert (await env.wait_done(key, r.json()["id"], max_wait=30))["status"] == "completed"
