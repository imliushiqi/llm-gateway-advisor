"""Provider adapter protocol and normalized boundary types."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class AdapterUsage:
    """Normalized token and cost metadata from provider responses."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    raw_provider_usage: Mapping[str, Any] | None = None
    cost_metadata: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class AdapterContentBlock:
    """Ordered provider-agnostic content block."""

    type: str
    text: str | None = None
    id: str | None = None
    tool_use_id: str | None = None
    data: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AdapterMessageRequest:
    """Normalized message request passed only after config route resolution."""

    request_id: str
    client_model_alias: str
    provider_model: str
    messages: Sequence[Mapping[str, Any]]
    system: str | Sequence[Mapping[str, Any]] | None = None
    max_tokens: int | None = None
    stream: bool = False
    temperature: float | None = None
    stop_sequences: Sequence[str] | None = None
    forwarded_headers: Mapping[str, str] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AdapterMessageResponse:
    """Normalized non-streaming provider response."""

    message_id: str
    role: str
    content_blocks: Sequence[AdapterContentBlock]
    stop_reason: str | None
    stop_sequence: str | None
    usage: AdapterUsage
    raw_response_ref: str | None = None


@dataclass(frozen=True, slots=True)
class AdapterCapabilities:
    """Stable provider capability metadata exposed above the adapter boundary."""

    supports_non_streaming_messages: bool
    supports_streaming_messages: bool
    supports_tool_use_blocks: bool
    supports_usage_metadata: bool
    supports_error_normalization: bool
    provider_family: str
    supports_streaming_tool_use: bool = True
    supports_streaming_usage: bool = True


@dataclass(frozen=True, slots=True)
class AdapterStreamEvent:
    """Normalized streaming seam for later Phase 2 orchestration."""

    event_type: str
    message_id: str | None = None
    block_index: int | None = None
    block_type: str | None = None
    delta: Mapping[str, Any] | None = None
    tool_use_id: str | None = None
    stop_reason: str | None = None
    usage: AdapterUsage | None = None
    raw_event_ref: str | None = None


class AdapterError(Exception):
    """Client-safe normalized provider error."""

    def __init__(
        self,
        kind: str,
        status_code: int,
        retryable: bool,
        message: str,
        provider_code: str | None = None,
        raw_error_ref: str | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.status_code = status_code
        self.retryable = retryable
        self.message = message
        self.provider_code = provider_code
        self.raw_error_ref = raw_error_ref


@runtime_checkable
class ProviderAdapter(Protocol):
    """Async provider adapter boundary with no concrete provider SDK coupling."""

    async def capabilities(self) -> AdapterCapabilities:
        """Return stable provider capability metadata."""

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        """Execute a normalized non-streaming message request."""

    def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
        """Yield normalized stream events for future streaming orchestration."""

    def extract_usage(self, raw: object) -> AdapterUsage:
        """Extract normalized usage metadata from provider-specific data."""

    def normalize_error(self, error: Exception | object) -> AdapterError:
        """Convert provider-specific errors to sanitized gateway errors."""
