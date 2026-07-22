from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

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
