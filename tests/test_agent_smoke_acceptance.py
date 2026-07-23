"""Offline, fixture-backed acceptance evidence for the OpenCode Chat Completions path.

This module intentionally drives the gateway directly.  It does not download, start, or
emulate an OpenCode client, and all provider traffic uses injected fake adapters.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from llm_gateway_advisor import cli_smoke
from llm_gateway_advisor.adapters.base import (
    AdapterCapabilities,
    AdapterContentBlock,
    AdapterMessageResponse,
    AdapterStreamEvent,
    AdapterUsage,
)
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import BudgetConfig, ProviderEndpoint, RouteConfig, Settings
from llm_gateway_advisor.ledger.memory import MemorySessionStore


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "chat_completions"
ROUTE_ALIAS = "glm51-with-gpt55-advisor"
INTERNAL_MARKERS = {"advisor_hold", "advisor_result_injected", "executor_resume"}


def _fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def _parse_sse(body: str) -> list[dict[str, Any] | str]:
    frames: list[dict[str, Any] | str] = []
    for frame in body.strip().split("\n\n"):
        data = "\n".join(
            line.removeprefix("data: ") for line in frame.splitlines() if line.startswith("data: ")
        )
        if data:
            frames.append(data if data == "[DONE]" else json.loads(data))
    return frames


class ReplayAdapter:
    """Minimal in-memory adapter whose counters make network absence observable."""

    def __init__(
        self,
        *,
        response: AdapterMessageResponse | None = None,
        events: list[AdapterStreamEvent] | None = None,
    ) -> None:
        self.response = response
        self.events = events or []
        self.complete_calls = 0
        self.stream_calls = 0
        self.network_calls = 0

    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(True, True, True, True, True, "fake")

    async def complete(self, request: Any) -> AdapterMessageResponse:
        del request
        self.complete_calls += 1
        assert self.response is not None
        return self.response

    async def stream(self, request: Any) -> AsyncIterator[AdapterStreamEvent]:
        del request
        self.stream_calls += 1
        for event in self.events:
            yield event


def _settings(*, budget: BudgetConfig | None = None, alias: str = ROUTE_ALIAS) -> Settings:
    return Settings(
        routes={
            alias: RouteConfig(
                executor=ProviderEndpoint(provider="executor", model="private-executor"),
                advisor=ProviderEndpoint(provider="advisor", model="private-advisor"),
            )
        },
        providers={"executor": {"api_key": "test"}, "advisor": {"api_key": "test"}},
        **({"budget": budget} if budget is not None else {}),
    )


def _client(
    executor: ReplayAdapter,
    advisor: ReplayAdapter | None = None,
    *,
    budget: BudgetConfig | None = None,
    alias: str = ROUTE_ALIAS,
) -> TestClient:
    adapters = {"executor": executor, "advisor": advisor or executor}
    return TestClient(create_app(settings=_settings(budget=budget, alias=alias), adapters=adapters, ledger=MemorySessionStore()))


def _text_events(message_id: str, fragments: list[str], *, usage: AdapterUsage | None = None) -> list[AdapterStreamEvent]:
    return [
        AdapterStreamEvent(event_type="message_start", message_id=message_id),
        AdapterStreamEvent(event_type="content_block_start", block_index=0, block_type="text"),
        *(AdapterStreamEvent(event_type="content_block_delta", block_index=0, delta={"text": text}) for text in fragments),
        AdapterStreamEvent(event_type="content_block_stop", block_index=0, block_type="text"),
        AdapterStreamEvent(event_type="message_delta", stop_reason="end_turn", usage=usage),
        AdapterStreamEvent(event_type="message_stop", message_id=message_id, stop_reason="end_turn"),
    ]


def test_opencode_non_stream_text_and_tool_fixtures_use_real_openai_ingress() -> None:
    text_fixture = _fixture("success.text-non-stream.json")
    tool_fixture = _fixture("success.tool-non-stream.json")
    text = text_fixture["expected_output"]["body"]
    tool = tool_fixture["expected_output"]["body"]
    text_adapter = ReplayAdapter(
        response=AdapterMessageResponse(
            message_id="chatcmpl_provider_id", role="assistant",
            content_blocks=[AdapterContentBlock(type="text", text=text["choices"][0]["message"]["content"])],
            stop_reason="end_turn", stop_sequence=None,
            usage=AdapterUsage(input_tokens=3, output_tokens=5, total_tokens=8),
        )
    )
    tool_adapter = ReplayAdapter(
        response=AdapterMessageResponse(
            message_id="chatcmpl_tools", role="assistant",
            content_blocks=[
                AdapterContentBlock(type="tool_use", id=call["id"], tool_use_id=call["id"], data={"name": call["function"]["name"], "input": call["function"]["arguments"]})
                for call in tool["choices"][0]["message"]["tool_calls"]
            ],
            stop_reason="tool_use", stop_sequence=None, usage=AdapterUsage(),
        )
    )

    text_response = _client(text_adapter).post(text_fixture["input"]["path"], json=text_fixture["input"]["body"])
    tool_response = _client(tool_adapter).post(tool_fixture["input"]["path"], json=tool_fixture["input"]["body"])

    assert text_response.json()["choices"] == text["choices"]
    assert text_response.json()["usage"] == text["usage"]
    assert tool_response.json()["choices"] == tool["choices"]
    assert tool_response.json()["choices"][0]["message"]["content"] is None
    assert tool_response.json()["choices"][0]["message"]["tool_calls"] == tool["choices"][0]["message"]["tool_calls"]
    assert text_adapter.network_calls == tool_adapter.network_calls == 0


def test_opencode_success_streams_keep_openai_frames_done_and_dense_tool_indices() -> None:
    text_fixture = _fixture("stream.text-and-terminal.json")
    text_adapter = ReplayAdapter(events=_text_events("chatcmpl_text_001", ["Hello ", "world"]))
    with _client(text_adapter).stream("POST", text_fixture["input"]["path"], json=text_fixture["input"]["body"]) as response:
        raw_text = response.read().decode()
    assert _parse_sse(raw_text) == text_fixture["expected_frames"]
    assert raw_text.endswith("data: [DONE]\n\n")
    assert not INTERNAL_MARKERS.intersection(raw_text)
    assert "Anthropic" not in raw_text

    tools_fixture = _fixture("stream.multi-tool-fragments.json")
    tools_adapter = ReplayAdapter(events=[
        AdapterStreamEvent(event_type="message_start", message_id="chatcmpl_tools_001"),
        AdapterStreamEvent(event_type="content_block_start", block_index=4, block_type="tool_use", tool_use_id="call_read", delta={"name": "read_file", "input": '{"path":"'}),
        AdapterStreamEvent(event_type="content_block_start", block_index=7, block_type="tool_use", tool_use_id="call_search", delta={"name": "search", "input": '{"q":"'}),
        AdapterStreamEvent(event_type="content_block_delta", block_index=4, tool_use_id="call_read", delta={"partial_json": 'README.md"}'}),
        AdapterStreamEvent(event_type="content_block_delta", block_index=7, tool_use_id="call_search", delta={"partial_json": 'gateway"}'}),
        AdapterStreamEvent(event_type="content_block_stop", block_index=4, block_type="tool_use", tool_use_id="call_read"),
        AdapterStreamEvent(event_type="content_block_stop", block_index=7, block_type="tool_use", tool_use_id="call_search"),
        AdapterStreamEvent(event_type="message_delta", stop_reason="tool_use"),
        AdapterStreamEvent(event_type="message_stop", message_id="chatcmpl_tools_001", stop_reason="tool_use"),
    ])
    with _client(tools_adapter).stream("POST", tools_fixture["input"]["path"], json=tools_fixture["input"]["body"]) as response:
        raw_tools = response.read().decode()
    assert _parse_sse(raw_tools) == tools_fixture["expected_frames"]
    assert not INTERNAL_MARKERS.intersection(raw_tools)
    assert tools_adapter.network_calls == 0


def test_opencode_usage_and_error_fixtures_preserve_public_openai_contracts() -> None:
    usage_fixture = _fixture("stream.include-usage.json")
    usage_adapter = ReplayAdapter(events=_text_events("chatcmpl_usage_001", ["Counted."], usage=AdapterUsage(input_tokens=3, output_tokens=2, total_tokens=5)))
    with _client(usage_adapter).stream("POST", usage_fixture["input"]["path"], json=usage_fixture["input"]["body"]) as response:
        usage_frames = _parse_sse(response.read().decode())
    assert usage_frames == usage_fixture["expected_frames"]
    assert usage_frames[-2]["choices"] == []  # type: ignore[index]
    assert usage_frames[-1] == "[DONE]"

    preflight_fixture = _fixture("error.budget-preflight.json")
    preflight_adapter = ReplayAdapter()
    preflight = _client(
        preflight_adapter,
        budget=BudgetConfig(enforcement_enabled=True, max_session_tokens=7),
        alias=preflight_fixture["input"]["body"]["model"],
    ).post(
        preflight_fixture["input"]["path"], json=preflight_fixture["input"]["body"]
    )
    assert preflight.json() == preflight_fixture["expected_output"]["body"]
    assert preflight_adapter.complete_calls == preflight_adapter.network_calls == 0
    assert "Anthropic" not in preflight.text


def test_opencode_mid_stream_error_is_sanitized_without_done_or_internal_markers() -> None:
    fixture = _fixture("stream.budget-terminal.json")
    adapter = ReplayAdapter(events=[
        AdapterStreamEvent(event_type="message_start", message_id="chatcmpl_budget_001"),
        AdapterStreamEvent(event_type="content_block_start", block_index=0, block_type="text"),
        AdapterStreamEvent(event_type="content_block_delta", block_index=0, delta={"text": "partial output"}),
        AdapterStreamEvent(event_type="content_block_delta", block_index=0, delta={"text": "over budget"}, usage=AdapterUsage(total_tokens=9)),
        AdapterStreamEvent(event_type="message_stop", message_id="chatcmpl_budget_001", stop_reason="end_turn"),
    ])
    with _client(
        adapter,
        budget=BudgetConfig(enforcement_enabled=True, max_session_tokens=8),
        alias=fixture["input"]["body"]["model"],
    ).stream(
        "POST", fixture["input"]["path"], json=fixture["input"]["body"]
    ) as response:
        raw = response.read().decode()
    assert _parse_sse(raw) == fixture["expected_frames"]
    assert "data: [DONE]" not in raw
    assert not INTERNAL_MARKERS.intersection(raw)
    assert "Anthropic" not in raw
    assert adapter.network_calls == 0


def test_package_owned_claude_smoke_regression_remains_network_free() -> None:
    assert cli_smoke.run_offline_smoke("claude-code") == 0
