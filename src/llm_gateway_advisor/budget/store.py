from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from llm_gateway_advisor.budget.types import (
    BudgetCallIdentity,
    BudgetReservation,
    BudgetSettlementResult,
)


@dataclass(frozen=True, slots=True)
class BudgetObservation:
    """Greatest cumulative streaming usage observation for a provider call."""

    identity: BudgetCallIdentity
    greatest_observed_tokens: int | None
    exceeded: bool


class BudgetStore(Protocol):
    """Internal persistence boundary for session-budget enforcement."""

    async def open(self) -> None: ...

    async def close(self) -> None: ...

    async def admit(
        self,
        identity: BudgetCallIdentity,
        reserved_tokens: int,
        max_session_tokens: int,
    ) -> BudgetReservation: ...

    async def settle(
        self,
        identity: BudgetCallIdentity,
        charged_tokens: int,
        usage_known: bool,
    ) -> BudgetSettlementResult | None: ...
