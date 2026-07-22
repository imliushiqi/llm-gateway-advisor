"""Streaming advisor orchestration service."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import asdict, dataclass, is_dataclass
from enum import Enum, auto
from typing import Any

from llm_gateway_advisor.adapters.base import (
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterStreamEvent,
    ProviderAdapter,
)
from llm_gateway_advisor.ledger.base import SessionStore
from llm_gateway_advisor.observability.logging import (
    EVENT_ADVISOR_HOLD,
    EVENT_ADVISOR_RESULT,
    EVENT_ADVISOR_RESUME,
    get_logger,
    log_event,
)
from llm_gateway_advisor.usage.aggregation import UsageAggregator
from llm_gateway_advisor.usage.budget import BudgetCallIdentity, BudgetReservation, BudgetSettlement


class AdvisorState(Enum):
    """Advisor stream orchestration states."""

    STREAMING = auto()
    ADVISOR_ACCUMULATING = auto()
    ADVISOR_HOLD = auto()
    ADVISOR_INJECTING = auto()
    COMPLETED = auto()
    ERROR = auto()


@dataclass(slots=True)
class AdvisorToolBlock:
    """Accumulated advisor tool invocation."""

    tool_use_id: str
    tool_name: str
    block_index: int
    partial_json: str = ""

    @property
    def complete_input(self) -> Any:
        """Return the complete JSON input for the advisor invocation."""

        return json.loads(self.partial_json)


def _request_id_from_builder(advisor_request_builder: Callable[[AdvisorToolBlock], AdapterMessageRequest]) -> str | None:
    owner = getattr(advisor_request_builder, "__self__", None)
    return getattr(owner, "request_id", None)


def _remap_event(event: AdapterStreamEvent, injected_block_count: int) -> AdapterStreamEvent:
    if event.block_index is None or injected_block_count == 0:
        return event
    return AdapterStreamEvent(
        event_type=event.event_type,
        message_id=event.message_id,
        block_index=event.block_index + injected_block_count,
        block_type=event.block_type,
        delta=event.delta,
        tool_use_id=event.tool_use_id,
        stop_reason=event.stop_reason,
        usage=event.usage,
        raw_event_ref=event.raw_event_ref,
    )


def _extract_delta_type(event: AdapterStreamEvent) -> str | None:
    if event.delta is None:
        return None
    delta_type = event.delta.get("type") or event.delta.get("delta", {}).get("type")
    return str(delta_type) if delta_type is not None else None


def _extract_input_json_delta(event: AdapterStreamEvent) -> str:
    if event.delta is None:
        return ""
    if "partial_json" in event.delta:
        return str(event.delta.get("partial_json") or "")
    partial_input = event.delta.get("partial_input")
    if isinstance(partial_input, dict):
        return json.dumps(partial_input)
    nested = event.delta.get("delta")
    if isinstance(nested, dict):
        return str(nested.get("partial_json") or "")
    return ""


def _is_internal_marker(event: AdapterStreamEvent) -> bool:
    return event.event_type in {"advisor_hold", "advisor_result_injected", "executor_resume"}


async def _next_stream_event(
    iterator: AsyncIterator[AdapterStreamEvent],
    stream_timeout_seconds: float | None,
) -> AdapterStreamEvent | None:
    try:
        if stream_timeout_seconds is None:
            return await anext(iterator)
        return await asyncio.wait_for(anext(iterator), timeout=stream_timeout_seconds)
    except (StopAsyncIteration, TimeoutError):
        return None


def _tool_result_events(invocation: AdvisorToolBlock, response: AdapterMessageResponse | None, error: Exception | None) -> list[AdapterStreamEvent]:
    is_error = error is not None
    text = "Advisor request failed."
    if response is not None:
        texts = [block.text for block in response.content_blocks if block.type == "text" and block.text]
        text = "\n".join(texts) if texts else "Advisor returned no text."
    delta = {
        "type": "tool_result",
        "tool_use_id": invocation.tool_use_id,
        "content": [{"type": "text", "text": text}],
    }
    if is_error:
        delta["is_error"] = True
    return [
        AdapterStreamEvent(
            event_type="content_block_start",
            block_index=invocation.block_index + 1,
            block_type="tool_result",
            delta=delta,
            tool_use_id=invocation.tool_use_id,
        ),
        AdapterStreamEvent(
            event_type="content_block_stop",
            block_index=invocation.block_index + 1,
            block_type="tool_result",
            tool_use_id=invocation.tool_use_id,
        ),
    ]


def _safe_mapping(value: object) -> dict[str, Any]:
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    if isinstance(value, Mapping):
        return dict(value)
    return {}


def _final_transcript_summary(message_count: int, final_event: AdapterStreamEvent | None) -> dict[str, Any]:
    return {
        "message_count": message_count + 1,
        "assistant_message_id": final_event.message_id if final_event is not None else None,
        "stop_reason": final_event.stop_reason if final_event is not None else None,
        "final_event_type": final_event.event_type if final_event is not None else None,
    }


async def orchestrate_stream(
    executor_stream: AsyncIterator[AdapterStreamEvent],
    advisor_adapter: ProviderAdapter,
    advisor_request_builder: Callable[[AdvisorToolBlock], AdapterMessageRequest],
    advisor_tool_name: str = "advisor",
    *,
    stream_timeout_seconds: float | None = None,
    usage_aggregator: UsageAggregator | None = None,
    executor_provider: str | None = None,
    executor_model: str | None = None,
    advisor_provider: str | None = None,
    advisor_model: str | None = None,
    ledger: SessionStore | None = None,
    session_id: str | None = None,
    request_message_count: int = 0,
    runtime_context: object | None = None,
    finalized_transcript_callback: Callable[[dict[str, Any]], None] | None = None,
    request_id: str | None = None,
    budget_max_tokens: int | None = None,
    budget_request_max_tokens: int | None = None,
) -> AsyncIterator[AdapterStreamEvent]:
    """Wrap executor stream with advisor hold/result/resume orchestration."""

    del runtime_context
    logger = get_logger()
    state = AdvisorState.STREAMING
    invocation: AdvisorToolBlock | None = None
    injected_block_count = 0
    request_id = request_id or _request_id_from_builder(advisor_request_builder)
    aggregator = usage_aggregator or UsageAggregator()
    final_event: AdapterStreamEvent | None = None
    finalized = False
    budget_executor_identity = (
        BudgetCallIdentity(session_id, request_id or "", "executor:0")
        if budget_max_tokens is not None and session_id is not None
        else None
    )

    iterator = executor_stream.__aiter__()
    while True:
        original_event = await _next_stream_event(iterator, stream_timeout_seconds)
        if original_event is None:
            break
        if _is_internal_marker(original_event):
            continue
        event = _remap_event(original_event, injected_block_count)
        if event.usage is not None and executor_provider is not None and executor_model is not None:
            aggregator.record("executor", executor_provider, executor_model, event.usage)
        if budget_executor_identity is not None and event.usage is not None and event.usage.total_tokens is not None:
            if event.usage.total_tokens > budget_max_tokens:
                close = getattr(iterator, "aclose", None)
                if close is not None:
                    await close()
                if ledger is not None:
                    await ledger.settle_budget(BudgetSettlement(budget_executor_identity, event.usage))
                    await ledger.append_finalized(
                        session_id,
                        {"outcome": "budget_exceeded_mid_stream", "message_count": request_message_count + 1},
                        {},
                    )
                yield AdapterStreamEvent(
                    event_type="budget_exceeded",
                    delta={"request_id": request_id or ""},
                )
                return
        if event.event_type == "message_stop":
            final_event = event
            finalized = True

        if state is AdvisorState.STREAMING:
            yield event
            if (
                event.event_type == "content_block_start"
                and event.block_type == "tool_use"
                and event.delta is not None
                and (
                    event.delta.get("name") == advisor_tool_name
                    or event.delta.get("tool_name") == advisor_tool_name
                )
                and event.tool_use_id is not None
                and event.block_index is not None
            ):
                invocation = AdvisorToolBlock(
                    tool_use_id=event.tool_use_id,
                    tool_name=advisor_tool_name,
                    block_index=event.block_index,
                )
                state = AdvisorState.ADVISOR_ACCUMULATING
            continue

        if state is AdvisorState.ADVISOR_ACCUMULATING:
            yield event
            if invocation is not None and (
                _extract_delta_type(event) == "input_json_delta" or event.delta and "partial_input" in event.delta
            ):
                invocation.partial_json += _extract_input_json_delta(event)
            if invocation is not None and event.event_type == "content_block_stop" and event.block_index == invocation.block_index:
                state = AdvisorState.ADVISOR_HOLD
                log_event(logger, EVENT_ADVISOR_HOLD, request_id=request_id, tool_use_id=invocation.tool_use_id)
                response: AdapterMessageResponse | None = None
                error: Exception | None = None
                try:
                    advisor_request = advisor_request_builder(invocation)
                    advisor_reservation: BudgetReservation | None = None
                    if budget_max_tokens is not None and ledger is not None and session_id is not None:
                        advisor_reservation = BudgetReservation(
                            identity=BudgetCallIdentity(session_id, request_id or "", "advisor:0"),
                            accepted=True,
                            chargeable=True,
                            reserved_tokens=budget_request_max_tokens or 0,
                        )
                        advisor_reservation = await ledger.reserve_budget(
                            advisor_reservation,
                            max_session_tokens=budget_max_tokens,
                        )
                        if not advisor_reservation.accepted:
                            await ledger.append_finalized(
                                session_id,
                                {"outcome": "budget_exceeded_mid_stream", "message_count": request_message_count + 1},
                                {},
                            )
                            yield AdapterStreamEvent(
                                event_type="budget_exceeded",
                                delta={"request_id": request_id or ""},
                            )
                            return
                    response = await advisor_adapter.complete(advisor_request)
                    if advisor_reservation is not None and ledger is not None:
                        await ledger.settle_budget(BudgetSettlement(advisor_reservation.identity, response.usage))
                    if advisor_provider is not None and advisor_model is not None:
                        aggregator.record("advisor", advisor_provider, advisor_model, response.usage)
                except json.JSONDecodeError as exc:
                    logger.warning("Malformed advisor tool input; injecting advisor error result.")
                    error = exc
                except Exception as exc:  # noqa: BLE001 - subcall failures become tool_result errors.
                    error = exc
                state = AdvisorState.ADVISOR_INJECTING
                for result_event in _tool_result_events(invocation, response, error):
                    yield result_event
                injected_block_count += 1
                log_event(logger, EVENT_ADVISOR_RESULT, request_id=request_id, tool_use_id=invocation.tool_use_id)
                log_event(logger, EVENT_ADVISOR_RESUME, request_id=request_id, tool_use_id=invocation.tool_use_id)
                invocation = None
                state = AdvisorState.STREAMING
            continue

    if finalized:
        summary = aggregator.summary()
        transcript_summary = _final_transcript_summary(request_message_count, final_event)
        if finalized_transcript_callback is not None:
            finalized_transcript_callback(transcript_summary)
        if ledger is not None and session_id is not None:
            roles = []
            if executor_provider is not None and executor_model is not None:
                roles.append({"role": "executor", "provider": executor_provider, "model": executor_model})
            if advisor_provider is not None and advisor_model is not None:
                roles.append({"role": "advisor", "provider": advisor_provider, "model": advisor_model})
            await ledger.append_finalized(
                session_id,
                transcript_summary,
                _safe_mapping(summary),
                provider_metadata={"provider_roles": roles},
            )
    state = AdvisorState.COMPLETED
    del state
