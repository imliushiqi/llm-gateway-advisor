from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.budget import BudgetEnforcer, MemoryBudgetStore, SQLiteBudgetStore
from llm_gateway_advisor.config.settings import BudgetConfig


def _enforcer(store: MemoryBudgetStore | SQLiteBudgetStore, allowance: int = 10) -> BudgetEnforcer:
    return BudgetEnforcer(
        BudgetConfig(enforcement_enabled=True, max_session_tokens=allowance), store
    )


@pytest.mark.asyncio
async def test_memory_admission_aggregates_active_reservations_and_settled_charges() -> None:
    enforcer = _enforcer(MemoryBudgetStore())
    await enforcer.open()
    try:
        settled = await enforcer.reserve(
            session_id="gw_session", request_id="request-settled", call_id="executor:0", max_tokens=8
        )
        assert settled is not None
        await enforcer.settle(settled, AdapterUsage(total_tokens=3))
        active = await enforcer.reserve(
            session_id="gw_session", request_id="request-active", call_id="advisor:0", max_tokens=6
        )
        rejected = await enforcer.reserve(
            session_id="gw_session", request_id="request-over-cap", call_id="executor:0", max_tokens=2
        )

        assert active is not None and active.accepted is True
        assert rejected is not None and rejected.accepted is False
    finally:
        await enforcer.close()


@pytest.mark.asyncio
async def test_memory_reservation_and_settlement_are_idempotent() -> None:
    enforcer = _enforcer(MemoryBudgetStore())
    await enforcer.open()
    try:
        first = await enforcer.reserve(
            session_id="gw_session", request_id="request-1", call_id="executor:0", max_tokens=8
        )
        duplicate = await enforcer.reserve(
            session_id="gw_session", request_id="request-1", call_id="executor:0", max_tokens=1
        )
        assert first is not None and duplicate == first
        settlement = await enforcer.settle(first, AdapterUsage(total_tokens=3))
        duplicate_settlement = await enforcer.settle(first, AdapterUsage(total_tokens=7))
        next_reservation = await enforcer.reserve(
            session_id="gw_session", request_id="request-2", call_id="advisor:0", max_tokens=7
        )

        assert settlement is not None and settlement.charged_tokens == 3
        assert duplicate_settlement == settlement
        assert next_reservation is not None and next_reservation.accepted is True
    finally:
        await enforcer.close()


@pytest.mark.asyncio
async def test_missing_usage_retains_conservative_reservation() -> None:
    enforcer = _enforcer(MemoryBudgetStore())
    await enforcer.open()
    try:
        reservation = await enforcer.reserve(
            session_id="gw_session", request_id="request-1", call_id="executor:0", max_tokens=10
        )
        assert reservation is not None
        settlement = await enforcer.settle(reservation)
        next_reservation = await enforcer.reserve(
            session_id="gw_session", request_id="request-2", call_id="advisor:0", max_tokens=1
        )

        assert settlement is not None
        assert settlement.charged_tokens == 10
        assert settlement.usage_known is False
        assert next_reservation is not None and next_reservation.accepted is False
    finally:
        await enforcer.close()


@pytest.mark.asyncio
async def test_stream_observation_uses_greatest_cumulative_usage_and_flags_excess() -> None:
    enforcer = _enforcer(MemoryBudgetStore())
    await enforcer.open()
    try:
        reservation = await enforcer.reserve(
            session_id="gw_session", request_id="request-1", call_id="executor:0", max_tokens=10
        )
        assert reservation is not None
        assert (await enforcer.observe_stream(reservation, AdapterUsage(total_tokens=6))).greatest_observed_tokens == 6
        assert (await enforcer.observe_stream(reservation, AdapterUsage(total_tokens=12))).exceeded is True
        observation = await enforcer.observe_stream(reservation, AdapterUsage(total_tokens=9))
        settlement = await enforcer.settle_stream(reservation)

        assert observation.greatest_observed_tokens == 12
        assert settlement is not None and settlement.charged_tokens == 12
    finally:
        await enforcer.close()


@pytest.mark.asyncio
async def test_disabled_enforcer_returns_no_reservation() -> None:
    enforcer = BudgetEnforcer(BudgetConfig(), MemoryBudgetStore())
    await enforcer.open()
    try:
        assert await enforcer.reserve(
            session_id="gw_session", request_id="request-1", call_id="executor:0", max_tokens=10
        ) is None
    finally:
        await enforcer.close()


@pytest.mark.asyncio
async def test_sqlite_reopen_preserves_settled_charges(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    first = _enforcer(SQLiteBudgetStore(database_path))
    await first.open()
    reservation = await first.reserve(
        session_id="gw_session", request_id="request-1", call_id="executor:0", max_tokens=8
    )
    assert reservation is not None
    await first.settle(reservation, AdapterUsage(total_tokens=3))
    await first.close()

    reopened = _enforcer(SQLiteBudgetStore(database_path))
    await reopened.open()
    try:
        next_reservation = await reopened.reserve(
            session_id="gw_session", request_id="request-2", call_id="advisor:0", max_tokens=7
        )
        assert next_reservation is not None and next_reservation.accepted is True
    finally:
        await reopened.close()


@pytest.mark.asyncio
async def test_sqlite_admission_is_atomic_across_connections(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    first = _enforcer(SQLiteBudgetStore(database_path))
    second = _enforcer(SQLiteBudgetStore(database_path))
    await first.open()
    await second.open()
    try:
        first_result, second_result = await asyncio.gather(
            first.reserve(
                session_id="gw_session", request_id="request-1", call_id="executor:0", max_tokens=10
            ),
            second.reserve(
                session_id="gw_session", request_id="request-2", call_id="executor:0", max_tokens=10
            ),
        )
        assert first_result is not None and second_result is not None
        assert [first_result.accepted, second_result.accepted].count(True) == 1
    finally:
        await first.close()
        await second.close()
