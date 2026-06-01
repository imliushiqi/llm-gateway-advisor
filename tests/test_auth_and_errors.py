from __future__ import annotations

from fastapi.testclient import TestClient


ERROR_FIELDS = {"type", "error"}


def assert_error_envelope(body: dict, expected_type: str) -> None:
    assert ERROR_FIELDS <= set(body)
    assert body["type"] == "error"
    assert body["error"]["type"] == expected_type
    assert body["error"]["message"]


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


def test_stream_true_is_rejected_before_provider_call(
    client: TestClient,
    success_fixture: dict,
    fake_adapter,
) -> None:
    payload = success_fixture["input"]["body"] | {"stream": True}

    response = client.post("/v1/messages", json=payload)

    assert response.status_code == 400
    assert_error_envelope(response.json(), "unsupported_feature")
    assert fake_adapter.call_count == 0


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
