from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.budget import BudgetEnforcer, MemoryBudgetStore, SQLiteBudgetStore
from llm_gateway_advisor.config.settings import BudgetConfig
from llm_gateway_advisor.ledger.sqlite import SCHEMA_VERSION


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
