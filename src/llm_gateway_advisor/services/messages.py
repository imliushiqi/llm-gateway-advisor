"""Route-independent non-streaming Messages service."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest, ProviderAdapter
from llm_gateway_advisor.config.settings import Settings
from llm_gateway_advisor.ingress.errors import (
    GatewayError,
    PROVIDER_CONTRACT_ERROR,
    PROVIDER_UNAVAILABLE,
    ROUTE_NOT_FOUND,
)
from llm_gateway_advisor.observability.logging import get_logger, log_event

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


async def handle_messages_create(
    request_id: str,
    body: "MessagesRequest",
    settings: Settings,
    adapters: Mapping[str, ProviderAdapter],
) -> "MessagesResponse":
    """Resolve an opaque route alias, call the provider adapter, and normalize the response."""

    from llm_gateway_advisor.ingress.messages import MessagesResponse, TextBlock, TokenUsage

    try:
        route = settings.routes[body.model]
    except KeyError as exc:
        raise GatewayError(
            error_type=ROUTE_NOT_FOUND,
            message="Unknown model alias.",
            status_code=400,
            request_id=request_id,
        ) from exc

    try:
        adapter = adapters[route.executor.provider]
    except KeyError as exc:
        raise GatewayError(
            error_type=PROVIDER_UNAVAILABLE,
            message="Configured provider is unavailable.",
            status_code=503,
            request_id=request_id,
            provider_name=route.executor.provider,
        ) from exc

    adapter_request = AdapterMessageRequest(
        request_id=request_id,
        client_model_alias=body.model,
        provider_model=route.executor.model,
        messages=[_message_param_to_mapping(message) for message in body.messages],
        system=_system_to_provider_value(body.system),
        max_tokens=body.max_tokens,
        stream=False,
        temperature=body.temperature,
        stop_sequences=body.stop_sequences,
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
