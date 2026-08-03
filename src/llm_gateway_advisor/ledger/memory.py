"""Async in-memory SessionStore retaining v1 ledger semantics."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from llm_gateway_advisor.ledger.base import (
    FinalizedTurn,
    LedgerContext,
    SessionListItem,
    SessionUsageSummary,
    provider_roles_from_metadata,
)
from llm_gateway_advisor.usage.budget import BudgetReservation, BudgetSettlement, BudgetSettlementResult


@dataclass(slots=True)
class LedgerEntry:
    """Minimum safe process-local state for one gateway-owned session."""

    lookup_key: str
    gateway_session_id: str
    session_id_source: str = "gateway_generated"
    transcript_summary: Mapping[str, Any] | None = None
    usage_summary: Mapping[str, Any] | None = None
    advisor_correlations: Sequence[Mapping[str, Any]] = field(default_factory=tuple)
    provider_roles: Sequence[Mapping[str, Any]] = field(default_factory=tuple)
    provider_metadata: Mapping[str, Any] = field(default_factory=dict)

    def record_turn(
        self,
        transcript_summary: Mapping[str, Any],
        usage_summary: Mapping[str, Any],
        provider_roles: Sequence[Mapping[str, Any]] | None = None,
        *,
        advisor_correlations: Sequence[Mapping[str, Any]] | None = None,
        provider_metadata: Mapping[str, Any] | None = None,
        raw_headers: Mapping[str, Any] | None = None,
        raw_provider_payload: Mapping[str, Any] | None = None,
    ) -> None:
        """Record one safe finalized turn while discarding raw inputs."""

        del raw_headers, raw_provider_payload
        safe_turn = FinalizedTurn.from_values(
            transcript_summary,
            usage_summary,
            advisor_correlations,
            provider_metadata,
        )
        self.transcript_summary = dict(safe_turn.transcript_summary)
        self.usage_summary = dict(safe_turn.usage_summary)
        self.provider_roles = [dict(role) for role in (provider_roles or ())]
        self.advisor_correlations = [dict(item) for item in safe_turn.advisor_correlations]
        self.provider_metadata = dict(safe_turn.provider_metadata)


class MemorySessionStore:
    """Async in-memory implementation with v1 body-identity and FIFO semantics."""

    def __init__(self, max_entries: int = 1024) -> None:
        if max_entries <= 0:
            raise ValueError("max_entries must be greater than zero")
        self.max_entries = max_entries
        self.entries: dict[str, LedgerEntry] = {}
        self._entries_by_session_id: dict[str, LedgerEntry] = {}
        self._budget_reservations: dict[tuple[str, str, str], BudgetReservation] = {}
        self._budget_settlements: dict[tuple[str, str, str], BudgetSettlementResult] = {}

    async def open(self) -> None:
        return None

    async def close(self) -> None:
        return None

    def resolve_or_create(self, metadata_identity: Mapping[str, Any] | None) -> LedgerEntry:
        lookup_key = self.lookup_key(metadata_identity)
        if lookup_key is None:
            raise ValueError("metadata identity is required to create a ledger entry")
        entry = self.entries.get(lookup_key)
        if entry is not None:
            return entry
        self._evict_oldest_if_needed()
        entry = LedgerEntry(lookup_key=lookup_key, gateway_session_id=f"gw_{uuid4().hex}")
        self.entries[lookup_key] = entry
        self._entries_by_session_id[entry.gateway_session_id] = entry
        return entry

    async def context_for_request(
        self,
        metadata_identity: Mapping[str, Any] | None,
        inbound_headers: Mapping[str, Any] | None = None,
    ) -> LedgerContext:
        del inbound_headers
        if self.lookup_key(metadata_identity) is None:
            return LedgerContext()
        return LedgerContext(entry=self.resolve_or_create(metadata_identity), stateless_path=False)

    async def context_for(self, gateway_session_id: str | None) -> LedgerContext:
        if gateway_session_id is None:
            return LedgerContext()
        entry = self._entries_by_session_id.get(gateway_session_id)
        if entry is None:
            return LedgerContext()
        return LedgerContext(entry=entry, stateless_path=False)

    async def append_finalized(
        self,
        session_id: str | None,
        transcript: Mapping[str, Any],
        usage_summary: Mapping[str, Any],
        advisor_correlations: Sequence[Mapping[str, Any]] | None = None,
        provider_metadata: Mapping[str, Any] | None = None,
    ) -> None:
        context = await self.context_for(session_id)
        if context.entry is None:
            return
        context.entry.record_turn(
            transcript,
            usage_summary,
            provider_roles_from_metadata(provider_metadata or {}),
            advisor_correlations=advisor_correlations,
            provider_metadata=provider_metadata,
        )

    async def list_sessions(self) -> tuple[SessionListItem, ...]:
        return tuple(
            SessionListItem(
                gateway_session_id=entry.gateway_session_id,
                session_id_source=entry.session_id_source,
                usage_summary=dict(entry.usage_summary or {}),
            )
            for entry in self.entries.values()
        )

    async def session_usage_summary(
        self, gateway_session_id: str | None
    ) -> SessionUsageSummary | None:
        context = await self.context_for(gateway_session_id)
        if context.entry is None:
            return None
        return SessionUsageSummary(
            gateway_session_id=context.entry.gateway_session_id,
            usage_summary=dict(context.entry.usage_summary or {}),
        )

    # Superseded by budget/; retained until Step 5 removes store budget delegation.
    async def reserve_budget(
        self, reservation: BudgetReservation, *, max_session_tokens: int
    ) -> BudgetReservation:
        key = _budget_key(reservation)
        existing = self._budget_reservations.get(key)
        if existing is not None:
            return existing

        unavailable = sum(
            active.reserved_tokens
            for active_key, active in self._budget_reservations.items()
            if active.identity.session_id == reservation.identity.session_id
            and active_key not in self._budget_settlements
        ) + sum(
            result.charged_tokens
            for key, result in self._budget_settlements.items()
            if key[0] == reservation.identity.session_id
        )
        accepted = unavailable + reservation.reserved_tokens <= max_session_tokens
        result = BudgetReservation(
            identity=reservation.identity,
            accepted=accepted,
            chargeable=reservation.chargeable,
            reserved_tokens=reservation.reserved_tokens,
        )
        if accepted:
            self._budget_reservations[key] = result
        return result

    async def settle_budget(self, settlement: BudgetSettlement) -> BudgetSettlementResult | None:
        key = _budget_key(settlement)
        existing = self._budget_settlements.get(key)
        if existing is not None:
            return existing
        reservation = self._budget_reservations.get(key)
        if reservation is None:
            return None
        observed_tokens = _usage_tokens(settlement)
        result = BudgetSettlementResult(
            identity=settlement.identity,
            charged_tokens=reservation.reserved_tokens if observed_tokens is None else observed_tokens,
            usage_known=observed_tokens is not None,
        )
        self._budget_settlements[key] = result
        return result

    @staticmethod
    def lookup_key(metadata_identity: Mapping[str, Any] | None) -> str | None:
        if not metadata_identity:
            return None
        parts = []
        for key, value in sorted(metadata_identity.items()):
            if value is None or isinstance(value, (dict, list, tuple, set)):
                continue
            text = str(value).strip()
            if text:
                parts.append(f"{key}={text}")
        return "|".join(parts) or None

    def _evict_oldest_if_needed(self) -> None:
        if len(self.entries) < self.max_entries:
            return
        oldest_lookup_key = next(iter(self.entries))
        oldest_entry = self.entries.pop(oldest_lookup_key)
        self._entries_by_session_id.pop(oldest_entry.gateway_session_id, None)


def _budget_key(reservation: BudgetReservation | BudgetSettlement) -> tuple[str, str, str]:
    identity = reservation.identity
    return identity.session_id, identity.request_id, identity.call_id


def _usage_tokens(settlement: BudgetSettlement) -> int | None:
    usage = settlement.observed_usage
    if usage is None:
        return None
    if usage.total_tokens is not None:
        return usage.total_tokens
    if usage.input_tokens is None or usage.output_tokens is None:
        return None
    return usage.input_tokens + usage.output_tokens
