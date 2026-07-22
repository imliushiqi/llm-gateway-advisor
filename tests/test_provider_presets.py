from __future__ import annotations

import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest
from llm_gateway_advisor.adapters.openai_compatible import OpenAICompatibleAdapter
from llm_gateway_advisor.config.presets import PresetV1, get_preset
from llm_gateway_advisor.config.settings import Settings
from llm_gateway_advisor.config.validate import ConfigValidationError, validate_settings


EXPECTED_PRESETS = {
    "deepseek@v1": {
        "base_url": "https://api.deepseek.com",
        "api_key_env": "DEEPSEEK_API_KEY",
        "model_aliases": {"chat": "deepseek-chat", "reasoner": "deepseek-reasoner"},
        "tool_streaming": True,
        "streaming_usage": True,
    },
    "openrouter@v1": {
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "model_aliases": {"gpt-4.1": "openai/gpt-4.1"},
        "tool_streaming": True,
        "streaming_usage": True,
    },
    "glm@v1": {
        "base_url": "https://open.bigmodel.cn/api/paas/v4/",
        "api_key_env": "ZAI_API_KEY",
        "model_aliases": {"glm-4.7": "glm-4.7"},
        "tool_streaming": False,
        "streaming_usage": False,
    },
}


def _settings(
    preset: str,
    *,
    model: str,
    provider_overrides: dict[str, object] | None = None,
) -> Settings:
    provider = {
        "enabled": True,
        "adapter": "openai_compatible",
        "preset": preset,
    }
    provider.update(provider_overrides or {})
    return Settings(
        routes={
            "opaque-route": {
                "executor": {"provider": "selected", "model": model},
                "advisor": {"provider": "selected", "model": model},
            }
        },
        providers={"selected": provider},
    )


@pytest.mark.parametrize(("preset_id", "expected"), EXPECTED_PRESETS.items())
def test_catalog_exposes_versioned_static_provider_contracts(preset_id: str, expected: dict[str, object]) -> None:
    preset = get_preset(preset_id)

    assert isinstance(preset, PresetV1)
    assert preset.identifier == preset_id
    assert preset.schema_version == 1
    assert preset.base_url == expected["base_url"]
    assert preset.api_key_env == expected["api_key_env"]
    assert preset.model_aliases == expected["model_aliases"]
    assert preset.capabilities.text_streaming is True
    assert preset.capabilities.tool_streaming is expected["tool_streaming"]
    assert preset.capabilities.streaming_usage is expected["streaming_usage"]
    assert preset.resolve_model(next(iter(preset.model_aliases))) in preset.model_aliases.values()


def test_catalog_entries_are_immutable() -> None:
    preset = get_preset("deepseek@v1")

    with pytest.raises(FrozenInstanceError):
        preset.base_url = "https://attacker.example"  # type: ignore[misc]


def test_unknown_or_malformed_preset_reference_is_rejected_offline() -> None:
    for preset_id in ("unknown@v1", "deepseek", "deepseek@v2", "deepseek@v1#unsafe"):
        with pytest.raises(ConfigValidationError, match="preset"):
            validate_settings(_settings(preset_id, model="chat"))


@pytest.mark.parametrize(
    ("preset_id", "model", "expected_model"),
    [
        ("deepseek@v1", "chat", "deepseek-chat"),
        ("openrouter@v1", "gpt-4.1", "openai/gpt-4.1"),
        ("glm@v1", "glm-4.7", "glm-4.7"),
    ],
)
def test_selected_preset_resolves_only_its_declared_aliases(
    preset_id: str, model: str, expected_model: str
) -> None:
    settings = _settings(preset_id, model=model)

    assert validate_settings(settings)
    assert settings.resolved_provider_config("selected")["base_url"] == get_preset(preset_id).base_url
    assert settings.resolved_provider_config("selected")["api_key_env"] == get_preset(preset_id).api_key_env
    assert settings.resolve_route("opaque-route").executor.model == expected_model


@pytest.mark.parametrize(
    ("preset_id", "model"),
    [
        ("deepseek@v1", "gpt-4.1"),
        ("openrouter@v1", "chat"),
        ("glm@v1", "reasoner"),
    ],
)
def test_preset_rejects_alias_outside_selected_mapping(preset_id: str, model: str) -> None:
    with pytest.raises(ConfigValidationError, match="model alias"):
        validate_settings(_settings(preset_id, model=model))


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("base_url", "https://attacker.example/v1"),
        ("api_key_env", "ATTACKER_API_KEY"),
    ],
)
def test_preset_rejects_server_owned_endpoint_and_auth_overrides(key: str, value: str) -> None:
    with pytest.raises(ConfigValidationError, match=key):
        validate_settings(_settings("deepseek@v1", model="chat", provider_overrides={key: value}))


def test_preset_diagnostics_redact_secret_bearing_endpoint_override() -> None:
    with pytest.raises(ConfigValidationError) as exc_info:
        validate_settings(
            _settings(
                "deepseek@v1",
                model="chat",
                provider_overrides={"base_url": "https://api.deepseek.com?api_key=sk-test-secret"},
            )
        )

    assert "[REDACTED]" in str(exc_info.value)
    assert "sk-test-secret" not in str(exc_info.value)


def test_preset_validation_does_not_construct_adapters_read_secrets_or_call_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from llm_gateway_advisor.adapters.openai_compatible import OpenAICompatibleAdapter

    def forbidden(*args: object, **kwargs: object) -> object:
        raise AssertionError("preset validation must remain offline")

    monkeypatch.setattr(OpenAICompatibleAdapter, "from_config", forbidden)
    monkeypatch.setattr("llm_gateway_advisor.config.validate.os.getenv", forbidden)
    monkeypatch.setattr("llm_gateway_advisor.config.validate.socket.create_connection", forbidden)

    assert validate_settings(_settings("deepseek@v1", model="chat"))


FIXTURE_DIRECTORY = Path("tests/fixtures/providers")


class ReplayClient:
    def __init__(self, non_stream_response: dict[str, object], stream_chunks: list[dict[str, object]]) -> None:
        self.calls = 0
        self._non_stream_response = non_stream_response
        self._stream_chunks = stream_chunks

    async def acompletion(self, **kwargs: object) -> object:
        self.calls += 1
        if kwargs["stream"]:
            async def chunks():
                for chunk in self._stream_chunks:
                    yield chunk

            return chunks()
        return self._non_stream_response


@pytest.mark.asyncio
@pytest.mark.parametrize("fixture_path", sorted(FIXTURE_DIRECTORY.glob("*-v1.json")), ids=lambda path: path.stem)
async def test_versioned_provider_fixture_replays_exact_catalog_capability_matrix(fixture_path: Path) -> None:
    fixture = json.loads(fixture_path.read_text())
    preset = get_preset(fixture["preset_id"])
    capabilities = fixture["capabilities"]

    assert fixture["preset_schema_version"] == preset.schema_version
    assert capabilities == {
        "text_streaming": preset.capabilities.text_streaming,
        "tool_streaming": preset.capabilities.tool_streaming,
        "streaming_usage": preset.capabilities.streaming_usage,
    }

    client = ReplayClient(fixture["non_stream_response"], fixture["stream_chunks"])
    adapter = OpenAICompatibleAdapter.from_config(
        {
            "base_url": preset.base_url,
            "api_key_env": preset.api_key_env,
            "supports_streaming_messages": capabilities["text_streaming"],
            "supports_tool_use_blocks": capabilities["tool_streaming"],
            "supports_usage_metadata": capabilities["streaming_usage"],
        },
        client=client,
    )
    request = AdapterMessageRequest(
        request_id="req_fixture",
        client_model_alias="fixture-route",
        provider_model=next(iter(preset.model_aliases.values())),
        messages=[{"role": "user", "content": "hello"}],
        stream=True,
    )

    response = await adapter.complete(request)
    assert response.content_blocks[0].text
    events = [event async for event in adapter.stream(request)]
    assert [event.event_type for event in events] == fixture["expected_stream_event_types"]

    if capabilities["tool_streaming"]:
        tool_client = ReplayClient(fixture["non_stream_response"], fixture["tool_chunks"])
        tool_adapter = OpenAICompatibleAdapter.from_config(
            {
                "base_url": preset.base_url,
                "api_key_env": preset.api_key_env,
                "supports_streaming_messages": capabilities["text_streaming"],
                "supports_tool_use_blocks": capabilities["tool_streaming"],
                "supports_usage_metadata": capabilities["streaming_usage"],
            },
            client=tool_client,
        )
        tool_events = [event async for event in tool_adapter.stream(request)]
        assert [event.event_type for event in tool_events] == fixture["expected_tool_event_types"]
        assert tool_events[-1].usage is not None
    else:
        assert fixture["tool"]["available"] is False
        assert fixture["usage"]["available"] is False

    error = fixture["error"]
    normalized = adapter.normalize_error(type("ProviderFailure", (Exception,), {"status_code": error["status_code"]})(error["message"]))
    assert isinstance(normalized, AdapterError)
    assert normalized.message == error["message"]
