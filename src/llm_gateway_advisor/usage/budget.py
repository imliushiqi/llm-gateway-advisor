"""Protocol-neutral session budget reservation and settlement policy."""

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


class BudgetPolicy:
    """Apply conservative per-dispatch token reservations without provider coupling."""

    def __init__(self, *, enforcement_enabled: bool, max_session_tokens: int | None = None) -> None:
        self.enforcement_enabled = enforcement_enabled
        self.max_session_tokens = max_session_tokens
        self._reservations: dict[BudgetCallIdentity, BudgetReservation] = {}
        self._settlements: dict[BudgetCallIdentity, BudgetSettlementResult] = {}

    def reserve(
        self,
        *,
        session_id: str,
        request_id: str,
        call_id: str,
        max_tokens: int | None,
    ) -> BudgetReservation:
        """Reserve the request's output allowance before one provider dispatch."""

        identity = BudgetCallIdentity(session_id, request_id, call_id)
        if not self.enforcement_enabled:
            return BudgetReservation(identity, accepted=True, chargeable=False, reserved_tokens=0)

        estimate = max_tokens or 0
        existing = self._reservations.get(identity)
        if existing is not None:
            return existing
        if self.max_session_tokens is None:
            return BudgetReservation(identity, accepted=False, chargeable=True, reserved_tokens=estimate)

        unavailable = sum(
            reservation.reserved_tokens
            for reservation_identity, reservation in self._reservations.items()
            if reservation_identity not in self._settlements
        ) + sum(result.charged_tokens for result in self._settlements.values())
        accepted = unavailable + estimate <= self.max_session_tokens
        reservation = BudgetReservation(identity, accepted=accepted, chargeable=True, reserved_tokens=estimate)
        if accepted:
            self._reservations[identity] = reservation
        return reservation

    def settle(self, settlement: BudgetSettlement) -> BudgetSettlementResult | None:
        """Settle a reservation exactly once, retaining estimates for unknown usage."""

        if not self.enforcement_enabled:
            return None
        if settlement.identity in self._settlements:
            return None
        reservation = self._reservations.get(settlement.identity)
        if reservation is None or not reservation.accepted:
            return None

        observed_tokens = _usage_tokens(settlement.observed_usage)
        result = BudgetSettlementResult(
            identity=settlement.identity,
            charged_tokens=reservation.reserved_tokens if observed_tokens is None else observed_tokens,
            usage_known=observed_tokens is not None,
        )
        self._settlements[settlement.identity] = result
        return result


class BudgetController:
    """Reconcile cumulative runtime observations before one final settlement."""

    def __init__(self, policy: BudgetPolicy) -> None:
        self._policy = policy
        self._observed_tokens: dict[BudgetCallIdentity, int] = {}

    def observe(self, identity: BudgetCallIdentity, usage: AdapterUsage | None) -> int | None:
        """Keep the greatest cumulative usage observed for a provider call."""

        tokens = _usage_tokens(usage)
        if tokens is None:
            return self._observed_tokens.get(identity)
        previous = self._observed_tokens.get(identity)
        if previous is None or tokens > previous:
            self._observed_tokens[identity] = tokens
        return self._observed_tokens[identity]

    def settle(
        self,
        identity: BudgetCallIdentity,
        *,
        observed_usage: AdapterUsage | None,
    ) -> BudgetSettlementResult | None:
        """Settle using the greatest observed cumulative usage, if any."""

        observed_tokens = self.observe(identity, observed_usage)
        usage = AdapterUsage(total_tokens=observed_tokens) if observed_tokens is not None else None
        return self._policy.settle(BudgetSettlement(identity=identity, observed_usage=usage))


def _usage_tokens(usage: AdapterUsage | None) -> int | None:
    if usage is None:
        return None
    if usage.total_tokens is not None:
        return usage.total_tokens
    if usage.input_tokens is None or usage.output_tokens is None:
        return None
    return usage.input_tokens + usage.output_tokens
