from __future__ import annotations

import pytest

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest, AdapterUsage
from llm_gateway_advisor.adapters.openai_compatible import OpenAICompatibleAdapter


def _request(*, stream: bool = False) -> AdapterMessageRequest:
    return AdapterMessageRequest(
        request_id="req_openai_compatible",
        client_model_alias="openai-compatible-advisor",
        provider_model="upstream-model-alias",
        messages=[{"role": "user", "content": "hello"}],
        max_tokens=64,
        stream=stream,
    )


class StubLiteLLMClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def acompletion(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get("stream"):
            async def _events():
                yield {"id": "chatcmpl_1", "choices": [{"delta": {"content": "hi"}}]}
                yield {"id": "chatcmpl_1", "choices": [{"finish_reason": "stop"}], "usage": {"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13}}

            return _events()
        return {
            "id": "chatcmpl_1",
            "choices": [{"message": {"role": "assistant", "content": "hello from litellm"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13},
        }


def test_openai_compatible_adapter_capabilities_cover_r14_contract() -> None:
    adapter = OpenAICompatibleAdapter(client=StubLiteLLMClient())

    capabilities = adapter.capabilities()

    assert capabilities.supports_non_streaming_messages is True
    assert capabilities.supports_streaming_messages is True
    assert capabilities.supports_tool_use_blocks == "openai_compatible"
    assert capabilities.supports_usage_metadata is True
    assert capabilities.supports_error_normalization is True
    assert capabilities.provider_family == "openai_compatible"


@pytest.mark.asyncio
async def test_openai_compatible_adapter_complete_maps_litellm_response_to_contract() -> None:
    client = StubLiteLLMClient()
    adapter = OpenAICompatibleAdapter(client=client)

    response = await adapter.complete(_request())

    assert response.message_id == "chatcmpl_1"
    assert response.role == "assistant"
    assert response.content_blocks[0].type == "text"
    assert response.content_blocks[0].text == "hello from litellm"
    assert response.stop_reason == "stop"
    assert response.usage.input_tokens == 5
    assert response.usage.output_tokens == 8
    assert response.usage.total_tokens == 13
    assert client.calls[0]["model"] == "upstream-model-alias"


@pytest.mark.asyncio
async def test_openai_compatible_adapter_stream_maps_litellm_events_and_usage() -> None:
    adapter = OpenAICompatibleAdapter(client=StubLiteLLMClient())

    events = [event async for event in adapter.stream(_request(stream=True))]

    assert [event.event_type for event in events] == ["content_block_delta", "message_stop"]
    assert events[0].delta == {"text": "hi"}
    assert events[1].stop_reason == "stop"
    assert events[1].usage == AdapterUsage(
        input_tokens=5,
        output_tokens=8,
        total_tokens=13,
        raw_provider_usage={"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13},
    )


def test_openai_compatible_adapter_extract_usage_preserves_raw_metadata() -> None:
    adapter = OpenAICompatibleAdapter(client=StubLiteLLMClient())

    usage = adapter.extract_usage({"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13})

    assert usage.input_tokens == 5
    assert usage.output_tokens == 8
    assert usage.total_tokens == 13
    assert usage.raw_provider_usage == {"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13}


def test_openai_compatible_adapter_normalize_error_sanitizes_provider_exception() -> None:
    adapter = OpenAICompatibleAdapter(client=StubLiteLLMClient())

    error = adapter.normalize_error(RuntimeError("litellm failed with api_key=secret"))

    assert isinstance(error, AdapterError)
    assert error.kind == "provider_error"
    assert error.retryable is False
    assert "secret" not in error.message


@pytest.mark.asyncio
async def test_openai_compatible_adapter_rejects_unsupported_stream_without_fallback() -> None:
    adapter = OpenAICompatibleAdapter(client=StubLiteLLMClient(), supports_streaming_messages=False)

    with pytest.raises(AdapterError, match="Streaming is not supported by this adapter."):
        [event async for event in adapter.stream(_request(stream=True))]
