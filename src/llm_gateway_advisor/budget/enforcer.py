from __future__ import annotations

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.budget.store import BudgetObservation, BudgetStore
from llm_gateway_advisor.budget.types import (
    BudgetCallIdentity,
    BudgetReservation,
    BudgetSettlementResult,
)
from llm_gateway_advisor.config.settings import BudgetConfig


class BudgetEnforcer:
    """Own session-budget admission, settlement, and stream observations."""

    def __init__(self, config: BudgetConfig, store: BudgetStore) -> None:
        self._config = config
        self._store = store
        self._observed_tokens: dict[BudgetCallIdentity, int] = {}

    async def open(self) -> None:
        await self._store.open()

    async def close(self) -> None:
        await self._store.close()

    async def reserve(
        self,
        *,
        session_id: str,
        request_id: str,
        call_id: str,
        max_tokens: int | None,
    ) -> BudgetReservation | None:
        if not self._config.enforcement_enabled:
            return None
        identity = BudgetCallIdentity(session_id, request_id, call_id)
        return await self._store.admit(
            identity,
            max_tokens or 0,
            self._config.max_session_tokens or 0,
        )

    async def settle(
        self,
        reservation: BudgetReservation,
        observed_usage: AdapterUsage | None = None,
    ) -> BudgetSettlementResult | None:
        if not self._config.enforcement_enabled:
            return None
        observed_tokens = _usage_tokens(observed_usage)
        return await self._store.settle(
            reservation.identity,
            reservation.reserved_tokens if observed_tokens is None else observed_tokens,
            observed_tokens is not None,
        )

    async def observe_stream(
        self,
        reservation: BudgetReservation,
        observed_usage: AdapterUsage | None,
    ) -> BudgetObservation:
        identity = reservation.identity
        tokens = _usage_tokens(observed_usage)
        previous = self._observed_tokens.get(identity)
        if tokens is not None and (previous is None or tokens > previous):
            self._observed_tokens[identity] = tokens
        greatest = self._observed_tokens.get(identity)
        return BudgetObservation(
            identity=identity,
            greatest_observed_tokens=greatest,
            exceeded=(
                greatest is not None
                and self._config.max_session_tokens is not None
                and greatest > self._config.max_session_tokens
            ),
        )

    async def settle_stream(
        self, reservation: BudgetReservation
    ) -> BudgetSettlementResult | None:
        greatest = self._observed_tokens.get(reservation.identity)
        usage = AdapterUsage(total_tokens=greatest) if greatest is not None else None
        return await self.settle(reservation, usage)


def _usage_tokens(usage: AdapterUsage | None) -> int | None:
    if usage is None:
        return None
    if usage.total_tokens is not None:
        return usage.total_tokens
    if usage.input_tokens is None or usage.output_tokens is None:
        return None
    return usage.input_tokens + usage.output_tokens
