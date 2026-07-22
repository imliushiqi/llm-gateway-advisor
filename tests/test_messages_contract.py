from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.anthropic import AnthropicAdapter
from llm_gateway_advisor.adapters.openai_compatible import OpenAICompatibleAdapter
from llm_gateway_advisor.adapters.registry import AdapterRegistry
from llm_gateway_advisor.config.settings import ProviderEndpoint, RouteConfig, Settings
from llm_gateway_advisor.adapters.base import AdapterContentBlock, AdapterUsage
from llm_gateway_advisor.ingress.messages import (
    MessageParam,
    MessagesRequest,
    _gateway_request_from_messages,
    _render_messages_response,
)
from llm_gateway_advisor.ledger.session import LedgerContext
from llm_gateway_advisor.services.gateway import GatewayRequest, GatewayResponse, complete
from llm_gateway_advisor.transcript.conversion import build_transcript_from_messages


def test_post_messages_non_streaming_success_matches_fixture(
    client: TestClient,
    success_fixture: dict,
) -> None:
    response = client.post(success_fixture["input"]["path"], json=success_fixture["input"]["body"])

    assert response.status_code == success_fixture["expected_output"]["status"]
    body = response.json()
    assert body["id"]
    assert body["type"] == "message"
    assert body["role"] == "assistant"
    assert body["model"] == "glm51-with-gpt55-advisor"
    assert body["content"] == success_fixture["expected_output"]["body"]["content"]
    assert body["content"][0]["type"] == "text"
    assert body["content"][0]["text"] == (
        "The gateway coordinates executor and advisor model calls behind an "
        "Anthropic-compatible local API."
    )
    assert body["stop_reason"] == "end_turn"
    assert body["stop_sequence"] is None
    assert body["usage"]["input_tokens"] >= 0
    assert body["usage"]["output_tokens"] >= 0



class RecordingRegistry(AdapterRegistry):
    def __init__(self, provider_name: str, adapter: object, adapter_type: str) -> None:
        super().__init__(
            allowed_adapters={adapter_type},
            factories={adapter_type: lambda config: adapter},
        )
        self.provider_name = provider_name
        self.required: list[tuple[str, str]] = []

    async def require_capability(self, provider_name: str, settings: Settings, capability_name: str):
        self.required.append((provider_name, capability_name))
        return await super().require_capability(provider_name, settings, capability_name)


class ServiceAnthropicClient:
    async def create_message(self, **kwargs):
        return {
            "id": "msg_service_anthropic",
            "role": "assistant",
            "content": [{"type": "text", "text": "anthropic service path"}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 3, "output_tokens": 5},
        }


class ServiceLiteLLMClient:
    async def acompletion(self, **kwargs):
        return {
            "id": "chatcmpl_service_openai_compatible",
            "choices": [
                {
                    "message": {"role": "assistant", "content": "openai compatible service path"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 7, "completion_tokens": 11, "total_tokens": 18},
        }


def _gateway_request(request_id: str, body: MessagesRequest) -> GatewayRequest:
    messages = [message.model_dump(exclude_none=True) for message in body.messages]
    system = [block.model_dump(exclude_none=True) for block in body.system] if isinstance(body.system, list) else body.system
    return GatewayRequest(
        request_id=request_id,
        client_model_alias=body.model,
        transcript=build_transcript_from_messages(messages, request_id=request_id),
        system=system,
        max_tokens=body.max_tokens,
        stream=body.stream,
        temperature=body.temperature,
        stop_sequences=body.stop_sequences,
    )


def test_messages_request_translates_to_protocol_neutral_gateway_request() -> None:
    body = MessagesRequest(
        model="gateway-alias",
        messages=[MessageParam(role="user", content="hello")],
        max_tokens=64,
        system="system prompt",
        temperature=0.2,
        stop_sequences=["STOP"],
    )

    request = _gateway_request_from_messages(
        "req_translate",
        body,
        LedgerContext(),
        forwarded_headers={"anthropic-version": "2023-06-01"},
    )

    assert request.request_id == "req_translate"
    assert request.client_model_alias == "gateway-alias"
    assert request.transcript.correlation_ids["request_id"].value == "req_translate"
    assert request.system == "system prompt"
    assert request.forwarded_headers == {"anthropic-version": "2023-06-01"}
    assert request.session_id is None


def test_messages_renderer_preserves_wire_shape_and_zero_defaults() -> None:
    rendered = _render_messages_response(
        GatewayResponse(
            message_id="msg_rendered",
            role="assistant",
            content_blocks=[
                AdapterContentBlock(type="tool_use", data={"name": "advisor"}),
                AdapterContentBlock(type="text", text="rendered response"),
            ],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(),
        ),
        "gateway-alias",
        "req_render",
    )

    assert rendered.model_dump() == {
        "id": "msg_rendered",
        "type": "message",
        "role": "assistant",
        "model": "gateway-alias",
        "content": [{"type": "text", "text": "rendered response"}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 0, "output_tokens": 0},
    }


@pytest.mark.asyncio
async def test_complete_uses_real_anthropic_adapter_behind_registry_gate() -> None:
    settings = Settings(
        routes={
            "anthropic-alias": RouteConfig(
                executor=ProviderEndpoint(provider="anthropic", model="claude-sonnet-4-6"),
                advisor=ProviderEndpoint(provider="anthropic", model="claude-sonnet-4-6"),
            )
        },
        providers={"anthropic": {"enabled": True, "adapter": "anthropic"}},
        gateway_token=None,
    )
    registry = RecordingRegistry("anthropic", AnthropicAdapter(ServiceAnthropicClient()), "anthropic")
    request = MessagesRequest(
        model="anthropic-alias",
        messages=[MessageParam(role="user", content="hello")],
        max_tokens=64,
    )

    response = await complete(_gateway_request("req_anthropic_service", request), settings, {}, adapter_registry=registry)

    assert response.content_blocks[0].text == "anthropic service path"
    assert response.usage.input_tokens == 3
    assert response.usage.output_tokens == 5
    assert registry.required == [("anthropic", "supports_non_streaming_messages")]


@pytest.mark.asyncio
async def test_complete_uses_gated_real_openai_compatible_adapter() -> None:
    settings = Settings(
        routes={
            "openai-compatible-alias": RouteConfig(
                executor=ProviderEndpoint(provider="openai_compatible", model="upstream-model-alias"),
                advisor=ProviderEndpoint(provider="openai_compatible", model="upstream-model-alias"),
            )
        },
        providers={"openai_compatible": {"enabled": True, "adapter": "openai_compatible"}},
        gateway_token=None,
    )
    registry = RecordingRegistry(
        "openai_compatible",
        OpenAICompatibleAdapter(ServiceLiteLLMClient()),
        "openai_compatible",
    )
    request = MessagesRequest(
        model="openai-compatible-alias",
        messages=[MessageParam(role="user", content="hello")],
        max_tokens=64,
    )

    response = await complete(_gateway_request("req_openai_service", request), settings, {}, adapter_registry=registry)

    assert response.content_blocks[0].text == "openai compatible service path"
    assert response.usage.input_tokens == 7
    assert response.usage.output_tokens == 11
    assert registry.required == [("openai_compatible", "supports_non_streaming_messages")]
