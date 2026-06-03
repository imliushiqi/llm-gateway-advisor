"""LiteLLM-backed OpenAI-compatible provider adapter."""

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

_SECRET_PATTERN = re.compile(r"(sk-[A-Za-z0-9_-]+|api[_-]?key=\S+|token\s+\S+)", re.IGNORECASE)


class _LiteLLMClient:
    async def acompletion(self, **kwargs: Any) -> Any:
        import litellm

        return await litellm.acompletion(**kwargs)


class OpenAICompatibleAdapter:
    """Normalize LiteLLM OpenAI-compatible responses into the adapter contract."""

    def __init__(self, client: Any | None = None, *, supports_streaming_messages: bool = True) -> None:
        self._client = client or _LiteLLMClient()
        self._supports_streaming_messages = supports_streaming_messages

    @classmethod
    def from_config(cls, config: Mapping[str, Any]) -> "OpenAICompatibleAdapter":
        del config
        return cls()

    def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=self._supports_streaming_messages,
            supports_tool_use_blocks="openai_compatible",
            supports_usage_metadata=True,
            supports_error_normalization=True,
            provider_family="openai_compatible",
        )

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        try:
            raw = await self._client.acompletion(**self._request_kwargs(request, stream=False))
        except Exception as exc:  # noqa: BLE001 - provider exceptions normalize at boundary
            raise self.normalize_error(exc) from exc
        return self._response_from_raw(raw)

    async def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
        if not self._supports_streaming_messages:
            raise AdapterError("unsupported_capability", 400, False, "Streaming is not supported by this adapter.")
        try:
            stream = await self._client.acompletion(**self._request_kwargs(request, stream=True))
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
        api_key = os.getenv("LITELLM_OPENAI_COMPATIBLE_API_KEY") or os.getenv("OPENAI_COMPATIBLE_API_KEY")
        if api_key:
            kwargs["api_key"] = api_key
        if request.max_tokens is not None:
            kwargs["max_tokens"] = request.max_tokens
        if request.temperature is not None:
            kwargs["temperature"] = request.temperature
        if request.stop_sequences is not None:
            kwargs["stop"] = list(request.stop_sequences)
        return kwargs

    def _response_from_raw(self, raw: object) -> AdapterMessageResponse:
        data = _to_mapping(raw) or {}
        choices = data.get("choices") if isinstance(data.get("choices"), list) else []
        first_choice = _to_mapping(choices[0]) if choices else {}
        message = _to_mapping(first_choice.get("message")) if first_choice else {}
        return AdapterMessageResponse(
            message_id=_str_or_default(data.get("id"), "chatcmpl_openai_compatible"),
            role=_str_or_default(message.get("role") if message else None, "assistant"),
            content_blocks=_content_blocks(message.get("content") if message else None),
            stop_reason=first_choice.get("finish_reason") if isinstance(first_choice.get("finish_reason"), str) else None,
            stop_sequence=None,
            usage=self.extract_usage(data.get("usage")),
        )

    def _stream_event_from_raw(self, raw: object) -> AdapterStreamEvent:
        data = _to_mapping(raw) or {}
        choices = data.get("choices") if isinstance(data.get("choices"), list) else []
        first_choice = _to_mapping(choices[0]) if choices else {}
        delta = _to_mapping(first_choice.get("delta")) if first_choice else None
        finish_reason = first_choice.get("finish_reason") if first_choice else None
        return AdapterStreamEvent(
            event_type="message_stop" if isinstance(finish_reason, str) else "content_block_delta",
            message_id=data.get("id") if isinstance(data.get("id"), str) else None,
            delta={"text": delta.get("content")} if delta and isinstance(delta.get("content"), str) else None,
            stop_reason=finish_reason if isinstance(finish_reason, str) else None,
            usage=self.extract_usage(data.get("usage")),
        )


def _content_blocks(raw: object) -> list[AdapterContentBlock]:
    if isinstance(raw, str):
        return [AdapterContentBlock(type="text", text=raw)]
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
