from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.base import AdapterCapabilities, AdapterContentBlock, AdapterMessageResponse, AdapterUsage
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import ProviderEndpoint, RouteConfig, Settings


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "chat_completions"
MODEL_ALIAS = "glm51-with-gpt55-advisor"


class ChatCompletionAdapter:
    def __init__(self, response: AdapterMessageResponse) -> None:
        self.response = response
        self.complete_calls = 0

    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(True, True, True, True, True, "fake")

    async def complete(self, request):
        del request
        self.complete_calls += 1
        return self.response


def _fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text())


def _client(adapter: ChatCompletionAdapter, *, gateway_token: str | None = None) -> TestClient:
    settings = Settings(
        routes={
            MODEL_ALIAS: RouteConfig(
                executor=ProviderEndpoint(provider="fake", model="upstream-private-model"),
                advisor=ProviderEndpoint(provider="fake", model="advisor-model"),
            )
        },
        providers={"fake": {"api_key": "test"}},
        **({"LLM_GATEWAY_TOKEN": gateway_token} if gateway_token is not None else {}),
    )
    return TestClient(create_app(settings=settings, adapters={"fake": adapter}))


def test_post_chat_completions_non_stream_success_matches_openai_fixture() -> None:
    fixture = _fixture("success.text-non-stream.json")
    adapter = ChatCompletionAdapter(
        AdapterMessageResponse(
            message_id="chatcmpl_provider_id",
            role="assistant",
            content_blocks=[AdapterContentBlock(type="text", text=fixture["expected_output"]["body"]["choices"][0]["message"]["content"])],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(input_tokens=3, output_tokens=5, total_tokens=8),
        )
    )

    response = _client(adapter).post(fixture["input"]["path"], json=fixture["input"]["body"])

    assert response.status_code == fixture["expected_output"]["status"]
    body = response.json()
    expected = fixture["expected_output"]["body"]
    assert body["id"] == "chatcmpl_provider_id"
    assert body["object"] == expected["object"]
    assert body["model"] == fixture["input"]["body"]["model"]
    assert body["choices"] == expected["choices"]
    assert body["usage"] == expected["usage"]
    assert not ({"type", "content_block_delta", "provider", "request_id"} & body.keys())


def test_post_chat_completions_tool_only_preserves_null_content_and_order() -> None:
    fixture = _fixture("success.tool-non-stream.json")
    expected = fixture["expected_output"]["body"]
    expected_calls = expected["choices"][0]["message"]["tool_calls"]
    adapter = ChatCompletionAdapter(
        AdapterMessageResponse(
            message_id="chatcmpl_tools",
            role="assistant",
            content_blocks=[
                AdapterContentBlock(type="tool_use", id=call["id"], tool_use_id=call["id"], data={"name": call["function"]["name"], "input": call["function"]["arguments"]})
                for call in expected_calls
            ],
            stop_reason="tool_use",
            stop_sequence=None,
            usage=AdapterUsage(),
        )
    )

    response = _client(adapter).post(fixture["input"]["path"], json=fixture["input"]["body"])

    assert response.status_code == fixture["expected_output"]["status"]
    body = response.json()
    assert body["object"] == "chat.completion"
    assert body["choices"] == expected["choices"]
    assert body["usage"] == expected["usage"]
    assert body["model"] == fixture["input"]["body"]["model"]


def test_chat_completions_prefers_new_token_cap_and_zero_defaults_usage() -> None:
    adapter = ChatCompletionAdapter(
        AdapterMessageResponse(
            message_id="chatcmpl_zero",
            role="assistant",
            content_blocks=[AdapterContentBlock(type="text", text="ok")],
            stop_reason="stop",
            stop_sequence=None,
            usage=AdapterUsage(),
        )
    )
    response = _client(adapter).post(
        "/v1/chat/completions",
        json={
            "model": MODEL_ALIAS,
            "messages": [{"role": "system", "content": "Be terse."}, {"role": "user", "content": "Hi"}],
            "max_completion_tokens": 32,
            "temperature": 0,
            "stop": ["A", "B"],
        },
    )

    assert response.status_code == 200
    assert response.json()["usage"] == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    assert adapter.complete_calls == 1
