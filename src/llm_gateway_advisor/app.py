"""FastAPI app factory for the Phase 1 gateway skeleton."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import asynccontextmanager

from fastapi import FastAPI

from llm_gateway_advisor.adapters.base import ProviderAdapter
from llm_gateway_advisor.adapters.registry import AdapterRegistry, build_adapter_registry, registry_from_adapters
from llm_gateway_advisor.budget import BudgetEnforcer, MemoryBudgetStore, SQLiteBudgetStore
from llm_gateway_advisor.config.settings import Settings, load_settings
from llm_gateway_advisor.ingress.chat_completions import create_chat_completion
from llm_gateway_advisor.ingress.errors import register_error_handlers
from llm_gateway_advisor.ingress.messages import create_message
from llm_gateway_advisor.ledger.base import SessionStore
from llm_gateway_advisor.ledger.memory import MemorySessionStore
from llm_gateway_advisor.ledger.sqlite import SQLiteSessionStore


def create_app(
    settings: Settings | None = None,
    adapters: Mapping[str, ProviderAdapter] | None = None,
    ledger: SessionStore | None = None,
    adapter_registry: AdapterRegistry | None = None,
    budget_enforcer: BudgetEnforcer | None = None,
) -> FastAPI:
    """Create the gateway ASGI app with an application-owned session store."""

    app_settings = settings or load_settings()
    session_store = ledger or _session_store_from_settings(app_settings)
    app_budget_enforcer = budget_enforcer or BudgetEnforcer(
        app_settings.budget,
        MemoryBudgetStore() if ledger is not None else _budget_store_from_settings(app_settings),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await app.state.ledger.open()
        await app.state.budget_enforcer.open()
        try:
            yield
        finally:
            await app.state.budget_enforcer.close()
            await app.state.ledger.close()

    app = FastAPI(title="Anthropic Messages-compatible Gateway", lifespan=lifespan)
    app.state.settings = app_settings
    app.state.adapters = dict(adapters or {})
    app.state.adapter_registry = adapter_registry or (
        registry_from_adapters(app.state.adapters) if adapters is not None else build_adapter_registry(app_settings)
    )
    app.state.ledger = session_store
    app.state.budget_enforcer = app_budget_enforcer
    register_error_handlers(app)
    app.add_api_route(
        app_settings.ingress.path,
        create_message,
        methods=["POST"],
        response_model=None,
    )
    app.add_api_route(
        "/v1/chat/completions",
        create_chat_completion,
        methods=["POST"],
        response_model=None,
    )
    return app


def _session_store_from_settings(settings: Settings) -> SessionStore:
    if settings.ledger.backend == "memory":
        return MemorySessionStore(max_entries=settings.ledger.max_entries)
    return SQLiteSessionStore(settings.ledger.database_path)


def _budget_store_from_settings(settings: Settings) -> MemoryBudgetStore | SQLiteBudgetStore:
    if settings.ledger.backend == "memory":
        return MemoryBudgetStore()
    return SQLiteBudgetStore(settings.ledger.database_path)
