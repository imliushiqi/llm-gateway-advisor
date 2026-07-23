from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest

from llm_gateway_advisor.adapters.base import (
    AdapterContentBlock,
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterStreamEvent,
    AdapterUsage,
)
from llm_gateway_advisor.adapters.openai_compatible import OpenAICompatibleAdapter
from llm_gateway_advisor.services.advisor_schema import AdvisorSchemaMode, AdvisorSchemaPolicy
from llm_gateway_advisor.ledger.memory import MemorySessionStore
from llm_gateway_advisor.services.streaming import AdvisorToolBlock, orchestrate_stream


class RecordingAdvisorAdapter:
    def __init__(self, *, raises: Exception | None = None) -> None:
        self.calls: list[AdapterMessageRequest] = []
        self.raises = raises

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        self.calls.append(request)
        if self.raises is not None:
            raise self.raises
        return AdapterMessageResponse(
            message_id="msg_advisor",
            role="assistant",
            content_blocks=[AdapterContentBlock(type="text", text="Advisor says check ordering.")],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(input_tokens=1, output_tokens=2, total_tokens=3),
        )

    async def capabilities(self):  # pragma: no cover - not used by these tests
        raise NotImplementedError

    def stream(self, request: AdapterMessageRequest):  # pragma: no cover - not used by these tests
        raise NotImplementedError

    def extract_usage(self, raw: object) -> AdapterUsage:  # pragma: no cover - not used by these tests
        return AdapterUsage()

    def normalize_error(self, error: Exception | object):  # pragma: no cover - not used by these tests
        raise NotImplementedError


async def _executor_stream(events: list[AdapterStreamEvent]) -> AsyncIterator[AdapterStreamEvent]:
    for event in events:
        yield event


class AdvisorToolReplayClient:
    async def acompletion(self, **kwargs):
        assert kwargs["stream"] is True

        async def _events():
            yield {
                "id": "chatcmpl_advisor",
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": "call_advisor",
                                    "function": {"name": "advisor", "arguments": '{"question":"check '},
                                }
                            ]
                        },
                    }
                ],
            }
            yield {
                "id": "chatcmpl_advisor",
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {"index": 0, "function": {"arguments": 'ordering"}'}}
                            ]
                        },
                    }
                ],
            }
            yield {"id": "chatcmpl_advisor", "choices": [{"index": 0, "finish_reason": "tool_calls"}]}
            yield {"id": "chatcmpl_advisor", "choices": [{"index": 0, "delta": {"content": " resumed"}}]}
            yield {"id": "chatcmpl_advisor", "choices": [{"index": 0, "finish_reason": "stop"}]}

        return _events()


@pytest.mark.asyncio
async def test_normalized_openai_advisor_tool_call_reaches_orchestration_and_resumes() -> None:
    executor = OpenAICompatibleAdapter(client=AdvisorToolReplayClient())
    advisor = RecordingAdvisorAdapter()
    request = AdapterMessageRequest(
        request_id="req_openai_advisor",
        client_model_alias="executor",
        provider_model="fake-executor",
        messages=[{"role": "user", "content": "review"}],
        stream=True,
    )

    output = [event async for event in orchestrate_stream(executor.stream(request), advisor, _builder)]

    assert len(advisor.calls) == 1
    assert advisor.calls[0].messages == [{"role": "user", "content": "{'question': 'check ordering'}"}]
    result_index = next(index for index, event in enumerate(output) if event.block_type == "tool_result")
    resumed = next(event for event in output[result_index + 1 :] if event.delta == {"text": " resumed"})
    assert resumed.block_type is None


def _builder(invocation: AdvisorToolBlock) -> AdapterMessageRequest:
    return AdapterMessageRequest(
        request_id="req_test",
        client_model_alias="glm51-with-gpt55-advisor",
        provider_model="fake-advisor-model",
        messages=[{"role": "user", "content": str(invocation.complete_input)}],
        stream=False,
    )


async def _collect(events: list[AdapterStreamEvent], advisor: RecordingAdvisorAdapter | None = None) -> list[AdapterStreamEvent]:
    return [event async for event in orchestrate_stream(_executor_stream(events), advisor or RecordingAdvisorAdapter(), _builder)]


def _text_events(*, block_index: int = 0, text: str = "done") -> list[AdapterStreamEvent]:
    return [
        AdapterStreamEvent(event_type="content_block_start", block_index=block_index, block_type="text"),
        AdapterStreamEvent(event_type="content_block_delta", block_index=block_index, block_type="text", delta={"text": text}),
        AdapterStreamEvent(event_type="content_block_stop", block_index=block_index, block_type="text"),
    ]


def _advisor_tool_events(*, name: str = "advisor", partials: list[str] | None = None) -> list[AdapterStreamEvent]:
    partials = partials or ['{"question":', '"Check risk"}']
    events = [
        AdapterStreamEvent(
            event_type="content_block_start",
            block_index=1,
            block_type="tool_use",
            delta={"name": name},
            tool_use_id="toolu_1",
        )
    ]
    events.extend(
        AdapterStreamEvent(
            event_type="content_block_delta",
            block_index=1,
            block_type="tool_use",
            delta={"type": "input_json_delta", "partial_json": partial},
            tool_use_id="toolu_1",
        )
        for partial in partials
    )
    events.append(
        AdapterStreamEvent(
            event_type="content_block_stop",
            block_index=1,
            block_type="tool_use",
            tool_use_id="toolu_1",
        )
    )
    return events


class RecordingSessionStore(MemorySessionStore):
    def __init__(self) -> None:
        super().__init__()
        self.append_calls: list[tuple[object, ...]] = []

    async def append_finalized(self, *args, **kwargs) -> None:
        self.append_calls.append(args)
        await super().append_finalized(*args, **kwargs)


@pytest.mark.asyncio
async def test_orchestrate_stream_awaits_append_only_after_message_stop() -> None:
    ledger = RecordingSessionStore()
    session_id = (await ledger.context_for_request({"thread_id": "stream-thread"})).gateway_session_id
    completed_events = [*_text_events(), AdapterStreamEvent(event_type="message_stop", message_id="msg_stream")]

    await _collect_with_ledger(completed_events, ledger, session_id)

    assert len(ledger.append_calls) == 1
    await _collect_with_ledger(_text_events(), ledger, session_id)
    assert len(ledger.append_calls) == 1


async def _collect_with_ledger(
    events: list[AdapterStreamEvent], ledger: RecordingSessionStore, session_id: str | None
) -> list[AdapterStreamEvent]:
    return [
        event
        async for event in orchestrate_stream(
            _executor_stream(events),
            RecordingAdvisorAdapter(),
            _builder,
            ledger=ledger,
            session_id=session_id,
            executor_provider="fake",
            executor_model="executor-model",
        )
    ]


@pytest.mark.asyncio
async def test_orchestrate_stream_text_passthrough_forwards_all_events() -> None:
    events = [AdapterStreamEvent(event_type="message_start"), *_text_events(), AdapterStreamEvent(event_type="message_stop")]
    advisor = RecordingAdvisorAdapter()

    output = await _collect(events, advisor)

    assert output == events
    assert advisor.calls == []


@pytest.mark.asyncio
async def test_orchestrate_stream_detects_advisor_tool_use() -> None:
    output = await _collect([*_advisor_tool_events(), *_text_events(block_index=2)])

    event_types = [event.event_type for event in output]
    result_index = next(i for i, event in enumerate(output) if event.block_type == "tool_result")

    assert event_types[:4] == ["content_block_start", "content_block_delta", "content_block_delta", "content_block_stop"]
    assert output[result_index].event_type == "content_block_start"
    assert output[result_index + 1].event_type == "content_block_stop"
    assert output[result_index + 2].block_type == "text"


@pytest.mark.asyncio
async def test_orchestrate_stream_accumulates_partial_json() -> None:
    advisor = RecordingAdvisorAdapter()

    await _collect(_advisor_tool_events(partials=['{"question":"first ', 'second"}']), advisor)

    assert len(advisor.calls) == 1
    assert advisor.calls[0].messages == [{"role": "user", "content": "{'question': 'first second'}"}]


@pytest.mark.asyncio
async def test_orchestrate_stream_advisor_failure_injects_error_result() -> None:
    output = await _collect([*_advisor_tool_events(), *_text_events(block_index=2)], RecordingAdvisorAdapter(raises=RuntimeError("boom")))

    result = next(event for event in output if event.block_type == "tool_result" and event.event_type == "content_block_start")

    assert result.delta is not None
    assert result.delta["is_error"] is True
    assert output[-1].block_type == "text"


@pytest.mark.asyncio
async def test_orchestrate_stream_remaps_block_indices_after_injection() -> None:
    output = await _collect([*_advisor_tool_events(), *_text_events(block_index=2)])

    text_start = next(event for event in output if event.block_type == "text" and event.event_type == "content_block_start")

    assert text_start.block_index == 3


@pytest.mark.asyncio
async def test_orchestrate_stream_non_advisor_tool_use_not_intercepted() -> None:
    events = [*_advisor_tool_events(name="search"), *_text_events(block_index=2)]
    advisor = RecordingAdvisorAdapter()

    output = await _collect(events, advisor)

    assert output == events
    assert advisor.calls == []
    assert all(event.block_type != "tool_result" for event in output)


@pytest.mark.asyncio
async def test_orchestrate_stream_logs_explicit_request_id(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO", logger="llm_gateway_advisor")

    await _collect_with_request_id(_advisor_tool_events(), "req_stream_logs")

    messages = [record.message for record in caplog.records]
    assert any('"event": "advisor.hold"' in message and '"request_id": "req_stream_logs"' in message for message in messages)
    assert any('"event": "advisor.result"' in message and '"request_id": "req_stream_logs"' in message for message in messages)
    assert any('"event": "advisor.resume"' in message and '"request_id": "req_stream_logs"' in message for message in messages)


async def _collect_with_request_id(events: list[AdapterStreamEvent], request_id: str) -> list[AdapterStreamEvent]:
    return [
        event
        async for event in orchestrate_stream(
            _executor_stream(events),
            RecordingAdvisorAdapter(),
            _builder,
            request_id=request_id,
        )
    ]



@pytest.mark.asyncio
@pytest.mark.parametrize(
    "input_json",
    [
        '"not an object"',
        '{"question":""}',
        '{"question":"valid", "unexpected":true}',
        '{}',
    ],
)
async def test_high_fidelity_invalid_input_injects_correlated_error_and_resumes(input_json: str) -> None:
    advisor = RecordingAdvisorAdapter()
    events = [*_advisor_tool_events(partials=[input_json]), *_text_events(block_index=2)]
    policy = AdvisorSchemaPolicy(AdvisorSchemaMode.HIGH_FIDELITY)

    output = [
        event
        async for event in orchestrate_stream(
            _executor_stream(events),
            advisor,
            lambda invocation: policy.build_advisor_request(
                invocation,
                request_id="req_high_fidelity",
                client_model_alias="executor",
                provider_model="advisor-model",
                max_tokens=None,
                forwarded_headers={},
            ),
        )
    ]

    result = next(event for event in output if event.block_type == "tool_result" and event.event_type == "content_block_start")
    assert advisor.calls == []
    assert result.delta is not None
    assert result.delta["is_error"] is True
    assert result.tool_use_id == "toolu_1"
    assert output[-3].block_type == "text"


@pytest.mark.asyncio
async def test_orchestrate_stream_advisor_malformed_json_fallback(caplog: pytest.LogCaptureFixture) -> None:
    advisor = RecordingAdvisorAdapter()
    events = [*_advisor_tool_events(partials=['{"question":"what']), *_text_events(block_index=2)]

    output = await _collect(events, advisor)

    result = next(event for event in output if event.block_type == "tool_result" and event.event_type == "content_block_start")

    assert advisor.calls == []
    assert result.delta is not None
    assert result.delta["is_error"] is True
    assert result.tool_use_id == "toolu_1"
    assert output[-3].block_type == "text"
    assert any("Malformed advisor tool input" in record.message for record in caplog.records)
