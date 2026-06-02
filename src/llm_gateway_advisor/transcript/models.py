"""Canonical transcript runtime model."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class CorrelationId:
    """Correlation identifier with explicit provenance."""

    value: str
    source: str


@dataclass(frozen=True, slots=True)
class CanonicalUsage:
    """Usage metadata preserved in canonical transcript state."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    raw_provider_usage: Mapping[str, Any] | None = None
    cost_metadata: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class CanonicalContentBlock:
    """Ordered provider-agnostic content block."""

    type: str
    text: str | None = None
    id: str | None = None
    tool_use_id: str | None = None
    data: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CanonicalMessage:
    """Canonical message preserving client/provider message metadata."""

    role: str
    content: Sequence[CanonicalContentBlock]
    id: str | None = None
    stop_reason: str | None = None
    usage: CanonicalUsage = field(default_factory=CanonicalUsage)
    provider_metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CanonicalTranscript:
    """Runtime-only canonical transcript for a gateway request/session."""

    messages: Sequence[CanonicalMessage]
    usage: CanonicalUsage = field(default_factory=CanonicalUsage)
    provider_metadata: Mapping[str, Any] = field(default_factory=dict)
    correlation_ids: Mapping[str, CorrelationId] = field(default_factory=dict)
