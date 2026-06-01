"""FastAPI app factory placeholder for tests that import the application seam."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI

from llm_gateway_advisor.config.settings import Settings
from llm_gateway_advisor.ingress.errors import register_error_handlers


def create_app(settings: Settings | None = None, adapters: Mapping[str, Any] | None = None) -> FastAPI:
    """Create the gateway ASGI app; route wiring is owned by the ingress plan."""

    del settings, adapters
    app = FastAPI()
    register_error_handlers(app)
    return app
