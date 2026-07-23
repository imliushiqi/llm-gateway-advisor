---
phase: 06-durable-session-ledger
verified: 2026-07-23T05:02:39Z
status: passed
score: 5/5 must-haves verified
overrides_applied: 0
---

# Phase 6: Durable Session Ledger — Verification Report

**Phase Goal:** Operator 可使用默认 SQLite ledger 安全检视 session，并在 gateway 重启后恢复同一 session 的 usage 与预算累计。
**Verified:** 2026-07-23T05:02:39Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
| --- | --- | --- | --- |
| 1 | async `SessionStore` 契约 + MemorySessionStore（v1 语义）+ 默认 SQLiteSessionStore 存在且被 gateway 使用 | ✓ VERIFIED | `base.py:75` `SessionStore` Protocol (open/close/context_for_request/context_for/append_finalized/list_sessions/session_usage_summary 全 async)；`memory.py:59` `MemorySessionStore`；`sqlite.py:35` `SQLiteSessionStore`；`app.py:58-61` 默认按 settings 选 `SQLiteSessionStore`，`app.py:32-38` lifespan 在请求前 `await open()`、shutdown 后 `await close()` |
| 2 | 重启/reopen SQLite 后同一 session identity 的记录/usage 恢复 — 有 fixture/test 验证 | ✓ VERIFIED | `tests/test_session_store_sqlite.py:38-77` close/reopen 后断言 `recovered.gateway_session_id == initial` 且 usage 聚合 = 2 turn 之和 (9/14/23)；`tests/test_session_store_lifecycle.py:43-66` 两个独立 app/TestClient 复用同一 DB 恢复 session+usage。离线 CLI 端到端抽查亦确认跨 open/close 恢复 |
| 3 | 落盘仅 redaction 后 canonical 数据（无 raw headers/secrets），schema 有版本与迁移路径 | ✓ VERIFIED | `base.py:107-131` `safe_record_value` 剔除 authorization/api_key/secret/content/messages/provider_payload 字段，`safe_provider_metadata` 仅留 provider/model/roles；`sqlite.py:319-320` `_safe_json` 落盘前再 `redact_value`；`sqlite.py:245-269` `_migrate` 有 `schema_version` 表 + 有序 DDL + 未来版本 `raise ValueError`（line 256-259）；`tests/test_session_store_sqlite.py:113-163` 直接 `sqlite3` 读 raw JSON 列断言 secrets 全部缺失 |
| 4 | CLI 可列出 sessions / 查看单 session usage 汇总，输出 redacted | ✓ VERIFIED | `cli.py:27-33` 注册 `ledger sessions` 与 `ledger session <gateway_session_id>` 子命令；`cli.py:89-115` 复用 `load_settings` 同一 `database_path`，仅调 `list_sessions()`/`session_usage_summary()` 公共 read-model，`cli.py:85` 输出前 `redact_value`；`cli.py:69-83` memory backend/unknown session 返回非零码无 traceback。`tests/test_ledger_cli.py` + 离线端到端抽查（4/6/10 聚合，secret 零泄漏，unknown=exit1，memory=exit1）全部通过 |
| 5 | `uv run pytest -q` 全绿（204 passed），v1.0 golden fixtures 未修改 | ✓ VERIFIED | `uv run pytest -q` → `204 passed`；`git diff --exit-code -- tests/fixtures .planning/milestones/v1.0-phases/phase-0/fixtures` exit 0 无输出 |

**Score:** 5/5 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
| --- | --- | --- | --- |
| `src/llm_gateway_advisor/ledger/base.py` | async storage DTO + SessionStore protocol | ✓ VERIFIED | frozen/slotted DTOs（LedgerContext/FinalizedTurn/SessionListItem/SessionUsageSummary）+ runtime_checkable Protocol；无 FastAPI/aiosqlite/ingress 依赖 |
| `src/llm_gateway_advisor/ledger/memory.py` | async v1-compatible MemorySessionStore | ✓ VERIFIED | body-only identity、header 忽略（`context_for_request:93` `del inbound_headers`）、FIFO eviction（`_evict_oldest_if_needed:159`）、safe write；`tests/test_session_store_memory.py:90-102` 验证 reuse 不耗容量 + 最旧驱逐 |
| `src/llm_gateway_advisor/ledger/sqlite.py` | versioned async SQLiteSessionStore | ✓ VERIFIED | foreign_keys/busy_timeout（`:51-52`）、versioned DDL 迁移、fail-closed 未来版本、SQL usage 聚合（`_usage_for_session:293-311`）|
| `src/llm_gateway_advisor/ledger/session.py` | 同步向后兼容 adapter | ✓ VERIFIED | `SessionLedger(MemorySessionStore)` 保留 sync 方法 + `metadata_identity_from_body` 导出 |
| `src/llm_gateway_advisor/app.py` | lifespan-owned store 工厂与 teardown | ✓ VERIFIED | `create_app` 默认 `SQLiteSessionStore`，`asynccontextmanager lifespan` open/close（`:32-38`）|
| `src/llm_gateway_advisor/config/settings.py` | validated ledger backend + database_path | ✓ VERIFIED | `LedgerConfig.backend: Literal["sqlite","memory"]="sqlite"`（`:57`）、config-owned `~/.local/share/llm-gateway-advisor/ledger.db` 默认路径（`:58`）|
| `src/llm_gateway_advisor/cli.py` | ledger sessions/session 命令 | ✓ VERIFIED | argparse 子命令、read-model 查询、`redact_value` 输出、安全非零诊断 |
| `pyproject.toml` / `uv.lock` | pinned aiosqlite==0.22.1 | ✓ VERIFIED | `pyproject.toml:23` `aiosqlite==0.22.1`，lockfile hash 已锁，无 ORM/Alembic |
| `tests/test_session_store_memory.py` / `test_session_store_sqlite.py` / `test_session_store_lifecycle.py` / `test_ledger_cli.py` | offline parity/reopen/redaction/CLI 契约 | ✓ VERIFIED | 4 个测试文件均实质断言行为，非 stub |

### Key Link Verification

| From | To | Via | Status | Details |
| --- | --- | --- | --- | --- |
| `app.py` | `ledger/sqlite.py` | lifespan 创建并 open 默认 SQLiteSessionStore | WIRED | `app.py:30,34,61` |
| `ingress/messages.py` | `ledger/base.py` | `await ledger.context_for_request` 解析 body identity | WIRED | `messages.py:178,266` |
| `services/gateway.py` | `ledger/base.py` | 终端非流 `await append_finalized` | WIRED | `gateway.py:368-378`（仅 `session_id` 非空时）|
| `services/streaming.py` | `ledger/base.py` | 终端 `message_stop` 后 `await append_finalized` | WIRED | `streaming.py:202-204,258-274`（仅 `finalized` 时）|
| `cli.py` | `config/settings.py` + `ledger/sqlite.py` | `load_settings` 同一 DB + read-model open/query/close | WIRED | `cli.py:64,75,92-115` |
| `ledger/sqlite.py` | `observability/logging.py` | `redact_value` 在 JSON 编码与输出前 | WIRED | `sqlite.py:22,320`；`cli.py:18,85` |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| --- | --- | --- | --- | --- |
| SQLite `session_usage_summary` | usage_summary | `finalized_turns.usage_summary_json` 经 SQL `SUM(json_extract)` 聚合 | Yes（跨 turn 累加 input/output/total tokens）| ✓ FLOWING |
| CLI `ledger sessions` 输出 | sessions[].usage_summary | `store.list_sessions()` → `_usage_for_session` | Yes（真实聚合值，抽查 4/6/10）| ✓ FLOWING |
| 重启恢复 | recovered gateway_session_id | reopen 后 `sessions.lookup_key` 匹配 | Yes（同一 gw_ ID）| ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| --- | --- | --- | --- |
| 全量回归 | `uv run pytest -q` | `204 passed` | ✓ PASS |
| Golden fixtures 未改 | `git diff --exit-code -- tests/fixtures .planning/milestones/v1.0-phases/phase-0/fixtures` | exit 0 无输出 | ✓ PASS |
| CLI 子命令注册 | `cli --help` | `{validate-config,ledger}` 含 ledger | ✓ PASS |
| CLI list + redaction | `cli ledger sessions <cfg>`（seed 含 SECRET-PROMPT/Bearer/api_key）| exit 0，输出仅 `gw_` ID + 聚合 usage，secret 0 泄漏 | ✓ PASS |
| CLI 单 session 聚合 | `cli ledger session <id> <cfg>` | exit 0，`{4,6,10}` | ✓ PASS |
| CLI unknown session | `cli ledger session gw_unknown <cfg>` | `ledger session not found`，exit 1 | ✓ PASS |
| CLI memory backend | `cli ledger sessions <mem-cfg>` | `requires the configured sqlite backend`，exit 1 | ✓ PASS |
| 文档化 commit | `git cat-file -e` 8 个 commit（ac8fd90 d399f41 587b5da 8b77ec8 5063dd8 e0af03d 40d4c1b 35e937e）| 全部存在，subject 匹配 | ✓ PASS |

### Probe Execution

无 `scripts/*/tests/probe-*.sh` 契约声明；本 phase 以 `uv run pytest`（204 passed）与离线 CLI 端到端抽查作为等价可运行验证，均通过。

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| --- | --- | --- | --- | --- |
| PERS-01 | 06-01, 06-02, 06-03 | async SessionStore 接口 + Memory（v1 语义）+ 默认 SQLite 两个 backend | ✓ SATISFIED | base.py Protocol；memory.py；sqlite.py；app.py 默认 SQLite |
| PERS-02 | 06-02, 06-03 | 重启后同一 identity 的 usage/记录可从 SQLite 恢复，有 fixture 验证 | ✓ SATISFIED | test_session_store_sqlite.py:38 reopen 恢复 test；test_session_store_lifecycle.py:43 双 app 恢复 test |
| PERS-03 | 06-01, 06-02, 06-04 | 持久化仅 redaction canonical，schema 带版本与迁移 | ✓ SATISFIED | safe_record_value/safe_provider_metadata 字段剔除；_safe_json redact_value；schema_version + 迁移；raw-row 负向 test |
| PERS-04 | 06-04 | CLI 检视 ledger（列表/单 session usage），输出 redacted | ✓ SATISFIED | cli.py ledger sessions/session；redact_value；test_ledger_cli.py |

无 ORPHANED requirement：REQUIREMENTS.md traceability 表将 PERS-01..04 全部映射至 Phase 6，且 4 个 PLAN 的 `requirements:` 字段合计恰好覆盖 PERS-01..04。

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| --- | --- | --- | --- | --- |
| — | — | 无 TBD/FIXME/XXX、无 placeholder/coming-soon、无 `return None` stub、无 hardcoded 空数据 | — | Phase 06 全部 modified 文件 grep 零命中 |

### Human Verification Required

无。本 phase 全部为后端持久化与离线 CLI，所有行为已通过 offline pytest（204 passed）与端到端 CLI 抽查程序化验证，无视觉/实时/外部服务依赖。默认 DB 路径为本地 `~/.local/share/llm-gateway-advisor/ledger.db`（local-first），多 worker 共享 SQLite 已在 REQUIREMENTS 显式 deferred（OTH-02，非本 phase gap）。

### Gaps Summary

无 gap。5 项 success criteria 全部在真实代码中验证通过，4 项 requirement 全部 SATISFIED，关键接链全部 WIRED 且数据真实流动，无 debt marker，无 stub，无需人工验证项。

phase goal 中「预算累计」由 token usage 聚合恢复（input/output/total 跨 turn 累加）满足；硬性预算 enforcement（reservation/settlement）显式属于 Phase 7（BUDG），REQUIREMENTS traceability 正确标记为 Pending，不是本 phase gap。

---

_Verified: 2026-07-23T05:02:39Z_
_Verifier: Claude (gsd-verifier)_
