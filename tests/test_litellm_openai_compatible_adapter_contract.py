from __future__ import annotations

import pytest

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest, AdapterUsage
from llm_gateway_advisor.adapters.openai_compatible import OpenAICompatibleAdapter
from llm_gateway_advisor.services.advisor_schema import AdvisorSchemaMode, AdvisorSchemaPolicy


def _request(*, stream: bool = False, tools: list[dict[str, object]] | None = None) -> AdapterMessageRequest:
    return AdapterMessageRequest(
        request_id="req_openai_compatible",
        client_model_alias="openai-compatible-advisor",
        provider_model="upstream-model-alias",
        messages=[{"role": "user", "content": "hello"}],
        max_tokens=64,
        stream=stream,
        metadata={"tools": tools} if tools is not None else {},
    )


class StubLiteLLMClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def acompletion(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get("stream"):

            async def _events():
                yield {"id": "chatcmpl_1", "choices": [{"delta": {"content": "hi"}}]}
                yield {
                    "id": "chatcmpl_1",
                    "choices": [{"finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13},
                }

            return _events()
        return {
            "id": "chatcmpl_1",
            "choices": [{"message": {"role": "assistant", "content": "hello from litellm"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13},
        }


class ToolReplayLiteLLMClient(StubLiteLLMClient):
    async def acompletion(self, **kwargs):
        self.calls.append(kwargs)
        if not kwargs.get("stream"):
            return {
                "id": "chatcmpl_tools",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": "call_advisor",
                                    "type": "function",
                                    "function": {"name": "advisor", "arguments": '{"question":"check"}'},
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
                "usage": {"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13},
            }

        async def _events():
            yield {
                "id": "chatcmpl_tools",
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": "call_advisor",
                                    "type": "function",
                                    "function": {"name": "advisor", "arguments": '{"question":"first '},
                                }
                            ]
                        },
                    }
                ],
            }
            yield {
                "id": "chatcmpl_tools",
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {"index": 0, "function": {"arguments": 'second"}'}},
                                {
                                    "index": 1,
                                    "id": "call_search",
                                    "type": "function",
                                    "function": {"name": "search", "arguments": '{"query":"docs"}'},
                                },
                            ]
                        },
                    }
                ],
            }
            yield {
                "id": "chatcmpl_tools",
                "choices": [{"index": 0, "finish_reason": "tool_calls"}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13},
            }
            yield {
                "id": "chatcmpl_tools",
                "choices": [],
                "usage": {"prompt_tokens": 7, "completion_tokens": 9, "total_tokens": 16},
            }

        return _events()


def _configured_adapter(client: StubLiteLLMClient) -> OpenAICompatibleAdapter:
    return OpenAICompatibleAdapter.from_config(
        {
            "base_url": "https://provider.example.test/v1",
            "api_key_env": "TEST_PROVIDER_API_KEY",
            "supports_streaming_messages": True,
            "supports_tool_use_blocks": True,
            "supports_usage_metadata": True,
        },
        client=client,
    )


def test_openai_compatible_adapter_capabilities_cover_r14_contract() -> None:
    adapter = OpenAICompatibleAdapter(client=StubLiteLLMClient())

    capabilities = adapter.capabilities()

    assert capabilities.supports_non_streaming_messages is True
    assert capabilities.supports_streaming_messages is True
    assert capabilities.supports_tool_use_blocks is True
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
async def test_openai_compatible_adapter_renders_logical_advisor_as_native_function_tool() -> None:
    client = StubLiteLLMClient()
    adapter = OpenAICompatibleAdapter(client=client)
    advisor = {
        **AdvisorSchemaPolicy(AdvisorSchemaMode.HIGH_FIDELITY).tool_definition(),
        "schema_version": "advisor-tool-schema/v1",
        "beta_field": "not-forwarded",
    }
    client_tool = {"type": "function", "function": {"name": "read_file", "parameters": {"type": "object"}}}

    await adapter.complete(_request(tools=[client_tool, advisor]))

    assert client.calls[0]["tools"] == [
        client_tool,
        {
            "type": "function",
            "function": {
                "name": "advisor",
                "description": "Consult the advisor model for strategic guidance",
                "parameters": AdvisorSchemaPolicy(AdvisorSchemaMode.HIGH_FIDELITY).tool_definition()["input_schema"],
            },
        },
    ]


@pytest.mark.asyncio
async def test_openai_compatible_adapter_forwards_only_config_owned_endpoint_and_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = StubLiteLLMClient()
    monkeypatch.setenv("TEST_PROVIDER_API_KEY", "selected-secret")
    monkeypatch.setenv("LITELLM_OPENAI_COMPATIBLE_API_KEY", "generic-secret")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "generic-secret")
    adapter = _configured_adapter(client)
    tools = [{"type": "function", "function": {"name": "advisor", "parameters": {}}}]

    await adapter.complete(_request(tools=tools))

    assert client.calls[0]["api_base"] == "https://provider.example.test/v1"
    assert client.calls[0]["api_key"] == "selected-secret"
    assert client.calls[0]["tools"] == tools
    assert "generic-secret" not in client.calls[0].values()


@pytest.mark.asyncio
async def test_openai_compatible_adapter_complete_normalizes_tool_calls() -> None:
    adapter = _configured_adapter(ToolReplayLiteLLMClient())

    response = await adapter.complete(_request())

    assert response.stop_reason == "tool_use"
    assert len(response.content_blocks) == 1
    block = response.content_blocks[0]
    assert block.type == "tool_use"
    assert block.id == "call_advisor"
    assert block.tool_use_id == "call_advisor"
    assert block.data == {"name": "advisor", "input": '{"question":"check"}'}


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


@pytest.mark.asyncio
async def test_openai_compatible_adapter_normalizes_fragmented_multi_tool_stream() -> None:
    adapter = _configured_adapter(ToolReplayLiteLLMClient())

    events = [event async for event in adapter.stream(_request(stream=True))]

    assert [(event.event_type, event.block_index, event.tool_use_id) for event in events] == [
        ("content_block_start", 0, "call_advisor"),
        ("content_block_delta", 0, "call_advisor"),
        ("content_block_delta", 0, "call_advisor"),
        ("content_block_start", 1, "call_search"),
        ("content_block_delta", 1, "call_search"),
        ("content_block_stop", 0, "call_advisor"),
        ("content_block_stop", 1, "call_search"),
        ("message_stop", None, None),
        ("usage", None, None),
    ]
    assert events[0].delta == {"type": "tool_use", "name": "advisor"}
    assert [event.delta for event in events if event.event_type == "content_block_delta"] == [
        {"type": "input_json_delta", "partial_json": '{"question":"first '},
        {"type": "input_json_delta", "partial_json": 'second"}'},
        {"type": "input_json_delta", "partial_json": '{"query":"docs"}'},
    ]
    assert events[7].stop_reason == "tool_use"
    assert events[7].usage == AdapterUsage(5, 8, 13, {"prompt_tokens": 5, "completion_tokens": 8, "total_tokens": 13})
    assert events[8].usage == AdapterUsage(7, 9, 16, {"prompt_tokens": 7, "completion_tokens": 9, "total_tokens": 16})
    assert all(event.delta != {"text": ""} for event in events)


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
