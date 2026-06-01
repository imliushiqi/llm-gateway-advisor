"""Anthropic Messages-compatible HTTP ingress schemas and route."""

from __future__ import annotations

from typing import Any, Literal
from uuid import uuid4

from fastapi import Header, Request
from fastapi.routing import APIRouter
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from llm_gateway_advisor.ingress.errors import AUTHENTICATION_ERROR, UNSUPPORTED_FEATURE, GatewayError
from llm_gateway_advisor.observability.logging import get_logger, log_event
from llm_gateway_advisor.services.messages import handle_messages_create

router = APIRouter()


class TextBlock(BaseModel):
    """Supported Phase 1 text content block."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["text"] = "text"
    text: str = Field(min_length=1)


class MessageParam(BaseModel):
    """Minimal user/assistant message accepted by the gateway."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str | list[TextBlock]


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

    @field_validator("stream")
    @classmethod
    def reject_streaming(cls, value: bool) -> bool:
        if value:
            raise ValueError("stream=true is not supported in Phase 1.")
        return value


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


@router.post("/v1/messages", response_model=MessagesResponse)
async def create_message(
    raw_body: dict[str, Any],
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> MessagesResponse:
    """Handle non-streaming Messages requests."""

    request_id = request.headers.get("x-request-id") or str(uuid4())
    request.state.request_id = request_id
    settings = request.app.state.settings
    adapters = request.app.state.adapters
    logger = get_logger()

    try:
        _require_gateway_auth(settings, authorization, request_id)
        if raw_body.get("stream") is True:
            raise GatewayError(
                error_type=UNSUPPORTED_FEATURE,
                message="stream=true is not supported in Phase 1.",
                status_code=400,
                request_id=request_id,
            )
        if any(field in raw_body for field in ("tools", "tool_choice", "thinking", "metadata", "service_tier", "output_config")):
            raise GatewayError(
                error_type=UNSUPPORTED_FEATURE,
                message="Requested feature is not supported in Phase 1.",
                status_code=400,
                request_id=request_id,
            )
        try:
            body = MessagesRequest.model_validate(raw_body)
        except ValidationError as exc:
            raise GatewayError(
                error_type="invalid_request_error",
                message="Request did not match the expected schema.",
                status_code=400,
                request_id=request_id,
            ) from exc
        log_event(logger, "request.start", request_id=request_id, route_alias=body.model)
        response = await handle_messages_create(request_id, body, settings, adapters)
        log_event(logger, "request.end", request_id=request_id, route_alias=body.model, status_code=200)
        return response
    except GatewayError as exc:
        if exc.request_id is None:
            exc.request_id = request_id
        log_event(logger, "error", request_id=request_id, error_type=exc.error_type)
        raise
