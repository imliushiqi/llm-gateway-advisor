"""Anthropic Messages-compatible HTTP ingress schemas and route."""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import Header, Request
from fastapi.datastructures import Headers
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from llm_gateway_advisor.adapters.base import AdapterMessageRequest, AdapterStreamEvent
from llm_gateway_advisor.adapters.registry import AdapterRegistryError, registry_from_adapters
from llm_gateway_advisor.ingress.errors import (
    AUTHENTICATION_ERROR,
    GatewayError,
    INVALID_REQUEST_ERROR,
    PROVIDER_UNAVAILABLE,
    ROUTE_NOT_FOUND,
    UNSUPPORTED_FEATURE,
)
from llm_gateway_advisor.ledger.session import LedgerContext, metadata_identity_from_body
from llm_gateway_advisor.observability.logging import get_logger, log_event
from llm_gateway_advisor.services.gateway import GatewayRequest, GatewayResponse, complete
from llm_gateway_advisor.services.messages import _message_param_to_mapping, _system_to_provider_value
from llm_gateway_advisor.services.streaming import AdvisorToolBlock, orchestrate_stream
from llm_gateway_advisor.transcript.conversion import build_transcript_from_messages


class TextBlock(BaseModel):
    """Supported Phase 1 text content block."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["text"] = "text"
    text: str = Field(min_length=1)


class ToolUseBlock(BaseModel):
    """Advisor tool_use history block accepted at ingress."""

    model_config = ConfigDict(extra="allow")

    type: Literal["tool_use"]
    id: str = Field(min_length=1)
    name: Literal["advisor"]
    tool_use_id: str = Field(min_length=1)


class ToolResultBlock(BaseModel):
    """Advisor tool_result history block accepted at ingress."""

    model_config = ConfigDict(extra="allow")

    type: Literal["tool_result"]
    tool_use_id: str = Field(min_length=1)


RequestContentBlock = Annotated[
    TextBlock | ToolUseBlock | ToolResultBlock,
    Field(discriminator="type"),
]


class MessageParam(BaseModel):
    """Minimal user/assistant message accepted by the gateway."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str | list[RequestContentBlock]


class TokenUsage(BaseModel):
    """Client-visible token usage."""

    model_config = ConfigDict(extra="forbid")

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class MessagesRequest(BaseModel):
    """Phase 1 non-streaming Messages request subset."""

    model_config = ConfigDict(extra="forbid")

    model: str = Field(min_length=1)
    messages: list[MessageParam] = Field(min_length=1)
    max_tokens: int = Field(gt=0)
    system: str | list[TextBlock] | None = None
    stream: bool = False
    temperature: float | None = None
    stop_sequences: list[str] | None = None


class MessagesResponse(BaseModel):
    """Minimal Anthropic Messages-compatible non-streaming response."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    type: Literal["message"] = "message"
    role: Literal["assistant"] = "assistant"
    model: str = Field(min_length=1)
    content: list[TextBlock] = Field(min_length=1)
    stop_reason: str | None = None
    stop_sequence: str | None = None
    usage: TokenUsage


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


def _render_sse(event: ServerSentEvent) -> str:
    lines = []
    if event.event is not None:
        lines.append(f"event: {event.event}")
    if event.id is not None:
        lines.append(f"id: {event.id}")
    if event.retry is not None:
        lines.append(f"retry: {event.retry}")
    data = event.raw_data if event.raw_data is not None else event.data
    lines.append(f"data: {json.dumps(data, separators=(',', ':'), default=str)}")
    return "\n".join(lines) + "\n\n"


def _stream_event_payload(event: AdapterStreamEvent) -> dict[str, Any]:
    payload: dict[str, Any] = {"type": event.event_type}
    if event.message_id is not None:
        payload["message_id"] = event.message_id
    if event.block_index is not None:
        payload["index"] = event.block_index
    if event.block_type is not None:
        payload["block_type"] = event.block_type
    if event.delta is not None:
        payload["delta"] = dict(event.delta)
    if event.tool_use_id is not None:
        payload["tool_use_id"] = event.tool_use_id
    if event.stop_reason is not None:
        payload["stop_reason"] = event.stop_reason
    if event.usage is not None:
        payload["usage"] = {
            "input_tokens": event.usage.input_tokens,
            "output_tokens": event.usage.output_tokens,
            "total_tokens": event.usage.total_tokens,
        }
    return payload


def _require_gateway_auth(settings: Any, authorization: str | None, request_id: str) -> None:
    if settings.gateway_token is None:
        return
    expected = f"Bearer {settings.gateway_token}"
    if authorization != expected:
        raise GatewayError(
            error_type=AUTHENTICATION_ERROR,
            message="Authentication failed.",
            status_code=401,
            request_id=request_id,
        )


def forwarded_headers_from_allowlist(headers: Headers, allowlist: list[str]) -> dict[str, str]:
    """Return the lowercased inbound header subset explicitly allowed for adapters."""

    return {
        name: headers[name]
        for name in {header.lower() for header in allowlist}
        if name in headers
    }


def _ledger_context(raw_body: dict[str, Any], request: Request) -> LedgerContext:
    ledger = request.app.state.ledger
    settings = request.app.state.settings
    identity = metadata_identity_from_body(
        raw_body,
        settings.ledger.metadata_identity_fields,
        settings.ledger.user_identity_fields,
    )
    return ledger.context_for_request(identity, inbound_headers=request.headers)


def _gateway_request_from_messages(
    request_id: str,
    body: MessagesRequest,
    ledger_context: LedgerContext,
    *,
    forwarded_headers: dict[str, str],
) -> GatewayRequest:
    messages = [_message_param_to_mapping(message) for message in body.messages]
    return GatewayRequest(
        request_id=request_id,
        client_model_alias=body.model,
        transcript=build_transcript_from_messages(messages, request_id=request_id),
        system=_system_to_provider_value(body.system),
        max_tokens=body.max_tokens,
        stream=body.stream,
        temperature=body.temperature,
        stop_sequences=body.stop_sequences,
        forwarded_headers=forwarded_headers,
        session_id=ledger_context.gateway_session_id,
    )


def _render_messages_response(response: GatewayResponse, model: str, request_id: str) -> MessagesResponse:
    content = [
        TextBlock(type="text", text=block.text)
        for block in response.content_blocks
        if block.type == "text" and block.text
    ]
    if not content:
        raise GatewayError(
            error_type=PROVIDER_CONTRACT_ERROR,
            message="Provider response did not match the expected contract.",
            status_code=502,
            request_id=request_id,
        )
    return MessagesResponse(
        id=response.message_id,
        model=model,
        content=content,
        stop_reason=response.stop_reason,
        stop_sequence=response.stop_sequence,
        usage=TokenUsage(
            input_tokens=response.usage.input_tokens or 0,
            output_tokens=response.usage.output_tokens or 0,
        ),
    )


async def create_message(
    raw_body: dict[str, Any],
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> MessagesResponse | EventSourceResponse:
    """Handle Messages requests with optional SSE streaming."""

    request_id = request.headers.get("x-request-id") or str(uuid4())
    request.state.request_id = request_id
    settings = request.app.state.settings
    adapters = request.app.state.adapters
    adapter_registry = getattr(request.app.state, "adapter_registry", None)
    logger = get_logger()

    try:
        _require_gateway_auth(settings, authorization, request_id)
        unsupported_fields = ("tools", "tool_choice", "thinking", "service_tier", "output_config")
        if any(field in raw_body for field in unsupported_fields):
            raise GatewayError(
                error_type=UNSUPPORTED_FEATURE,
                message="Requested feature is not supported in Phase 1.",
                status_code=400,
                request_id=request_id,
            )
        try:
            validation_body = dict(raw_body)
            validation_body.pop("metadata", None)
            validation_body.pop("user_id", None)
            validation_body.pop("user", None)
            body = MessagesRequest.model_validate(validation_body)
        except ValidationError as exc:
            raise GatewayError(
                error_type=INVALID_REQUEST_ERROR,
                message="Request did not match the expected schema.",
                status_code=400,
                request_id=request_id,
            ) from exc
        ledger_context = _ledger_context(raw_body, request)
        log_event(logger, "request.start", request_id=request_id, route_alias=body.model)
        if body.stream:
            response = await _create_streaming_response(
                request_id,
                body,
                settings,
                adapters,
                adapter_registry,
                request,
                ledger_context,
                forwarded_headers=forwarded_headers_from_allowlist(request.headers, settings.ingress.auth_header_allowlist),
            )
            log_event(logger, "request.end", request_id=request_id, route_alias=body.model, status_code=200)
            return response
        response = await complete(
            _gateway_request_from_messages(
                request_id,
                body,
                ledger_context,
                forwarded_headers=forwarded_headers_from_allowlist(
                    request.headers,
                    settings.ingress.auth_header_allowlist,
                ),
            ),
            settings,
            adapters,
            adapter_registry=adapter_registry,
            ledger=request.app.state.ledger,
        )
        response = _render_messages_response(response, body.model, request_id)
        log_event(logger, "request.end", request_id=request_id, route_alias=body.model, status_code=200)
        return response
    except GatewayError as exc:
        if exc.request_id is None:
            exc.request_id = request_id
        log_event(logger, "error", request_id=request_id, error_type=exc.error_type)
        raise


def _registry_error(exc: AdapterRegistryError, request_id: str, provider_name: str) -> GatewayError:
    error_type = PROVIDER_UNAVAILABLE if exc.status_code >= 500 else UNSUPPORTED_FEATURE
    return GatewayError(
        error_type=error_type,
        message=exc.message,
        status_code=exc.status_code,
        request_id=request_id,
        provider_name=provider_name,
    )


async def _create_streaming_response(
    request_id: str,
    body: MessagesRequest,
    settings: Any,
    adapters: dict[str, Any],
    adapter_registry: Any,
    request: Request,
    ledger_context: LedgerContext,
    *,
    forwarded_headers: dict[str, str],
) -> EventSourceResponse:
    try:
        route = settings.resolve_route(body.model)
    except KeyError as exc:
        raise GatewayError(
            error_type=ROUTE_NOT_FOUND,
            message="Unknown model alias.",
            status_code=400,
            request_id=request_id,
        ) from exc

    registry = adapter_registry or registry_from_adapters(adapters)

    try:
        executor_adapter = await registry.require_capability(route.executor.provider, settings, "supports_streaming_messages")
    except AdapterRegistryError as exc:
        raise _registry_error(exc, request_id, route.executor.provider) from exc
    try:
        advisor_adapter = await registry.require_capability(route.advisor.provider, settings, "supports_non_streaming_messages")
        advisor_capabilities = await advisor_adapter.capabilities()
        if advisor_capabilities.supports_tool_use_blocks is not True:
            raise AdapterRegistryError("Tool use blocks are not supported by this adapter.", status_code=400)
    except AdapterRegistryError as exc:
        raise _registry_error(exc, request_id, route.advisor.provider) from exc

    async def sse_event_generator() -> Any:
        executor_request = AdapterMessageRequest(
            request_id=request_id,
            client_model_alias=body.model,
            provider_model=route.executor.model,
            messages=[_message_param_to_mapping(message) for message in body.messages],
            system=_system_to_provider_value(body.system),
            max_tokens=body.max_tokens,
            stream=True,
            temperature=body.temperature,
            stop_sequences=body.stop_sequences,
            forwarded_headers=forwarded_headers,
            metadata={"tools": [_advisor_tool_definition()]},
        )

        def advisor_request_builder(invocation: AdvisorToolBlock) -> AdapterMessageRequest:
            input_value = invocation.complete_input
            question = input_value.get("question") if isinstance(input_value, dict) else None
            return AdapterMessageRequest(
                request_id=request_id,
                client_model_alias=body.model,
                provider_model=route.advisor.model,
                messages=[{"role": "user", "content": str(question or input_value)}],
                system="Give concise strategic advice for the coding agent. Focus on tradeoffs and next actions.",
                max_tokens=body.max_tokens,
                stream=False,
                forwarded_headers=forwarded_headers,
            )

        async for event in orchestrate_stream(
            executor_adapter.stream(executor_request),
            advisor_adapter,
            advisor_request_builder,
            stream_timeout_seconds=settings.ingress.stream_timeout_seconds,
            executor_provider=route.executor.provider,
            executor_model=route.executor.model,
            advisor_provider=route.advisor.provider,
            advisor_model=route.advisor.model,
            ledger=request.app.state.ledger,
            session_id=ledger_context.gateway_session_id,
            request_message_count=len(body.messages),
            request_id=request_id,
        ):
            yield _render_sse(ServerSentEvent(event=event.event_type, data=_stream_event_payload(event)))

    return EventSourceResponse(sse_event_generator())
