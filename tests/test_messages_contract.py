from __future__ import annotations

from fastapi.testclient import TestClient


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


def test_no_gateway_token_configured_allows_local_request(
    client: TestClient,
    success_fixture: dict,
) -> None:
    response = client.post("/v1/messages", json=success_fixture["input"]["body"])

    assert response.status_code == 200
    assert response.json()["type"] == "message"
