from __future__ import annotations

from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.base import (
    AdapterCapabilities,
    AdapterContentBlock,
    AdapterError,
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterUsage,
    ProviderAdapter,
)
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.ingress.errors import (
    INTERNAL_ERROR,
    PROVIDER_CONTRACT_ERROR,
    PROVIDER_UNAVAILABLE,
)


ERROR_FIELDS = {"type", "error"}


class NonTextOnlyAdapter(ProviderAdapter):
    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=False,
            supports_tool_use_blocks=True,
            supports_usage_metadata=True,
            supports_error_normalization=True,
            provider_family="fake",
        )

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        return AdapterMessageResponse(
            message_id="msg_non_text_only",
            role="assistant",
            content_blocks=[
                AdapterContentBlock(type="tool_use", id="toolu_gap", data={"name": "advisor"})
            ],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(input_tokens=7, output_tokens=3),
        )

    def stream(self, request: AdapterMessageRequest):
        raise NotImplementedError

    def extract_usage(self, raw: object) -> AdapterUsage:
        return AdapterUsage()

    def normalize_error(self, error: Exception | object):
        raise NotImplementedError


class ProviderSecretAdapter(ProviderAdapter):
    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=False,
            supports_tool_use_blocks=True,
            supports_usage_metadata=True,
            supports_error_normalization=True,
            provider_family="fake",
        )

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        del request
        raise AdapterError(
            PROVIDER_UNAVAILABLE,
            503,
            True,
            "raw provider secret Bearer provider-token sk-provider-secret",
            provider_code="upstream_overloaded",
            raw_error_ref="https://provider.example/errors?api_key=sk-provider-secret&token=provider-token&visible=1",
        )

    def stream(self, request: AdapterMessageRequest):
        raise NotImplementedError

    def extract_usage(self, raw: object) -> AdapterUsage:
        return AdapterUsage()

    def normalize_error(self, error: Exception | object):
        raise NotImplementedError


class InternalFailureAdapter(ProviderAdapter):
    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=False,
            supports_tool_use_blocks=True,
            supports_usage_metadata=True,
            supports_error_normalization=True,
            provider_family="fake",
        )

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        del request
        raise RuntimeError("internal failure leaked-secret-token")

    def stream(self, request: AdapterMessageRequest):
        raise NotImplementedError

    def extract_usage(self, raw: object) -> AdapterUsage:
        return AdapterUsage()

    def normalize_error(self, error: Exception | object):
        raise NotImplementedError


def assert_error_envelope(body: dict, expected_type: str) -> None:
    assert ERROR_FIELDS <= set(body)
    assert body["type"] == "error"
    assert body["error"]["type"] == expected_type
    assert body["error"]["message"]


def _payload_with_messages(success_fixture: dict, messages: list[dict]) -> dict:
    return success_fixture["input"]["body"] | {"messages": messages}


def test_configured_token_requires_bearer_authorization(
    authed_client: TestClient,
    success_fixture: dict,
    fake_adapter,
) -> None:
    missing = authed_client.post("/v1/messages", json=success_fixture["input"]["body"])
    invalid = authed_client.post(
        "/v1/messages",
        json=success_fixture["input"]["body"],
        headers={"Authorization": "Bearer wrong-token"},
    )
    valid = authed_client.post(
        "/v1/messages",
        json=success_fixture["input"]["body"],
        headers={"Authorization": "Bearer secret-token"},
    )

    assert missing.status_code == 401
    assert_error_envelope(missing.json(), "authentication_error")
    assert invalid.status_code == 401
    assert_error_envelope(invalid.json(), "authentication_error")
    assert valid.status_code == 200
    assert fake_adapter.call_count == 1


def test_stream_true_returns_sse_response(
    settings,
    success_fixture: dict,
    streaming_text_adapter,
) -> None:
    app = create_app(settings=settings, adapters={"fake": streaming_text_adapter})
    client = TestClient(app)
    payload = success_fixture["input"]["body"] | {"stream": True}

    response = client.post("/v1/messages", json=payload)

    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    assert "message_start" in response.text


def test_unsupported_tools_field_is_rejected_before_provider_call(
    client: TestClient,
    success_fixture: dict,
    fake_adapter,
) -> None:
    payload = success_fixture["input"]["body"] | {"tools": [{"name": "advisor"}]}

    response = client.post("/v1/messages", json=payload)

    assert response.status_code == 400
    assert_error_envelope(response.json(), "unsupported_feature")
    assert fake_adapter.call_count == 0


def test_streaming_tools_field_is_rejected_before_provider_call(
    settings,
    success_fixture: dict,
    streaming_text_adapter,
) -> None:
    app = create_app(settings=settings, adapters={"fake": streaming_text_adapter})
    client = TestClient(app)
    payload = success_fixture["input"]["body"] | {"stream": True, "tools": [{"name": "client_tool"}]}

    response = client.post("/v1/messages", json=payload)

    assert response.status_code == 400
    assert_error_envelope(response.json(), "unsupported_feature")
    assert streaming_text_adapter.call_count == 0



def test_missing_required_fields_and_empty_messages_use_error_envelope(
    client: TestClient,
    success_fixture: dict,
    fake_adapter,
) -> None:
    base_payload = success_fixture["input"]["body"]
    cases = [
        ({k: v for k, v in base_payload.items() if k != "model"}, "invalid_request_error"),
        ({k: v for k, v in base_payload.items() if k != "max_tokens"}, "invalid_request_error"),
        (base_payload | {"messages": []}, "invalid_request_error"),
    ]

    for payload, error_type in cases:
        response = client.post("/v1/messages", json=payload)
        assert response.status_code == 400
        assert_error_envelope(response.json(), error_type)

    assert fake_adapter.call_count == 0


def test_orphan_tool_result_history_returns_invalid_transcript_without_provider_call(
    client: TestClient,
    success_fixture: dict,
    fake_adapter,
) -> None:
    payload = _payload_with_messages(
        success_fixture,
        [
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_orphan",
                        "content": [{"type": "text", "text": "advisor answer"}],
                    }
                ],
            }
        ],
    )

    response = client.post("/v1/messages", json=payload)

    assert response.status_code == 400
    assert_error_envelope(response.json(), "invalid_transcript")
    assert fake_adapter.call_count == 0


def test_duplicate_tool_use_id_history_returns_invalid_transcript_without_provider_call(
    client: TestClient,
    success_fixture: dict,
    fake_adapter,
) -> None:
    payload = _payload_with_messages(
        success_fixture,
        [
            {
                "role": "assistant",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "block_1",
                        "tool_use_id": "toolu_duplicate",
                        "name": "advisor",
                        "input": {"question": "first?"},
                    }
                ],
            },
            {
                "role": "assistant",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "block_2",
                        "tool_use_id": "toolu_duplicate",
                        "name": "advisor",
                        "input": {"question": "second?"},
                    }
                ],
            },
        ],
    )

    response = client.post("/v1/messages", json=payload)

    assert response.status_code == 400
    assert_error_envelope(response.json(), "invalid_transcript")
    assert fake_adapter.call_count == 0


def test_tool_use_history_requires_advisor_name_and_tool_use_id(
    client: TestClient,
    success_fixture: dict,
    fake_adapter,
) -> None:
    cases = [
        _payload_with_messages(
            success_fixture,
            [
                {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "block_non_advisor",
                            "tool_use_id": "toolu_non_advisor",
                            "name": "other_tool",
                            "input": {"question": "first?"},
                        }
                    ],
                }
            ],
        ),
        _payload_with_messages(
            success_fixture,
            [
                {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "block_missing_tool_use_id",
                            "name": "advisor",
                            "input": {"question": "first?"},
                        }
                    ],
                }
            ],
        ),
    ]

    for payload in cases:
        response = client.post("/v1/messages", json=payload)

        assert response.status_code == 400
        assert_error_envelope(response.json(), "invalid_request_error")

    assert fake_adapter.call_count == 0


def test_malformed_content_block_still_returns_invalid_request_error_without_provider_call(
    client: TestClient,
    success_fixture: dict,
    fake_adapter,
) -> None:
    payload = _payload_with_messages(
        success_fixture,
        [{"role": "user", "content": [{"type": "text"}]}],
    )

    response = client.post("/v1/messages", json=payload)

    assert response.status_code == 400
    assert_error_envelope(response.json(), "invalid_request_error")
    assert fake_adapter.call_count == 0


def test_provider_503_maps_to_provider_unavailable(provider_error_client: TestClient) -> None:
    payload = {
        "model": "glm51-with-gpt55-advisor",
        "stream": False,
        "max_tokens": 64,
        "messages": [{"role": "user", "content": [{"type": "text", "text": "Trigger failure."}]}],
    }

    response = provider_error_client.post("/v1/messages", json=payload)

    assert response.status_code == 503
    assert_error_envelope(response.json(), "provider_unavailable")
    assert response.json()["error"]["provider"]["raw_code"] == "upstream_overloaded"


def test_unknown_route_alias_returns_route_error_without_provider_call(
    client: TestClient,
    success_fixture: dict,
    fake_adapter,
) -> None:
    payload = success_fixture["input"]["body"] | {"model": "unknown-route"}

    response = client.post("/v1/messages", json=payload)

    assert response.status_code == 400
    assert_error_envelope(response.json(), "route_not_found")
    assert fake_adapter.call_count == 0


def test_non_text_only_provider_response_maps_to_provider_contract_error(
    settings,
    success_fixture: dict,
) -> None:
    app = create_app(settings=settings, adapters={"fake": NonTextOnlyAdapter()})
    client = TestClient(app)
    payload = success_fixture["input"]["body"]

    response = client.post("/v1/messages", json=payload)

    assert response.status_code == 502
    body = response.json()
    assert_error_envelope(body, "provider_contract_error")
    assert body["error"]["message"] == "Provider response did not match the expected contract."
    assert body["error"]["provider"] == {"name": "fake"}
    assert "toolu_gap" not in response.text
    assert "Explain the project goal in one sentence." not in response.text


def test_adapter_error_payload_exposes_only_safe_provider_diagnostics(settings, success_fixture: dict) -> None:
    app = create_app(settings=settings, adapters={"fake": ProviderSecretAdapter()})
    client = TestClient(app)

    response = client.post("/v1/messages", json=success_fixture["input"]["body"])

    assert response.status_code == 503
    body = response.json()
    assert_error_envelope(body, PROVIDER_UNAVAILABLE)
    assert body["error"]["provider"] == {
        "name": "fake",
        "retryable": True,
        "raw_code": "upstream_overloaded",
    }
    assert body["request_id"]
    assert body["error"]["message"] == "Provider is temporarily unavailable."
    for forbidden in ["Bearer provider-token", "sk-provider-secret", "provider-token"]:
        assert forbidden not in response.text


def test_uncaught_internal_error_uses_gateway_envelope_without_raw_exception(
    settings,
    success_fixture: dict,
) -> None:
    app = create_app(settings=settings, adapters={"fake": InternalFailureAdapter()})
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post(
        "/v1/messages",
        json=success_fixture["input"]["body"],
        headers={"X-Request-Id": "req-internal-error"},
    )

    assert response.status_code == 500
    body = response.json()
    assert_error_envelope(body, INTERNAL_ERROR)
    assert body["request_id"] == "req-internal-error"
    assert body["error"]["message"] == "Internal gateway error."
    assert "leaked-secret-token" not in response.text
