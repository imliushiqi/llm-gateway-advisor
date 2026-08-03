from __future__ import annotations

from dataclasses import dataclass

from llm_gateway_advisor.adapters.base import AdapterUsage


@dataclass(frozen=True, slots=True)
class BudgetCallIdentity:
    """Unique identity for one provider dispatch within a gateway request."""

    session_id: str
    request_id: str
    call_id: str


@dataclass(frozen=True, slots=True)
class BudgetReservation:
    """Admission decision and conservative token reservation for one dispatch."""

    identity: BudgetCallIdentity
    accepted: bool
    chargeable: bool
    reserved_tokens: int


@dataclass(frozen=True, slots=True)
class BudgetSettlement:
    """Final or provisional usage observation for one reserved provider call."""

    identity: BudgetCallIdentity
    observed_usage: AdapterUsage | None


@dataclass(frozen=True, slots=True)
class BudgetSettlementResult:
    """Idempotent settlement result expressed in configured token units."""

    identity: BudgetCallIdentity
    charged_tokens: int
    usage_known: bool
