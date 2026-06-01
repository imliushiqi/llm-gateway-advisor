"""FastAPI app factory for the Phase 1 gateway skeleton."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest
from llm_gateway_advisor.config.settings import Settings
from llm_gateway_advisor.ingress.errors import (
    AUTHENTICATION_ERROR,
    ROUTE_NOT_FOUND,
    UNSUPPORTED_FEATURE,
    GatewayError,
    register_error_handlers,
)
from llm_gateway_advisor.observability.logging import log_event, get_logger


def create_app(settings: Settings | None = None, adapters: Mapping[str, Any] | None = None) -> FastAPI:
    """Create the gateway ASGI app."""

    app_settings = settings or Settings()
    provider_adapters = adapters or {}
    app = FastAPI()
    register_error_handlers(app)
    logger = get_logger()

    @app.post(app_settings.ingress.path)
    async def messages(request: Request) -> dict[str, Any]:
        request_id = request.headers.get("x-request-id") or str(uuid4())
        request.state.request_id = request_id
        body = await request.json()
        log_event(
            logger,
            "request.start",
            request_id=request_id,
            route_alias=body.get("model"),
            authorization=request.headers.get("authorization"),
            request_body=body,
        )
        if app_settings.gateway_token:
            expected = f"Bearer {app_settings.gateway_token}"
            if request.headers.get("authorization") != expected:
                log_event(logger, "error", request_id=request_id, error_type=AUTHENTICATION_ERROR)
                raise GatewayError(AUTHENTICATION_ERROR, "Authentication failed.", 401, request_id)
        if body.get("stream") is True or body.get("tools"):
            log_event(logger, "error", request_id=request_id, error_type=UNSUPPORTED_FEATURE, request_body=body)
            raise GatewayError(UNSUPPORTED_FEATURE, "Requested feature is not supported in Phase 1.", 400, request_id)
        model = body.get("model")
        try:
            route = app_settings.resolve_route(model)
        except KeyError as exc:
            log_event(logger, "error", request_id=request_id, error_type=ROUTE_NOT_FOUND)
            raise GatewayError(ROUTE_NOT_FOUND, "Model route was not found.", 400, request_id) from exc
        adapter = provider_adapters[route.executor.provider]
        log_event(
            logger,
            "provider.call.start",
            request_id=request_id,
            route_alias=model,
            provider=route.executor.provider,
            provider_payload=body,
            api_key=app_settings.providers.get(route.executor.provider, {}).get("api_key"),
        )
        try:
            response = await adapter.complete(
                AdapterMessageRequest(
                    request_id=request_id,
                    client_model_alias=model,
                    provider_model=route.executor.model,
                    messages=body.get("messages", []),
                    max_tokens=body.get("max_tokens"),
                    stream=False,
                )
            )
        except AdapterError as exc:
            log_event(logger, "error", request_id=request_id, error_type=exc.kind)
            raise GatewayError.from_adapter_error(exc, request_id=request_id, provider_name=route.executor.provider) from exc
        log_event(
            logger,
            "provider.call.end",
            request_id=request_id,
            route_alias=model,
            provider=route.executor.provider,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )
        log_event(logger, "request.end", request_id=request_id, route_alias=model, status_code=200)
        return {
            "id": response.message_id,
            "type": "message",
            "role": response.role,
            "model": model,
            "content": [block.data | {"type": block.type, "text": block.text} for block in response.content_blocks],
            "stop_reason": response.stop_reason,
            "stop_sequence": response.stop_sequence,
            "usage": {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            },
        }

    return app
