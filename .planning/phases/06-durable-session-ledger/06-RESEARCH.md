# Phase 6: Durable Session Ledger - Research

**Researched:** 2026-07-23  
**Domain:** Async local SQLite persistence for gateway session accounting  
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- 唯一新依赖 `aiosqlite==0.22.1`（研究结论），无 ORM/Alembic；schema 用 in-repo 显式版本化 DDL，`PRAGMA foreign_keys=ON` + busy timeout。
- `SessionStore` 为 async protocol；`MemorySessionStore` 保持 v1 行为语义（现有测试不变）；`SQLiteSessionStore` 为默认 backend，DB 路径 config-owned。
- store 生命周期由 FastAPI lifespan 拥有；事务短小原子；provider await/SSE yield 不得在事务内。
- 落盘仅 redaction 后的 canonical 记录；绝不落盘 raw headers/secrets；复用中心化 redaction 工具。
- 测试必须保持网络无关且文件系统干净（per-test temp DB + 显式 cleanup）。
- 复用现有 argparse CLI 模式新增 ledger 检视子命令（session 列表 / 单 session usage 汇总），输出 redacted。

### Claude's Discretion
其余实现细节（表结构、模块命名、CLI 子命令拼写）在遵循 `.planning/research/ARCHITECTURE.md` 与既有代码约定的前提下自行决定。

### Deferred Ideas (OUT OF SCOPE)
- Budget enforcement（Phase 7）。
- 多 uvicorn worker 共享 SQLite（OTH-02，v2.1+）。
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|---|---|---|
| PERS-01 | Session ledger 通过 async `SessionStore` 提供 `MemorySessionStore` 与默认 `SQLiteSessionStore`。 | 以 async storage port 替换目前的同步 `SessionLedger`，保留 memory compatibility backend。 |
| PERS-02 | Gateway 重启后按同一 session identity 恢复 usage/预算累计与 session 记录。 | SQLite session/turn tables、reopen fixture、app lifespan open/close。 |
| PERS-03 | 仅持久化 redaction 后 canonical 记录，schema 显式版本与迁移策略。 | 写前 safe-record construction、`schema_version` migration、redaction negative tests。 |
| PERS-04 | CLI 可检视 session 列表和单 session usage 汇总，输出 redacted。 | 扩展现有 argparse `main()`，只通过 store 的 inspection/read-model API 输出。 |
</phase_requirements>

## Summary

[VERIFIED: repository source] 当前的 `SessionLedger` 是同步、进程内 dict：用由 request body metadata/user fields 导出的稳定 `lookup_key` 解析 session，生成 `gw_…` ID，且在 `record_turn()` 中故意丢弃 raw headers 与 raw provider payload。`gateway.complete()` 与 `orchestrate_stream()` 分别在正常终结时调用同步 `append_finalized()`。因此本 phase 的核心是一次有边界的 async-port 迁移：将 identity resolution、session lookup、safe finalized turn 写入和 inspection 收敛到 `SessionStore`，让 gateway 与 ingress 只依赖该 protocol。来源：`src/llm_gateway_advisor/ledger/session.py:10-191`、`services/gateway.py:284-396`、`services/streaming.py:161-276`。

[VERIFIED: repository source] `create_app()` 目前直接创建 `SessionLedger`，没有 lifespan；`ingress/messages.py` 同步解析 ledger context 后传 `session_id` 给 protocol-neutral `GatewayRequest`。保持该“仅从 body metadata/user 导出 identity、绝不从 header 接受 session ID”的安全契约，同时把相关调用改为 await，是最小且正确的接缝。来源：`src/llm_gateway_advisor/app.py:17-41`、`ingress/messages.py:169-199`、`tests/test_session_ledger.py:23-45,97-106`。

[VERIFIED: repository source] 测试已通过项目自定义 `pytest.mark.asyncio` hook 运行协程，无 `pytest-asyncio` 依赖；完整套件在本研究时为 **188 passed**。其中历史 v1 的 **168** 个 fixture/golden baseline 是不可变契约，188 是在其上增加 Phase 5 contract coverage 后的当前总数。因此计划和验收不得把“完整 suite 必须恰为 168”当作计数断言，而应断言 frozen 168 baseline 保持原样、全套件持续通过。来源：`tests/conftest.py:28-42`、`.planning/phases/05-shared-gateway-seam/05-VERIFICATION.md:34,77,93`、本研究运行的 `uv run pytest -q`。

**Primary recommendation:** 先在 `ledger/` 引入 awaitable `SessionStore` 与 memory parity backend，再实现 versioned `SQLiteSessionStore` 并将它作为 config-owned 默认；通过 FastAPI `lifespan` 统一 open/migrate/close，并以 reopen、redaction、CLI read-model fixtures 锁定 PERS-01 至 PERS-04。

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|---|---|---|---|
| Session identity derivation | API / Backend | — | [VERIFIED: repository source] identity 仅由 request body metadata/user fields 导出，不能由 client header 控制。来源：`ledger/session.py:148-170`。 |
| Session and finalized-turn persistence | Database / Storage | API / Backend | [VERIFIED: repository source] storage owns safe records, schema/migrations and recovery; gateway owns call sequencing. 来源：`services/gateway.py:360-377`、`.planning/research/ARCHITECTURE.md:134-150`。 |
| Store lifecycle | Frontend Server (ASGI application) | Database / Storage | [CITED: fastapi.tiangolo.com/advanced/events/] lifespan 的 pre-yield/post-yield 是资源建立与清理的官方模式。 |
| Usage aggregation | API / Backend | Database / Storage | [VERIFIED: repository source] `UsageAggregator` computes observed provider usage; the store persists the finalized safe summary, not policy decisions. 来源：`services/gateway.py:359-377`、`services/streaming.py:200-274`。 |
| Operator inspection | CLI / Local process | Database / Storage | [VERIFIED: repository source] current argparse CLI dispatches subcommands; inspection must query a read model rather than ingress/session internals. 来源：`cli.py:15-40`。 |

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---|---:|---|---|
| Python `typing.Protocol` + dataclasses | stdlib | Define immutable safe records and async storage port | [VERIFIED: repository source] project already uses slotted/frozen dataclasses and typed contracts; no additional package is necessary. 来源：`services/gateway.py:37-79`。 |
| `aiosqlite` | `0.22.1` | Async SQLite backend and connection lifecycle | [VERIFIED: npm registry] PyPI reports `0.22.1` as latest; aiosqlite official docs state each connection uses one shared worker thread and request queue, so the event loop is not blocked by SQLite calls. Package is designated by locked CONTEXT and `slopcheck` returned OK. [CITED: aiosqlite.omnilib.dev/en/stable/] |
| FastAPI lifespan + `contextlib.asynccontextmanager` | existing FastAPI | Open/migrate/close the SQLite store | [CITED: fastapi.tiangolo.com/advanced/events/] FastAPI documents lifespan for startup/shutdown resource management; supplying lifespan means do not also rely on startup/shutdown event handlers. |
| SQLite built-in SQL | stdlib/runtime | Versioned DDL, transactions, read models | [VERIFIED: repository source] locked scope explicitly excludes ORM/Alembic. 来源：`06-CONTEXT.md:20-23`。 |

### Supporting

| Library / module | Version | Purpose | When to Use |
|---|---:|---|---|
| `observability.logging.redact_value` | existing | Recursively redact secret-like keys, raw prompt/content fields and sensitive URL query values | [VERIFIED: repository source] apply when constructing a persisted turn and when serializing CLI output; do not substitute an ad hoc filter. 来源：`observability/logging.py:19-107`。 |
| `argparse` | stdlib | Register operator commands | [VERIFIED: repository source] keep the existing command-dispatch style for ledger inspection. 来源：`cli.py:15-24`。 |
| pytest + project `conftest.py` coroutine hook | existing | Unit, reopen and lifespan integration tests | [VERIFIED: repository source] marked async tests run via `asyncio.run`; do not install `pytest-asyncio`. 来源：`tests/conftest.py:28-42`、`pyproject.toml:24-32`。 |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|---|---|---|
| Explicit SQL migrations | Alembic / ORM | [VERIFIED: repository source] prohibited by requirement scope; adds dependencies and migration machinery disproportionate to one local SQLite schema. 来源：`.planning/REQUIREMENTS.md:81-83`。 |
| `aiosqlite` default store | Postgres / Redis | [VERIFIED: repository source] out of scope for the local-first, single-process v2.0 target; multi-worker shared SQLite validation is deferred. 来源：`06-CONTEXT.md:62-67`、`.planning/REQUIREMENTS.md:67-70`。 |
| Async `SessionStore` | Persisting the current dict directly | [VERIFIED: repository source] current object combines domain state and in-process indexes; serialization would not provide schema versioning/reopen lifecycle or a clean async boundary. 来源：`ledger/session.py:64-145`、`.planning/research/ARCHITECTURE.md:263-269`。 |

**Installation:**
```bash
uv add 'aiosqlite==0.22.1'
```

**Version verification:**
```bash
python3 -m pip index versions aiosqlite
# aiosqlite (0.22.1) — verified 2026-07-23
```

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | slopcheck | Disposition |
|---|---|---:|---:|---|---|---|
| `aiosqlite==0.22.1` | PyPI | Not independently retrieved | Not independently retrieved | `github.com/omnilib/aiosqlite` [CITED: aiosqlite.omnilib.dev/en/stable/] | OK | Approved |

**Packages removed due to slopcheck [SLOP] verdict:** none.  
**Packages flagged as suspicious [SUS]:** none.

[VERIFIED: npm registry] `slopcheck install aiosqlite` reported `OK`; its follow-on local `pip` executable invocation failed after the verdict, but did not invalidate the completed check. PyPI version verification independently confirms `0.22.1`. Package recommendation is additionally supported by locked user decision and official aiosqlite documentation.

## Architecture Patterns

### System Architecture Diagram

```text
Anthropic Messages request
  │ body metadata/user fields only
  ▼
ingress/messages.py
  │ await store.context_for_request(identity)
  ▼
GatewayRequest(session_id)
  │
  ├── gateway.complete()
  │     └─ UsageAggregator → await store.append_finalized(safe turn)
  │
  └── gateway.stream() → orchestrate_stream()
        └─ terminal message_stop → await store.append_finalized(safe turn)
                                      │
                                      ▼
                          SessionStore protocol
                          ├─ MemorySessionStore (tests/ephemeral)
                          └─ SQLiteSessionStore (default)
                                ├─ open: PRAGMA + versioned migration
                                ├─ short write/read transactions
                                └─ close: FastAPI lifespan teardown

CLI: ledger sessions / ledger session <gateway_session_id>
  └─ open configured SQLite store → redacted read model → stdout
```

[VERIFIED: repository source] only successful non-stream `complete()` and streaming `message_stop` currently finalize ledger state; retain that terminal-only semantic in both backends. Do not create Phase 7 reservation/settlement tables or behavior here. 来源：`services/gateway.py:359-377`、`services/streaming.py:258-275`、`06-CONTEXT.md:11-14`。

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── app.py                     # constructs default store and owns lifespan
├── cli.py                     # ledger inspection command registration
├── config/settings.py         # LedgerConfig backend/path settings
├── ledger/
│   ├── base.py                # SessionStore protocol, contexts, safe read/write DTOs
│   ├── memory.py              # async v1-semantic bounded in-memory backend
│   ├── sqlite.py              # SQLite connection, schema version and read models
│   └── session.py             # compatibility re-exports or retire after callers migrate
└── services/
    ├── gateway.py             # await finalized non-stream append
    └── streaming.py           # await terminal stream append

tests/
├── test_session_store_memory.py
├── test_session_store_sqlite.py
├── test_session_store_lifecycle.py
└── test_ledger_cli.py
```

### Pattern 1: Small async port with explicit safe DTOs

**What:** define a `@runtime_checkable`/structural async `SessionStore` protocol whose methods express only current phase needs: `open()`, `close()`, `context_for_request()`, `append_finalized()`, `list_sessions()`, and `session_usage_summary()`. Make `LedgerContext`, `LedgerEntry`/safe turn record and CLI projection immutable/slotted DTOs, independent of aiosqlite types.

**When to use:** all ingress, gateway, streaming and CLI interactions with ledger state.

**Example:**
```python
class SessionStore(Protocol):
    async def open(self) -> None: ...
    async def close(self) -> None: ...
    async def context_for_request(
        self, metadata_identity: Mapping[str, Any], *, inbound_headers: Mapping[str, Any] | None = None
    ) -> LedgerContext: ...
    async def append_finalized(
        self, session_id: str | None, transcript: Mapping[str, Any], usage_summary: Mapping[str, Any],
        advisor_correlations: Sequence[Mapping[str, Any]] | None = None,
        provider_metadata: Mapping[str, Any] | None = None,
    ) -> None: ...
```

[VERIFIED: repository source] the shape deliberately preserves today’s `context_for_request()` and `append_finalized()` semantics, including stateless requests and provider metadata allowlisting. 来源：`ledger/session.py:87-123,173-191`。

### Pattern 2: Safe records before persistence, never raw payload columns

**What:** construct one sanitized finalized-turn record before dispatching to either backend. Reuse `_safe_provider_metadata()` semantics and `redact_value()` for nested serializable values; reject/strip raw headers, raw provider payload and raw prompt/content fields instead of storing them as “redacted later”.

**When to use:** every store write and every CLI serialization path.

**Example:**
```python
safe_turn = FinalizedTurn(
    transcript_summary=redact_value(dict(transcript_summary)),
    usage_summary=redact_value(dict(usage_summary)),
    provider_metadata=_safe_provider_metadata(provider_metadata or {}),
)
await store.append_finalized(session_id, safe_turn)
```

[VERIFIED: repository source] current code’s allowlist only retains provider/model/provider_roles, while `redact_value()` treats `authorization`, `token`, `secret`, `prompt`, `messages`, `content`, and provider payload keys as sensitive. Preserve the stricter allowlist as the principal boundary; redaction is defense in depth. 来源：`ledger/session.py:173-191`、`observability/logging.py:19-99`。

### Pattern 3: Versioned migration under a short startup transaction

**What:** `SQLiteSessionStore.open()` connects, enables required pragmas, reads a single schema version row, and applies ordered in-repo DDL migrations transactionally until it reaches the supported version. Schema should include `schema_version`, `sessions` and append-only `finalized_turns` tables. For PERS-02, session-level cumulative usage should be computed deterministically from finalized turn summaries or atomically maintained in session columns; plan must choose and test one source of truth.

**When to use:** every SQLite open, including a new empty file and a reopened existing file.

**Example:**
```python
await connection.execute("PRAGMA foreign_keys = ON")
await connection.execute("PRAGMA busy_timeout = 5000")
await connection.execute("BEGIN")
try:
    await apply_pending_migrations(connection)
    await connection.commit()
except Exception:
    await connection.rollback()
    raise
```

[CITED: aiosqlite.omnilib.dev/en/stable/] aiosqlite operations are queued per connection and transaction completion requires explicit `await db.commit()`; this supports a short explicit migration/write transaction. [ASSUMED] `5000` milliseconds is a reasonable initial busy timeout, but user confirmation is needed if a policy value beyond the locked “busy timeout required” decision must be frozen.

### Pattern 4: Lifespan-owned default store with injected test double

**What:** app factory chooses an injected `SessionStore` when supplied; otherwise it constructs the config-owned SQLite store. A FastAPI lifespan opens it before requests and closes it after all requests. Tests needing application lifecycle must use `with TestClient(app)`.

**When to use:** ASGI runtime and integration tests.

**Example:**
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    await app.state.ledger.open()
    try:
        yield
    finally:
        await app.state.ledger.close()

app = FastAPI(title="Anthropic Messages-compatible Gateway", lifespan=lifespan)
```

[CITED: fastapi.tiangolo.com/advanced/events/] code before `yield` runs at startup and code after it runs at shutdown; supplying lifespan makes startup/shutdown handlers mutually exclusive. [CITED: fastapi.tiangolo.com/advanced/testing-events/] `with TestClient(app)` triggers lifespan startup and teardown in tests.

### Suggested SQLite read/write schema

```text
schema_version(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)
sessions(
  gateway_session_id TEXT PRIMARY KEY,
  lookup_key TEXT NOT NULL UNIQUE,
  session_id_source TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
)
finalized_turns(
  id INTEGER PRIMARY KEY,
  gateway_session_id TEXT NOT NULL REFERENCES sessions(gateway_session_id),
  turn_number INTEGER NOT NULL,
  transcript_summary_json TEXT NOT NULL,
  usage_summary_json TEXT NOT NULL,
  provider_metadata_json TEXT NOT NULL,
  advisor_correlations_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(gateway_session_id, turn_number)
)
```

[ASSUMED] This normalized minimal schema is recommended because it preserves safe per-turn audit history and supports a session list plus aggregate usage without storing raw prompts. The Phase 6 planner should lock exact columns/JSON encoding only after matching all current `LedgerEntry` assertions.

### Anti-Patterns to Avoid

- **Keep `SessionLedger` synchronous and put file I/O inside it:** [VERIFIED: repository source] this forces blocking/implementation leakage into ingress and gateway and cannot offer a lifecycle-owned durable backend. Use awaited protocol calls instead. 来源：`app.py:17-41`、`gateway.py:367-377`。
- **Hold `BEGIN` across provider `await` or an SSE iterator:** [CITED: aiosqlite.omnilib.dev/en/stable/] queued operations on one connection will serialize behind that transaction; reserve transactions for resolve/create, migration and finalized append only.
- **Persist incoming headers, provider raw response/payload, or canonical content without a safe projection:** [VERIFIED: repository source] existing contract expressly discards raw values and tests enforce no secret in repr. 来源：`ledger/session.py:23-41`、`tests/test_session_ledger.py:47-64`。
- **Accept `x-gateway-session-id` or any client header as a session selector:** [VERIFIED: repository source] v1 contract rejects header routing; retain body-only safe identity. 来源：`tests/test_session_ledger.py:34-45,97-106`。
- **Implement Phase 7 budgeting in PERS tables/workflow:** [VERIFIED: repository source] enforcement is explicitly deferred; PERS only needs recoverable usage/session records upon which Phase 7 can build. 来源：`06-CONTEXT.md:11-14,62-67`。

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---|---|---|---|
| Async SQLite worker/thread bridge | custom `sqlite3` executor/lock wrapper | `aiosqlite==0.22.1` | [CITED: aiosqlite.omnilib.dev/en/stable/] it already provides an async interface and serializes work per connection through a shared request queue. |
| ASGI resource startup/shutdown orchestration | ad hoc globals or unpaired startup/shutdown logic | FastAPI `lifespan` + `asynccontextmanager` | [CITED: fastapi.tiangolo.com/advanced/events/] it couples resource acquisition and cleanup in one supported lifecycle mechanism. |
| Secret filtering | a second ledger-only regex redactor | `observability.logging.redact_value` plus current provider metadata allowlist | [VERIFIED: repository source] central implementation already handles nested sensitive keys and text. 来源：`observability/logging.py:52-107`。 |
| Migration framework | Alembic/ORM migration stack | ordered in-repo DDL functions + schema version table | [VERIFIED: repository source] locked scope forbids ORM/Alembic and needs only local versioned DDL. 来源：`06-CONTEXT.md:20-23`。 |

**Key insight:** persistence is a domain boundary, not a serialization detail. Keep all data shaping/redaction above the backend and all SQL below the port so memory parity, reopen recovery and Phase 7 storage evolution remain testable.

## Common Pitfalls

### Pitfall 1: Async port conversion misses one terminal writer
**What goes wrong:** non-streaming calls persist through SQLite but streaming calls still use a sync in-memory path, or stream completion is not awaited before the response iterator ends.

**Why it happens:** two existing finalization sites live in different modules.

**How to avoid:** change both `gateway.complete()` and `orchestrate_stream()` in one planned migration; use a protocol method that both await; test non-stream and `message_stop` recovery separately.

**Warning signs:** `grep append_finalized` finds non-awaited calls; restart test passes for non-stream only.

[VERIFIED: repository source] the two writers are `services/gateway.py:367-377` and `services/streaming.py:263-274`.

### Pitfall 2: TestClient never runs lifespan
**What goes wrong:** direct `TestClient(app)` construction creates a client that appears to work with an injected memory store, but migrations/open/close are never tested for SQLite.

**How to avoid:** use `with TestClient(app) as client:` for lifespan integration tests and assert a store is open inside / closed after the block.

[CITED: fastapi.tiangolo.com/advanced/testing-events/] context-managed TestClient executes lifespan startup and teardown.

### Pitfall 3: SQLite tests leak files or state across tests
**What goes wrong:** one database location shared across tests creates order dependence, stale rows, or a repository `.db` artifact.

**How to avoid:** each SQLite test receives `tmp_path / "ledger.db"`, explicitly closes the store, and verifies only that temporary directory; never point defaults at the repository root in tests.

[VERIFIED: repository source] project test fixtures already use pytest fixture injection and fixture-first fake provider tests, so `tmp_path` isolation fits the existing suite. 来源：`tests/conftest.py:45-162`。

### Pitfall 4: Migration non-idempotence or unsupported-version overwrite
**What goes wrong:** reopen re-runs DDL destructively, or a newer database is silently “downgraded”.

**How to avoid:** test first open, close/reopen with no changes, upgrade from a fixture at each previous supported version, and reject a database version greater than supported without modification.

[ASSUMED] exact historical-version fixture count depends on the initial schema/migration sequence chosen in implementation; at minimum lock v0 empty DB → v1 schema and future-version rejection.

### Pitfall 5: “Redacted” data still stores sensitive content
**What goes wrong:** raw `content`, tool arguments, headers, or a nested provider payload is JSON-encoded before the sanitizer runs; a CLI reads it faithfully and leaks it.

**How to avoid:** make persisted write DTOs impossible to construct from raw request/provider objects, use the existing explicit provider metadata allowlist, apply central redaction at the boundary, and inspect raw SQLite rows in negative tests.

[VERIFIED: repository source] content/prompt-like keys and secret strings are redacted centrally, while current ledger tests explicitly pass secret headers/payloads and assert they are absent. 来源：`observability/logging.py:31-99`、`tests/test_session_ledger.py:47-94`。

### Pitfall 6: CLI opens an arbitrary store or prints rich internal records
**What goes wrong:** inspection config/path diverges from serving config, CLI needs provider secrets, or it serializes `__dict__` with new internal fields.

**How to avoid:** reuse `load_settings()` and one `SQLiteSessionStore` read-model construction path; select fields explicitly and run `redact_value()` immediately before printing. Add a missing/no-session exit contract without disclosing lookup-key details unless safely redacted.

[VERIFIED: repository source] current CLI already calls `load_settings()` and returns structured success/failure exit codes. 来源：`cli.py:15-40`。

## Code Examples

### Open/migrate/close store via app lifespan
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI

@asynccontextmanager
async def lifespan(app: FastAPI):
    await app.state.ledger.open()
    try:
        yield
    finally:
        await app.state.ledger.close()

app = FastAPI(lifespan=lifespan)
```

Source: [FastAPI lifespan events](https://fastapi.tiangolo.com/advanced/events/).

### Reopen fixture with project-native async test runner
```python
@pytest.mark.asyncio
async def test_sqlite_reopen_recovers_session_usage(tmp_path: Path) -> None:
    database_path = tmp_path / "ledger.db"
    first = SQLiteSessionStore(database_path)
    await first.open()
    context = await first.context_for_request({"thread_id": "thread-123"})
    await first.append_finalized(context.gateway_session_id, safe_turn)
    await first.close()

    reopened = SQLiteSessionStore(database_path)
    await reopened.open()
    recovered = await reopened.context_for_request({"thread_id": "thread-123"})
    assert recovered.gateway_session_id == context.gateway_session_id
    assert (await reopened.session_usage_summary(context.gateway_session_id)).total_tokens == 42
    await reopened.close()
```

[VERIFIED: repository source] `pytest.mark.asyncio` is supported by the repository’s local hook rather than `pytest-asyncio`. Source: `tests/conftest.py:28-42`.

### Context-managed FastAPI lifecycle test
```python
with TestClient(create_app(settings=settings)) as client:
    response = client.post("/v1/messages", json=body)
    assert response.status_code == 200
# lifespan teardown has closed the configured store
```

Source: [FastAPI testing lifespan events](https://fastapi.tiangolo.com/advanced/testing-events/).

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|---|---|---|---|
| `SessionLedger` synchronous process-local dict | async `SessionStore` with memory parity and SQLite default | Phase 6 | [VERIFIED: repository source] required to make prior session usage recoverable after process restart. 来源：`ledger/session.py:64-145`、`.planning/REQUIREMENTS.md:24-27`。 |
| `FastAPI(...)` without lifecycle resource management | `FastAPI(lifespan=...)` | Phase 6 | [CITED: fastapi.tiangolo.com/advanced/events/] makes store ownership/open/close explicit. |
| Current total test count treated as v1 baseline | frozen v1 168 fixture baseline plus additive suite count | Phase 5 onward | [VERIFIED: repository source] the current total is 188, while fixture baseline remains immutable. 来源：`05-VERIFICATION.md:34,77,93`、current pytest result. |

**Deprecated/outdated:**
- [CITED: fastapi.tiangolo.com/advanced/events/] FastAPI `startup`/`shutdown` event handlers are not the selected pattern here; do not mix them with the new lifespan handler.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|---|---|---|
| A1 | A 5000 ms SQLite `busy_timeout` is the initial appropriate value. | Architecture Pattern 3 | Could be too short/long for local operating conditions; requirement only locks that a timeout exists. |
| A2 | Suggested `sessions` + append-only `finalized_turns` schema and JSON projections are the best minimal form. | Architecture Patterns | Exact current `LedgerEntry` parity or Phase 7 needs may favor different columns. |
| A3 | At minimum migration fixtures should cover v0→v1 and future-version rejection. | Common Pitfall 4 | Migration testing scope may need expansion after the DDL version sequence is finalized. |

## Open Questions

1. **Should SQLite remain the unconditional runtime default when no explicit DB path is configured?**
   - What we know: [VERIFIED: repository source] locked decision says SQLite is the default and its path is config-owned, but current `LedgerConfig` has only identity fields and `max_entries`. 来源：`06-CONTEXT.md:20-23`、`config/settings.py:53-59`。
   - What's unclear: the exact safe default path and whether a config selector for explicit memory mode is desired.
   - Recommendation: planner should add `ledger.database_path` with a documented local default outside source/test fixtures; retain injected `MemorySessionStore` for tests. Do not silently fall back to memory when production SQLite open/migration fails.

2. **What is the exact CLI spelling and identifier exposure policy?**
   - What we know: [VERIFIED: repository source] required outputs are session list and one-session usage aggregate, and existing CLI uses argparse. 来源：`.planning/REQUIREMENTS.md:24-27`、`cli.py:15-40`。
   - What's unclear: whether `lookup_key` is operator-visible or only `gateway_session_id` should be shown.
   - Recommendation: choose `ledger sessions` and `ledger session <gateway_session_id>`; list only generated session ID, timestamps and aggregate usage by default, redacting/hiding lookup key.

3. **Should session cumulative usage be materialized or aggregated from turns?**
   - What we know: PERS requires recovery and CLI aggregate, but Phase 7 enforcement is deferred.
   - What's unclear: the desired future write/read tradeoff.
   - Recommendation: keep append-only safe turn records as source of truth and aggregate with SQL for Phase 6 unless targeted measurements prove a need for materialized totals; this avoids premature budget-state semantics. [ASSUMED]

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|---|---|---:|---:|---|
| Python | runtime/tests | ✓ | 3.14.6 | — |
| `uv` project environment | install/test commands | ✓ | project environment resolved | — |
| `aiosqlite` PyPI package | SQLite async store | ✓ registry-visible | 0.22.1 | none; this is the locked dependency |
| FastAPI/TestClient | lifespan integration | ✓ project dependency | installed in `.venv` | — |
| SQLite runtime | `aiosqlite` backend | ✓ [ASSUMED] | Python bundled sqlite not separately version-probed | none expected for CPython environment |

**Missing dependencies with no fallback:** none identified.  
**Missing dependencies with fallback:** none identified.

## Validation Architecture

### Test Framework

| Property | Value |
|---|---|
| Framework | pytest (project-local async hook; no `pytest-asyncio`) [VERIFIED: repository source] |
| Config file | `pyproject.toml` [VERIFIED: repository source] |
| Quick run command | `uv run pytest -q tests/test_session_store_memory.py tests/test_session_store_sqlite.py tests/test_ledger_cli.py -x` [ASSUMED: files to create in Wave 0] |
| Full suite command | `uv run pytest -q` [VERIFIED: repository source] |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|---|---|---|---|---|
| PERS-01 | Awaitable protocol; memory backend preserves identity, stateless/header rejection, max-entry eviction and safe metadata behavior | unit | `uv run pytest -q tests/test_session_store_memory.py -x` | ❌ Wave 0 |
| PERS-01 | Gateway non-stream and stream finalizers await the injected store | integration | `uv run pytest -q tests/test_gateway_seam.py tests/test_advisor_orchestration.py -x` | ✅ extend |
| PERS-02 | Close/reopen DB restores same gateway session ID and cumulative usage | async integration | `uv run pytest -q tests/test_session_store_sqlite.py -x` | ❌ Wave 0 |
| PERS-02 | App lifespan opens/migrates/closes configured default SQLite store | FastAPI integration | `uv run pytest -q tests/test_session_store_lifecycle.py -x` | ❌ Wave 0 |
| PERS-03 | Raw DB rows and CLI output exclude header/token/secret/prompt/content/provider payload; migrations are idempotent and future version rejects | unit/integration | `uv run pytest -q tests/test_session_store_sqlite.py tests/test_ledger_cli.py -x` | ❌ Wave 0 |
| PERS-04 | `ledger sessions` and `ledger session` return redacted list/aggregate and useful absent-session failure | CLI integration | `uv run pytest -q tests/test_ledger_cli.py -x` | ❌ Wave 0 |
| SEAM-02 invariant | Frozen v1 baseline and all additive regressions remain green | full regression | `uv run pytest -q` | ✅ |

### Sampling Rate

- **Per task commit:** targeted store/CLI tests plus `uv run pytest -q tests/test_gateway_seam.py tests/test_advisor_orchestration.py -x`.
- **Per wave merge:** `uv run pytest -q`.
- **Phase gate:** full suite green; frozen 168-test golden baseline content remains unchanged, while current full-suite count is allowed to grow beyond its verified current 188 tests only with additive, justified coverage.

### Wave 0 Gaps

- [ ] `tests/test_session_store_memory.py` — v1 semantic parity contract for async memory backend.
- [ ] `tests/test_session_store_sqlite.py` — DDL, migrations, reopen recovery, raw-row redaction and per-test `tmp_path` DB isolation.
- [ ] `tests/test_session_store_lifecycle.py` — lifespan open/close ownership via context-managed `TestClient`.
- [ ] `tests/test_ledger_cli.py` — list/detail CLI read models, output redaction and failure exit codes.
- [ ] Extend existing direct gateway/stream tests to prove both finalizers call the new async port exactly once.
- [x] No framework install gap — pytest async execution is supplied by `tests/conftest.py`.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---|---|---|
| V2 Authentication | yes | [VERIFIED: repository source] retain gateway auth and never store authorization header. 来源：`ingress/messages.py:145-156`、`ledger/session.py:23-41`。 |
| V3 Session Management | yes | [VERIFIED: repository source] derive identity only from configured request body metadata/user fields; generated session IDs are never ingress-controlled. 来源：`ledger/session.py:74-103,148-170`。 |
| V4 Access Control | yes | [ASSUMED] local CLI access inherits operating-system access to the configured DB; do not expose ledger inspection as an unauthenticated HTTP route. |
| V5 Input Validation | yes | [VERIFIED: repository source] settings validation and scalar-only identity extraction prevent nested identity objects from becoming keys. 来源：`config/settings.py:73-97`、`ledger/session.py:126-170`。 |
| V6 Cryptography | no | [VERIFIED: repository source] this phase does not introduce cryptographic operations; never hand-roll encryption as an incidental persistence feature. |

### Known Threat Patterns for SQLite ledger

| Pattern | STRIDE | Standard Mitigation |
|---|---|---|
| Client-forged session selector header | Spoofing | [VERIFIED: repository source] ignore inbound header for ledger identity; derive from configured body fields only. 来源：`tests/test_session_ledger.py:34-45`。 |
| Raw secret/prompt persisted in DB/backup | Information Disclosure | [VERIFIED: repository source] safe DTO allowlist plus central `redact_value`; raw database row negative tests. 来源：`ledger/session.py:173-191`、`observability/logging.py:83-99`。 |
| Dangling turns after migration/write exception | Tampering / Reliability | [CITED: aiosqlite.omnilib.dev/en/stable/] short transaction with explicit commit/rollback; migration recovery fixtures. |
| SQLite foreign-key violations | Tampering / Integrity | [VERIFIED: repository source] locked `PRAGMA foreign_keys=ON` decision and FK from turns to sessions. 来源：`06-CONTEXT.md:20-23`。 |
| Multi-worker lock contention | Denial of Service / Reliability | [VERIFIED: repository source] v2.0 excludes multi-worker shared SQLite; busy timeout is required but is not evidence of supported multi-process deployment. 来源：`06-CONTEXT.md:62-67`、`.planning/REQUIREMENTS.md:67-70`。 |

## Sources

### Primary (HIGH confidence)
- [Repository `SessionLedger`](../../../../src/llm_gateway_advisor/ledger/session.py) — current identity, safe record and bounded-memory semantics.
- [Repository gateway service](../../../../src/llm_gateway_advisor/services/gateway.py) — non-stream usage aggregation/finalization point.
- [Repository streaming service](../../../../src/llm_gateway_advisor/services/streaming.py) — stream terminal finalization point.
- [Repository app factory](../../../../src/llm_gateway_advisor/app.py) — existing no-lifespan store construction.
- [Repository settings](../../../../src/llm_gateway_advisor/config/settings.py) and [CLI](../../../../src/llm_gateway_advisor/cli.py) — configuration and argparse conventions.
- [FastAPI lifespan events](https://fastapi.tiangolo.com/advanced/events/) — async context-manager lifecycle semantics and handler exclusivity.
- [FastAPI lifespan testing](https://fastapi.tiangolo.com/advanced/testing-events/) — context-managed TestClient lifecycle execution.
- [aiosqlite documentation](https://aiosqlite.omnilib.dev/en/stable/) — per-connection worker/queue and explicit transaction commit behavior.
- PyPI `pip index versions aiosqlite` executed 2026-07-23 — current version `0.22.1`.

### Secondary (MEDIUM confidence)
- [Phase 6 context](06-CONTEXT.md) — user-locked storage, safety, CLI and scope decisions.
- [Architecture research](../../research/ARCHITECTURE.md) — async storage-port ordering and integration boundary.
- [Persistence pitfalls research](../../research/PITFALLS.md) — SQLite long-transaction, lifecycle and redaction failure modes.

### Tertiary (LOW confidence)
- None beyond explicitly listed assumptions.

## Metadata

**Confidence breakdown:**
- Standard stack: **HIGH** — package/version verified against PyPI, official docs, locked decision and legitimacy audit.
- Architecture: **HIGH** — all ledger call sites and lifecycle/config/CLI anchors read in current repository; FastAPI/aiosqlite behavior documented officially.
- Pitfalls: **HIGH** — derived from current two finalization paths, existing redaction tests and official lifecycle/transaction behavior; exact schema/timing parameters explicitly marked assumed.

**Research date:** 2026-07-23  
**Valid until:** 2026-08-22 for stable local persistence stack; recheck package/docs before implementation if delayed.
