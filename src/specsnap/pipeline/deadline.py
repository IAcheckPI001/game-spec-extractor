"""Hạn chót của một job, kiểm tra hợp tác giữa các bước pipeline.

Worker chạy pipeline trong thread; `asyncio.wait_for` hết hạn KHÔNG dừng được thread đó. Không có
hạn chót, thread bỏ rơi vẫn chạy tiếp (giữ khóa OCR, gọi Vision tốn tiền) trong khi job đã được
xếp lại. Pipeline gọi `check()` trước mỗi bước tốn kém để tự dừng sớm; một lệnh OCR/Vision đang
chạy dở thì vẫn phải chờ nó xong.
"""

import time
from dataclasses import dataclass


class PipelineTimeout(Exception):
    """Hết hạn chót của job; `args[0]` = bước sắp bắt đầu khi phát hiện."""


@dataclass(frozen=True)
class Deadline:
    at: float  # time.monotonic()

    @classmethod
    def after(cls, seconds: float) -> "Deadline":
        return cls(time.monotonic() + seconds)

    def remaining(self) -> float:
        return self.at - time.monotonic()

    def check(self, stage: str) -> None:
        if self.remaining() <= 0:
            raise PipelineTimeout(stage)


def check(deadline: Deadline | None, stage: str) -> None:
    if deadline is not None:
        deadline.check(stage)
