"""Protocol-neutral contracts for the shared gateway workflow."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from llm_gateway_advisor.adapters.base import AdapterContentBlock, AdapterUsage
from llm_gateway_advisor.transcript.models import CanonicalTranscript


@dataclass(frozen=True, slots=True)
class GatewayRequest:
    """Validated gateway input without ingress wire-protocol types."""

    request_id: str
    client_model_alias: str
    transcript: CanonicalTranscript
    system: str | Sequence[Mapping[str, Any]] | None = None
    max_tokens: int | None = None
    stream: bool = False
    temperature: float | None = None
    stop_sequences: Sequence[str] | None = None
    forwarded_headers: Mapping[str, str] = field(default_factory=dict)
    session_id: str | None = None


@dataclass(frozen=True, slots=True)
class GatewayResponse:
    """Normalized non-streaming gateway output before protocol rendering."""

    message_id: str
    role: str
    content_blocks: Sequence[AdapterContentBlock]
    stop_reason: str | None
    stop_sequence: str | None
    usage: AdapterUsage
    raw_response_ref: str | None = None


@dataclass(frozen=True, slots=True)
class GatewayStreamEvent:
    """Normalized streaming gateway output before protocol rendering."""

    kind: str
    message_id: str | None = None
    block_index: int | None = None
    block_type: str | None = None
    delta: Mapping[str, Any] | None = None
    tool_use_id: str | None = None
    stop_reason: str | None = None
    usage: AdapterUsage | None = None
    raw_event_ref: str | None = None
