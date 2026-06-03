"""Typed LangGraph runtime state for Phase 3 orchestration."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.transcript.models import CanonicalTranscript


@dataclass(frozen=True, slots=True)
class GatewayRuntimeContext:
    """Gateway-owned runtime metadata kept outside provider transcript payloads."""

    request_id: str
    gateway_session_id: str | None = None
    outbound_headers: dict[str, str] = field(default_factory=dict)
    provider_metadata: dict[str, Any] = field(default_factory=dict)
    advisor_metadata: dict[str, Any] = field(default_factory=dict)
    stateless_path: bool = False


@dataclass(frozen=True, slots=True)
class UsageEntry:
    """Role-scoped usage entry captured during orchestration."""

    role: str
    provider: str
    model: str
    usage: AdapterUsage


@dataclass(frozen=True, slots=True)
class GatewayState:
    """Minimal Phase 3 LangGraph state contract."""

    messages: list[dict[str, Any]] = field(default_factory=list)
    canonical_transcript: CanonicalTranscript | None = None
    request_messages: list[dict[str, Any]] = field(default_factory=list)
    adapter_alias: str = ""
    capability_errors: list[str] = field(default_factory=list)
    validation_errors: list[str] = field(default_factory=list)
    usage_entries: list[UsageEntry | dict[str, Any]] = field(default_factory=list)
    usage_summary: dict[str, Any] = field(default_factory=dict)
    advisor_required: bool = False
    runtime: GatewayRuntimeContext = field(default_factory=lambda: GatewayRuntimeContext(request_id=""))
