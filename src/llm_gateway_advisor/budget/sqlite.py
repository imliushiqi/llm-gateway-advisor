from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import aiosqlite

from llm_gateway_advisor.budget.types import (
    BudgetCallIdentity,
    BudgetReservation,
    BudgetSettlementResult,
)
from llm_gateway_advisor.ledger.sqlite_schema import BUSY_TIMEOUT_MS, migrate


class SQLiteBudgetStore:
    """Durable budget persistence using the ledger database's shared schema."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self._connection: aiosqlite.Connection | None = None
        self._lock = asyncio.Lock()

    async def open(self) -> None:
        if self._connection is not None:
            return
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = await aiosqlite.connect(self.database_path)
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            await connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
            await migrate(connection)
        except Exception:
            await connection.close()
            raise
        self._connection = connection

    async def close(self) -> None:
        if self._connection is None:
            return
        connection, self._connection = self._connection, None
        await connection.close()

    async def admit(
        self,
        identity: BudgetCallIdentity,
        reserved_tokens: int,
        max_session_tokens: int,
    ) -> BudgetReservation:
        async with self._lock:
            connection = self._require_connection()
            await connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = await connection.execute(
                    "SELECT reserved_tokens, status FROM budget_calls "
                    "WHERE gateway_session_id = ? AND request_id = ? AND call_id = ?",
                    (identity.session_id, identity.request_id, identity.call_id),
                )
                existing = await cursor.fetchone()
                await cursor.close()
                if existing is not None:
                    await connection.commit()
                    return BudgetReservation(identity, True, True, int(existing[0]))

                cursor = await connection.execute(
                    "SELECT COALESCE(SUM(CASE WHEN status = 'settled' THEN charged_tokens "
                    "ELSE reserved_tokens END), 0) FROM budget_calls WHERE gateway_session_id = ?",
                    (identity.session_id,),
                )
                row = await cursor.fetchone()
                await cursor.close()
                unavailable = 0 if row is None else int(row[0])
                accepted = unavailable + reserved_tokens <= max_session_tokens
                if accepted:
                    await connection.execute(
                        "INSERT INTO budget_calls (gateway_session_id, request_id, call_id, status, "
                        "reserved_tokens, charged_tokens, usage_known, created_at, settled_at) "
                        "VALUES (?, ?, ?, 'active', ?, NULL, NULL, ?, NULL)",
                        (
                            identity.session_id,
                            identity.request_id,
                            identity.call_id,
                            reserved_tokens,
                            _utc_now(),
                        ),
                    )
                await connection.commit()
            except Exception:
                await connection.rollback()
                raise
        return BudgetReservation(identity, accepted, True, reserved_tokens)

    async def settle(
        self,
        identity: BudgetCallIdentity,
        charged_tokens: int,
        usage_known: bool,
    ) -> BudgetSettlementResult | None:
        async with self._lock:
            connection = self._require_connection()
            await connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = await connection.execute(
                    "SELECT status, reserved_tokens, charged_tokens, usage_known FROM budget_calls "
                    "WHERE gateway_session_id = ? AND request_id = ? AND call_id = ?",
                    (identity.session_id, identity.request_id, identity.call_id),
                )
                row = await cursor.fetchone()
                await cursor.close()
                if row is None:
                    await connection.commit()
                    return None
                if str(row[0]) == "settled":
                    await connection.commit()
                    return BudgetSettlementResult(identity, int(row[2]), bool(row[3]))
                await connection.execute(
                    "UPDATE budget_calls SET status = 'settled', charged_tokens = ?, usage_known = ?, "
                    "settled_at = ? WHERE gateway_session_id = ? AND request_id = ? AND call_id = ?",
                    (
                        charged_tokens,
                        usage_known,
                        _utc_now(),
                        identity.session_id,
                        identity.request_id,
                        identity.call_id,
                    ),
                )
                await connection.commit()
            except Exception:
                await connection.rollback()
                raise
        return BudgetSettlementResult(identity, charged_tokens, usage_known)

    def _require_connection(self) -> aiosqlite.Connection:
        if self._connection is None:
            raise RuntimeError("SQLiteBudgetStore is not open")
        return self._connection


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()
