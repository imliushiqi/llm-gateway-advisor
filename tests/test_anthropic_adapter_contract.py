from __future__ import annotations

import pytest

from llm_gateway_advisor.adapters.anthropic import AnthropicAdapter
from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest, AdapterUsage
from llm_gateway_advisor.services.advisor_schema import AdvisorSchemaMode, AdvisorSchemaPolicy


def _request(*, stream: bool = False, tools: list[dict[str, object]] | None = None, tool_choice: object | None = None) -> AdapterMessageRequest:
    return AdapterMessageRequest(
        request_id="req_anthropic",
        client_model_alias="glm51-with-gpt55-advisor",
        provider_model="claude-sonnet-4-6",
        messages=[{"role": "user", "content": "hello"}],
        max_tokens=64,
        stream=stream,
        metadata={
            **({"tools": tools} if tools is not None else {}),
            **({"tool_choice": tool_choice} if tool_choice is not None else {}),
        },
    )


class StubAnthropicClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def create_message(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "id": "msg_1",
            "role": "assistant",
            "content": [{"type": "text", "text": "hello from anthropic"}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 4, "output_tokens": 6},
        }

    async def stream_message(self, **kwargs):
        self.calls.append(kwargs)
        yield {"type": "message_start", "message": {"id": "msg_1"}}
        yield {"type": "content_block_start", "index": 0, "content_block": {"type": "text"}}
        yield {"type": "content_block_delta", "index": 0, "delta": {"text": "hello"}}
        yield {"type": "message_delta", "usage": {"output_tokens": 6}}
        yield {"type": "message_stop"}


def test_anthropic_adapter_capabilities_cover_r14_contract() -> None:
    adapter = AnthropicAdapter(client=StubAnthropicClient())

    capabilities = adapter.capabilities()

    assert capabilities.supports_non_streaming_messages is True
    assert capabilities.supports_streaming_messages is True
    assert capabilities.supports_tool_use_blocks is True
    assert capabilities.supports_usage_metadata is True
    assert capabilities.supports_error_normalization is True
    assert capabilities.provider_family == "anthropic"


@pytest.mark.asyncio
async def test_anthropic_adapter_renders_only_logical_advisor_as_native_custom_tool() -> None:
    client = StubAnthropicClient()
    adapter = AnthropicAdapter(client=client)
    advisor = {
        **AdvisorSchemaPolicy(AdvisorSchemaMode.HIGH_FIDELITY).tool_definition(),
        "schema_version": "advisor-tool-schema/v1",
        "beta_field": "not-forwarded",
    }
    client_tool = {"type": "function", "function": {"name": "read_file", "parameters": {"type": "object"}}}

    await adapter.complete(_request(tools=[client_tool, advisor], tool_choice={"type": "function", "function": {"name": "read_file"}}))

    assert client.calls[0]["tools"] == [
        client_tool,
        {
            "type": "custom",
            "name": "advisor",
            "description": "Consult the advisor model for strategic guidance",
            "input_schema": AdvisorSchemaPolicy(AdvisorSchemaMode.HIGH_FIDELITY).tool_definition()["input_schema"],
        },
    ]
    assert "tool_choice" not in client.calls[0]


@pytest.mark.asyncio
async def test_anthropic_adapter_complete_maps_response_to_adapter_contract() -> None:
    client = StubAnthropicClient()
    adapter = AnthropicAdapter(client=client)

    response = await adapter.complete(_request())

    assert response.message_id == "msg_1"
    assert response.role == "assistant"
    assert response.content_blocks[0].type == "text"
    assert response.content_blocks[0].text == "hello from anthropic"
    assert response.stop_reason == "end_turn"
    assert response.usage.input_tokens == 4
    assert response.usage.output_tokens == 6
    assert client.calls[0]["model"] == "claude-sonnet-4-6"


@pytest.mark.asyncio
async def test_anthropic_adapter_stream_maps_events_and_usage() -> None:
    adapter = AnthropicAdapter(client=StubAnthropicClient())

    events = [event async for event in adapter.stream(_request(stream=True))]

    assert [event.event_type for event in events] == [
        "message_start",
        "content_block_start",
        "content_block_delta",
        "message_delta",
        "message_stop",
    ]
    assert events[3].usage == AdapterUsage(output_tokens=6, raw_provider_usage={"output_tokens": 6})


def test_anthropic_adapter_extract_usage_preserves_raw_metadata() -> None:
    adapter = AnthropicAdapter(client=StubAnthropicClient())

    usage = adapter.extract_usage({"input_tokens": 4, "output_tokens": 6})

    assert usage.input_tokens == 4
    assert usage.output_tokens == 6
    assert usage.total_tokens == 10
    assert usage.raw_provider_usage == {"input_tokens": 4, "output_tokens": 6}


def test_anthropic_adapter_normalize_error_sanitizes_provider_exception() -> None:
    adapter = AnthropicAdapter(client=StubAnthropicClient())

    error = adapter.normalize_error(RuntimeError("upstream overloaded with secret token sk-ant-123"))

    assert isinstance(error, AdapterError)
    assert error.kind == "provider_error"
    assert error.retryable is False
    assert "sk-ant-123" not in error.message


@pytest.mark.asyncio
async def test_anthropic_adapter_rejects_unsupported_stream_without_fallback() -> None:
    adapter = AnthropicAdapter(client=StubAnthropicClient(), supports_streaming_messages=False)

    with pytest.raises(AdapterError, match="Streaming is not supported by this adapter."):
        [event async for event in adapter.stream(_request(stream=True))]
