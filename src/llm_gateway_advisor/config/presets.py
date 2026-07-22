"""Static, versioned provider routing contracts."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class PresetCapabilities:
    """Provider capabilities proven for a single versioned preset."""

    text_streaming: bool
    tool_streaming: bool
    streaming_usage: bool


@dataclass(frozen=True, slots=True)
class PresetV1:
    """Immutable server-owned contract for an OpenAI-compatible provider."""

    identifier: str
    schema_version: int
    base_url: str
    api_key_env: str
    model_aliases: Mapping[str, str]
    capabilities: PresetCapabilities

    def resolve_model(self, alias: str) -> str:
        """Resolve an operator-selected alias without accepting arbitrary models."""

        try:
            return self.model_aliases[alias]
        except KeyError as exc:
            raise ValueError(f"unsupported model alias '{alias}' for preset '{self.identifier}'") from exc


def _aliases(**aliases: str) -> Mapping[str, str]:
    return MappingProxyType(aliases)


PRESETS: Mapping[str, PresetV1] = MappingProxyType(
    {
        "deepseek@v1": PresetV1(
            identifier="deepseek@v1",
            schema_version=1,
            base_url="https://api.deepseek.com",
            api_key_env="DEEPSEEK_API_KEY",
            model_aliases=_aliases(chat="deepseek-chat", reasoner="deepseek-reasoner"),
            capabilities=PresetCapabilities(text_streaming=True, tool_streaming=True, streaming_usage=True),
        ),
        "openrouter@v1": PresetV1(
            identifier="openrouter@v1",
            schema_version=1,
            base_url="https://openrouter.ai/api/v1",
            api_key_env="OPENROUTER_API_KEY",
            model_aliases=_aliases(**{"gpt-4.1": "openai/gpt-4.1"}),
            capabilities=PresetCapabilities(text_streaming=True, tool_streaming=True, streaming_usage=True),
        ),
        "glm@v1": PresetV1(
            identifier="glm@v1",
            schema_version=1,
            base_url="https://open.bigmodel.cn/api/paas/v4/",
            api_key_env="ZAI_API_KEY",
            model_aliases=_aliases(**{"glm-4.7": "glm-4.7"}),
            capabilities=PresetCapabilities(text_streaming=True, tool_streaming=False, streaming_usage=False),
        ),
    }
)


def get_preset(identifier: str) -> PresetV1:
    """Look up an exact versioned preset identifier."""

    try:
        return PRESETS[identifier]
    except KeyError as exc:
        raise ValueError(f"unknown provider preset '{identifier}'") from exc
