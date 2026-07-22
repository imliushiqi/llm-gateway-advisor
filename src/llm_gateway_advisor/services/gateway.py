"""Protocol-neutral contracts and execution for the shared gateway workflow."""

from __future__ import annotations

import inspect
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field, is_dataclass
from typing import Any

from llm_gateway_advisor.adapters.base import AdapterContentBlock, AdapterError, AdapterMessageResponse, AdapterUsage, ProviderAdapter
from llm_gateway_advisor.adapters.registry import AdapterRegistry, AdapterRegistryError, registry_from_adapters
from llm_gateway_advisor.config.settings import Settings
from llm_gateway_advisor.ingress.errors import (
    GatewayError,
    INVALID_TRANSCRIPT_ERROR,
    PROVIDER_CONTRACT_ERROR,
    PROVIDER_UNAVAILABLE,
    ROUTE_NOT_FOUND,
    UNSUPPORTED_FEATURE,
)
from llm_gateway_advisor.ledger.session import SessionLedger
from llm_gateway_advisor.observability.logging import get_logger, log_event
from llm_gateway_advisor.transcript.conversion import transcript_to_adapter_request
from llm_gateway_advisor.transcript.models import CanonicalTranscript
from llm_gateway_advisor.transcript.validation import TranscriptValidationError, validate_advisor_history
from llm_gateway_advisor.usage.aggregation import UsageAggregator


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


async def complete(
    request: GatewayRequest,
    settings: Settings,
    adapters: Mapping[str, ProviderAdapter],
    *,
    adapter_registry: AdapterRegistry | None = None,
    ledger: SessionLedger | None = None,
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
        raise GatewayError.from_adapter_error(
            exc,
            request_id=request.request_id,
            provider_name=route.executor.provider,
        ) from exc

    if not any(block.type == "text" and block.text for block in adapter_response.content_blocks):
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
        ledger.append_finalized(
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
