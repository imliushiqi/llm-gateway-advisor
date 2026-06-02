from __future__ import annotations

import logging

from fastapi.testclient import TestClient


def _joined_logs(caplog) -> str:
    return "\n".join(record.getMessage() for record in caplog.records)


def test_phase01_observability_contract_logs_request_and_provider_events_with_redaction(
    authed_client: TestClient,
    success_fixture: dict,
    caplog,
) -> None:
    with caplog.at_level(logging.INFO):
        response = authed_client.post(
            "/v1/messages",
            json=success_fixture["input"]["body"],
            headers={
                "Authorization": "Bearer secret-token",
                "X-Request-Id": "req-phase01-observability",
            },
        )

    assert response.status_code == 200

    logs = _joined_logs(caplog)
    for event_name in ["request.start", "provider.call.start", "provider.call.end", "request.end"]:
        assert event_name in logs
    assert '"request_id": "req-phase01-observability"' in logs
    assert '"route_alias": "glm51-with-gpt55-advisor"' in logs
    assert '"provider": "fake"' in logs
    assert '"status_code": 200' in logs
    assert '"input_tokens": 12' in logs
    assert '"output_tokens": 16' in logs

    for forbidden in [
        "Bearer secret-token",
        "secret-token",
        "sk-test-secret",
        "Explain the project goal in one sentence.",
        '"messages"',
        '"content"',
    ]:
        assert forbidden not in logs


def test_phase01_observability_contract_logs_error_without_prompt_or_token(
    authed_client: TestClient,
    success_fixture: dict,
    caplog,
) -> None:
    payload = success_fixture["input"]["body"] | {"tools": [{"name": "advisor"}]}

    with caplog.at_level(logging.INFO):
        response = authed_client.post(
            "/v1/messages",
            json=payload,
            headers={
                "Authorization": "Bearer secret-token",
                "X-Request-Id": "req-phase01-observability-error",
            },
        )

    assert response.status_code == 400
    assert response.json()["error"]["type"] == "unsupported_feature"

    logs = _joined_logs(caplog)
    assert "error" in logs
    assert '"request_id": "req-phase01-observability-error"' in logs
    assert '"error_type": "unsupported_feature"' in logs
    assert "request.start" not in logs
    assert "provider.call.start" not in logs

    for forbidden in [
        "Bearer secret-token",
        "secret-token",
        "sk-test-secret",
        "Explain the project goal in one sentence.",
        '"messages"',
        '"content"',
    ]:
        assert forbidden not in logs
