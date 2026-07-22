---
phase: 06-durable-session-ledger
plan: 03
subsystem: api
tags: [python, fastapi, lifespan, sqlite, session-ledger, async]

requires:
  - phase: 06-durable-session-ledger
    provides: async SessionStore protocol and versioned SQLite backend
provides:
  - Configured SQLite-default and explicit memory session-store selection
  - FastAPI lifespan-owned session-store open and close lifecycle
  - Awaited body-derived session context and terminal finalization writers
affects: [06-04, durable-session-ledger, hard-budget-enforcement]

tech-stack:
  added: []
  patterns: [lifespan-owned async resource, config-owned local database path, awaited terminal persistence]

key-files:
  created:
    - tests/test_session_store_lifecycle.py
  modified:
    - config/gateway.example.yaml
    - src/llm_gateway_advisor/config/settings.py
    - src/llm_gateway_advisor/app.py
    - src/llm_gateway_advisor/ingress/messages.py
    - src/llm_gateway_advisor/services/gateway.py
    - src/llm_gateway_advisor/services/streaming.py
    - src/llm_gateway_advisor/ledger/sqlite.py
    - tests/test_gateway_seam.py
    - tests/test_advisor_orchestration.py
    - tests/test_config_settings.py

key-decisions:
  - "Use ~/.local/share/llm-gateway-advisor/ledger.db as the deterministic default SQLite location rather than a repository-relative path."
  - "Open a configured database directory before connecting while allowing SQLite errors to propagate without memory fallback."
  - "Retain explicit memory backend selection for v1-compatible ephemeral deployments and isolated tests."

patterns-established:
  - "The ASGI application owns SessionStore lifecycle through a FastAPI async lifespan context manager."
  - "Ingress resolves body-derived session identity and both terminal writers await the async storage port."

requirements-completed: [PERS-01, PERS-02]

duration: 22min
completed: 2026-07-23
---

# Phase 06 Plan 03: Async Ledger Runtime Wiring Summary

**Configured SQLite session storage is now the application default, opened and closed by FastAPI lifespan while ingress and both successful terminal gateway paths await the shared async port.**

## Performance

- **Duration:** 22 min
- **Started:** 2026-07-23T20:58:00Z
- **Completed:** 2026-07-23T21:20:00Z
- **Tasks:** 2
- **Files modified:** 11

## Accomplishments

- Added validated `sqlite`/`memory` backend configuration and a deterministic user-data default SQLite path outside the repository, fixtures, and temporary test locations.
- Made `create_app()` construct or accept a `SessionStore`, then own `open()`/`close()` through FastAPI lifespan with no silent SQLite-to-memory fallback.
- Awaited body-only identity lookup in Messages ingress plus safe final persistence in non-stream and terminal `message_stop` stream paths.
- Added context-managed `TestClient` lifecycle/reopen coverage, explicit-memory coverage, and recording-store assertions for one awaited terminal write per successful path.

## Task Commits

Each task was committed atomically:

1. **Task 1: 写 config/lifespan 与两个 awaited finalizer 的 integration contracts** - `5063dd8` (test)
2. **Task 2: 配置默认 SQLite、添加 lifespan，并迁移 ingress/gateway/stream writer** - `e0af03d` (feat)

## Files Created/Modified

- `tests/test_session_store_lifecycle.py` - Lifespan ownership, SQLite reopen recovery, and injected memory endpoint contracts.
- `src/llm_gateway_advisor/config/settings.py` - Validated backend selector and config-owned expanded database path.
- `config/gateway.example.yaml` - Documents the safe default SQLite ledger configuration.
- `src/llm_gateway_advisor/app.py` - Store factory and FastAPI lifespan ownership.
- `src/llm_gateway_advisor/ingress/messages.py` - Awaited body-derived ledger context resolution.
- `src/llm_gateway_advisor/services/gateway.py` - Awaited non-stream terminal persistence through `SessionStore`.
- `src/llm_gateway_advisor/services/streaming.py` - Awaited terminal `message_stop` persistence through `SessionStore`.
- `src/llm_gateway_advisor/ledger/sqlite.py` - Ensures the configured parent directory exists before opening the local database.
- `tests/test_gateway_seam.py`, `tests/test_advisor_orchestration.py`, `tests/test_config_settings.py` - Async port and configuration contracts.

## Decisions Made

- Default to `~/.local/share/llm-gateway-advisor/ledger.db`, keeping runtime persistence outside source and test directories.
- Treat inability to create, open, or migrate SQLite as a startup failure; do not silently degrade durability by substituting memory.
- Preserve the old bounded-memory behavior only through explicit `ledger.backend: memory` configuration or an injected store.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] Create the configured SQLite parent directory before connection**
- **Found during:** Task 2
- **Issue:** The safe default user-data directory does not necessarily exist on a new machine, causing application lifespan startup to fail before opening SQLite.
- **Fix:** Create the configured database parent directory immediately before connecting; connection and migration errors still propagate unchanged.
- **Files modified:** `src/llm_gateway_advisor/ledger/sqlite.py`
- **Verification:** Full suite passes, including offline smoke lifecycle tests using the default configuration.
- **Committed in:** `e0af03d`

---

**Total deviations:** 1 auto-fixed (1 missing critical functionality)
**Impact on plan:** The fix makes the declared default path usable on first launch without changing backend selection, transaction scope, or error handling semantics.

## Issues Encountered

- The RED run failed as intended because `create_app()` still constructed the synchronous `SessionLedger` rather than a configured SQLite store.
- Existing smoke tests use the default configuration inside a lifespan context; the missing default user-data directory exposed the required parent-directory creation behavior.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Plan 06-04 can open the same configured SQLite store for CLI session-list and usage inspection read models.
- Phase 07 can rely on a single lifespan-owned async persistence port for future budget accounting.
- Multi-worker SQLite support and budget reservation/settlement remain deliberately out of scope.

## Self-Check: PASSED

- Verified `tests/test_session_store_lifecycle.py` and all modified runtime modules exist.
- Verified task commits `5063dd8` and `e0af03d` exist.

---
*Phase: 06-durable-session-ledger*
*Completed: 2026-07-23*
