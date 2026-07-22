"""Protocol-neutral contracts and execution for the shared gateway workflow."""

from __future__ import annotations

import inspect
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, is_dataclass
from typing import Any

from llm_gateway_advisor.adapters.base import (
    AdapterContentBlock,
    AdapterError,
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterStreamEvent,
    AdapterUsage,
    ProviderAdapter,
)
from llm_gateway_advisor.adapters.registry import AdapterRegistry, AdapterRegistryError, registry_from_adapters
from llm_gateway_advisor.config.settings import Settings
from llm_gateway_advisor.ingress.errors import (
    BUDGET_EXCEEDED,
    GatewayError,
    INVALID_TRANSCRIPT_ERROR,
    PROVIDER_CONTRACT_ERROR,
    PROVIDER_UNAVAILABLE,
    ROUTE_NOT_FOUND,
    UNSUPPORTED_FEATURE,
)
from llm_gateway_advisor.ledger.base import SessionStore
from llm_gateway_advisor.observability.logging import get_logger, log_event
from llm_gateway_advisor.services.streaming import AdvisorToolBlock, orchestrate_stream
from llm_gateway_advisor.transcript.conversion import transcript_to_adapter_request
from llm_gateway_advisor.transcript.models import CanonicalTranscript
from llm_gateway_advisor.transcript.validation import TranscriptValidationError, validate_advisor_history
from llm_gateway_advisor.usage.aggregation import UsageAggregator
from llm_gateway_advisor.usage.budget import BudgetCallIdentity, BudgetReservation, BudgetSettlement


@dataclass(frozen=True, slots=True)
class GatewayRequest:
    """Validated gateway input without ingress wire-protocol types."""

    request_id: str
    client_model_alias: str
    transcript: CanonicalTranscript
    system: str | Sequence[Mapping[str, Any]] | None = None
    max_tokens: int | None = None
    stream: bool = False
    temperature: float | None = None
    stop_sequences: Sequence[str] | None = None
    forwarded_headers: Mapping[str, str] = field(default_factory=dict)
    session_id: str | None = None
    client_tool_definitions: Sequence[Mapping[str, Any]] = field(default_factory=tuple)
    tool_choice: str | Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class GatewayResponse:
    """Normalized non-streaming gateway output before protocol rendering."""

    message_id: str
    role: str
    content_blocks: Sequence[AdapterContentBlock]
    stop_reason: str | None
    stop_sequence: str | None
    usage: AdapterUsage
    raw_response_ref: str | None = None


@dataclass(frozen=True, slots=True)
class GatewayStreamEvent:
    """Normalized streaming gateway output before protocol rendering."""

    kind: str
    message_id: str | None = None
    block_index: int | None = None
    block_type: str | None = None
    delta: Mapping[str, Any] | None = None
    tool_use_id: str | None = None
    stop_reason: str | None = None
    usage: AdapterUsage | None = None
    raw_event_ref: str | None = None


def _safe_mapping(value: object) -> dict[str, Any]:
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    if isinstance(value, Mapping):
        return dict(value)
    return {}


def _transcript_summary(message_count: int, response: AdapterMessageResponse) -> dict[str, Any]:
    return {
        "message_count": message_count,
        "assistant_message_id": response.message_id,
        "stop_reason": response.stop_reason,
    }


async def _adapter_capabilities(adapter: ProviderAdapter) -> Any:
    capabilities = adapter.capabilities()
    if inspect.isawaitable(capabilities):
        return await capabilities
    return capabilities


def _registry_error(exc: AdapterRegistryError, request_id: str, provider_name: str) -> GatewayError:
    error_type = PROVIDER_UNAVAILABLE if exc.status_code >= 500 else UNSUPPORTED_FEATURE
    return GatewayError(
        error_type=error_type,
        message=exc.message,
        status_code=exc.status_code,
        request_id=request_id,
        provider_name=provider_name,
    )


async def _adapter_for_non_streaming(
    *,
    provider_name: str,
    settings: Settings,
    adapters: Mapping[str, ProviderAdapter],
    adapter_registry: AdapterRegistry | None,
    request_id: str,
) -> ProviderAdapter:
    registry = adapter_registry or registry_from_adapters(adapters)
    try:
        adapter = await registry.require_capability(provider_name, settings, "supports_non_streaming_messages")
        capabilities = await _adapter_capabilities(adapter)
        if capabilities.supports_usage_metadata is not True or capabilities.supports_error_normalization is not True:
            raise AdapterRegistryError("Required adapter capability is not supported.", status_code=400)
        return adapter
    except AdapterRegistryError as exc:
        raise _registry_error(exc, request_id, provider_name) from exc


def _advisor_tool_definition() -> dict[str, Any]:
    return {
        "type": "custom",
        "name": "advisor",
        "description": "Consult the advisor model for strategic guidance",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {
                    "type": "string",
                    "description": "The question or decision point to consult about",
                }
            },
            "required": ["question"],
        },
    }


def _client_tool_name(tool_definition: Mapping[str, Any]) -> str | None:
    if tool_definition.get("type") == "function":
        function = tool_definition.get("function")
        if isinstance(function, Mapping) and isinstance(function.get("name"), str):
            return function["name"]
    name = tool_definition.get("name")
    return name if isinstance(name, str) else None


def _executor_tool_metadata(request: GatewayRequest) -> dict[str, Any]:
    for tool_definition in request.client_tool_definitions:
        if _client_tool_name(tool_definition) == "advisor":
            raise GatewayError(
                error_type=INVALID_TRANSCRIPT_ERROR,
                message="Client tool name advisor is reserved.",
                status_code=400,
                request_id=request.request_id,
            )
    metadata: dict[str, Any] = {"tools": [*request.client_tool_definitions, _advisor_tool_definition()]}
    if request.tool_choice is not None:
        metadata["tool_choice"] = request.tool_choice
    return metadata


async def _adapter_for_streaming(
    *,
    provider_name: str,
    capability_name: str,
    settings: Settings,
    adapters: Mapping[str, ProviderAdapter],
    adapter_registry: AdapterRegistry | None,
    request_id: str,
) -> ProviderAdapter:
    registry = adapter_registry or registry_from_adapters(adapters)
    try:
        return await registry.require_capability(provider_name, settings, capability_name)
    except AdapterRegistryError as exc:
        raise _registry_error(exc, request_id, provider_name) from exc


def _gateway_stream_event(event: AdapterStreamEvent) -> GatewayStreamEvent:
    return GatewayStreamEvent(
        kind=event.event_type,
        message_id=event.message_id,
        block_index=event.block_index,
        block_type=event.block_type,
        delta=event.delta,
        tool_use_id=event.tool_use_id,
        stop_reason=event.stop_reason,
        usage=event.usage,
        raw_event_ref=event.raw_event_ref,
    )


def _budget_reservation(
    request: GatewayRequest,
    settings: Settings,
    ledger: SessionStore | None,
    *,
    call_id: str,
) -> BudgetReservation | None:
    if not settings.budget.enforcement_enabled or ledger is None or request.session_id is None:
        return None
    return BudgetReservation(
        identity=BudgetCallIdentity(request.session_id, request.request_id, call_id),
        accepted=True,
        chargeable=True,
        reserved_tokens=request.max_tokens or 0,
    )


async def _reserve_budget(
    request: GatewayRequest,
    settings: Settings,
    ledger: SessionStore | None,
    *,
    call_id: str,
) -> BudgetReservation | None:
    reservation = _budget_reservation(request, settings, ledger, call_id=call_id)
    if reservation is None:
        return None
    assert ledger is not None
    admitted = await ledger.reserve_budget(reservation, max_session_tokens=settings.budget.max_session_tokens or 0)
    if not admitted.accepted:
        raise GatewayError(
            error_type=BUDGET_EXCEEDED,
            message="Session token budget exceeded.",
            status_code=429,
            request_id=request.request_id,
        )
    return admitted


async def _settle_budget(
    ledger: SessionStore | None,
    reservation: BudgetReservation | None,
    usage: AdapterUsage | None,
) -> None:
    if ledger is not None and reservation is not None:
        await ledger.settle_budget(BudgetSettlement(reservation.identity, usage))


async def stream(
    request: GatewayRequest,
    settings: Settings,
    adapters: Mapping[str, ProviderAdapter],
    *,
    adapter_registry: AdapterRegistry | None = None,
    ledger: SessionStore | None = None,
) -> AsyncIterator[GatewayStreamEvent]:
    """Execute a streaming request through the protocol-neutral gateway."""

    try:
        validate_advisor_history(request.transcript)
        tool_metadata = _executor_tool_metadata(request)
    except TranscriptValidationError as exc:
        raise GatewayError(
            error_type=INVALID_TRANSCRIPT_ERROR,
            message=exc.reason,
            status_code=400,
            request_id=request.request_id,
        ) from exc

    try:
        route = settings.resolve_route(request.client_model_alias)
    except KeyError as exc:
        raise GatewayError(
            error_type=ROUTE_NOT_FOUND,
            message="Unknown model alias.",
            status_code=400,
            request_id=request.request_id,
        ) from exc

    executor_adapter = await _adapter_for_streaming(
        provider_name=route.executor.provider,
        capability_name="supports_streaming_messages",
        settings=settings,
        adapters=adapters,
        adapter_registry=adapter_registry,
        request_id=request.request_id,
    )
    await _adapter_for_streaming(
        provider_name=route.executor.provider,
        capability_name="supports_streaming_tool_use",
        settings=settings,
        adapters=adapters,
        adapter_registry=adapter_registry,
        request_id=request.request_id,
    )
    advisor_adapter = await _adapter_for_streaming(
        provider_name=route.advisor.provider,
        capability_name="supports_non_streaming_messages",
        settings=settings,
        adapters=adapters,
        adapter_registry=adapter_registry,
        request_id=request.request_id,
    )
    try:
        advisor_capabilities = await _adapter_capabilities(advisor_adapter)
        if advisor_capabilities.supports_tool_use_blocks is not True:
            raise AdapterRegistryError("Tool use blocks are not supported by this adapter.", status_code=400)
    except AdapterRegistryError as exc:
        raise _registry_error(exc, request.request_id, route.advisor.provider) from exc

    executor_request = transcript_to_adapter_request(
        request.transcript,
        client_model_alias=request.client_model_alias,
        provider_model=route.executor.model,
        system=request.system,
        max_tokens=request.max_tokens,
        stream=True,
        temperature=request.temperature,
        stop_sequences=request.stop_sequences,
        forwarded_headers=request.forwarded_headers,
    )
    executor_request = AdapterMessageRequest(
        request_id=executor_request.request_id,
        client_model_alias=executor_request.client_model_alias,
        provider_model=executor_request.provider_model,
        messages=executor_request.messages,
        system=executor_request.system,
        max_tokens=executor_request.max_tokens,
        stream=True,
        temperature=executor_request.temperature,
        stop_sequences=executor_request.stop_sequences,
        forwarded_headers=executor_request.forwarded_headers,
        metadata=tool_metadata,
    )

    executor_reservation = await _reserve_budget(
        request,
        settings,
        ledger,
        call_id="executor:0",
    )

    def advisor_request_builder(invocation: AdvisorToolBlock) -> AdapterMessageRequest:
        input_value = invocation.complete_input
        question = input_value.get("question") if isinstance(input_value, dict) else None
        return AdapterMessageRequest(
            request_id=request.request_id,
            client_model_alias=request.client_model_alias,
            provider_model=route.advisor.model,
            messages=[{"role": "user", "content": str(question or input_value)}],
            system="Give concise strategic advice for the coding agent. Focus on tradeoffs and next actions.",
            max_tokens=request.max_tokens,
            stream=False,
            forwarded_headers=request.forwarded_headers,
        )

    async def gateway_events() -> AsyncIterator[GatewayStreamEvent]:
        executor_usage: AdapterUsage | None = None
        try:
            async for event in orchestrate_stream(
                executor_adapter.stream(executor_request),
                advisor_adapter,
                advisor_request_builder,
                stream_timeout_seconds=settings.ingress.stream_timeout_seconds,
                executor_provider=route.executor.provider,
                executor_model=route.executor.model,
                advisor_provider=route.advisor.provider,
                advisor_model=route.advisor.model,
                ledger=ledger,
                session_id=request.session_id,
                request_message_count=len(request.transcript.messages),
                request_id=request.request_id,
                budget_max_tokens=settings.budget.max_session_tokens if settings.budget.enforcement_enabled else None,
                budget_request_max_tokens=request.max_tokens,
            ):
                if event.usage is not None:
                    executor_usage = event.usage
                yield _gateway_stream_event(event)
        finally:
            await _settle_budget(ledger, executor_reservation, executor_usage)

    return gateway_events()


async def complete(
    request: GatewayRequest,
    settings: Settings,
    adapters: Mapping[str, ProviderAdapter],
    *,
    adapter_registry: AdapterRegistry | None = None,
    ledger: SessionStore | None = None,
) -> GatewayResponse:
    """Execute a validated non-streaming request through the shared gateway."""

    try:
        route = settings.resolve_route(request.client_model_alias)
    except KeyError as exc:
        raise GatewayError(
            error_type=ROUTE_NOT_FOUND,
            message="Unknown model alias.",
            status_code=400,
            request_id=request.request_id,
        ) from exc

    try:
        validate_advisor_history(request.transcript)
    except TranscriptValidationError as exc:
        raise GatewayError(
            error_type=INVALID_TRANSCRIPT_ERROR,
            message=exc.reason,
            status_code=400,
            request_id=request.request_id,
        ) from exc

    adapter = await _adapter_for_non_streaming(
        provider_name=route.executor.provider,
        settings=settings,
        adapters=adapters,
        adapter_registry=adapter_registry,
        request_id=request.request_id,
    )
    adapter_request = transcript_to_adapter_request(
        request.transcript,
        client_model_alias=request.client_model_alias,
        provider_model=route.executor.model,
        system=request.system,
        max_tokens=request.max_tokens,
        stream=request.stream,
        temperature=request.temperature,
        stop_sequences=request.stop_sequences,
        forwarded_headers=request.forwarded_headers,
    )

    executor_reservation = await _reserve_budget(
        request,
        settings,
        ledger,
        call_id="executor:0",
    )
    logger = get_logger()
    log_event(
        logger,
        "provider.call.start",
        request_id=request.request_id,
        route_alias=request.client_model_alias,
        provider=route.executor.provider,
    )
    try:
        adapter_response = await adapter.complete(adapter_request)
    except AdapterError as exc:
        await _settle_budget(ledger, executor_reservation, None)
        raise GatewayError.from_adapter_error(
            exc,
            request_id=request.request_id,
            provider_name=route.executor.provider,
        ) from exc

    await _settle_budget(ledger, executor_reservation, adapter_response.usage)

    has_text = any(block.type == "text" and block.text for block in adapter_response.content_blocks)
    has_client_tool_call = any(
        block.type == "tool_use"
        and (block.id or block.tool_use_id)
        and isinstance(block.data.get("name"), str)
        and block.data.get("name") != "advisor"
        for block in adapter_response.content_blocks
    )
    if not has_text and not has_client_tool_call:
        raise GatewayError(
            error_type=PROVIDER_CONTRACT_ERROR,
            message="Provider response did not match the expected contract.",
            status_code=502,
            request_id=request.request_id,
            provider_name=route.executor.provider,
        )

    aggregator = UsageAggregator()
    aggregator.record(
        role="executor",
        provider=route.executor.provider,
        model=route.executor.model,
        usage=adapter_response.usage,
    )
    usage_summary = aggregator.summary()
    if ledger is not None and request.session_id is not None:
        await ledger.append_finalized(
            request.session_id,
            _transcript_summary(len(request.transcript.messages) + 1, adapter_response),
            _safe_mapping(usage_summary),
            provider_metadata={
                "provider_roles": [
                    {"role": "executor", "provider": route.executor.provider, "model": route.executor.model}
                ]
            },
        )

    log_event(
        logger,
        "provider.call.end",
        request_id=request.request_id,
        route_alias=request.client_model_alias,
        provider=route.executor.provider,
        input_tokens=adapter_response.usage.input_tokens or 0,
        output_tokens=adapter_response.usage.output_tokens or 0,
    )
    return GatewayResponse(
        message_id=adapter_response.message_id,
        role=adapter_response.role,
        content_blocks=adapter_response.content_blocks,
        stop_reason=adapter_response.stop_reason,
        stop_sequence=adapter_response.stop_sequence,
        usage=adapter_response.usage,
        raw_response_ref=adapter_response.raw_response_ref,
    )
