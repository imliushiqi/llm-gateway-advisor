from __future__ import annotations

import logging

from fastapi.testclient import TestClient

from llm_gateway_advisor.observability.logging import REDACTED, log_event, redact_value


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


def test_redact_value_redacts_nested_provider_fragments_and_sensitive_url_queries() -> None:
    payload = {
        "event": "provider.error",
        "request_id": "req-redaction",
        "route_alias": "glm51-with-gpt55-advisor",
        "provider": "fake",
        "error_type": "provider_unavailable",
        "usage": {"input_tokens": 12, "output_tokens": 16, "total_tokens": 28},
        "provider_error": {
            "authorization": "Bearer nested-provider-token",
            "message": "upstream failed without secret text",
            "fragments": [
                {"api_key": "sk-nested-api-key"},
                {"token": "nested-token-value"},
                {"secret": "nested-secret-value"},
                "Bearer nested-string-token",
                "https://provider.example/v1/messages?api_key=sk-url&key=plain-key&token=url-token&secret=url-secret&authorization=Bearer%20url-token&region=us",
            ],
        },
    }

    redacted = redact_value(payload)
    serialized = str(redacted)

    assert redacted["event"] == "provider.error"
    assert redacted["request_id"] == "req-redaction"
    assert redacted["route_alias"] == "glm51-with-gpt55-advisor"
    assert redacted["provider"] == "fake"
    assert redacted["error_type"] == "provider_unavailable"
    assert redacted["usage"] == {"input_tokens": 12, "output_tokens": 16, "total_tokens": 28}
    assert REDACTED in serialized
    for forbidden in [
        "Bearer nested-provider-token",
        "sk-nested-api-key",
        "nested-token-value",
        "nested-secret-value",
        "Bearer nested-string-token",
        "sk-url",
        "plain-key",
        "url-token",
        "url-secret",
        "Bearer%20url-token",
    ]:
        assert forbidden not in serialized
    assert "https://provider.example/v1/messages" in serialized
    assert "region=us" in serialized


def test_log_event_preserves_safe_diagnostics_while_redacting_nested_values(caplog) -> None:
    logger = logging.getLogger("llm_gateway_advisor.test.redaction")

    with caplog.at_level(logging.INFO):
        log_event(
            logger,
            "provider.call.end",
            request_id="req-safe-diagnostics",
            route_alias="glm51-with-gpt55-advisor",
            provider="fake",
            error_type="provider_unavailable",
            input_tokens=12,
            output_tokens=16,
            nested={"url": "https://example.test/path?token=raw-token&ok=1"},
        )

    logs = joined_logs(caplog)
    assert '"event": "provider.call.end"' in logs
    assert '"request_id": "req-safe-diagnostics"' in logs
    assert '"route_alias": "glm51-with-gpt55-advisor"' in logs
    assert '"provider": "fake"' in logs
    assert '"error_type": "provider_unavailable"' in logs
    assert '"input_tokens": 12' in logs
    assert '"output_tokens": 16' in logs
    assert REDACTED in logs
    assert "raw-token" not in logs
