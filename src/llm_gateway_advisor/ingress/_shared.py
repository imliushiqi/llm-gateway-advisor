"""Protocol-neutral ingress request helpers shared by both wire protocols.

These helpers are not specific to the Anthropic Messages or OpenAI Chat
Completions shape — they resolve cross-cutting request context (gateway auth,
ledger identity, forwarded headers) that every ingress route needs.
"""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.datastructures import Headers

from llm_gateway_advisor.ingress.errors import AUTHENTICATION_ERROR, GatewayError
from llm_gateway_advisor.ledger.base import LedgerContext
from llm_gateway_advisor.ledger.session import metadata_identity_from_body


def require_gateway_auth(settings: Any, authorization: str | None, request_id: str) -> None:
    """Raise an authentication error unless the bearer token matches settings."""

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


async def ledger_context_for_request(raw_body: dict[str, Any], request: Request) -> LedgerContext:
    """Resolve the gateway session ledger context for an inbound request."""

    ledger = request.app.state.ledger
    settings = request.app.state.settings
    identity = metadata_identity_from_body(
        raw_body,
        settings.ledger.metadata_identity_fields,
        settings.ledger.user_identity_fields,
    )
    return await ledger.context_for_request(identity, inbound_headers=request.headers)
