from __future__ import annotations

import pytest

from llm_gateway_advisor.adapters.base import AdapterCapabilities
from llm_gateway_advisor.adapters.registry import (
    AdapterRegistry,
    AdapterRegistryError,
    build_adapter_registry,
)
from llm_gateway_advisor.config.settings import AdapterGateConfig, Settings

DISABLED_MESSAGE = "This adapter is disabled by configuration or registry gate."


class RecordingAdapter:
    def __init__(self, provider_family: str, *, streaming: bool = True) -> None:
        self.provider_family = provider_family
        self.streaming = streaming

    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=self.streaming,
            supports_tool_use_blocks=True,
            supports_usage_metadata=True,
            supports_error_normalization=True,
            provider_family=self.provider_family,
        )

    async def complete(self, request):  # pragma: no cover - registry tests do not call providers
        raise AssertionError("registry tests should not call complete")

    def stream(self, request):  # pragma: no cover - registry tests do not call providers
        raise AssertionError("registry tests should not call stream")

    def extract_usage(self, raw):  # pragma: no cover - registry tests do not call providers
        raise AssertionError("registry tests should not call extract_usage")

    def normalize_error(self, error):  # pragma: no cover - registry tests do not call providers
        raise AssertionError("registry tests should not call normalize_error")


def _settings(*, openai_enabled: bool = False) -> Settings:
    return Settings(
        routes={
            "glm51-with-gpt55-advisor": {
                "executor": {"provider": "anthropic", "model": "claude-sonnet-4-6"},
                "advisor": {"provider": "anthropic", "model": "claude-opus-4-6"},
            },
            "openai-compatible-advisor": {
                "executor": {"provider": "openai_compatible", "model": "opaque-upstream-alias"},
                "advisor": {"provider": "anthropic", "model": "claude-opus-4-6"},
            },
        },
        providers={
            "anthropic": {"enabled": True, "adapter": "anthropic", "api_key_env": "ANTHROPIC_API_KEY"},
            "openai_compatible": {
                "enabled": openai_enabled,
                "adapter": "openai_compatible",
                "backend": "litellm",
                "api_key_env": "OPENAI_COMPATIBLE_API_KEY",
            },
        },
    )


def test_settings_openai_compatible_provider_gate_defaults_disabled_when_absent() -> None:
    settings = Settings()

    gate = settings.provider_gate("openai_compatible")

    assert gate == AdapterGateConfig(enabled=False, adapter_type="openai_compatible")


def test_settings_anthropic_provider_gate_is_enabled_only_when_configured() -> None:
    absent_settings = Settings()
    configured_settings = _settings()

    assert absent_settings.provider_gate("anthropic") == AdapterGateConfig(enabled=False, adapter_type="anthropic")
    assert configured_settings.provider_gate("anthropic") == AdapterGateConfig(enabled=True, adapter_type="anthropic")


def test_adapter_registry_requires_configuration_gate_before_construction() -> None:
    registry = AdapterRegistry(
        allowed_adapters={"anthropic", "openai_compatible"},
        factories={
            "anthropic": lambda config: RecordingAdapter("anthropic"),
            "openai_compatible": lambda config: RecordingAdapter("openai_compatible"),
        },
    )

    with pytest.raises(AdapterRegistryError, match=DISABLED_MESSAGE):
        registry.build("openai_compatible", _settings(openai_enabled=False))


def test_adapter_registry_requires_allowlist_gate_separate_from_configuration() -> None:
    registry = AdapterRegistry(
        allowed_adapters={"anthropic"},
        factories={
            "anthropic": lambda config: RecordingAdapter("anthropic"),
            "openai_compatible": lambda config: RecordingAdapter("openai_compatible"),
        },
    )

    with pytest.raises(AdapterRegistryError, match=DISABLED_MESSAGE):
        registry.build("openai_compatible", _settings(openai_enabled=True))


def test_create_app_attaches_adapter_registry_built_from_settings() -> None:
    from llm_gateway_advisor.app import create_app

    app = create_app(settings=_settings(openai_enabled=True))

    assert "anthropic" in app.state.adapter_registry.available_adapter_names()
    assert "openai_compatible" in app.state.adapter_registry.available_adapter_names()


def test_litellm_openai_compatible_requires_settings_gate_and_registry_allowlist() -> None:
    registry = AdapterRegistry(
        allowed_adapters={"anthropic", "openai_compatible"},
        factories={
            "anthropic": lambda config: RecordingAdapter("anthropic"),
            "openai_compatible": lambda config: RecordingAdapter("openai_compatible"),
        },
    )

    adapter = registry.build("openai_compatible", _settings(openai_enabled=True))

    assert adapter.provider_family == "openai_compatible"


def test_build_adapter_registry_registers_primary_and_feature_flagged_secondary() -> None:
    registry = build_adapter_registry(
        settings=_settings(openai_enabled=True),
        allowed_adapters={"anthropic", "openai_compatible"},
    )

    assert "anthropic" in registry.available_adapter_names()
    assert "openai_compatible" in registry.available_adapter_names()


@pytest.mark.asyncio
async def test_adapter_capabilities_advertise_required_r14_contract() -> None:
    registry = AdapterRegistry(
        allowed_adapters={"anthropic"},
        factories={"anthropic": lambda config: RecordingAdapter("anthropic")},
    )

    capabilities = await registry.build("anthropic", _settings()).capabilities()

    assert capabilities.supports_non_streaming_messages is True
    assert capabilities.supports_streaming_messages is True
    assert capabilities.supports_usage_metadata is True
    assert capabilities.supports_error_normalization is True


@pytest.mark.asyncio
async def test_unsupported_streaming_capability_rejects_without_fallback() -> None:
    registry = AdapterRegistry(
        allowed_adapters={"anthropic"},
        factories={"anthropic": lambda config: RecordingAdapter("anthropic", streaming=False)},
    )

    with pytest.raises(AdapterRegistryError, match="Streaming is not supported by this adapter."):
        await registry.require_capability("anthropic", _settings(), "supports_streaming_messages")


@pytest.mark.asyncio
async def test_false_preset_streaming_tool_capability_rejects_before_adapter_dispatch() -> None:
    settings = Settings(
        routes={},
        providers={"glm": {"enabled": True, "adapter": "openai_compatible", "preset": "glm@v1"}},
    )
    calls = 0

    def factory(config):
        nonlocal calls
        calls += 1
        return RecordingAdapter("openai_compatible")

    registry = AdapterRegistry(allowed_adapters={"openai_compatible"}, factories={"openai_compatible": factory})

    with pytest.raises(AdapterRegistryError, match="Streaming tool use is not supported by this adapter."):
        await registry.require_capability("glm", settings, "supports_streaming_tool_use")

    assert calls == 0


@pytest.mark.asyncio
async def test_false_preset_streaming_usage_capability_rejects_before_adapter_dispatch() -> None:
    settings = Settings(
        routes={},
        providers={"glm": {"enabled": True, "adapter": "openai_compatible", "preset": "glm@v1"}},
    )
    calls = 0

    def factory(config):
        nonlocal calls
        calls += 1
        return RecordingAdapter("openai_compatible")

    registry = AdapterRegistry(allowed_adapters={"openai_compatible"}, factories={"openai_compatible": factory})

    with pytest.raises(AdapterRegistryError, match="Streaming usage is not supported by this adapter."):
        await registry.require_capability("glm", settings, "supports_streaming_usage")

    assert calls == 0
