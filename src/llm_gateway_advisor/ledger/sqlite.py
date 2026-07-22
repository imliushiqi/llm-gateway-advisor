"""Versioned async SQLite implementation of the session storage port."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import aiosqlite

from llm_gateway_advisor.ledger.base import (
    FinalizedTurn,
    LedgerContext,
    SessionListItem,
    SessionUsageSummary,
)
from llm_gateway_advisor.ledger.memory import MemorySessionStore
from llm_gateway_advisor.observability.logging import redact_value
from llm_gateway_advisor.usage.budget import BudgetReservation, BudgetSettlement, BudgetSettlementResult

SCHEMA_VERSION = 2
BUSY_TIMEOUT_MS = 5_000


@dataclass(frozen=True, slots=True)
class _SQLiteLedgerEntry:
    lookup_key: str
    gateway_session_id: str
    session_id_source: str


class SQLiteSessionStore:
    """Persist safe finalized session records in a local SQLite database."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self._connection: aiosqlite.Connection | None = None
        self._budget_lock = asyncio.Lock()

    async def open(self) -> None:
        """Connect, initialize connection safeguards, and apply known migrations."""

        if self._connection is not None:
            return

        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = await aiosqlite.connect(self.database_path)
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            await connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
            await self._migrate(connection)
        except Exception:
            await connection.close()
            raise
        self._connection = connection

    async def close(self) -> None:
        """Close the connection; repeated calls are safe."""

        if self._connection is None:
            return
        connection, self._connection = self._connection, None
        await connection.close()

    async def context_for_request(
        self,
        metadata_identity: Mapping[str, Any] | None,
        inbound_headers: Mapping[str, Any] | None = None,
    ) -> LedgerContext:
        """Resolve only a scalar request-body identity, never inbound headers."""

        del inbound_headers
        lookup_key = MemorySessionStore.lookup_key(metadata_identity)
        if lookup_key is None:
            return LedgerContext()

        connection = self._require_connection()
        cursor = await connection.execute(
            "SELECT gateway_session_id, session_id_source FROM sessions WHERE lookup_key = ?",
            (lookup_key,),
        )
        row = await cursor.fetchone()
        await cursor.close()
        if row is not None:
            return LedgerContext(
                entry=_SQLiteLedgerEntry(
                    lookup_key=lookup_key,
                    gateway_session_id=str(row[0]),
                    session_id_source=str(row[1]),
                ),
                stateless_path=False,
            )

        entry = _SQLiteLedgerEntry(
            lookup_key=lookup_key,
            gateway_session_id=f"gw_{uuid4().hex}",
            session_id_source="gateway_generated",
        )
        now = _utc_now()
        await connection.execute("BEGIN")
        try:
            await connection.execute(
                "INSERT INTO sessions (gateway_session_id, lookup_key, session_id_source, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    entry.gateway_session_id,
                    entry.lookup_key,
                    entry.session_id_source,
                    now,
                    now,
                ),
            )
            await connection.commit()
        except Exception:
            await connection.rollback()
            raise
        return LedgerContext(entry=entry, stateless_path=False)

    async def context_for(self, gateway_session_id: str | None) -> LedgerContext:
        if gateway_session_id is None:
            return LedgerContext()
        connection = self._require_connection()
        cursor = await connection.execute(
            "SELECT lookup_key, gateway_session_id, session_id_source "
            "FROM sessions WHERE gateway_session_id = ?",
            (gateway_session_id,),
        )
        row = await cursor.fetchone()
        await cursor.close()
        if row is None:
            return LedgerContext()
        return LedgerContext(
            entry=_SQLiteLedgerEntry(
                lookup_key=str(row[0]),
                gateway_session_id=str(row[1]),
                session_id_source=str(row[2]),
            ),
            stateless_path=False,
        )

    async def append_finalized(
        self,
        session_id: str | None,
        transcript: Mapping[str, Any],
        usage_summary: Mapping[str, Any],
        advisor_correlations: Sequence[Mapping[str, Any]] | None = None,
        provider_metadata: Mapping[str, Any] | None = None,
    ) -> None:
        """Append one pre-sanitized terminal turn in a short write transaction."""

        if session_id is None:
            return
        connection = self._require_connection()
        safe_turn = FinalizedTurn.from_values(
            transcript,
            usage_summary,
            advisor_correlations,
            provider_metadata,
        )
        serialized_turn = (
            _safe_json(safe_turn.transcript_summary),
            _safe_json(safe_turn.usage_summary),
            _safe_json(safe_turn.provider_metadata),
            _safe_json(safe_turn.advisor_correlations),
        )

        await connection.execute("BEGIN")
        try:
            cursor = await connection.execute(
                "SELECT COALESCE(MAX(turn_number), 0) + 1 FROM finalized_turns "
                "WHERE gateway_session_id = ?",
                (session_id,),
            )
            row = await cursor.fetchone()
            await cursor.close()
            if row is None:
                raise RuntimeError("could not allocate a finalized turn number")
            await connection.execute(
                "INSERT INTO finalized_turns ("
                "gateway_session_id, turn_number, transcript_summary_json, usage_summary_json, "
                "provider_metadata_json, advisor_correlations_json, created_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?)",
                (session_id, int(row[0]), *serialized_turn, _utc_now()),
            )
            await connection.execute(
                "UPDATE sessions SET updated_at = ? WHERE gateway_session_id = ?",
                (_utc_now(), session_id),
            )
            await connection.commit()
        except Exception:
            await connection.rollback()
            raise

    async def list_sessions(self) -> tuple[SessionListItem, ...]:
        connection = self._require_connection()
        cursor = await connection.execute(
            "SELECT gateway_session_id, session_id_source FROM sessions ORDER BY created_at, gateway_session_id"
        )
        rows = await cursor.fetchall()
        await cursor.close()
        return tuple(
            [
                SessionListItem(
                    gateway_session_id=str(row[0]),
                    session_id_source=str(row[1]),
                    usage_summary=await self._usage_for_session(str(row[0])),
                )
                for row in rows
            ]
        )

    async def session_usage_summary(
        self, gateway_session_id: str | None
    ) -> SessionUsageSummary | None:
        if gateway_session_id is None or (await self.context_for(gateway_session_id)).entry is None:
            return None
        return SessionUsageSummary(
            gateway_session_id=gateway_session_id,
            usage_summary=await self._usage_for_session(gateway_session_id),
        )

    async def reserve_budget(
        self, reservation: BudgetReservation, *, max_session_tokens: int
    ) -> BudgetReservation:
        async with self._budget_lock:
            connection = self._require_connection()
            identity = reservation.identity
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
                    return BudgetReservation(
                        identity=identity,
                        accepted=True,
                        chargeable=reservation.chargeable,
                        reserved_tokens=int(existing[0]),
                    )

                cursor = await connection.execute(
                    "SELECT COALESCE(SUM(CASE WHEN status = 'settled' THEN charged_tokens "
                    "ELSE reserved_tokens END), 0) FROM budget_calls WHERE gateway_session_id = ?",
                    (identity.session_id,),
                )
                row = await cursor.fetchone()
                await cursor.close()
                unavailable = 0 if row is None else int(row[0])
                accepted = unavailable + reservation.reserved_tokens <= max_session_tokens
                if accepted:
                    await connection.execute(
                        "INSERT INTO budget_calls (gateway_session_id, request_id, call_id, status, "
                        "reserved_tokens, charged_tokens, usage_known, created_at, settled_at) "
                        "VALUES (?, ?, ?, 'active', ?, NULL, NULL, ?, NULL)",
                        (
                            identity.session_id,
                            identity.request_id,
                            identity.call_id,
                            reservation.reserved_tokens,
                            _utc_now(),
                        ),
                    )
                await connection.commit()
            except Exception:
                await connection.rollback()
                raise
        return BudgetReservation(
            identity=identity,
            accepted=accepted,
            chargeable=reservation.chargeable,
            reserved_tokens=reservation.reserved_tokens,
        )

    async def settle_budget(self, settlement: BudgetSettlement) -> BudgetSettlementResult | None:
        async with self._budget_lock:
            connection = self._require_connection()
            identity = settlement.identity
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
                    return BudgetSettlementResult(
                        identity=identity,
                        charged_tokens=int(row[2]),
                        usage_known=bool(row[3]),
                    )
                observed_tokens = _usage_tokens(settlement)
                charged_tokens = int(row[1]) if observed_tokens is None else observed_tokens
                usage_known = observed_tokens is not None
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
        return BudgetSettlementResult(
            identity=identity,
            charged_tokens=charged_tokens,
            usage_known=usage_known,
        )

    async def schema_version(self) -> int:
        connection = self._require_connection()
        cursor = await connection.execute("SELECT MAX(version) FROM schema_version")
        row = await cursor.fetchone()
        await cursor.close()
        return 0 if row is None or row[0] is None else int(row[0])

    async def foreign_keys_enabled(self) -> bool:
        connection = self._require_connection()
        cursor = await connection.execute("PRAGMA foreign_keys")
        row = await cursor.fetchone()
        await cursor.close()
        return row is not None and int(row[0]) == 1

    async def busy_timeout_ms(self) -> int:
        connection = self._require_connection()
        cursor = await connection.execute("PRAGMA busy_timeout")
        row = await cursor.fetchone()
        await cursor.close()
        return 0 if row is None else int(row[0])

    async def _migrate(self, connection: aiosqlite.Connection) -> None:
        await connection.execute("BEGIN")
        try:
            await connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_version ("
                "version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
            cursor = await connection.execute("SELECT MAX(version) FROM schema_version")
            row = await cursor.fetchone()
            await cursor.close()
            current_version = 0 if row is None or row[0] is None else int(row[0])
            if current_version > SCHEMA_VERSION:
                raise ValueError(
                    f"SQLite session ledger schema version {current_version} is newer than supported {SCHEMA_VERSION}"
                )
            if current_version < 1:
                await self._apply_v1_schema(connection)
                await connection.execute(
                    "INSERT INTO schema_version (version, applied_at) VALUES (1, ?)",
                    (_utc_now(),),
                )
            if current_version < 2:
                await self._apply_v2_schema(connection)
                await connection.execute(
                    "INSERT INTO schema_version (version, applied_at) VALUES (2, ?)",
                    (_utc_now(),),
                )
            await connection.commit()
        except Exception:
            await connection.rollback()
            raise

    async def _apply_v1_schema(self, connection: aiosqlite.Connection) -> None:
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

    async def _apply_v2_schema(self, connection: aiosqlite.Connection) -> None:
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

    async def _usage_for_session(self, gateway_session_id: str) -> dict[str, Any]:
        connection = self._require_connection()
        cursor = await connection.execute(
            "SELECT COUNT(*), "
            "COALESCE(SUM(CAST(json_extract(usage_summary_json, '$.input_tokens') AS INTEGER)), 0), "
            "COALESCE(SUM(CAST(json_extract(usage_summary_json, '$.output_tokens') AS INTEGER)), 0), "
            "COALESCE(SUM(CAST(json_extract(usage_summary_json, '$.total_tokens') AS INTEGER)), 0) "
            "FROM finalized_turns WHERE gateway_session_id = ?",
            (gateway_session_id,),
        )
        row = await cursor.fetchone()
        await cursor.close()
        if row is None or int(row[0]) == 0:
            return {}
        return {
            "input_tokens": int(row[1]),
            "output_tokens": int(row[2]),
            "total_tokens": int(row[3]),
        }

    def _require_connection(self) -> aiosqlite.Connection:
        if self._connection is None:
            raise RuntimeError("SQLiteSessionStore is not open")
        return self._connection


def _safe_json(value: Any) -> str:
    return json.dumps(redact_value(value), sort_keys=True, separators=(",", ":"), default=str)


def _usage_tokens(settlement: BudgetSettlement) -> int | None:
    usage = settlement.observed_usage
    if usage is None:
        return None
    if usage.total_tokens is not None:
        return usage.total_tokens
    if usage.input_tokens is None or usage.output_tokens is None:
        return None
    return usage.input_tokens + usage.output_tokens


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()
