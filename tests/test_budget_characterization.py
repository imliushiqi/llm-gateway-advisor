from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path

import pytest

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.ledger.memory import MemorySessionStore
from llm_gateway_advisor.ledger.sqlite import SCHEMA_VERSION, SQLiteSessionStore
from llm_gateway_advisor.usage.budget import BudgetCallIdentity, BudgetReservation, BudgetSettlement


def _reservation(
    *,
    session_id: str = "gw_session",
    request_id: str,
    call_id: str,
    reserved_tokens: int,
) -> BudgetReservation:
    return BudgetReservation(
        identity=BudgetCallIdentity(session_id, request_id, call_id),
        accepted=True,
        chargeable=True,
        reserved_tokens=reserved_tokens,
    )


@pytest.mark.asyncio
async def test_memory_admission_counts_active_reservations_and_settled_charges() -> None:
    store = MemorySessionStore()
    await store.open()

    settled = await store.reserve_budget(
        _reservation(request_id="request-settled", call_id="executor:0", reserved_tokens=8),
        max_session_tokens=10,
    )
    await store.settle_budget(BudgetSettlement(settled.identity, AdapterUsage(total_tokens=3)))
    active = await store.reserve_budget(
        _reservation(request_id="request-active", call_id="advisor:0", reserved_tokens=6),
        max_session_tokens=10,
    )
    rejected = await store.reserve_budget(
        _reservation(request_id="request-over-cap", call_id="executor:0", reserved_tokens=2),
        max_session_tokens=10,
    )

    assert settled.accepted is True
    assert active.accepted is True
    assert rejected.accepted is False


@pytest.mark.asyncio
async def test_memory_budget_request_identity_reserves_and_settles_once() -> None:
    store = MemorySessionStore()
    await store.open()

    first_reservation = await store.reserve_budget(
        _reservation(request_id="request-1", call_id="executor:0", reserved_tokens=8),
        max_session_tokens=10,
    )
    duplicate_reservation = await store.reserve_budget(
        _reservation(request_id="request-1", call_id="executor:0", reserved_tokens=1),
        max_session_tokens=10,
    )
    first_settlement = await store.settle_budget(
        BudgetSettlement(first_reservation.identity, AdapterUsage(total_tokens=3))
    )
    duplicate_settlement = await store.settle_budget(
        BudgetSettlement(first_reservation.identity, AdapterUsage(total_tokens=7))
    )
    next_reservation = await store.reserve_budget(
        _reservation(request_id="request-2", call_id="advisor:0", reserved_tokens=7),
        max_session_tokens=10,
    )

    assert duplicate_reservation == first_reservation
    assert first_settlement is not None
    assert first_settlement.charged_tokens == 3
    assert duplicate_settlement == first_settlement
    assert next_reservation.accepted is True


@pytest.mark.asyncio
async def test_sqlite_budget_admission_is_atomic_across_store_connections(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    first = SQLiteSessionStore(database_path)
    second = SQLiteSessionStore(database_path)

    try:
        await first.open()
        await second.open()
        first_result, second_result = await asyncio.gather(
            first.reserve_budget(
                _reservation(request_id="request-1", call_id="executor:0", reserved_tokens=10),
                max_session_tokens=10,
            ),
            second.reserve_budget(
                _reservation(request_id="request-2", call_id="executor:0", reserved_tokens=10),
                max_session_tokens=10,
            ),
        )

        assert [first_result.accepted, second_result.accepted].count(True) == 1
    finally:
        await first.close()
        await second.close()


@pytest.mark.asyncio
async def test_sqlite_upgrades_v1_database_and_reopens_existing_v2_database(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        connection.execute(
            "CREATE TABLE sessions ("
            "gateway_session_id TEXT PRIMARY KEY, "
            "lookup_key TEXT NOT NULL UNIQUE, "
            "session_id_source TEXT NOT NULL, "
            "created_at TEXT NOT NULL, "
            "updated_at TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE finalized_turns ("
            "id INTEGER PRIMARY KEY, "
            "gateway_session_id TEXT NOT NULL REFERENCES sessions(gateway_session_id), "
            "turn_number INTEGER NOT NULL, "
            "transcript_summary_json TEXT NOT NULL, "
            "usage_summary_json TEXT NOT NULL, "
            "provider_metadata_json TEXT NOT NULL, "
            "advisor_correlations_json TEXT NOT NULL, "
            "created_at TEXT NOT NULL, "
            "UNIQUE(gateway_session_id, turn_number))"
        )
        connection.execute("INSERT INTO schema_version (version, applied_at) VALUES (1, 'v1')")
        connection.commit()
    finally:
        connection.close()

    upgraded = SQLiteSessionStore(database_path)
    reopened = SQLiteSessionStore(database_path)
    try:
        await upgraded.open()
        assert await upgraded.schema_version() == SCHEMA_VERSION
        await upgraded.close()

        connection = sqlite3.connect(database_path)
        try:
            assert connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'budget_calls'"
            ).fetchone() == ("budget_calls",)
        finally:
            connection.close()

        await reopened.open()
        assert await reopened.schema_version() == SCHEMA_VERSION
    finally:
        await upgraded.close()
        await reopened.close()
