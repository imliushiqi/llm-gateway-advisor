"""FastAPI app factory for the Phase 1 gateway skeleton."""

from __future__ import annotations

from collections.abc import Mapping

from fastapi import FastAPI

from llm_gateway_advisor.adapters.base import ProviderAdapter
from llm_gateway_advisor.adapters.registry import AdapterRegistry, build_adapter_registry, registry_from_adapters
from llm_gateway_advisor.config.settings import Settings, load_settings
from llm_gateway_advisor.ingress.errors import register_error_handlers
from llm_gateway_advisor.ingress.messages import create_message
from llm_gateway_advisor.ledger.session import SessionLedger
from llm_gateway_advisor.orchestration.checkpointing import create_checkpointer


def create_app(
    settings: Settings | None = None,
    adapters: Mapping[str, ProviderAdapter] | None = None,
    ledger: SessionLedger | None = None,
    adapter_registry: AdapterRegistry | None = None,
) -> FastAPI:
    """Create the gateway ASGI app with injected settings, adapters, and ledger."""

    app = FastAPI(title="Anthropic Messages-compatible Gateway")
    app_settings = settings or load_settings()
    app.state.settings = app_settings
    app.state.adapters = dict(adapters or {})
    app.state.adapter_registry = adapter_registry or (
        registry_from_adapters(app.state.adapters) if adapters is not None else build_adapter_registry(app_settings)
    )
    app.state.ledger = ledger or SessionLedger(max_entries=app.state.settings.ledger.max_entries)
    app.state.checkpointer = create_checkpointer()
    register_error_handlers(app)
    app.add_api_route(
        app_settings.ingress.path,
        create_message,
        methods=["POST"],
        response_model=None,
    )
    return app
