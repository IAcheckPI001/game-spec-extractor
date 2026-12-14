"""ADR-038: Vision qua OpenAI Responses API bằng API key, đo usage như Anthropic."""

import json
from collections.abc import Iterator
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any

import pytest

from specsnap.core.config import Settings
from specsnap.pipeline import ocr
from specsnap.pipeline.vision import (
    AnthropicVisionReader,
    OpenAIVisionReader,
    build_reader,
)
from specsnap.pipeline.vision_http import usage_tokens
from specsnap.pipeline.vision_rows import ROWS_PROMPT, ROWS_SYSTEM
from specsnap.worker.runner import Worker
from tests.conftest import PNG, MakeEnv
from tests.test_vision_usage import usage, work

pytest.importorskip("openai")

MODEL = "test-vision-model"


def response(n_in: int, n_out: int, text: str) -> dict[str, Any]:
    return {
        "id": "resp_test",
        "object": "response",
        "created_at": 0,
        "model": MODEL,
        "status": "completed",
        "output": [
            {
                "type": "message",
                "id": "msg_test",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": text, "annotations": []}],
            }
        ],
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "tools": [],
        "usage": {
            "input_tokens": n_in,
            "output_tokens": n_out,
            "total_tokens": n_in + n_out,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    }


ROWS_JSON = json.dumps(
    {"rows": [{"label": "CASH IN", "value": "20.00"}], "in_guess": "20.00", "out_guess": None}
)


@pytest.fixture
def openai_server() -> Iterator[tuple[str, list[dict[str, Any]]]]:
    seen: list[dict[str, Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append({"path": self.path, "auth": self.headers.get("Authorization"), **data})
            prompt = data["input"][0]["content"][-1]["text"]
            if prompt == ROWS_PROMPT:
                body = response(70, 7, ROWS_JSON)
            else:
                body = response(50, 5, '{"in_raw":"20.00","out_raw":"8.00"}')
            encoded = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            with suppress(ConnectionError):
                self.wfile.write(encoded)

        def log_message(self, *args: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/v1", seen
        finally:
            server.shutdown()
            thread.join()


def test_openai_reader_sends_image_and_parses_rows(
    openai_server: tuple[str, list[dict[str, Any]]],
) -> None:
    base_url, seen = openai_server
    reader = OpenAIVisionReader("sk-test", MODEL, base_url=base_url)
    rows = reader.read_rows(PNG)
    assert rows.in_guess == "20.00"
    reading = reader.read(PNG, "read IN/OUT", variant="enhanced")
    assert (reading.in_raw, reading.out_raw, reading.variant) == ("20.00", "8.00", "enhanced")
    first = seen[0]
    assert first["path"] == "/v1/responses" and first["auth"] == "Bearer sk-test"
    assert first["model"] == MODEL and first["instructions"] == ROWS_SYSTEM
    assert first["max_output_tokens"] == 4000 * OpenAIVisionReader.output_budget_factor
    image = first["input"][0]["content"][0]
    assert image["type"] == "input_image"
    assert image["image_url"].startswith("data:image/png;base64,")


def test_build_reader_by_provider_and_gate() -> None:
    assert isinstance(
        build_reader(
            "openai",
            anthropic_api_key=None,
            anthropic_model="m",
            openai_api_key="sk-x",
            openai_model=MODEL,
        ),
        OpenAIVisionReader,
    )
    assert isinstance(
        build_reader(
            "anthropic",
            anthropic_api_key="sk-a",
            anthropic_model="m",
            openai_api_key="sk-x",
            openai_model=MODEL,
        ),
        AnthropicVisionReader,
    )
    # Key của nhà cung cấp KHÁC không mở cổng
    assert (
        build_reader(
            "openai",
            anthropic_api_key="sk-a",
            anthropic_model="m",
            openai_api_key=None,
            openai_model=MODEL,
        )
        is None
    )

    def worker(**kw: Any) -> Worker:
        return Worker(Settings(_env_file=None, **kw), None, None, None)  # type: ignore[arg-type]

    on = {"allow_external_llm": True, "vision_provider": "openai"}
    assert worker(**on, anthropic_api_key="sk-a")._vision_for({}) is None
    w = worker(**on, openai_api_key="sk-x", openai_vision_model=MODEL)
    assert isinstance(w._vision_for({}), OpenAIVisionReader)
    assert w._vision_for({"allow_external_llm": False}) is None  # org từ chối
    with pytest.raises(ValueError, match="OPENAI_VISION_MODEL"):
        Settings(_env_file=None, vision_provider="openai", openai_api_key="sk-x")


def test_usage_tokens_reads_both_envelopes() -> None:
    assert usage_tokens({"input_tokens": 3, "output_tokens": 4}) == (3, 4)
    assert usage_tokens({"prompt_tokens": 5, "completion_tokens": 6}) == (5, 6)
    assert usage_tokens(None) == (None, None)


async def test_worker_meters_openai_calls(
    make_env: MakeEnv,
    openai_server: tuple[str, list[dict[str, Any]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base_url, _ = openai_server
    env, worker, job_id = await work(
        make_env,
        label="keno",
        confidence_shadow=True,
        vision_provider="openai",
        openai_api_key="sk-test",
        openai_vision_model=MODEL,
        openai_base_url=base_url,
    )
    monkeypatch.setattr(ocr, "available", lambda: True)
    monkeypatch.setattr(ocr, "read_text_lines", lambda _: [])
    await worker.process(job_id)
    summary, calls = await usage(env, job_id)
    assert calls and {c.model for c in calls} == {MODEL}
    assert all(c.status == "http_200" for c in calls)
    assert summary.used_llm and summary.usage_status == "complete"
    assert summary.input_tokens == sum(c.input_tokens or 0 for c in calls)
    assert summary.output_tokens == sum(c.output_tokens or 0 for c in calls)
