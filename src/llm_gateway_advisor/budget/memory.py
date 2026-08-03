from __future__ import annotations

import asyncio

from llm_gateway_advisor.budget.types import (
    BudgetCallIdentity,
    BudgetReservation,
    BudgetSettlementResult,
)


class MemoryBudgetStore:
    """Process-local budget persistence with atomic per-session admission."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._reservations: dict[BudgetCallIdentity, BudgetReservation] = {}
        self._settlements: dict[BudgetCallIdentity, BudgetSettlementResult] = {}

    async def open(self) -> None:
        return None

    async def close(self) -> None:
        return None

    async def admit(
        self,
        identity: BudgetCallIdentity,
        reserved_tokens: int,
        max_session_tokens: int,
    ) -> BudgetReservation:
        async with self._lock:
            existing = self._reservations.get(identity)
            if existing is not None:
                return existing

            unavailable = sum(
                active.reserved_tokens
                for active_identity, active in self._reservations.items()
                if active_identity.session_id == identity.session_id
                and active_identity not in self._settlements
            ) + sum(
                result.charged_tokens
                for settlement_identity, result in self._settlements.items()
                if settlement_identity.session_id == identity.session_id
            )
            accepted = unavailable + reserved_tokens <= max_session_tokens
            result = BudgetReservation(
                identity=identity,
                accepted=accepted,
                chargeable=True,
                reserved_tokens=reserved_tokens,
            )
            if accepted:
                self._reservations[identity] = result
            return result

    async def settle(
        self,
        identity: BudgetCallIdentity,
        charged_tokens: int,
        usage_known: bool,
    ) -> BudgetSettlementResult | None:
        async with self._lock:
            existing = self._settlements.get(identity)
            if existing is not None:
                return existing
            if identity not in self._reservations:
                return None
            result = BudgetSettlementResult(identity, charged_tokens, usage_known)
            self._settlements[identity] = result
            return result
