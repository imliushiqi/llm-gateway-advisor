"""Route-independent non-streaming Messages service."""

from __future__ import annotations

import inspect
from collections.abc import Mapping
from dataclasses import asdict, is_dataclass
from typing import TYPE_CHECKING, Any

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageResponse, ProviderAdapter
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
from llm_gateway_advisor.transcript.conversion import build_transcript_from_messages, transcript_to_adapter_request
from llm_gateway_advisor.transcript.validation import TranscriptValidationError, validate_advisor_history
from llm_gateway_advisor.usage.aggregation import UsageAggregator

if TYPE_CHECKING:
    from llm_gateway_advisor.ingress.messages import MessagesRequest, MessagesResponse, TextBlock, TokenUsage


def _message_param_to_mapping(message: object) -> dict[str, object]:
    if hasattr(message, "model_dump"):
        return message.model_dump(exclude_none=True)
    if isinstance(message, Mapping):
        return dict(message)
    return {}


def _system_to_provider_value(system: object) -> object:
    if isinstance(system, list):
        return [item.model_dump(exclude_none=True) if hasattr(item, "model_dump") else item for item in system]
    return system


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
        error_type = PROVIDER_UNAVAILABLE if exc.status_code >= 500 else UNSUPPORTED_FEATURE
        raise GatewayError(
            error_type=error_type,
            message=exc.message,
            status_code=exc.status_code,
            request_id=request_id,
            provider_name=provider_name,
        ) from exc


async def handle_messages_create(
    request_id: str,
    body: "MessagesRequest",
    settings: Settings,
    adapters: Mapping[str, ProviderAdapter],
    *,
    adapter_registry: AdapterRegistry | None = None,
    ledger: SessionLedger | None = None,
    session_id: str | None = None,
    runtime_context: object | None = None,
    forwarded_headers: Mapping[str, str] | None = None,
) -> "MessagesResponse":
    """Resolve an opaque route alias, validate transcript, call adapter, and normalize response."""

    del runtime_context
    from llm_gateway_advisor.ingress.messages import MessagesResponse, TextBlock, TokenUsage

    try:
        route = settings.resolve_route(body.model)
    except KeyError as exc:
        raise GatewayError(
            error_type=ROUTE_NOT_FOUND,
            message="Unknown model alias.",
            status_code=400,
            request_id=request_id,
        ) from exc

    canonical_transcript = build_transcript_from_messages(
        [_message_param_to_mapping(message) for message in body.messages],
        request_id=request_id,
        provider=route.executor.provider,
        provider_model=route.executor.model,
    )
    try:
        validate_advisor_history(canonical_transcript)
    except TranscriptValidationError as exc:
        raise GatewayError(
            error_type=INVALID_TRANSCRIPT_ERROR,
            message=exc.reason,
            status_code=400,
            request_id=request_id,
        ) from exc

    adapter = await _adapter_for_non_streaming(
        provider_name=route.executor.provider,
        settings=settings,
        adapters=adapters,
        adapter_registry=adapter_registry,
        request_id=request_id,
    )

    adapter_request = transcript_to_adapter_request(
        canonical_transcript,
        client_model_alias=body.model,
        provider_model=route.executor.model,
        system=_system_to_provider_value(body.system),
        max_tokens=body.max_tokens,
        stream=False,
        temperature=body.temperature,
        stop_sequences=body.stop_sequences,
        forwarded_headers=dict(forwarded_headers or {}),
    )

    logger = get_logger()
    log_event(
        logger,
        "provider.call.start",
        request_id=request_id,
        route_alias=body.model,
        provider=route.executor.provider,
    )
    try:
        adapter_response = await adapter.complete(adapter_request)
    except AdapterError as exc:
        raise GatewayError.from_adapter_error(
            exc,
            request_id=request_id,
            provider_name=route.executor.provider,
        ) from exc

    aggregator = UsageAggregator()
    aggregator.record(
        role="executor",
        provider=route.executor.provider,
        model=route.executor.model,
        usage=adapter_response.usage,
    )
    usage_summary = aggregator.summary()

    if ledger is not None and session_id is not None:
        ledger.append_finalized(
            session_id,
            _transcript_summary(len(canonical_transcript.messages) + 1, adapter_response),
            _safe_mapping(usage_summary),
            provider_metadata={
                "provider_roles": [
                    {"role": "executor", "provider": route.executor.provider, "model": route.executor.model}
                ]
            },
        )

    usage = TokenUsage(
        input_tokens=adapter_response.usage.input_tokens or 0,
        output_tokens=adapter_response.usage.output_tokens or 0,
    )
    log_event(
        logger,
        "provider.call.end",
        request_id=request_id,
        route_alias=body.model,
        provider=route.executor.provider,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
    )

    content = [
        TextBlock(type="text", text=block.text or "")
        for block in adapter_response.content_blocks
        if block.type == "text"
    ]
    if not content:
        raise GatewayError(
            error_type=PROVIDER_CONTRACT_ERROR,
            message="Provider response did not match the expected contract.",
            status_code=502,
            request_id=request_id,
            provider_name=route.executor.provider,
        )

    return MessagesResponse(
        id=adapter_response.message_id,
        type="message",
        role="assistant",
        model=body.model,
        content=content,
        stop_reason=adapter_response.stop_reason,
        stop_sequence=adapter_response.stop_sequence,
        usage=usage,
    )
