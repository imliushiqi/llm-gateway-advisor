"""Shared SQLite schema migrations for ledger-backed stores."""

from __future__ import annotations

from datetime import UTC, datetime

import aiosqlite

SCHEMA_VERSION = 2
BUSY_TIMEOUT_MS = 5_000


async def migrate(connection: aiosqlite.Connection) -> None:
    """Apply all supported schema migrations transactionally."""

    await connection.execute("BEGIN")
    try:
        await connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_version ("
            "version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        current = await current_version(connection)
        if current > SCHEMA_VERSION:
            raise ValueError(
                f"SQLite session ledger schema version {current} is newer than supported {SCHEMA_VERSION}"
            )
        if current < 1:
            await _apply_v1_schema(connection)
            await connection.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (1, ?)",
                (_utc_now(),),
            )
        if current < 2:
            await _apply_v2_schema(connection)
            await connection.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (2, ?)",
                (_utc_now(),),
            )
        await connection.commit()
    except Exception:
        await connection.rollback()
        raise


async def current_version(connection: aiosqlite.Connection) -> int:
    """Return the latest applied schema version, or zero for an empty ledger."""

    cursor = await connection.execute("SELECT MAX(version) FROM schema_version")
    row = await cursor.fetchone()
    await cursor.close()
    return 0 if row is None or row[0] is None else int(row[0])


async def _apply_v1_schema(connection: aiosqlite.Connection) -> None:
    await connection.execute(
        "CREATE TABLE sessions ("
        "gateway_session_id TEXT PRIMARY KEY, "
        "lookup_key TEXT NOT NULL UNIQUE, "
        "session_id_source TEXT NOT NULL, "
        "created_at TEXT NOT NULL, "
        "updated_at TEXT NOT NULL)"
    )
    await connection.execute(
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


async def _apply_v2_schema(connection: aiosqlite.Connection) -> None:
    await connection.execute(
        "CREATE TABLE budget_calls ("
        "gateway_session_id TEXT NOT NULL, "
        "request_id TEXT NOT NULL, "
        "call_id TEXT NOT NULL, "
        "status TEXT NOT NULL CHECK(status IN ('active', 'settled')), "
        "reserved_tokens INTEGER NOT NULL, "
        "charged_tokens INTEGER, "
        "usage_known INTEGER, "
        "created_at TEXT NOT NULL, "
        "settled_at TEXT, "
        "PRIMARY KEY (gateway_session_id, request_id, call_id))"
    )


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()
