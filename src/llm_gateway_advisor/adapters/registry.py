"""Provider adapter registry with configuration and capability gates."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from llm_gateway_advisor.adapters.base import AdapterCapabilities, ProviderAdapter
from llm_gateway_advisor.config.settings import Settings

DISABLED_MESSAGE = "This adapter is disabled by configuration or registry gate."


class AdapterRegistryError(Exception):
    """Client-safe registry/capability gate failure."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


AdapterFactory = Callable[[Mapping[str, Any]], ProviderAdapter]


class AdapterRegistry:
    """Build and gate provider adapters from settings-owned provider names."""

    def __init__(
        self,
        *,
        allowed_adapters: set[str],
        factories: Mapping[str, AdapterFactory],
        instances: Mapping[str, ProviderAdapter] | None = None,
    ) -> None:
        self._allowed_adapters = set(allowed_adapters)
        self._factories = dict(factories)
        self._instances = dict(instances or {})

    def available_adapter_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._allowed_adapters & set(self._factories)))

    def build(self, provider_name: str, settings: Settings) -> ProviderAdapter:
        if provider_name in self._instances:
            return self._instances[provider_name]
        gate = settings.provider_gate(provider_name)
        if gate.enabled is not True or gate.adapter_type not in self._allowed_adapters:
            raise AdapterRegistryError(DISABLED_MESSAGE)
        factory = self._factories.get(gate.adapter_type)
        if factory is None:
            raise AdapterRegistryError(DISABLED_MESSAGE)
        if provider_name in self._instances:
            return self._instances[provider_name]
        config = settings.resolved_provider_config(provider_name)
        adapter = factory(config)
        self._instances[provider_name] = adapter
        return adapter

    async def require_capability(
        self,
        provider_name: str,
        settings: Settings,
        capability_name: str,
    ) -> ProviderAdapter:
        config = settings.resolved_provider_config(provider_name)
        if config.get(capability_name) is False:
            raise AdapterRegistryError(_unsupported_capability_message(capability_name), status_code=400)
        adapter = self.build(provider_name, settings)
        capabilities = adapter.capabilities()
        if hasattr(capabilities, "__await__"):
            capabilities = await capabilities
        if getattr(capabilities, capability_name) is not True:
            raise AdapterRegistryError(_unsupported_capability_message(capability_name), status_code=400)
        return adapter


def _unsupported_capability_message(capability_name: str) -> str:
    if capability_name == "supports_streaming_messages":
        return "Streaming is not supported by this adapter."
    if capability_name == "supports_non_streaming_messages":
        return "Non-streaming messages are not supported by this adapter."
    if capability_name == "supports_tool_use_blocks":
        return "Tool use blocks are not supported by this adapter."
    if capability_name == "supports_streaming_tool_use":
        return "Streaming tool use is not supported by this adapter."
    if capability_name == "supports_streaming_usage":
        return "Streaming usage is not supported by this adapter."
    if capability_name == "supports_usage_metadata":
        return "Usage metadata is not supported by this adapter."
    if capability_name == "supports_error_normalization":
        return "Error normalization is not supported by this adapter."
    return "Required adapter capability is not supported."


def _missing_factory(config: Mapping[str, Any]) -> ProviderAdapter:
    del config
    raise AdapterRegistryError(DISABLED_MESSAGE)


def _anthropic_factory(config: Mapping[str, Any]) -> ProviderAdapter:
    from llm_gateway_advisor.adapters.anthropic import AnthropicAdapter

    return AnthropicAdapter.from_config(config)


def _openai_compatible_factory(config: Mapping[str, Any]) -> ProviderAdapter:
    from llm_gateway_advisor.adapters.openai_compatible import OpenAICompatibleAdapter

    return OpenAICompatibleAdapter.from_config(config)


def build_adapter_registry(settings: Settings, allowed_adapters: Sequence[str] | set[str] | None = None) -> AdapterRegistry:
    allowed = set(allowed_adapters or {settings.provider_gate(name).adapter_type for name in settings.providers})
    factories: dict[str, AdapterFactory] = {
        "anthropic": _anthropic_factory,
        "openai_compatible": _openai_compatible_factory,
    }
    return AdapterRegistry(allowed_adapters=allowed, factories=factories)


def registry_from_adapters(adapters: Mapping[str, ProviderAdapter]) -> AdapterRegistry:
    return AdapterRegistry(
        allowed_adapters=set(adapters),
        factories={name: (lambda config, adapter=adapter: adapter) for name, adapter in adapters.items()},
        instances=adapters,
    )
