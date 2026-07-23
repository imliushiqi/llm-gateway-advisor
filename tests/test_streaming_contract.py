from __future__ import annotations

import asyncio
import hashlib
import json
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.sse import ServerSentEvent
from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.base import AdapterMessageRequest, AdapterStreamEvent
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import Settings
from llm_gateway_advisor.ingress.messages import _render_sse, _stream_event_payload
from llm_gateway_advisor.services.gateway import GatewayStreamEvent
from llm_gateway_advisor.services.streaming import orchestrate_stream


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


def _stream_events(client: TestClient, fixture: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    with client.stream(
        fixture["input"]["method"],
        fixture["input"]["path"],
        json=fixture["input"]["body"],
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        return _parse_sse(response.read().decode())


def _payload(events: list[tuple[str, dict[str, Any]]], event_name: str, *, block_type: str | None = None) -> dict[str, Any]:
    for name, data in events:
        if name != event_name:
            continue
        if block_type is None or data.get("block_type") == block_type:
            return data
    raise AssertionError(f"missing event {event_name} block_type={block_type}")




def test_streaming_budget_terminal_error_is_final_anthropic_frame() -> None:
    rendered = _render_sse(
        ServerSentEvent(
            event="error",
            data=_stream_event_payload(
                GatewayStreamEvent(kind="budget_exceeded", delta={"request_id": "req_budget"})
            ),
        )
    )
    events = _parse_sse(rendered)

    assert events == [
        (
            "error",
            {
                "type": "error",
                "error": {"type": "budget_exceeded", "message": "Session token budget exceeded."},
                "request_id": "req_budget",
            },
        )
    ]
    assert all(name not in {"message_delta", "message_stop"} for name, _ in events)


class RecordingAdvisorAdapter:
    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, request):
        self.calls += 1
        raise AssertionError("advisor adapter must not be called for malformed JSON")


async def _malformed_advisor_json_stream():
    yield AdapterStreamEvent(event_type="message_start", message_id="msg_malformed")
    yield AdapterStreamEvent(
        event_type="content_block_start",
        block_index=0,
        block_type="tool_use",
        delta={"type": "tool_use", "name": "advisor", "tool_name": "advisor"},
        tool_use_id="toolu_malformed",
    )
    yield AdapterStreamEvent(
        event_type="content_block_delta",
        block_index=0,
        delta={"type": "input_json_delta", "partial_json": '{"question": '},
    )
    yield AdapterStreamEvent(event_type="content_block_stop", block_index=0, block_type="tool_use")
    yield AdapterStreamEvent(event_type="content_block_start", block_index=1, block_type="text")
    yield AdapterStreamEvent(event_type="content_block_delta", block_index=1, delta={"text": "resumed"})
    yield AdapterStreamEvent(event_type="content_block_stop", block_index=1, block_type="text")
    yield AdapterStreamEvent(event_type="message_stop", message_id="msg_malformed", stop_reason="end_turn")


def test_streaming_malformed_advisor_json_injects_terminal_error_tool_result() -> None:
    advisor_adapter = RecordingAdvisorAdapter()

    def build_advisor_request(invocation) -> AdapterMessageRequest:
        input_value = invocation.complete_input
        return AdapterMessageRequest(
            request_id="req_malformed",
            client_model_alias="glm51-with-gpt55-advisor",
            provider_model="advisor-model",
            messages=[{"role": "user", "content": str(input_value)}],
            max_tokens=64,
        )

    async def collect_events() -> list[AdapterStreamEvent]:
        events: list[AdapterStreamEvent] = []
        async for event in orchestrate_stream(
            _malformed_advisor_json_stream(),
            advisor_adapter,  # type: ignore[arg-type]
            build_advisor_request,
        ):
            events.append(event)
        return events

    events = asyncio.run(collect_events())
    result_start = next(event for event in events if event.event_type == "content_block_start" and event.block_type == "tool_result")
    result_stop = next(event for event in events if event.event_type == "content_block_stop" and event.block_type == "tool_result")

    assert advisor_adapter.calls == 0
    assert result_start.tool_use_id == "toolu_malformed"
    assert result_start.delta is not None
    assert result_start.delta["tool_use_id"] == "toolu_malformed"
    assert result_start.delta["is_error"] is True
    assert result_stop.tool_use_id == "toolu_malformed"
    assert events[-1].event_type == "message_stop"


def test_streaming_stalled_executor_times_out_without_events() -> None:
    async def stalled_executor_stream():
        await asyncio.sleep(10)
        yield AdapterStreamEvent(event_type="message_stop")

    async def collect_events() -> list[AdapterStreamEvent]:
        events: list[AdapterStreamEvent] = []
        async for event in orchestrate_stream(
            stalled_executor_stream(),
            advisor_adapter=None,  # type: ignore[arg-type]
            advisor_request_builder=lambda invocation: None,  # type: ignore[return-value]
            stream_timeout_seconds=0.01,
        ):
            events.append(event)
        return events

    started_at = time.monotonic()
    events = asyncio.run(collect_events())

    assert events == []
    assert time.monotonic() - started_at < 1


def test_streaming_advisor_capability_failure_reports_advisor_provider(
    settings,
    streaming_fixture_dir,
    message_fixture_dir,
    streaming_hold_fixture: dict[str, Any],
) -> None:
    from llm_gateway_advisor.adapters.fake import FakeProviderAdapter

    class NoToolUseAdvisor(FakeProviderAdapter):
        async def capabilities(self):
            return replace(await super().capabilities(), supports_tool_use_blocks=False)

    executor = FakeProviderAdapter(
        fixture_dir=streaming_fixture_dir,
        fixture_id="stream_tool_use_advisor_hold",
        provider_name="fake-executor",
    )
    advisor = NoToolUseAdvisor(
        fixture_dir=message_fixture_dir,
        fixture_id="non_stream_text_minimal",
        provider_name="fake-advisor",
    )
    app = create_app(settings=settings, adapters={"fake": executor, "fake-advisor": advisor})
    settings.routes["glm51-with-gpt55-advisor"].advisor.provider = "fake-advisor"
    client = TestClient(app)

    with client.stream(
        streaming_hold_fixture["input"]["method"],
        streaming_hold_fixture["input"]["path"],
        json=streaming_hold_fixture["input"]["body"],
    ) as response:
        assert response.status_code == 400
        body = json.loads(response.read())

    assert body["error"]["provider"]["name"] == "fake-advisor"



def test_streaming_resource_timeout_has_positive_ingress_default() -> None:
    assert Settings().ingress.stream_timeout_seconds > 0


def test_streaming_text_pass_through_returns_sse_events(
    streaming_client_factory,
    streaming_text_fixture: dict[str, Any],
) -> None:
    events = _stream_events(streaming_client_factory("stream_text_minimal"), streaming_text_fixture)

    assert [name for name, _ in events] == [entry["event"] for entry in streaming_text_fixture["expected_stream"]]
    assert [name for name, _ in events] == [
        "message_start",
        "content_block_start",
        "content_block_delta",
        "content_block_delta",
        "content_block_stop",
        "message_delta",
        "message_stop",
    ]


def test_streaming_text_event_ordering_invariants(
    streaming_client_factory,
    streaming_text_fixture: dict[str, Any],
) -> None:
    events = _stream_events(streaming_client_factory("stream_text_minimal"), streaming_text_fixture)
    names = [name for name, _ in events]

    assert names[0] == "message_start"
    assert names[-1] == "message_stop"
    assert names.index("content_block_start") < names.index("content_block_delta")
    assert names.index("content_block_delta") < names.index("content_block_stop")
    assert names.index("message_delta") < names.index("message_stop")


def test_streaming_advisor_frozen_fixture_hashes_and_high_fidelity_metadata() -> None:
    fixture_dir = Path(__file__).parent / "fixtures"
    frozen_hashes = {
        fixture_dir / "streaming" / "stream-tool-use-advisor-hold.json": "4ed35366b7a61b9de3b1788ca0799255bd7f1e6a654f7ad3aca2503fd6b29a67",
        fixture_dir / "chat_completions" / "stream.advisor-hold-resume.json": "6f46486015d475adf56bcd1bb55b09e200d9d788144992d5cf2525210ae7fbe8",
    }
    for path, expected_hash in frozen_hashes.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected_hash

    high_fidelity = json.loads(
        (fixture_dir / "streaming" / "stream-tool-use-advisor-hold-high-fidelity.json").read_text()
    )
    assert high_fidelity["fixture_contract"] == "advisor-tool-schema/v1"
    assert high_fidelity["schema_version"] == "advisor-tool-schema/v1"
    assert high_fidelity["covered_requirements"] == ["SCHM-02"]
    assert high_fidelity["provider_behavior"]["stream_events"][5]["data"]["partial_input"] == {
        "question": "Check the risk in this plan."
    }
    assert [
        entry["event"]
        for entry in high_fidelity["expected_stream"]
        if entry.get("internal")
    ] == ["advisor_hold", "advisor_result_injected", "executor_resume"]


def test_streaming_advisor_hold_resume_produces_tool_result(
    streaming_client_factory,
    streaming_hold_fixture: dict[str, Any],
) -> None:
    events = _stream_events(streaming_client_factory("stream_tool_use_advisor_hold"), streaming_hold_fixture)
    names = [name for name, _ in events]
    tool_use_index = next(
        index for index, (name, data) in enumerate(events) if name == "content_block_start" and data.get("block_type") == "tool_use"
    )
    tool_stop_index = next(
        index for index, (name, data) in enumerate(events) if name == "content_block_stop" and data.get("index") == events[tool_use_index][1]["index"]
    )
    result_index = next(
        index for index, (name, data) in enumerate(events) if name == "content_block_start" and data.get("block_type") == "tool_result"
    )
    resumed_text_index = next(
        index
        for index, (name, data) in enumerate(events)
        if index > result_index and name == "content_block_start" and data.get("block_type") == "text"
    )

    tool_use = _payload(events, "content_block_start", block_type="tool_use")
    tool_result = _payload(events, "content_block_start", block_type="tool_result")
    assert tool_use["delta"]["tool_name"] == "advisor"
    assert tool_result["tool_use_id"] == tool_use["tool_use_id"]
    assert tool_result["delta"]["tool_use_id"] == tool_use["tool_use_id"]
    assert tool_stop_index < result_index < resumed_text_index
    assert names[-1] == "message_stop"


@pytest.mark.parametrize(
    ("settings", "mode_fixture"),
    [
        pytest.param("behavioral", ("stream-tool-use-advisor-hold.json", "stream_tool_use_advisor_hold"), id="behavioral"),
        pytest.param(
            "high_fidelity",
            ("stream-tool-use-advisor-hold-high-fidelity.json", "stream_tool_use_advisor_hold_high_fidelity"),
            id="high_fidelity",
        ),
    ],
    indirect=["settings"],
)
def test_streaming_advisor_mode_fixture_contract(
    streaming_client_factory,
    streaming_fixture_dir,
    mode_fixture,
) -> None:
    fixture_name, fixture_id = mode_fixture
    fixture = json.loads((streaming_fixture_dir / fixture_name).read_text())
    client = streaming_client_factory(fixture_id)
    events = _stream_events(client, fixture)
    names = [name for name, _ in events]
    tool_use = _payload(events, "content_block_start", block_type="tool_use")
    tool_result = _payload(events, "content_block_start", block_type="tool_result")

    assert tool_result["tool_use_id"] == tool_use["tool_use_id"]
    assert tool_result["delta"]["tool_use_id"] == tool_use["tool_use_id"]
    assert names[-1] == "message_stop"


@pytest.mark.parametrize(
    ("settings", "mode_fixture"),
    [
        pytest.param("behavioral", ("stream-tool-use-advisor-hold.json", "stream_tool_use_advisor_hold"), id="behavioral"),
        pytest.param(
            "high_fidelity",
            ("stream-tool-use-advisor-hold-high-fidelity.json", "stream_tool_use_advisor_hold_high_fidelity"),
            id="high_fidelity",
        ),
    ],
    indirect=["settings"],
)
def test_streaming_advisor_mode_invokes_one_advisor_subcall(
    streaming_fixture_dir,
    message_fixture_dir,
    settings,
    mode_fixture,
) -> None:
    from llm_gateway_advisor.adapters.fake import FakeProviderAdapter

    fixture_name, fixture_id = mode_fixture
    fixture = json.loads((streaming_fixture_dir / fixture_name).read_text())
    executor = FakeProviderAdapter(streaming_fixture_dir, fixture_id, provider_name="fake-executor")
    advisor = FakeProviderAdapter(message_fixture_dir, "non_stream_text_minimal", provider_name="fake-advisor")
    settings.routes["glm51-with-gpt55-advisor"].advisor.provider = "fake-advisor"
    events = _stream_events(TestClient(create_app(settings=settings, adapters={"fake": executor, "fake-advisor": advisor})), fixture)

    assert advisor.call_count == 1
    assert events[-1][0] == "message_stop"


def test_streaming_advisor_result_references_correct_tool_use_id(
    streaming_client_factory,
    streaming_hold_fixture: dict[str, Any],
) -> None:
    events = _stream_events(streaming_client_factory("stream_tool_use_advisor_hold"), streaming_hold_fixture)

    tool_use = _payload(events, "content_block_start", block_type="tool_use")
    tool_result = _payload(events, "content_block_start", block_type="tool_result")

    assert tool_result["tool_use_id"] == tool_use["tool_use_id"]
    assert tool_result["delta"]["tool_use_id"] == tool_use["tool_use_id"]


def test_streaming_advisor_block_indices_are_sequential(
    streaming_client_factory,
    streaming_hold_fixture: dict[str, Any],
) -> None:
    events = _stream_events(streaming_client_factory("stream_tool_use_advisor_hold"), streaming_hold_fixture)

    block_indices = [data["index"] for name, data in events if name == "content_block_start"]

    assert block_indices == list(range(len(block_indices)))


def test_streaming_no_internal_markers_emitted_to_client(
    streaming_client_factory,
    streaming_hold_fixture: dict[str, Any],
) -> None:
    events = _stream_events(streaming_client_factory("stream_tool_use_advisor_hold"), streaming_hold_fixture)

    assert {"advisor_hold", "advisor_result_injected", "executor_resume"}.isdisjoint({name for name, _ in events})


def test_streaming_advisor_failure_injects_error_result(
    streaming_client_factory,
    streaming_failure_fixture: dict[str, Any],
) -> None:
    events = _stream_events(
        streaming_client_factory("stream_advisor_failure", advisor_fixture_id="provider_error_normalized"),
        streaming_failure_fixture,
    )

    tool_result = _payload(events, "content_block_start", block_type="tool_result")

    assert tool_result["delta"]["is_error"] is True
    assert events[-1][0] == "message_stop"
