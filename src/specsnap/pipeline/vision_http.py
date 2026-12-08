"""Meter each SDK send, including its internal retries. Imported with the Vision extra."""

import logging
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic
from typing import Any

from anthropic import DefaultHttpxClient

from specsnap.db.usage import VisionUsage

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class VisionRequest:
    usage: VisionUsage
    operation: str
    variant: str
    model: str


current_request: ContextVar[VisionRequest | None] = ContextVar("vision_request", default=None)


def _tokens(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


class MeteredHttpClient(DefaultHttpxClient):
    def send(self, request: Any, **kwargs: Any) -> Any:
        ctx = current_request.get()
        if ctx is None:
            return super().send(request, **kwargs)
        call_id = ctx.usage.start(ctx.operation, ctx.variant, ctx.model)
        started = monotonic()
        status = "transport_error"
        input_tokens = output_tokens = None
        try:
            try:
                response = super().send(request, **kwargs)
            except Exception as exc:
                status = type(exc).__name__[:24]
                raise
            status = f"http_{response.status_code}"
            # Read the provider envelope before the SDK/application parse the model's output.
            try:
                body = response.json()
            except Exception:
                # A malformed envelope must still reach the SDK with its original HTTP status.
                body = None
            usage = body.get("usage") if isinstance(body, dict) else None
            if isinstance(usage, dict):
                input_tokens = _tokens(usage.get("input_tokens"))
                output_tokens = _tokens(usage.get("output_tokens"))
            return response
        finally:
            try:
                ctx.usage.finish(
                    call_id,
                    status,
                    round((monotonic() - started) * 1000),
                    input_tokens,
                    output_tokens,
                )
            except Exception:
                # The durable pending row keeps the total partial. Never resend a paid request
                # because writing its local receipt failed.
                log.exception("Failed to store Vision usage for %s", call_id)
