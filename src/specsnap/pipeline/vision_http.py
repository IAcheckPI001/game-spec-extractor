"""Meter each SDK send, including its internal retries (ADR-028, ADR-038).

Shared by the Anthropic and OpenAI readers: each SDK gets an httpx client whose `send` records one
`vision_calls` row per HTTP attempt. SDKs are imported lazily so either extra works alone.
"""

import logging
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic
from typing import Any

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


def usage_tokens(usage: object) -> tuple[int | None, int | None]:
    """Input/output tokens from a provider envelope.

    Anthropic Messages and OpenAI Responses use `input_tokens`/`output_tokens`; OpenAI-compatible
    Chat Completions endpoints use `prompt_tokens`/`completion_tokens`.
    """
    if not isinstance(usage, dict):
        return None, None
    n_in = _tokens(usage.get("input_tokens"))
    n_out = _tokens(usage.get("output_tokens"))
    if n_in is None and n_out is None:
        n_in = _tokens(usage.get("prompt_tokens"))
        n_out = _tokens(usage.get("completion_tokens"))
    return n_in, n_out


class MeteredSend:
    """Mixin placed before an SDK's default HTTP client in the MRO.

    No client base class on purpose: the SDKs may ship different HTTP packages (`httpx`,
    `httpx2`) and each checks that its own client type is passed.
    """

    def send(self, request: Any, **kwargs: Any) -> Any:
        parent: Any = super()
        ctx = current_request.get()
        if ctx is None:
            return parent.send(request, **kwargs)
        call_id = ctx.usage.start(ctx.operation, ctx.variant, ctx.model)
        started = monotonic()
        status = "transport_error"
        input_tokens = output_tokens = None
        try:
            try:
                response = parent.send(request, **kwargs)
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
            if isinstance(body, dict):
                input_tokens, output_tokens = usage_tokens(body.get("usage"))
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


def anthropic_http_client() -> Any:
    from anthropic import DefaultHttpxClient

    class MeteredAnthropicClient(MeteredSend, DefaultHttpxClient):
        pass

    return MeteredAnthropicClient()


def openai_http_client() -> Any:
    from openai import DefaultHttpxClient

    class MeteredOpenAIClient(MeteredSend, DefaultHttpxClient):
        pass

    return MeteredOpenAIClient()
