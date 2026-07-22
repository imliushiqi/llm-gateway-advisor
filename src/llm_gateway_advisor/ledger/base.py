"""Storage-port contracts and safe ledger data transfer objects."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from llm_gateway_advisor.observability.logging import redact_value
from llm_gateway_advisor.usage.budget import BudgetReservation, BudgetSettlement, BudgetSettlementResult


@dataclass(frozen=True, slots=True)
class LedgerContext:
    """Resolved request ledger context without provider-facing session state."""

    entry: Any | None = None
    stateless_path: bool = True

    @property
    def gateway_session_id(self) -> str | None:
        entry = self.entry
        return None if entry is None else entry.gateway_session_id

    def provider_headers(self) -> dict[str, str]:
        return {}

    def model_transcript_metadata(self) -> dict[str, str]:
        return {}


@dataclass(frozen=True, slots=True)
class FinalizedTurn:
    """Safe finalized record accepted by storage backends."""

    transcript_summary: Mapping[str, Any]
    usage_summary: Mapping[str, Any]
    advisor_correlations: Sequence[Mapping[str, Any]] = ()
    provider_metadata: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_values(
        cls,
        transcript: Mapping[str, Any],
        usage_summary: Mapping[str, Any],
        advisor_correlations: Sequence[Mapping[str, Any]] | None = None,
        provider_metadata: Mapping[str, Any] | None = None,
    ) -> FinalizedTurn:
        return cls(
            transcript_summary=safe_record_value(transcript),
            usage_summary=safe_record_value(usage_summary),
            advisor_correlations=tuple(
                safe_record_value(item) for item in (advisor_correlations or ())
            ),
            provider_metadata=safe_provider_metadata(provider_metadata or {}),
        )


@dataclass(frozen=True, slots=True)
class SessionListItem:
    """Redacted session projection suitable for operator inspection."""

    gateway_session_id: str
    session_id_source: str
    usage_summary: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SessionUsageSummary:
    """Redacted usage projection for one session."""

    gateway_session_id: str
    usage_summary: Mapping[str, Any]


@runtime_checkable
class SessionStore(Protocol):
    """Async storage boundary for gateway-owned session state."""

    async def open(self) -> None: ...

    async def close(self) -> None: ...

    async def context_for_request(
        self,
        metadata_identity: Mapping[str, Any] | None,
        inbound_headers: Mapping[str, Any] | None = None,
    ) -> LedgerContext: ...

    async def context_for(self, gateway_session_id: str | None) -> LedgerContext: ...

    async def append_finalized(
        self,
        session_id: str | None,
        transcript: Mapping[str, Any],
        usage_summary: Mapping[str, Any],
        advisor_correlations: Sequence[Mapping[str, Any]] | None = None,
        provider_metadata: Mapping[str, Any] | None = None,
    ) -> None: ...

    async def list_sessions(self) -> Sequence[SessionListItem]: ...

    async def session_usage_summary(
        self, gateway_session_id: str | None
    ) -> SessionUsageSummary | None: ...

    async def reserve_budget(
        self, reservation: BudgetReservation, *, max_session_tokens: int
    ) -> BudgetReservation: ...

    async def settle_budget(
        self, settlement: BudgetSettlement
    ) -> BudgetSettlementResult | None: ...


def safe_record_value(value: Mapping[str, Any]) -> dict[str, Any]:
    """Redact nested values and omit raw payload-bearing fields."""

    return {
        str(key): redact_value(item)
        for key, item in value.items()
        if str(key).lower()
        not in {"authorization", "api_key", "secret", "content", "messages", "provider_payload"}
    }


def safe_provider_metadata(metadata: Mapping[str, Any]) -> dict[str, Any]:
    """Keep only provider identity and role data safe for a durable record."""

    safe: dict[str, Any] = {}
    provider = metadata.get("provider")
    if isinstance(provider, str) and provider:
        safe["provider"] = provider
    model = metadata.get("model")
    if isinstance(model, str) and model:
        safe["model"] = model
    roles = provider_roles_from_metadata(metadata)
    if roles:
        safe["provider_roles"] = [dict(role) for role in roles]
    return safe


def provider_roles_from_metadata(metadata: Mapping[str, Any]) -> tuple[Mapping[str, Any], ...]:
    roles = metadata.get("provider_roles")
    if not isinstance(roles, Sequence) or isinstance(roles, (str, bytes)):
        return ()
    return tuple(dict(role) for role in roles if isinstance(role, Mapping))
