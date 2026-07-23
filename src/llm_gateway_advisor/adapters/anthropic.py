"""Anthropic provider adapter."""

from __future__ import annotations

import os
import re
from collections.abc import AsyncIterator, Mapping
from typing import Any

from llm_gateway_advisor.adapters.base import (
    AdapterCapabilities,
    AdapterContentBlock,
    AdapterError,
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterStreamEvent,
    AdapterUsage,
)

_SECRET_PATTERN = re.compile(r"(sk-ant-[A-Za-z0-9_-]+|api[_-]?key=\S+|token\s+\S+)", re.IGNORECASE)


class AnthropicAdapter:
    """Normalize Anthropic SDK messages into the provider adapter contract."""

    def __init__(self, client: Any, *, supports_streaming_messages: bool = True) -> None:
        self._client = client
        self._supports_streaming_messages = supports_streaming_messages

    @classmethod
    def from_config(cls, config: Mapping[str, Any]) -> "AnthropicAdapter":
        try:
            from anthropic import AsyncAnthropic
        except ImportError as exc:  # pragma: no cover - dependency is installed in normal runtime
            raise AdapterError("provider_unavailable", 503, True, "Anthropic SDK is unavailable.") from exc
        api_key_env = config.get("api_key_env")
        kwargs: dict[str, Any] = {}
        if isinstance(api_key_env, str) and os.getenv(api_key_env):
            kwargs["api_key"] = os.environ[api_key_env]
        return cls(AsyncAnthropic(**kwargs))

    def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=self._supports_streaming_messages,
            supports_tool_use_blocks=True,
            supports_usage_metadata=True,
            supports_error_normalization=True,
            provider_family="anthropic",
        )

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        try:
            if hasattr(self._client, "create_message"):
                raw = await self._client.create_message(**self._request_kwargs(request, stream=False))
            else:
                raw = await self._client.messages.create(**self._request_kwargs(request, stream=False))
        except Exception as exc:  # noqa: BLE001 - provider exceptions normalize at boundary
            raise self.normalize_error(exc) from exc
        return self._response_from_raw(raw)

    async def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
        if not self._supports_streaming_messages:
            raise AdapterError("unsupported_capability", 400, False, "Streaming is not supported by this adapter.")
        try:
            if hasattr(self._client, "stream_message"):
                stream = self._client.stream_message(**self._request_kwargs(request, stream=True))
            else:
                stream = await self._client.messages.create(**self._request_kwargs(request, stream=True))
            async for raw_event in stream:
                yield self._stream_event_from_raw(raw_event)
        except AdapterError:
            raise
        except Exception as exc:  # noqa: BLE001 - provider exceptions normalize at boundary
            raise self.normalize_error(exc) from exc

    def extract_usage(self, raw: object) -> AdapterUsage:
        usage = _to_mapping(raw)
        if usage is None:
            return AdapterUsage()
        input_tokens = _int_or_none(usage.get("input_tokens"))
        output_tokens = _int_or_none(usage.get("output_tokens"))
        total_tokens = _int_or_none(usage.get("total_tokens"))
        if total_tokens is None and input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens
        return AdapterUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            raw_provider_usage=dict(usage),
        )

    def normalize_error(self, error: Exception | object) -> AdapterError:
        status_code = _int_or_none(getattr(error, "status_code", None)) or 503
        retryable = status_code in {408, 409, 429, 500, 502, 504}
        provider_code = getattr(error, "code", None)
        return AdapterError(
            kind="provider_error",
            status_code=status_code,
            retryable=retryable,
            message=_sanitize(str(error)),
            provider_code=provider_code if isinstance(provider_code, str) else None,
        )

    def _request_kwargs(self, request: AdapterMessageRequest, *, stream: bool) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "model": request.provider_model,
            "messages": list(request.messages),
            "stream": stream,
        }
        if request.max_tokens is not None:
            kwargs["max_tokens"] = request.max_tokens
        if request.system is not None:
            kwargs["system"] = request.system
        if request.temperature is not None:
            kwargs["temperature"] = request.temperature
        if request.stop_sequences is not None:
            kwargs["stop_sequences"] = list(request.stop_sequences)
        tools = request.metadata.get("tools")
        if isinstance(tools, list):
            kwargs["tools"] = [_render_anthropic_tool(tool) for tool in tools]
        return kwargs

    def _response_from_raw(self, raw: object) -> AdapterMessageResponse:
        data = _to_mapping(raw) or {}
        return AdapterMessageResponse(
            message_id=_str_or_default(data.get("id"), "msg_anthropic"),
            role=_str_or_default(data.get("role"), "assistant"),
            content_blocks=_content_blocks(data.get("content")),
            stop_reason=data.get("stop_reason") if isinstance(data.get("stop_reason"), str) else None,
            stop_sequence=data.get("stop_sequence") if isinstance(data.get("stop_sequence"), str) else None,
            usage=self.extract_usage(data.get("usage")),
        )

    def _stream_event_from_raw(self, raw: object) -> AdapterStreamEvent:
        data = _to_mapping(raw) or {}
        event_type = _str_or_default(data.get("type"), "provider_event")
        message = _to_mapping(data.get("message")) or {}
        content_block = _to_mapping(data.get("content_block")) or {}
        delta = _to_mapping(data.get("delta")) or None
        return AdapterStreamEvent(
            event_type=event_type,
            message_id=message.get("id") if isinstance(message.get("id"), str) else None,
            block_index=_int_or_none(data.get("index")),
            block_type=content_block.get("type") if isinstance(content_block.get("type"), str) else None,
            delta=delta,
            tool_use_id=content_block.get("id") if isinstance(content_block.get("id"), str) else None,
            stop_reason=data.get("stop_reason") if isinstance(data.get("stop_reason"), str) else None,
            usage=self.extract_usage(data.get("usage")),
        )


def _render_anthropic_tool(tool: object) -> object:
    if not isinstance(tool, Mapping) or tool.get("name") != "advisor":
        return tool
    name = tool.get("name")
    description = tool.get("description")
    input_schema = tool.get("input_schema")
    if not isinstance(name, str) or not isinstance(description, str) or not isinstance(input_schema, Mapping):
        return tool
    return {
        "type": "custom",
        "name": name,
        "description": description,
        "input_schema": dict(input_schema),
    }


def _content_blocks(raw: object) -> list[AdapterContentBlock]:
    if not isinstance(raw, list):
        return []
    blocks: list[AdapterContentBlock] = []
    for block in raw:
        data = _to_mapping(block)
        if data is None:
            continue
        blocks.append(
            AdapterContentBlock(
                type=_str_or_default(data.get("type"), "text"),
                text=data.get("text") if isinstance(data.get("text"), str) else None,
                id=data.get("id") if isinstance(data.get("id"), str) else None,
                tool_use_id=data.get("tool_use_id") if isinstance(data.get("tool_use_id"), str) else None,
                data={k: v for k, v in data.items() if k not in {"type", "text", "id", "tool_use_id"}},
            )
        )
    return blocks


def _to_mapping(value: object) -> Mapping[str, Any] | None:
    if isinstance(value, Mapping):
        return value
    if hasattr(value, "model_dump"):
        dumped = value.model_dump(exclude_none=True)
        return dumped if isinstance(dumped, Mapping) else None
    return None


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) else None


def _str_or_default(value: object, default: str) -> str:
    return value if isinstance(value, str) else default


def _sanitize(message: str) -> str:
    return _SECRET_PATTERN.sub("[REDACTED]", message)
