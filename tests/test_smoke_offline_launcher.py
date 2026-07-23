from __future__ import annotations

import json
from typing import Any

from fastapi.testclient import TestClient

from llm_gateway_advisor import cli_smoke

ALIAS = "glm51-with-gpt55-advisor"


def _fixture_text(name: str) -> dict[str, Any]:
    return json.loads(cli_smoke.fixture_text(name))


def _client() -> TestClient:
    return TestClient(cli_smoke.create_offline_app())


def _parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    frames: list[tuple[str, dict[str, Any]]] = []
    for frame in body.strip().split("\n\n"):
        if not frame:
            continue
        event_name: str | None = None
        data_lines: list[str] = []
        for line in frame.splitlines():
            if line.startswith("event: "):
                event_name = line.removeprefix("event: ")
            elif line.startswith("data: "):
                data_lines.append(line.removeprefix("data: "))
        if event_name is not None:
            frames.append((event_name, json.loads("\n".join(data_lines))))
    return frames


def test_offline_non_stream_returns_message_with_alias_model() -> None:
    body = _fixture_text("success.basic.json")["input"]["body"]

    with _client() as client:
        response = client.post("/v1/messages", json=body)

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "message"
    assert payload["role"] == "assistant"
    assert payload["model"] == ALIAS
    assert any(block["type"] == "text" for block in payload["content"])
    assert payload["usage"]["input_tokens"] >= 0
    assert payload["usage"]["output_tokens"] >= 0


def test_offline_stream_emits_advisor_hold_resume_without_internal_markers() -> None:
    body = _fixture_text("stream-tool-use-advisor-hold.json")["input"]["body"]

    with _client() as client, client.stream("POST", "/v1/messages", json=body) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        text = response.read().decode()

    events = _parse_sse(text)
    names = [name for name, _ in events]
    assert names[0] == "message_start"
    assert names[-1] == "message_stop"

    block_types = [data.get("block_type") for name, data in events if name == "content_block_start"]
    assert "tool_use" in block_types
    assert "tool_result" in block_types
    assert block_types.index("tool_use") < block_types.index("tool_result")

    assert {"advisor_hold", "advisor_result_injected", "executor_resume"}.isdisjoint(set(names))


def test_offline_rejects_request_time_provider_override() -> None:
    body = _fixture_text("success.basic.json")["input"]["body"]
    body["provider"] = "not-allowed"

    with _client() as client:
        response = client.post("/v1/messages", json=body)

    assert response.status_code == 400
    payload = response.json()
    assert payload["type"] == "error"
    assert payload["error"]["type"] == "invalid_request_error"


def test_offline_adapters_never_make_network_calls() -> None:
    app = cli_smoke.create_offline_app()

    assert all(adapter.network_calls == 0 for adapter in app.state.adapters.values())
