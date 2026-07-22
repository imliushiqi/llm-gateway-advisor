from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.base import AdapterCapabilities, AdapterContentBlock, AdapterMessageResponse, AdapterUsage
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import BudgetConfig, ProviderEndpoint, RouteConfig, Settings
from llm_gateway_advisor.ledger.memory import MemorySessionStore


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "chat_completions"
MODEL_ALIAS = "budget-model"


class CountingAdapter:
    def __init__(self) -> None:
        self.complete_calls = 0

    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(True, True, True, True, True, "fake")

    async def complete(self, request):
        del request
        self.complete_calls += 1
        return AdapterMessageResponse(
            message_id="chatcmpl_error",
            role="assistant",
            content_blocks=[AdapterContentBlock(type="text", text="should not dispatch")],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(),
        )


def _fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text())


def _client(adapter: CountingAdapter, **settings_values) -> TestClient:
    settings_values = dict(settings_values)
    gateway_token = settings_values.pop("gateway_token", None)
    if gateway_token is not None:
        settings_values["LLM_GATEWAY_TOKEN"] = gateway_token
    settings = Settings(
        routes={
            MODEL_ALIAS: RouteConfig(
                executor=ProviderEndpoint(provider="fake", model="private-model"),
                advisor=ProviderEndpoint(provider="fake", model="advisor-model"),
            )
        },
        providers={"fake": {"api_key": "test"}},
        **settings_values,
    )
    return TestClient(create_app(settings=settings, adapters={"fake": adapter}, ledger=MemorySessionStore()))


def _assert_openai_error(response, *, status: int, error_type: str, code: str | None = None) -> None:
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"message", "type", "param", "code"}
    assert body["error"]["type"] == error_type
    assert body["error"]["code"] == (code or error_type)
    assert body["error"]["param"] is None
    assert "Anthropic" not in body["error"]["message"]


def test_chat_completions_invalid_requests_fail_before_provider_dispatch() -> None:
    cases = [
        {"model": MODEL_ALIAS, "messages": [{"role": "user", "content": "hi"}], "max_completion_tokens": 8, "max_tokens": 7},
        {"model": MODEL_ALIAS, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 8, "temperature": 2.1},
        {"model": MODEL_ALIAS, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 8, "presence_penalty": 1},
        {"model": MODEL_ALIAS, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 8, "tools": [{"type": "function", "function": {"name": "bad", "parameters": {}, "unexpected": True}}]},
    ]
    for body in cases:
        adapter = CountingAdapter()
        response = _client(adapter).post("/v1/chat/completions", json=body)
        _assert_openai_error(response, status=400, error_type="invalid_request_error")
        assert adapter.complete_calls == 0


def test_chat_completions_invalid_bearer_token_fails_before_provider_dispatch() -> None:
    adapter = CountingAdapter()
    response = _client(adapter, gateway_token="secret-token").post(
        "/v1/chat/completions",
        headers={"Authorization": "Bearer incorrect"},
        json={"model": MODEL_ALIAS, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 8},
    )

    _assert_openai_error(response, status=401, error_type="authentication_error")
    assert adapter.complete_calls == 0


def test_chat_completions_budget_preflight_matches_openai_fixture_without_dispatch() -> None:
    fixture = _fixture("error.budget-preflight.json")
    adapter = CountingAdapter()
    client = _client(adapter, budget=BudgetConfig(enforcement_enabled=True, max_session_tokens=7))

    response = client.post(fixture["input"]["path"], json=fixture["input"]["body"])

    assert response.status_code == fixture["expected_output"]["status"]
    assert response.json() == fixture["expected_output"]["body"]
    assert adapter.complete_calls == 0
