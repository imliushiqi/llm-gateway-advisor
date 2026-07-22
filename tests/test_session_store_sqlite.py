from __future__ import annotations

import asyncio
import json
import sqlite3
from pathlib import Path

import pytest

from llm_gateway_advisor.adapters.base import AdapterUsage
from llm_gateway_advisor.ledger.sqlite import SCHEMA_VERSION, SQLiteSessionStore
from llm_gateway_advisor.usage.budget import BudgetCallIdentity, BudgetReservation, BudgetSettlement


async def _close_all(*stores: SQLiteSessionStore) -> None:
    for store in stores:
        await store.close()


async def _reserve(
    store: SQLiteSessionStore,
    *,
    request_id: str,
    call_id: str,
    reserved_tokens: int = 10,
    allowance: int = 10,
) -> BudgetReservation:
    return await store.reserve_budget(
        BudgetReservation(
            identity=BudgetCallIdentity("gw_session", request_id, call_id),
            accepted=True,
            chargeable=True,
            reserved_tokens=reserved_tokens,
        ),
        max_session_tokens=allowance,
    )


@pytest.mark.asyncio
async def test_sqlite_budget_reservations_are_atomic_and_active_reservations_survive_reopen(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "ledger.db"
    first = SQLiteSessionStore(database_path)
    reopened = SQLiteSessionStore(database_path)

    try:
        await first.open()
        accepted, rejected = await asyncio.gather(
            _reserve(first, request_id="req-1", call_id="executor:0"),
            _reserve(first, request_id="req-2", call_id="executor:0"),
        )
        assert [accepted.accepted, rejected.accepted].count(True) == 1
        await first.close()

        await reopened.open()
        after_reopen = await _reserve(reopened, request_id="req-3", call_id="advisor:0")
        assert after_reopen.accepted is False
    finally:
        await _close_all(first, reopened)


@pytest.mark.asyncio
async def test_sqlite_budget_settlement_is_immutable_and_reconciles_known_usage(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    store = SQLiteSessionStore(database_path)

    try:
        await store.open()
        reservation = await _reserve(store, request_id="req-1", call_id="executor:0")
        first = await store.settle_budget(BudgetSettlement(reservation.identity, None))
        duplicate = await store.settle_budget(BudgetSettlement(reservation.identity, None))

        assert first is not None
        assert first.charged_tokens == 10
        assert first.usage_known is False
        assert duplicate == first
    finally:
        await store.close()


@pytest.mark.asyncio
async def test_sqlite_store_initializes_versioned_schema_pragmas_and_reopens(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    store = SQLiteSessionStore(database_path)
    reopened = SQLiteSessionStore(database_path)

    try:
        await store.open()
        assert await store.schema_version() == SCHEMA_VERSION
        assert await store.foreign_keys_enabled() is True
        assert await store.busy_timeout_ms() > 0
        await store.open()

        await store.close()
        await reopened.open()
        assert await reopened.schema_version() == SCHEMA_VERSION
    finally:
        await _close_all(store, reopened)


@pytest.mark.asyncio
async def test_sqlite_store_recovers_identity_turns_and_aggregated_usage_after_reopen(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "ledger.db"
    first = SQLiteSessionStore(database_path)
    reopened = SQLiteSessionStore(database_path)

    try:
        await first.open()
        initial = await first.context_for_request({"thread_id": "thread-123"})
        assert initial.gateway_session_id is not None

        await first.append_finalized(
            initial.gateway_session_id,
            transcript={"message_count": 1},
            usage_summary={"input_tokens": 2, "output_tokens": 3, "total_tokens": 5},
            provider_metadata={"provider": "fake", "model": "executor-model"},
        )
        await first.append_finalized(
            initial.gateway_session_id,
            transcript={"message_count": 2},
            usage_summary={"input_tokens": 7, "output_tokens": 11, "total_tokens": 18},
            provider_metadata={"provider": "fake", "model": "executor-model"},
        )
        await first.close()

        await reopened.open()
        recovered = await reopened.context_for_request({"thread_id": "thread-123"})
        summary = await reopened.session_usage_summary(recovered.gateway_session_id)

        assert recovered.gateway_session_id == initial.gateway_session_id
        assert summary is not None
        assert summary.usage_summary == {
            "input_tokens": 9,
            "output_tokens": 14,
            "total_tokens": 23,
        }
        assert len(await reopened.list_sessions()) == 1
    finally:
        await _close_all(first, reopened)


@pytest.mark.asyncio
async def test_sqlite_store_rejects_future_schema_without_modifying_rows(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    connection = sqlite3.connect(database_path)
    try:
        connection.execute(
            "CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO schema_version (version, applied_at) VALUES (?, 'future')",
            (SCHEMA_VERSION + 1,),
        )
        connection.commit()
    finally:
        connection.close()

    store = SQLiteSessionStore(database_path)
    with pytest.raises(ValueError, match="newer"):
        await store.open()
    await store.close()

    connection = sqlite3.connect(database_path)
    try:
        assert connection.execute("SELECT version FROM schema_version").fetchone() == (
            SCHEMA_VERSION + 1,
        )
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'sessions'"
        ).fetchone() is None
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_sqlite_store_persists_only_redacted_canonical_turn_json(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    store = SQLiteSessionStore(database_path)
    secrets = (
        "Bearer header-secret",
        "sk-provider-secret",
        "raw provider payload",
        "raw prompt body",
        "nested token secret",
    )

    try:
        await store.open()
        context = await store.context_for_request({"thread_id": "thread-456"})
        await store.append_finalized(
            context.gateway_session_id,
            transcript={
                "message_count": 2,
                "prompt": "raw prompt body",
                "content": "raw prompt body",
            },
            usage_summary={
                "total_tokens": 7,
                "nested": {"token": "nested token secret"},
            },
            advisor_correlations=[{"content": "raw prompt body"}],
            provider_metadata={
                "provider": "fake",
                "model": "executor-model",
                "authorization": "Bearer header-secret",
                "api_key": "sk-provider-secret",
                "provider_payload": {"content": "raw provider payload"},
            },
        )
    finally:
        await store.close()

    connection = sqlite3.connect(database_path)
    try:
        row = connection.execute(
            "SELECT transcript_summary_json, usage_summary_json, "
            "provider_metadata_json, advisor_correlations_json FROM finalized_turns"
        ).fetchone()
        assert row is not None
        serialized = json.dumps(row)
        assert all(secret not in serialized for secret in secrets)
        assert "authorization" not in serialized.lower()
        assert "provider_payload" not in serialized.lower()
    finally:
        connection.close()
