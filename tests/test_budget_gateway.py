from __future__ import annotations

import asyncio

import pytest

from llm_gateway_advisor.adapters.base import (
    AdapterCapabilities,
    AdapterContentBlock,
    AdapterMessageResponse,
    AdapterStreamEvent,
    AdapterUsage,
)
from llm_gateway_advisor.budget import BudgetEnforcer, MemoryBudgetStore
from llm_gateway_advisor.config.settings import BudgetConfig, ProviderEndpoint, RouteConfig, Settings
from llm_gateway_advisor.ingress.errors import BUDGET_EXCEEDED, GatewayError
from llm_gateway_advisor.ledger.memory import MemorySessionStore
from llm_gateway_advisor.services.gateway import GatewayRequest, complete, stream
from llm_gateway_advisor.transcript.conversion import build_transcript_from_messages


class CountingAdapter:
    def __init__(self, events: list[AdapterStreamEvent] | None = None) -> None:
        self.complete_calls = 0
        self.stream_calls = 0
        self.closed = False
        self._events = events or []

    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(True, True, True, True, True, "fake")

    async def complete(self, request):
        del request
        self.complete_calls += 1
        return AdapterMessageResponse(
            message_id="msg_budget",
            role="assistant",
            content_blocks=[AdapterContentBlock(type="text", text="ok")],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(total_tokens=3),
        )

    def stream(self, request):
        del request
        self.stream_calls += 1

        async def events():
            try:
                for event in self._events:
                    yield event
            finally:
                self.closed = True

        return events()


def _settings(*, allowance: int, enabled: bool = True) -> Settings:
    return Settings(
        routes={
            "budget-model": RouteConfig(
                executor=ProviderEndpoint(provider="executor", model="executor-model"),
                advisor=ProviderEndpoint(provider="advisor", model="advisor-model"),
            )
        },
        providers={"executor": {"enabled": True, "adapter": "fake"}, "advisor": {"enabled": True, "adapter": "fake"}},
        budget=BudgetConfig(enforcement_enabled=enabled, max_session_tokens=allowance if enabled else None),
        gateway_token=None,
    )


def _request(session_id: str, *, request_id: str = "req_budget") -> GatewayRequest:
    return GatewayRequest(
        request_id=request_id,
        client_model_alias="budget-model",
        transcript=build_transcript_from_messages([{"role": "user", "content": "budget"}], request_id=request_id),
        max_tokens=8,
        stream=True,
        session_id=session_id,
    )


@pytest.mark.asyncio
async def test_complete_rejects_exhausted_session_before_executor_call() -> None:
    ledger = MemorySessionStore()
    adapter = CountingAdapter()

    with pytest.raises(GatewayError) as captured:
        await complete(
            _request("session_exhausted"),
            _settings(allowance=7),
            {"executor": adapter, "advisor": adapter},
            ledger=ledger,
            budget_enforcer=BudgetEnforcer(_settings(allowance=7).budget, MemoryBudgetStore()),
        )

    assert (captured.value.status_code, captured.value.error_type) == (429, BUDGET_EXCEEDED)
    assert adapter.complete_calls == 0


@pytest.mark.asyncio
async def test_stream_rejects_exhausted_session_before_executor_iterator_is_created() -> None:
    ledger = MemorySessionStore()
    adapter = CountingAdapter()

    with pytest.raises(GatewayError) as captured:
        await stream(
            _request("session_exhausted"),
            _settings(allowance=7),
            {"executor": adapter, "advisor": adapter},
            ledger=ledger,
            budget_enforcer=BudgetEnforcer(_settings(allowance=7).budget, MemoryBudgetStore()),
        )

    assert (captured.value.status_code, captured.value.error_type) == (429, BUDGET_EXCEEDED)
    assert adapter.stream_calls == 0


@pytest.mark.asyncio
async def test_stream_emits_one_terminal_budget_event_and_closes_upstream_before_advisor() -> None:
    ledger = MemorySessionStore()
    executor = CountingAdapter(
        [
            AdapterStreamEvent(event_type="message_start", message_id="msg_stream"),
            AdapterStreamEvent(event_type="content_block_start", block_index=0, block_type="text"),
            AdapterStreamEvent(
                event_type="content_block_delta",
                block_index=0,
                delta={"text": "over budget"},
                usage=AdapterUsage(total_tokens=9),
            ),
            AdapterStreamEvent(event_type="message_stop", message_id="msg_stream", stop_reason="end_turn"),
        ]
    )
    advisor = CountingAdapter()

    events = [
        event
        async for event in await stream(
            _request("session_stream"),
            _settings(allowance=8),
            {"executor": executor, "advisor": advisor},
            ledger=ledger,
            budget_enforcer=BudgetEnforcer(_settings(allowance=8).budget, MemoryBudgetStore()),
        )
    ]

    assert [event.kind for event in events][-1:] == ["budget_exceeded"]
    assert [event.kind for event in events].count("budget_exceeded") == 1
    assert "message_stop" not in [event.kind for event in events]
    assert executor.closed is True
    assert advisor.complete_calls == 0


def test_disabled_enforcement_preserves_executor_dispatch() -> None:
    async def exercise() -> int:
        adapter = CountingAdapter()
        response = await complete(
            _request("session_disabled"),
            _settings(allowance=1, enabled=False),
            {"executor": adapter, "advisor": adapter},
            ledger=MemorySessionStore(),
        )
        assert response.message_id == "msg_budget"
        return adapter.complete_calls

    assert asyncio.run(exercise()) == 1
