"""Sanitized gateway error envelope and FastAPI handlers."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from llm_gateway_advisor.adapters.base import AdapterError
from llm_gateway_advisor.observability.logging import redact_value

INVALID_REQUEST_ERROR = "invalid_request_error"
AUTHENTICATION_ERROR = "authentication_error"
UNSUPPORTED_FEATURE = "unsupported_feature"
ROUTE_NOT_FOUND = "route_not_found"
PROVIDER_UNAVAILABLE = "provider_unavailable"
PROVIDER_CONTRACT_ERROR = "provider_contract_error"
INVALID_TRANSCRIPT_ERROR = "invalid_transcript"
INTERNAL_ERROR = "internal_error"
BUDGET_EXCEEDED = "budget_exceeded"


class ErrorProvider(BaseModel):
    """Safe provider diagnostics for client-visible errors."""

    name: str | None = None
    retryable: bool | None = None
    raw_code: str | None = None


class ErrorDetail(BaseModel):
    """Client-safe nested error detail."""

    type: str
    message: str
    provider: ErrorProvider | None = None


class ErrorResponse(BaseModel):
    """Gateway-owned error response envelope."""

    type: str = "error"
    error: ErrorDetail
    request_id: str | None = None


def _safe_provider_code(value: str | None) -> str | None:
    if value is None:
        return None
    redacted = redact_value(value)
    return redacted if isinstance(redacted, str) else None


class GatewayError(Exception):
    """Client-safe gateway exception."""

    def __init__(
        self,
        error_type: str,
        message: str,
        status_code: int = 400,
        request_id: str | None = None,
        provider_name: str | None = None,
        provider_code: str | None = None,
        retryable: bool | None = None,
        raw_error_ref: str | None = None,
    ) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.message = message
        self.status_code = status_code
        self.request_id = request_id
        self.provider_name = provider_name
        self.provider_code = provider_code
        self.retryable = retryable
        self.raw_error_ref = raw_error_ref

    @classmethod
    def from_adapter_error(
        cls,
        error: AdapterError,
        *,
        request_id: str | None = None,
        provider_name: str | None = None,
    ) -> "GatewayError":
        """Convert a normalized adapter error without leaking provider text."""

        if error.kind == PROVIDER_UNAVAILABLE:
            message = "Provider is temporarily unavailable."
        elif error.kind == PROVIDER_CONTRACT_ERROR:
            message = "Provider response did not match the expected contract."
        else:
            message = "Provider request failed."
        return cls(
            error_type=error.kind,
            message=message,
            status_code=error.status_code,
            request_id=request_id,
            provider_name=provider_name,
            provider_code=error.provider_code,
            retryable=error.retryable,
            raw_error_ref=error.raw_error_ref,
        )

    def to_response(self) -> ErrorResponse:
        """Serialize the sanitized client error envelope."""

        provider = None
        if self.provider_name or self.provider_code or self.retryable is not None:
            provider = ErrorProvider(
                name=self.provider_name,
                retryable=self.retryable,
                raw_code=_safe_provider_code(self.provider_code),
            )
        return ErrorResponse(
            error=ErrorDetail(type=self.error_type, message=self.message, provider=provider),
            request_id=self.request_id,
        )


def _request_id(request: Request | None) -> str:
    if request is None:
        return str(uuid4())
    value = getattr(request.state, "request_id", None)
    if isinstance(value, str) and value:
        return value
    value = request.headers.get("x-request-id")
    return value or str(uuid4())


def _json_error(error: GatewayError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        content=error.to_response().model_dump(exclude_none=True),
    )


def register_error_handlers(app: Any) -> None:
    """Register sanitized FastAPI exception handlers."""

    @app.exception_handler(GatewayError)
    async def gateway_error_handler(request: Request, exc: GatewayError) -> JSONResponse:
        if exc.request_id is None:
            exc.request_id = _request_id(request)
        return _json_error(exc)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        del exc
        return _json_error(
            GatewayError(
                error_type=INVALID_REQUEST_ERROR,
                message="Request did not match the expected schema.",
                status_code=400,
                request_id=_request_id(request),
            )
        )

    @app.exception_handler(Exception)
    async def uncaught_error_handler(request: Request, exc: Exception) -> JSONResponse:
        del exc
        return _json_error(
            GatewayError(
                error_type=INTERNAL_ERROR,
                message="Internal gateway error.",
                status_code=500,
                request_id=_request_id(request),
            )
        )
