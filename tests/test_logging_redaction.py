from __future__ import annotations

import logging

from fastapi.testclient import TestClient


FORBIDDEN_LOG_TEXT = [
    "Bearer secret-token",
    "sk-test-secret",
    "Explain the project goal in one sentence.",
]


def joined_logs(caplog) -> str:
    return "\n".join(record.getMessage() for record in caplog.records)


def test_structured_logs_include_events_and_redact_sensitive_values(
    authed_client: TestClient,
    success_fixture: dict,
    caplog,
) -> None:
    with caplog.at_level(logging.INFO):
        response = authed_client.post(
            "/v1/messages",
            json=success_fixture["input"]["body"],
            headers={"Authorization": "Bearer secret-token"},
        )

    assert response.status_code == 200
    logs = joined_logs(caplog)
    for event_name in [
        "request.start",
        "request.end",
        "provider.call.start",
        "provider.call.end",
    ]:
        assert event_name in logs
    for forbidden in FORBIDDEN_LOG_TEXT:
        assert forbidden not in logs


def test_error_logs_redact_token_provider_secret_and_raw_prompt(
    authed_client: TestClient,
    success_fixture: dict,
    caplog,
) -> None:
    payload = success_fixture["input"]["body"] | {"tools": [{"name": "advisor"}]}

    with caplog.at_level(logging.INFO):
        response = authed_client.post(
            "/v1/messages",
            json=payload,
            headers={"Authorization": "Bearer secret-token"},
        )

    assert response.status_code == 400
    logs = joined_logs(caplog)
    assert "error" in logs
    for forbidden in FORBIDDEN_LOG_TEXT:
        assert forbidden not in logs
