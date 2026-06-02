from __future__ import annotations

import json

import pytest

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest, AdapterStreamEvent
from llm_gateway_advisor.adapters.fake import FakeProviderAdapter


def streaming_request() -> AdapterMessageRequest:
    return AdapterMessageRequest(
        request_id="req_stream_fixture",
        client_model_alias="glm51-with-gpt55-advisor",
        provider_model="fake-executor-model",
        messages=[{"role": "user", "content": [{"type": "text", "text": "stream"}]}],
        max_tokens=128,
        stream=True,
    )


async def collect_stream(adapter: FakeProviderAdapter) -> list[AdapterStreamEvent]:
    return [event async for event in adapter.stream(streaming_request())]


@pytest.mark.asyncio
async def test_fake_adapter_stream_yields_fixture_events(streaming_fixture_dir) -> None:
    adapter = FakeProviderAdapter(streaming_fixture_dir, "stream_text_minimal")
    fixture = json.loads((streaming_fixture_dir / "stream-text-minimal.json").read_text())

    events = await collect_stream(adapter)

    assert all(isinstance(event, AdapterStreamEvent) for event in events)
    assert len(events) == len(fixture["provider_behavior"]["stream_events"])
    assert [event.event_type for event in events] == [
        event["event"] for event in fixture["provider_behavior"]["stream_events"]
    ]


@pytest.mark.asyncio
async def test_fake_adapter_stream_text_minimal_event_order(streaming_text_adapter) -> None:
    events = await collect_stream(streaming_text_adapter)

    assert [event.event_type for event in events] == [
        "message_start",
        "content_block_start",
        "content_block_delta",
        "content_block_delta",
        "content_block_stop",
        "message_delta",
        "message_stop",
    ]
    assert events[0].event_type == "message_start"
    assert events[-1].event_type == "message_stop"


@pytest.mark.asyncio
async def test_fake_adapter_stream_advisor_hold_contains_tool_use(streaming_hold_adapter) -> None:
    events = await collect_stream(streaming_hold_adapter)

    tool_use_events = [
        event
        for event in events
        if event.event_type == "content_block_start" and event.block_type == "tool_use"
    ]
    assert len(tool_use_events) == 1
    assert tool_use_events[0].tool_use_id == "toolu_advisor_001"


@pytest.mark.asyncio
async def test_fake_adapter_capabilities_streaming_true(streaming_text_adapter) -> None:
    capabilities = await streaming_text_adapter.capabilities()

    assert capabilities.supports_streaming_messages is True
    assert capabilities.supports_tool_use_blocks is True


@pytest.mark.asyncio
async def test_fake_adapter_stream_unknown_fixture_raises(streaming_fixture_dir) -> None:
    adapter = FakeProviderAdapter(streaming_fixture_dir, "missing_stream_fixture")

    with pytest.raises(AdapterError):
        [event async for event in adapter.stream(streaming_request())]
