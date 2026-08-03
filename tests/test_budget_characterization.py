from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.budget import BudgetEnforcer, MemoryBudgetStore, SQLiteBudgetStore
from llm_gateway_advisor.config.settings import BudgetConfig
from llm_gateway_advisor.ledger.sqlite import SCHEMA_VERSION
from llm_gateway_advisor.ledger.sqlite import SQLiteSessionStore


def _enforcer(
    store: MemoryBudgetStore | SQLiteBudgetStore, allowance: int = 10
) -> BudgetEnforcer:
    return BudgetEnforcer(
        BudgetConfig(enforcement_enabled=True, max_session_tokens=allowance), store
    )


@pytest.mark.asyncio
async def test_memory_admission_counts_active_reservations_and_settled_charges() -> None:
    enforcer = _enforcer(MemoryBudgetStore())
    await enforcer.open()
    try:
        settled = await enforcer.reserve(
            session_id="gw_session",
            request_id="request-settled",
            call_id="executor:0",
            max_tokens=8,
        )
        assert settled is not None
        await enforcer.settle(settled, AdapterUsage(total_tokens=3))
        active = await enforcer.reserve(
            session_id="gw_session",
            request_id="request-active",
            call_id="advisor:0",
            max_tokens=6,
        )
        rejected = await enforcer.reserve(
            session_id="gw_session",
            request_id="request-over-cap",
            call_id="executor:0",
            max_tokens=2,
        )

        assert settled.accepted is True
        assert active is not None and active.accepted is True
        assert rejected is not None and rejected.accepted is False
    finally:
        await enforcer.close()


@pytest.mark.asyncio
async def test_memory_budget_request_identity_reserves_and_settles_once() -> None:
    enforcer = _enforcer(MemoryBudgetStore())
    await enforcer.open()
    try:
        first_reservation = await enforcer.reserve(
            session_id="gw_session",
            request_id="request-1",
            call_id="executor:0",
            max_tokens=8,
        )
        duplicate_reservation = await enforcer.reserve(
            session_id="gw_session",
            request_id="request-1",
            call_id="executor:0",
            max_tokens=1,
        )
        assert first_reservation is not None
        first_settlement = await enforcer.settle(
            first_reservation, AdapterUsage(total_tokens=3)
        )
        duplicate_settlement = await enforcer.settle(
            first_reservation, AdapterUsage(total_tokens=7)
        )
        next_reservation = await enforcer.reserve(
            session_id="gw_session",
            request_id="request-2",
            call_id="advisor:0",
            max_tokens=7,
        )

        assert duplicate_reservation == first_reservation
        assert first_settlement is not None
        assert first_settlement.charged_tokens == 3
        assert duplicate_settlement == first_settlement
        assert next_reservation is not None and next_reservation.accepted is True
    finally:
        await enforcer.close()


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

    upgraded = SQLiteBudgetStore(database_path)
    reopened = SQLiteBudgetStore(database_path)
    try:
        await upgraded.open()
        await upgraded.close()

        connection = sqlite3.connect(database_path)
        try:
            assert connection.execute(
                "SELECT version FROM schema_version ORDER BY version DESC LIMIT 1"
            ).fetchone() == (SCHEMA_VERSION,)
            assert connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'budget_calls'"
            ).fetchone() == ("budget_calls",)
        finally:
            connection.close()

        await reopened.open()
    finally:
        await upgraded.close()
        await reopened.close()


@pytest.mark.asyncio
async def test_ledger_and_budget_share_one_sqlite_file_without_conflict(tmp_path: Path) -> None:
    """Guard the topology introduced by extracting budget out of SessionStore.

    SQLiteSessionStore and SQLiteBudgetStore hold separate connections to the
    same database file. Both route through the shared migrate(), so neither
    downgrades the global schema version, and durable budget charges survive a
    restart while the ledger persists finalized turns independently.
    """

    database_path = tmp_path / "shared.db"

    ledger_store = SQLiteSessionStore(database_path)
    await ledger_store.open()
    await ledger_store.close()

    budget_enforcer = _enforcer(SQLiteBudgetStore(database_path), allowance=50)
    await budget_enforcer.open()
    reservation = await budget_enforcer.reserve(
        session_id="shared-session",
        request_id="request-1",
        call_id="executor:0",
        max_tokens=10,
    )
    assert reservation is not None and reservation.accepted
    settlement = await budget_enforcer.settle(reservation, AdapterUsage(total_tokens=42))
    assert settlement is not None and settlement.charged_tokens == 42
    await budget_enforcer.close()

    # A fresh enforcer on the same file must still see the settled charge: with a
    # 50-token cap and 42 already charged, a 20-token reservation is rejected.
    reopened = _enforcer(SQLiteBudgetStore(database_path), allowance=50)
    await reopened.open()
    try:
        follow_up = await reopened.reserve(
            session_id="shared-session",
            request_id="request-2",
            call_id="executor:0",
            max_tokens=20,
        )
        assert follow_up is not None and not follow_up.accepted
    finally:
        await reopened.close()

    connection = sqlite3.connect(database_path)
    try:
        version = connection.execute(
            "SELECT version FROM schema_version ORDER BY version DESC LIMIT 1"
        ).fetchone()
    finally:
        connection.close()
    assert version == (SCHEMA_VERSION,)
