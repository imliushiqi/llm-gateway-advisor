"""Ingress path parameterization tests.

Verifies that the Messages route is registered from
``Settings.ingress.path`` rather than a hardcoded ``/v1/messages``. A
non-default path must be reachable for both non-streaming and streaming
requests, while the default path must return 404 under the same config. The
default ``/v1/messages`` behavior is covered by the existing contract suite.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.fake import FakeProviderAdapter
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import IngressConfig, ProviderEndpoint, RouteConfig, Settings

MODEL_ALIAS = "glm51-with-gpt55-advisor"
CUSTOM_PATH = "/custom/messages"


def _custom_path_settings() -> Settings:
    return Settings(
        ingress=IngressConfig(path=CUSTOM_PATH),
        routes={
            MODEL_ALIAS: RouteConfig(
                executor=ProviderEndpoint(provider="fake", model="fake-executor-model"),
                advisor=ProviderEndpoint(provider="fake", model="fake-advisor-model"),
            )
        },
        providers={"fake": {"api_key": "sk-test-secret"}},
        gateway_token=None,
    )


def _non_stream_body() -> dict:
    return {"model": MODEL_ALIAS, "max_tokens": 64, "messages": [{"role": "user", "content": "hi"}]}


def test_default_ingress_path_is_v1_messages() -> None:
    assert Settings().ingress.path == "/v1/messages"


def test_custom_ingress_path_serves_non_streaming_request(message_fixture_dir) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")
    app = create_app(settings=_custom_path_settings(), adapters={"fake": adapter})

    response = TestClient(app).post(CUSTOM_PATH, json=_non_stream_body())

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "message"
    assert payload["role"] == "assistant"


def test_default_messages_path_returns_404_under_custom_ingress(message_fixture_dir) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")
    app = create_app(settings=_custom_path_settings(), adapters={"fake": adapter})

    response = TestClient(app).post("/v1/messages", json=_non_stream_body())

    assert response.status_code == 404


def test_custom_ingress_path_serves_streaming_request(
    message_fixture_dir, streaming_fixture_dir
) -> None:
    executor = FakeProviderAdapter(
        fixture_dir=streaming_fixture_dir,
        fixture_id="stream_text_minimal",
        provider_name="fake-executor",
    )
    advisor = FakeProviderAdapter(
        fixture_dir=message_fixture_dir,
        fixture_id="non_stream_text_minimal",
        provider_name="fake-advisor",
    )
    settings = _custom_path_settings()
    settings.routes[MODEL_ALIAS].advisor.provider = "fake-advisor"
    app = create_app(settings=settings, adapters={"fake": executor, "fake-advisor": advisor})

    body = {
        "model": MODEL_ALIAS,
        "max_tokens": 128,
        "stream": True,
        "messages": [{"role": "user", "content": "hi"}],
    }
    with TestClient(app).stream("POST", CUSTOM_PATH, json=body) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
