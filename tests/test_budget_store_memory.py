from __future__ import annotations

import asyncio

import pytest

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.ledger.memory import MemorySessionStore
from llm_gateway_advisor.usage.budget import BudgetCallIdentity, BudgetReservation, BudgetSettlement


async def _reserve(
    store: MemorySessionStore,
    *,
    session_id: str = "gw_session",
    request_id: str,
    call_id: str,
    reserved_tokens: int = 10,
    allowance: int = 10,
) -> BudgetReservation:
    return await store.reserve_budget(
        BudgetReservation(
            identity=BudgetCallIdentity(session_id, request_id, call_id),
            accepted=True,
            chargeable=True,
            reserved_tokens=reserved_tokens,
        ),
        max_session_tokens=allowance,
    )


@pytest.mark.asyncio
async def test_memory_budget_reservations_are_atomic_per_session() -> None:
    store = MemorySessionStore()
    await store.open()

    first, second = await asyncio.gather(
        _reserve(store, request_id="req-1", call_id="executor:0"),
        _reserve(store, request_id="req-2", call_id="executor:0"),
    )

    assert [first.accepted, second.accepted].count(True) == 1


@pytest.mark.asyncio
async def test_memory_budget_reservation_keys_each_provider_dispatch_separately() -> None:
    store = MemorySessionStore()
    await store.open()

    executor = await _reserve(store, request_id="req-1", call_id="executor:0", allowance=20)
    advisor = await _reserve(store, request_id="req-1", call_id="advisor:0", allowance=20)
    retry = await _reserve(store, request_id="req-1", call_id="executor:retry:1", allowance=20)

    assert executor.accepted is True
    assert advisor.accepted is True
    assert retry.accepted is False


@pytest.mark.asyncio
async def test_memory_budget_settlement_is_idempotent_and_reconciles_known_usage() -> None:
    store = MemorySessionStore()
    await store.open()
    reservation = await _reserve(store, request_id="req-1", call_id="executor:0", reserved_tokens=10)

    first = await store.settle_budget(
        BudgetSettlement(reservation.identity, AdapterUsage(total_tokens=4))
    )
    duplicate = await store.settle_budget(
        BudgetSettlement(reservation.identity, AdapterUsage(total_tokens=9))
    )
    next_reservation = await _reserve(
        store,
        request_id="req-2",
        call_id="advisor:0",
        reserved_tokens=6,
        allowance=10,
    )

    assert first is not None
    assert first.charged_tokens == 4
    assert first.usage_known is True
    assert duplicate == first
    assert next_reservation.accepted is True


@pytest.mark.asyncio
async def test_memory_budget_settlement_retains_missing_usage_conservatively() -> None:
    store = MemorySessionStore()
    await store.open()
    reservation = await _reserve(store, request_id="req-1", call_id="executor:0")

    settlement = await store.settle_budget(BudgetSettlement(reservation.identity, None))
    next_reservation = await _reserve(store, request_id="req-2", call_id="advisor:0")

    assert settlement is not None
    assert settlement.charged_tokens == 10
    assert settlement.usage_known is False
    assert next_reservation.accepted is False
