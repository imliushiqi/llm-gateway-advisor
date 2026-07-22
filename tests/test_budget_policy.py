from __future__ import annotations

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.usage.budget import (
    BudgetCallIdentity,
    BudgetController,
    BudgetPolicy,
    BudgetSettlement,
)


def test_disabled_policy_admits_without_chargeable_reservation() -> None:
    policy = BudgetPolicy(enforcement_enabled=False)

    reservation = policy.reserve(
        session_id="session-1",
        request_id="request-1",
        call_id="executor:0",
        max_tokens=512,
    )

    assert reservation.accepted is True
    assert reservation.chargeable is False
    assert reservation.reserved_tokens == 0
    assert policy.settle(
        BudgetSettlement(identity=reservation.identity, observed_usage=AdapterUsage(total_tokens=10))
    ) is None


def test_call_identity_keeps_executor_advisor_and_retry_distinct() -> None:
    executor = BudgetCallIdentity("session-1", "request-1", "executor:0")
    advisor = BudgetCallIdentity("session-1", "request-1", "advisor:0")
    retry = BudgetCallIdentity("session-1", "request-1", "executor:retry:1")

    assert len({executor, advisor, retry}) == 3


def test_enabled_policy_reserves_request_max_tokens_and_rejects_duplicate_settlement() -> None:
    policy = BudgetPolicy(enforcement_enabled=True, max_session_tokens=1_000)
    reservation = policy.reserve(
        session_id="session-1",
        request_id="request-1",
        call_id="executor:0",
        max_tokens=400,
    )

    assert reservation.accepted is True
    assert reservation.chargeable is True
    assert reservation.reserved_tokens == 400

    settlement = BudgetSettlement(
        identity=reservation.identity,
        observed_usage=AdapterUsage(total_tokens=250),
    )
    assert policy.settle(settlement).charged_tokens == 250
    assert policy.settle(settlement) is None


def test_controller_replaces_cumulative_usage_monotonically_and_preserves_missing_usage() -> None:
    policy = BudgetPolicy(enforcement_enabled=True, max_session_tokens=1_000)
    reservation = policy.reserve(
        session_id="session-1",
        request_id="request-1",
        call_id="executor:0",
        max_tokens=400,
    )
    controller = BudgetController(policy)

    assert controller.observe(reservation.identity, AdapterUsage(total_tokens=100)) == 100
    assert controller.observe(reservation.identity, AdapterUsage(total_tokens=240)) == 240
    assert controller.observe(reservation.identity, AdapterUsage(total_tokens=180)) == 240
    assert controller.settle(reservation.identity, observed_usage=None).charged_tokens == 240


def test_missing_usage_retains_the_conservative_reservation() -> None:
    policy = BudgetPolicy(enforcement_enabled=True, max_session_tokens=1_000)
    reservation = policy.reserve(
        session_id="session-1",
        request_id="request-1",
        call_id="advisor:0",
        max_tokens=400,
    )

    assert policy.settle(BudgetSettlement(identity=reservation.identity, observed_usage=None)).charged_tokens == 400
