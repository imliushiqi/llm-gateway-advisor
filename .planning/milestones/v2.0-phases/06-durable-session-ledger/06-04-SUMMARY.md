---
phase: 06-durable-session-ledger
plan: 04
subsystem: cli
tags: [python, argparse, sqlite, session-ledger, redaction]

requires:
  - phase: 06-durable-session-ledger
    provides: Config-selected SQLite SessionStore and safe public read-model projections
provides:
  - Redacted offline session-list CLI inspection
  - Redacted per-session aggregate usage CLI inspection
  - Safe nonzero diagnostics for unavailable or unsupported durable-ledger inspection
affects: [hard-budget-enforcement, installable-cli, durable-session-ledger]

tech-stack:
  added: []
  patterns: [argparse nested commands, configured-store inspection, explicit output projection, defensive stdout redaction]

key-files:
  created:
    - tests/test_ledger_cli.py
  modified:
    - src/llm_gateway_advisor/cli.py

key-decisions:
  - "Reuse the serving YAML configuration and its configured SQLite path rather than accepting a standalone database-path override."
  - "Serialize only explicit public read-model fields and apply redact_value immediately before JSON stdout output."
  - "Treat memory selection, missing sessions, malformed configuration, and unavailable durable storage as safe nonzero CLI outcomes."

patterns-established:
  - "Local operator inspection opens, queries, and closes a fresh configured SQLiteSessionStore in one async bridge with finally cleanup."
  - "CLI output never serializes store internals, raw SQLite data, provider configuration, or dataclass __dict__ values."

requirements-completed: [PERS-03, PERS-04]

duration: 22min
completed: 2026-07-23
---

# Phase 06 Plan 04: Redacted Ledger Inspection CLI Summary

**The existing argparse entrypoint now safely lists configured SQLite ledger sessions and reports one session’s cumulative observed usage without exposing lookup keys, raw records, or provider secrets.**

## Performance

- **Duration:** 22 min
- **Started:** 2026-07-23T20:55:39Z
- **Completed:** 2026-07-23T21:17:39Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Added `ledger sessions [config-path]` to inspect only safe generated IDs, source values, and aggregate usage from the same SQLite database used by serving.
- Added `ledger session <gateway_session_id> [config-path]` for a single redacted cumulative usage projection.
- Locked fixture-first, per-test SQLite CLI contracts covering success, unknown session, memory backend, malformed configuration, unavailable storage, and nested sensitive-value redaction.

## Task Commits

Each task was committed atomically:

1. **Task 1: 写 redacted ledger inspection CLI 的 failing contracts** - `40d4c1b` (test)
2. **Task 2: 实现 argparse ledger sessions 与 session usage inspection** - `35e937e` (feat)

## Files Created/Modified

- `tests/test_ledger_cli.py` - Offline real-SQLite contracts for session list/detail projections, safe failures, and redaction exclusions.
- `src/llm_gateway_advisor/cli.py` - Nested argparse ledger commands, async SQLite read-model lifecycle, explicit JSON serialization, and safe diagnostics.

## Decisions Made

- Reused `load_settings()` and its configured `ledger.database_path` so inspection cannot select an arbitrary database unrelated to the serving configuration.
- Kept inspection SQLite-only: explicit memory configuration has no durable history and receives a deterministic nonzero diagnostic.
- Used public `list_sessions()` and `session_usage_summary()` DTO APIs, then explicitly selected fields and applied `redact_value()` immediately before stdout serialization.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- The first RED run failed as intended because `ledger` was not yet an argparse command.
- `ruff` is not installed in this environment, so validation used `uv run python -m compileall -q` and `git diff --check`; both passed.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 6 now satisfies its durable-ledger operator inspection surface; Phase 7 can build budget accounting on the same SQLite store and inspect its eventual cumulative usage through this CLI foundation.
- No HTTP inspection endpoint, raw SQLite query interface, new dependency, or multi-worker behavior was introduced.

## Self-Check: PASSED

- Verified `tests/test_ledger_cli.py` and `src/llm_gateway_advisor/cli.py` exist.
- Verified task commits `40d4c1b` and `35e937e` exist.

---
*Phase: 06-durable-session-ledger*
*Completed: 2026-07-23*
