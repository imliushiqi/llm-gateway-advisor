from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.base import (
    AdapterCapabilities,
    AdapterContentBlock,
    AdapterMessageResponse,
    AdapterStreamEvent,
    AdapterUsage,
)
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import ProviderEndpoint, RouteConfig, Settings


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "chat_completions"
MODEL_ALIAS = "glm51-with-gpt55-advisor"


def _fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURE_DIR / name).read_text())


def _parse_openai_sse(body: str) -> list[dict[str, Any] | str]:
    frames: list[dict[str, Any] | str] = []
    for frame in body.strip().split("\n\n"):
        data = "\n".join(line.removeprefix("data: ") for line in frame.splitlines() if line.startswith("data: "))
        if data:
            frames.append(data if data == "[DONE]" else json.loads(data))
    return frames


class StreamingChatAdapter:
    def __init__(self, events: list[AdapterStreamEvent], *, message_id: str) -> None:
        self.events = events
        self.message_id = message_id
        self.stream_calls = 0
        self.complete_calls = 0

    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(True, True, True, True, True, "fake")

    async def stream(self, request: Any) -> AsyncIterator[AdapterStreamEvent]:
        del request
        self.stream_calls += 1
        for event in self.events:
            yield event

    async def complete(self, request: Any) -> AdapterMessageResponse:
        del request
        self.complete_calls += 1
        return AdapterMessageResponse(
            message_id="advisor_subcall",
            role="assistant",
            content_blocks=[AdapterContentBlock(type="text", text="Use clear terminal ordering.")],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(input_tokens=1, output_tokens=1, total_tokens=2),
        )


def _settings(schema_mode: str = "behavioral") -> Settings:
    return Settings(
        routes={
            MODEL_ALIAS: RouteConfig(
                executor=ProviderEndpoint(provider="executor", model="private-executor"),
                advisor=ProviderEndpoint(provider="advisor", model="private-advisor"),
            )
        },
        providers={"executor": {"api_key": "test"}, "advisor": {"api_key": "test"}},
        advisor={"schema_mode": schema_mode},
    )


def _client(
    executor: StreamingChatAdapter,
    advisor: StreamingChatAdapter | None = None,
    *,
    schema_mode: str = "behavioral",
) -> TestClient:
    return TestClient(create_app(settings=_settings(schema_mode), adapters={"executor": executor, "advisor": advisor or executor}))


def _text_events(message_id: str, text: list[str], *, usage: AdapterUsage | None = None) -> list[AdapterStreamEvent]:
    events = [
        AdapterStreamEvent(event_type="message_start", message_id=message_id),
        AdapterStreamEvent(event_type="content_block_start", block_index=0, block_type="text"),
    ]
    events.extend(AdapterStreamEvent(event_type="content_block_delta", block_index=0, delta={"text": fragment}) for fragment in text)
    events.extend(
        [
            AdapterStreamEvent(event_type="content_block_stop", block_index=0, block_type="text"),
            AdapterStreamEvent(event_type="message_delta", stop_reason="end_turn", usage=usage),
            AdapterStreamEvent(event_type="message_stop", message_id=message_id, stop_reason="end_turn"),
        ]
    )
    return events


def _stream(client: TestClient, fixture: dict[str, Any]) -> tuple[str, list[dict[str, Any] | str]]:
    with client.stream("POST", fixture["input"]["path"], json=fixture["input"]["body"]) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        body = response.read().decode()
    return body, _parse_openai_sse(body)


def test_chat_completions_streams_text_terminal_and_literal_done() -> None:
    fixture = _fixture("stream.text-and-terminal.json")
    adapter = StreamingChatAdapter(_text_events("chatcmpl_text_001", ["Hello ", "world"]), message_id="chatcmpl_text_001")

    raw, frames = _stream(_client(adapter), fixture)

    assert frames == fixture["expected_frames"]
    assert raw.endswith("data: [DONE]\n\n")
    assert "event:" not in raw
    assert adapter.stream_calls == 1


def test_chat_completions_streams_multi_tool_fragments_with_dense_indices() -> None:
    fixture = _fixture("stream.multi-tool-fragments.json")
    adapter = StreamingChatAdapter(
        [
            AdapterStreamEvent(event_type="message_start", message_id="chatcmpl_tools_001"),
            AdapterStreamEvent(
                event_type="content_block_start",
                block_index=4,
                block_type="tool_use",
                tool_use_id="call_read",
                delta={"name": "read_file", "input": '{"path":"'},
            ),
            AdapterStreamEvent(
                event_type="content_block_start",
                block_index=7,
                block_type="tool_use",
                tool_use_id="call_search",
                delta={"name": "search", "input": '{"q":"'},
            ),
            AdapterStreamEvent(event_type="content_block_delta", block_index=4, tool_use_id="call_read", delta={"partial_json": 'README.md"}'}),
            AdapterStreamEvent(event_type="content_block_delta", block_index=7, tool_use_id="call_search", delta={"partial_json": 'gateway"}'}),
            AdapterStreamEvent(event_type="content_block_stop", block_index=4, block_type="tool_use", tool_use_id="call_read"),
            AdapterStreamEvent(event_type="content_block_stop", block_index=7, block_type="tool_use", tool_use_id="call_search"),
            AdapterStreamEvent(event_type="message_delta", stop_reason="tool_use"),
            AdapterStreamEvent(event_type="message_stop", message_id="chatcmpl_tools_001", stop_reason="tool_use"),
        ],
        message_id="chatcmpl_tools_001",
    )

    raw, frames = _stream(_client(adapter), fixture)

    assert frames == fixture["expected_frames"]
    assert "event:" not in raw
    assert {"advisor_hold", "advisor_result_injected", "executor_resume", "content_block_delta", "tool_use"}.isdisjoint(raw)


def test_chat_completions_streams_usage_only_chunk_before_done() -> None:
    fixture = _fixture("stream.include-usage.json")
    adapter = StreamingChatAdapter(
        _text_events("chatcmpl_usage_001", ["Counted."], usage=AdapterUsage(input_tokens=3, output_tokens=2, total_tokens=5)),
        message_id="chatcmpl_usage_001",
    )

    _, frames = _stream(_client(adapter), fixture)

    assert frames == fixture["expected_frames"]
    assert frames[-2]["choices"] == []  # type: ignore[index]
    assert all(frame == "[DONE]" or frame["usage"] is None for frame in frames[:-2])  # type: ignore[index]


@pytest.mark.parametrize(
    ("schema_mode", "fixture_name"),
    [
        pytest.param("behavioral", "stream.advisor-hold-resume.json", id="behavioral"),
        pytest.param("high_fidelity", "stream.advisor-hold-resume-high-fidelity.json", id="high_fidelity"),
    ],
)
def test_chat_completions_advisor_mode_fixture_contract_hides_internal_markers(
    schema_mode: str,
    fixture_name: str,
) -> None:
    fixture = _fixture(fixture_name)
    executor = StreamingChatAdapter(
        [
            AdapterStreamEvent(event_type="message_start", message_id="chatcmpl_advisor_001"),
            AdapterStreamEvent(event_type="content_block_start", block_index=0, block_type="text"),
            AdapterStreamEvent(event_type="content_block_delta", block_index=0, delta={"text": "Before advice. "}),
            AdapterStreamEvent(event_type="content_block_stop", block_index=0, block_type="text"),
            AdapterStreamEvent(event_type="content_block_start", block_index=1, block_type="tool_use", tool_use_id="advisor_call", delta={"name": "advisor"}),
            AdapterStreamEvent(event_type="content_block_delta", block_index=1, tool_use_id="advisor_call", delta={"partial_input": {"question": "review"}}),
            AdapterStreamEvent(event_type="content_block_stop", block_index=1, block_type="tool_use", tool_use_id="advisor_call"),
            AdapterStreamEvent(event_type="content_block_start", block_index=2, block_type="text"),
            AdapterStreamEvent(event_type="content_block_delta", block_index=2, delta={"text": "After advice."}),
            AdapterStreamEvent(event_type="content_block_stop", block_index=2, block_type="text"),
            AdapterStreamEvent(event_type="message_delta", stop_reason="end_turn"),
            AdapterStreamEvent(event_type="message_stop", message_id="chatcmpl_advisor_001", stop_reason="end_turn"),
        ],
        message_id="chatcmpl_advisor_001",
    )
    advisor = StreamingChatAdapter([], message_id="advisor_subcall")

    raw, frames = _stream(_client(executor, advisor, schema_mode=schema_mode), fixture)

    assert frames == fixture["expected_frames"]
    assert advisor.complete_calls == 1
    assert frames[-1] == "[DONE]"
    assert {"advisor_hold", "advisor_result_injected", "executor_resume", "content_block_delta", "tool_use"}.isdisjoint(raw)
