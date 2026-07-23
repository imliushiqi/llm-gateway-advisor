"""LiteLLM-backed OpenAI-compatible provider adapter."""

from __future__ import annotations

import os
import re
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass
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

_SECRET_PATTERN = re.compile(r"(sk-[A-Za-z0-9_-]+|api[_-]?key=\S+|token\s+\S+)", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class _OpenAICompatibleConfig:
    base_url: str | None = None
    api_key_env: str | None = None
    supports_streaming_messages: bool = True
    supports_tool_use_blocks: bool = True
    supports_usage_metadata: bool = True
    supports_streaming_tool_use: bool = True
    supports_streaming_usage: bool = True

    @classmethod
    def from_mapping(cls, config: Mapping[str, Any]) -> "_OpenAICompatibleConfig":
        return cls(
            base_url=config.get("base_url") if isinstance(config.get("base_url"), str) else None,
            api_key_env=config.get("api_key_env") if isinstance(config.get("api_key_env"), str) else None,
            supports_streaming_messages=_bool_or_default(config.get("supports_streaming_messages"), True),
            supports_tool_use_blocks=_bool_or_default(config.get("supports_tool_use_blocks"), True),
            supports_usage_metadata=_bool_or_default(config.get("supports_usage_metadata"), True),
            supports_streaming_tool_use=_bool_or_default(config.get("supports_streaming_tool_use"), True),
            supports_streaming_usage=_bool_or_default(config.get("supports_streaming_usage"), True),
        )


@dataclass(slots=True)
class _OpenToolBlock:
    block_index: int
    tool_use_id: str


class _LiteLLMClient:
    async def acompletion(self, **kwargs: Any) -> Any:
        import litellm

        return await litellm.acompletion(**kwargs)


class OpenAICompatibleAdapter:
    """Normalize LiteLLM OpenAI-compatible responses into the adapter contract."""

    def __init__(
        self,
        client: Any | None = None,
        *,
        supports_streaming_messages: bool = True,
        config: _OpenAICompatibleConfig | None = None,
    ) -> None:
        self._client = client or _LiteLLMClient()
        self._config = config or _OpenAICompatibleConfig(supports_streaming_messages=supports_streaming_messages)

    @classmethod
    def from_config(cls, config: Mapping[str, Any], *, client: Any | None = None) -> "OpenAICompatibleAdapter":
        return cls(client=client, config=_OpenAICompatibleConfig.from_mapping(config))

    def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=self._config.supports_streaming_messages,
            supports_tool_use_blocks=self._config.supports_tool_use_blocks,
            supports_usage_metadata=self._config.supports_usage_metadata,
            supports_error_normalization=True,
            provider_family="openai_compatible",
            supports_streaming_tool_use=self._config.supports_streaming_tool_use,
            supports_streaming_usage=self._config.supports_streaming_usage,
        )

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        try:
            raw = await self._client.acompletion(**self._request_kwargs(request, stream=False))
        except Exception as exc:  # noqa: BLE001 - provider exceptions normalize at boundary
            raise self.normalize_error(exc) from exc
        return self._response_from_raw(raw)

    async def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
        if not self._config.supports_streaming_messages:
            raise AdapterError("unsupported_capability", 400, False, "Streaming is not supported by this adapter.")
        tool_blocks: dict[tuple[int, int], _OpenToolBlock] = {}
        next_block_index = 0
        try:
            stream = await self._client.acompletion(**self._request_kwargs(request, stream=True))
            async for raw_event in stream:
                events, next_block_index = self._stream_events_from_raw(raw_event, tool_blocks, next_block_index)
                for event in events:
                    yield event
        except AdapterError:
            raise
        except Exception as exc:  # noqa: BLE001 - provider exceptions normalize at boundary
            raise self.normalize_error(exc) from exc

    def extract_usage(self, raw: object) -> AdapterUsage:
        usage = _to_mapping(raw)
        if usage is None:
            return AdapterUsage()
        input_tokens = _int_or_none(usage.get("prompt_tokens"))
        output_tokens = _int_or_none(usage.get("completion_tokens"))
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
        if self._config.base_url is not None:
            kwargs["api_base"] = self._config.base_url
        if self._config.api_key_env is not None:
            api_key = os.getenv(self._config.api_key_env)
            if api_key:
                kwargs["api_key"] = api_key
        if request.max_tokens is not None:
            kwargs["max_tokens"] = request.max_tokens
        if request.temperature is not None:
            kwargs["temperature"] = request.temperature
        if request.stop_sequences is not None:
            kwargs["stop"] = list(request.stop_sequences)
        tools = request.metadata.get("tools")
        if isinstance(tools, list):
            kwargs["tools"] = [_render_openai_tool(tool) for tool in tools]
        return kwargs

    def _response_from_raw(self, raw: object) -> AdapterMessageResponse:
        data = _to_mapping(raw) or {}
        choices = data.get("choices") if isinstance(data.get("choices"), list) else []
        first_choice = _to_mapping(choices[0]) if choices else {}
        message = _to_mapping(first_choice.get("message")) if first_choice else {}
        finish_reason = first_choice.get("finish_reason") if first_choice else None
        return AdapterMessageResponse(
            message_id=_str_or_default(data.get("id"), "chatcmpl_openai_compatible"),
            role=_str_or_default(message.get("role") if message else None, "assistant"),
            content_blocks=_content_blocks(message),
            stop_reason=_stop_reason(finish_reason),
            stop_sequence=None,
            usage=self.extract_usage(data.get("usage")),
        )

    def _stream_events_from_raw(
        self,
        raw: object,
        tool_blocks: dict[tuple[int, int], _OpenToolBlock],
        next_block_index: int,
    ) -> tuple[list[AdapterStreamEvent], int]:
        data = _to_mapping(raw) or {}
        message_id = data.get("id") if isinstance(data.get("id"), str) else None
        usage = self.extract_usage(data.get("usage")) if data.get("usage") is not None else None
        choices = data.get("choices") if isinstance(data.get("choices"), list) else []
        if not choices:
            return ([AdapterStreamEvent(event_type="usage", message_id=message_id, usage=usage)] if usage is not None else []), next_block_index

        events: list[AdapterStreamEvent] = []
        usage_attached = False
        for choice_position, raw_choice in enumerate(choices):
            choice = _to_mapping(raw_choice) or {}
            choice_index = _int_or_none(choice.get("index"))
            if choice_index is None:
                choice_index = choice_position
            delta = _to_mapping(choice.get("delta")) or {}
            content = delta.get("content")
            if isinstance(content, str):
                events.append(AdapterStreamEvent(event_type="content_block_delta", message_id=message_id, delta={"text": content}))

            raw_tool_calls = delta.get("tool_calls")
            if isinstance(raw_tool_calls, list):
                for tool_position, raw_tool_call in enumerate(raw_tool_calls):
                    tool_call = _to_mapping(raw_tool_call) or {}
                    tool_index = _int_or_none(tool_call.get("index"))
                    if tool_index is None:
                        tool_index = tool_position
                    key = (choice_index, tool_index)
                    function = _to_mapping(tool_call.get("function")) or {}
                    tool = tool_blocks.get(key)
                    if tool is None:
                        tool_use_id = tool_call.get("id") if isinstance(tool_call.get("id"), str) else f"call_{choice_index}_{tool_index}"
                        tool = _OpenToolBlock(next_block_index, tool_use_id)
                        tool_blocks[key] = tool
                        next_block_index += 1
                        start_delta: dict[str, Any] = {"type": "tool_use"}
                        if isinstance(function.get("name"), str):
                            start_delta["name"] = function["name"]
                        events.append(
                            AdapterStreamEvent(
                                event_type="content_block_start",
                                message_id=message_id,
                                block_index=tool.block_index,
                                block_type="tool_use",
                                delta=start_delta,
                                tool_use_id=tool.tool_use_id,
                            )
                        )
                    arguments = function.get("arguments")
                    if isinstance(arguments, str) and arguments:
                        events.append(
                            AdapterStreamEvent(
                                event_type="content_block_delta",
                                message_id=message_id,
                                block_index=tool.block_index,
                                block_type="tool_use",
                                delta={"type": "input_json_delta", "partial_json": arguments},
                                tool_use_id=tool.tool_use_id,
                            )
                        )

            finish_reason = choice.get("finish_reason")
            if isinstance(finish_reason, str):
                stop_reason = _stop_reason(finish_reason)
                if finish_reason == "tool_calls":
                    open_keys = [key for key in tool_blocks if key[0] == choice_index]
                    for key in open_keys:
                        tool = tool_blocks.pop(key)
                        events.append(
                            AdapterStreamEvent(
                                event_type="content_block_stop",
                                message_id=message_id,
                                block_index=tool.block_index,
                                block_type="tool_use",
                                tool_use_id=tool.tool_use_id,
                            )
                        )
                events.append(
                    AdapterStreamEvent(
                        event_type="message_stop",
                        message_id=message_id,
                        stop_reason=stop_reason,
                        usage=usage if not usage_attached else None,
                    )
                )
                usage_attached = usage is not None
        if usage is not None and not usage_attached:
            events.append(AdapterStreamEvent(event_type="usage", message_id=message_id, usage=usage))
        return events, next_block_index


def _render_openai_tool(tool: object) -> object:
    if not isinstance(tool, Mapping) or tool.get("name") != "advisor":
        return tool
    name = tool.get("name")
    description = tool.get("description")
    input_schema = tool.get("input_schema")
    if not isinstance(name, str) or not isinstance(description, str) or not isinstance(input_schema, Mapping):
        return tool
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": dict(input_schema),
        },
    }


def _content_blocks(message: Mapping[str, Any] | None) -> list[AdapterContentBlock]:
    if message is None:
        return []
    blocks: list[AdapterContentBlock] = []
    content = message.get("content")
    if isinstance(content, str):
        blocks.append(AdapterContentBlock(type="text", text=content))
    elif isinstance(content, list):
        for block in content:
            data = _to_mapping(block)
            if data is None:
                continue
            blocks.append(
                AdapterContentBlock(
                    type=_str_or_default(data.get("type"), "text"),
                    text=data.get("text") if isinstance(data.get("text"), str) else None,
                    id=data.get("id") if isinstance(data.get("id"), str) else None,
                    tool_use_id=data.get("tool_use_id") if isinstance(data.get("tool_use_id"), str) else None,
                    data={key: value for key, value in data.items() if key not in {"type", "text", "id", "tool_use_id"}},
                )
            )
    raw_tool_calls = message.get("tool_calls")
    if isinstance(raw_tool_calls, list):
        for raw_tool_call in raw_tool_calls:
            tool_call = _to_mapping(raw_tool_call) or {}
            function = _to_mapping(tool_call.get("function")) or {}
            tool_use_id = tool_call.get("id") if isinstance(tool_call.get("id"), str) else None
            data: dict[str, Any] = {}
            if isinstance(function.get("name"), str):
                data["name"] = function["name"]
            if isinstance(function.get("arguments"), str):
                data["input"] = function["arguments"]
            blocks.append(AdapterContentBlock(type="tool_use", id=tool_use_id, tool_use_id=tool_use_id, data=data))
    return blocks


def _to_mapping(value: object) -> Mapping[str, Any] | None:
    if isinstance(value, Mapping):
        return value
    if hasattr(value, "model_dump"):
        dumped = value.model_dump(exclude_none=True)
        return dumped if isinstance(dumped, Mapping) else None
    return None


def _bool_or_default(value: object, default: bool) -> bool:
    return value if isinstance(value, bool) else default


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) else None


def _str_or_default(value: object, default: str) -> str:
    return value if isinstance(value, str) else default


def _stop_reason(finish_reason: object) -> str | None:
    if not isinstance(finish_reason, str):
        return None
    return "tool_use" if finish_reason == "tool_calls" else finish_reason


def _sanitize(message: str) -> str:
    return _SECRET_PATTERN.sub("[REDACTED]", message)
