"""OpenAI Chat Completions-compatible HTTP ingress schemas and route."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any, Literal
from uuid import uuid4

from fastapi import Header, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from starlette.responses import JSONResponse

from llm_gateway_advisor.adapters.base import AdapterContentBlock, AdapterUsage
from llm_gateway_advisor.ingress.errors import (
    AUTHENTICATION_ERROR,
    BUDGET_EXCEEDED,
    GatewayError,
    INVALID_REQUEST_ERROR,
    PROVIDER_CONTRACT_ERROR,
)
from llm_gateway_advisor.ingress.messages import (
    _ledger_context,
    _require_gateway_auth,
    forwarded_headers_from_allowlist,
)
from llm_gateway_advisor.ledger.base import LedgerContext
from llm_gateway_advisor.services.gateway import GatewayRequest, GatewayResponse, complete
from llm_gateway_advisor.transcript.conversion import build_transcript_from_openai_messages


class ChatFunction(BaseModel):
    """Supported OpenAI function tool definition."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    description: str | None = None
    parameters: dict[str, Any] | None = None


class ChatToolCallFunction(BaseModel):
    """Function call emitted in assistant message history."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    arguments: str


class ChatTool(BaseModel):
    """Supported OpenAI function tool."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["function"]
    function: ChatFunction


class ChatToolCall(BaseModel):
    """Assistant history tool call retained in its OpenAI wire form."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    type: Literal["function"]
    function: ChatToolCallFunction


class ChatMessage(BaseModel):
    """Strict supported Chat Completions input message."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    tool_calls: list[ChatToolCall] | None = None
    tool_call_id: str | None = None

    @model_validator(mode="after")
    def validate_role_content(self) -> "ChatMessage":
        if self.role in {"system", "user"} and not isinstance(self.content, str):
            raise ValueError("system and user messages require text content")
        if self.role == "assistant":
            if self.content is None and not self.tool_calls:
                raise ValueError("assistant content may be null only with tool_calls")
            if self.tool_call_id is not None:
                raise ValueError("assistant messages cannot contain tool_call_id")
        if self.role == "tool":
            if not isinstance(self.content, str) or not self.tool_call_id:
                raise ValueError("tool messages require content and tool_call_id")
            if self.tool_calls is not None:
                raise ValueError("tool messages cannot contain tool_calls")
        if self.role != "assistant" and self.tool_calls is not None:
            raise ValueError("tool_calls are only supported on assistant messages")
        return self


class NamedToolChoice(BaseModel):
    """Supported named OpenAI function tool choice."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["function"]
    function: ChatFunction


class StreamOptions(BaseModel):
    """Accepted only to reject streaming at this non-stream endpoint stage."""

    model_config = ConfigDict(extra="forbid")

    include_usage: bool = False


class ChatCompletionsRequest(BaseModel):
    """Strict non-streaming OpenAI Chat Completions request subset."""

    model_config = ConfigDict(extra="forbid")

    model: str = Field(min_length=1)
    messages: list[ChatMessage] = Field(min_length=1)
    tools: list[ChatTool] | None = None
    tool_choice: Literal["none", "auto", "required"] | NamedToolChoice | None = None
    stream: bool = False
    stream_options: StreamOptions | None = None
    max_completion_tokens: int | None = Field(default=None, gt=0)
    max_tokens: int | None = Field(default=None, gt=0)
    temperature: float | None = Field(default=None, ge=0, le=2)
    stop: str | list[str] | None = None

    @model_validator(mode="before")
    @classmethod
    def reject_unsupported_fields(cls, value: Any) -> Any:
        if isinstance(value, Mapping) and any(key in value for key in ("presence_penalty", "frequency_penalty", "logit_bias")):
            raise ValueError("unsupported request field")
        return value

    @model_validator(mode="after")
    def validate_non_stream_subset(self) -> "ChatCompletionsRequest":
        if self.stream:
            raise ValueError("streaming is not supported by this endpoint yet")
        if self.stream_options is not None:
            raise ValueError("stream_options require streaming support")
        if self.max_completion_tokens is not None and self.max_tokens is not None:
            raise ValueError("max_completion_tokens and max_tokens cannot both be set")
        stops = [self.stop] if isinstance(self.stop, str) else self.stop
        if stops is not None and (not 1 <= len(stops) <= 4 or any(not item for item in stops)):
            raise ValueError("stop must contain between one and four non-empty strings")
        return self


def _openai_error(error: GatewayError) -> JSONResponse:
    if error.error_type == BUDGET_EXCEEDED:
        error_type = BUDGET_EXCEEDED
        status_code = 429
    elif error.error_type == AUTHENTICATION_ERROR:
        error_type = AUTHENTICATION_ERROR
        status_code = 401
    elif error.status_code >= 500:
        error_type = "api_error"
        status_code = error.status_code
    else:
        error_type = INVALID_REQUEST_ERROR
        status_code = 400
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "message": error.message,
                "type": error_type,
                "param": None,
                "code": error_type,
            }
        },
    )


def _gateway_request_from_chat_completions(
    request_id: str,
    body: ChatCompletionsRequest,
    ledger_context: LedgerContext,
    *,
    forwarded_headers: Mapping[str, str],
) -> GatewayRequest:
    messages = [message.model_dump(exclude_none=True) for message in body.messages]
    tool_choice = body.tool_choice.model_dump(exclude_none=True) if isinstance(body.tool_choice, BaseModel) else body.tool_choice
    stops = [body.stop] if isinstance(body.stop, str) else body.stop
    return GatewayRequest(
        request_id=request_id,
        client_model_alias=body.model,
        transcript=build_transcript_from_openai_messages(messages, request_id=request_id),
        max_tokens=body.max_completion_tokens if body.max_completion_tokens is not None else body.max_tokens,
        stream=False,
        temperature=body.temperature,
        stop_sequences=stops,
        forwarded_headers=forwarded_headers,
        session_id=ledger_context.gateway_session_id,
        client_tool_definitions=[tool.model_dump(exclude_none=True) for tool in body.tools or []],
        tool_choice=tool_choice,
    )


def _finish_reason(stop_reason: str | None, request_id: str) -> str:
    mappings = {
        None: "stop",
        "end_turn": "stop",
        "stop": "stop",
        "max_tokens": "length",
        "length": "length",
        "tool_use": "tool_calls",
        "tool_calls": "tool_calls",
        "content_filter": "content_filter",
    }
    try:
        return mappings[stop_reason]
    except KeyError as exc:
        raise GatewayError(
            error_type=PROVIDER_CONTRACT_ERROR,
            message="Provider response did not match the expected contract.",
            status_code=502,
            request_id=request_id,
        ) from exc


def _tool_call(block: AdapterContentBlock, request_id: str) -> dict[str, Any]:
    call_id = block.id or block.tool_use_id
    name = block.data.get("name")
    arguments = block.data.get("input")
    if not isinstance(call_id, str) or not call_id or not isinstance(name, str) or not name:
        raise GatewayError(
            error_type=PROVIDER_CONTRACT_ERROR,
            message="Provider response did not match the expected contract.",
            status_code=502,
            request_id=request_id,
        )
    return {
        "id": call_id,
        "type": "function",
        "function": {
            "name": name,
            "arguments": arguments if isinstance(arguments, str) else json.dumps(arguments or {}, separators=(",", ":")),
        },
    }


def _usage(usage: AdapterUsage) -> dict[str, int]:
    prompt_tokens = usage.input_tokens or 0
    completion_tokens = usage.output_tokens or 0
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": usage.total_tokens if usage.total_tokens is not None else prompt_tokens + completion_tokens,
    }


def _render_chat_completion_response(response: GatewayResponse, model: str, request_id: str) -> dict[str, Any]:
    if response.role != "assistant":
        raise GatewayError(
            error_type=PROVIDER_CONTRACT_ERROR,
            message="Provider response did not match the expected contract.",
            status_code=502,
            request_id=request_id,
        )
    text = "".join(block.text or "" for block in response.content_blocks if block.type == "text")
    tool_calls = [_tool_call(block, request_id) for block in response.content_blocks if block.type == "tool_use"]
    if not text and not tool_calls:
        raise GatewayError(
            error_type=PROVIDER_CONTRACT_ERROR,
            message="Provider response did not match the expected contract.",
            status_code=502,
            request_id=request_id,
        )
    message: dict[str, Any] = {"role": "assistant", "content": text if text else None}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {
        "id": response.message_id or f"chatcmpl_{uuid4().hex}",
        "object": "chat.completion",
        "created": 0,
        "model": model,
        "choices": [{"index": 0, "message": message, "finish_reason": _finish_reason(response.stop_reason, request_id)}],
        "usage": _usage(response.usage),
    }


async def create_chat_completion(
    raw_body: dict[str, Any],
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> JSONResponse:
    """Handle strict, non-streaming OpenAI Chat Completions requests."""

    request_id = request.headers.get("x-request-id") or str(uuid4())
    request.state.request_id = request_id
    try:
        _require_gateway_auth(request.app.state.settings, authorization, request_id)
        validation_body = dict(raw_body)
        for key in ("metadata", "user_id", "user"):
            validation_body.pop(key, None)
        try:
            body = ChatCompletionsRequest.model_validate(validation_body)
        except ValidationError as exc:
            raise GatewayError(
                error_type=INVALID_REQUEST_ERROR,
                message="Request did not match the expected schema.",
                status_code=400,
                request_id=request_id,
            ) from exc
        ledger_context = await _ledger_context(raw_body, request)
        response = await complete(
            _gateway_request_from_chat_completions(
                request_id,
                body,
                ledger_context,
                forwarded_headers=forwarded_headers_from_allowlist(
                    request.headers,
                    request.app.state.settings.ingress.auth_header_allowlist,
                ),
            ),
            request.app.state.settings,
            request.app.state.adapters,
            adapter_registry=getattr(request.app.state, "adapter_registry", None),
            ledger=request.app.state.ledger,
        )
        return JSONResponse(_render_chat_completion_response(response, body.model, request_id))
    except GatewayError as exc:
        return _openai_error(exc)
