"""ADR-042: `SPECSNAP_VISION_EFFORT` đi tới tham số `output_config.effort` của Messages API."""

from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from specsnap.core.config import Settings
from specsnap.pipeline.vision import AnthropicVisionReader, build_reader
from specsnap.worker.runner import Worker
from tests.conftest import PNG


def sent_request(reader: AnthropicVisionReader) -> dict[str, Any]:
    sent: dict[str, Any] = {}

    def create(**kwargs: Any) -> Any:
        sent.update(kwargs)
        block = SimpleNamespace(type="text", text='{"in_raw": "1", "out_raw": "2"}')
        return SimpleNamespace(content=[block], stop_reason="end_turn")

    reader._client = SimpleNamespace(messages=SimpleNamespace(create=create))  # type: ignore[assignment]
    reader.read(PNG, "read IN and OUT")
    return sent


def test_default_setting_is_low(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SPECSNAP_VISION_EFFORT", raising=False)
    assert Settings(_env_file=None).vision_effort == "low"


def test_setting_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPECSNAP_VISION_EFFORT", "medium")
    assert Settings(_env_file=None).vision_effort == "medium"


def test_unknown_effort_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, vision_effort="fast")


@pytest.mark.parametrize("effort", ["low", "medium", "high"])
def test_effort_is_sent(effort: str) -> None:
    reader = AnthropicVisionReader("k", "claude-haiku-5-5", effort=effort)
    assert sent_request(reader)["output_config"] == {"effort": effort}


def test_default_omits_parameter() -> None:
    reader = AnthropicVisionReader("k", "claude-haiku-4-5", effort="default")
    assert "output_config" not in sent_request(reader)


def test_build_reader_passes_effort() -> None:
    reader = build_reader(
        "anthropic",
        anthropic_api_key="k",
        anthropic_model="claude-haiku-5-5",
        openai_api_key=None,
        openai_model=None,
        anthropic_effort="low",
    )
    assert isinstance(reader, AnthropicVisionReader)
    assert sent_request(reader)["output_config"] == {"effort": "low"}


def test_worker_uses_configured_effort() -> None:
    settings = Settings(
        _env_file=None,
        allow_external_llm=True,
        vision_provider="anthropic",
        anthropic_api_key="k",
        vision_effort="medium",
    )
    worker = Worker.__new__(Worker)
    worker.settings = settings
    worker._vision = None
    reader = worker._vision_for({})
    assert isinstance(reader, AnthropicVisionReader)
    assert sent_request(reader)["output_config"] == {"effort": "medium"}
