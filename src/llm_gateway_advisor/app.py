"""FastAPI app factory for the Phase 1 gateway skeleton."""

from __future__ import annotations

from collections.abc import Mapping

from fastapi import FastAPI

from llm_gateway_advisor.adapters.base import ProviderAdapter
from llm_gateway_advisor.config.settings import Settings, load_settings
from llm_gateway_advisor.ingress.errors import register_error_handlers
from llm_gateway_advisor.ingress.messages import router


def create_app(
    settings: Settings | None = None,
    adapters: Mapping[str, ProviderAdapter] | None = None,
) -> FastAPI:
    """Create the gateway ASGI app with injected settings and adapters."""

    app = FastAPI(title="Anthropic Messages-compatible Gateway")
    app.state.settings = settings or load_settings()
    app.state.adapters = dict(adapters or {})
    register_error_handlers(app)
    app.include_router(router)
    return app
