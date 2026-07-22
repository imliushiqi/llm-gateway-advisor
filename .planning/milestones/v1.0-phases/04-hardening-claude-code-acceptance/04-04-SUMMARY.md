---
phase: 04-hardening-claude-code-acceptance
plan: 04
subsystem: documentation
tags: [claude-code, smoke-test, operator-guide, anthropic-compatible, docs]

requires:
  - phase: 04-hardening-claude-code-acceptance
    provides: Hardened provider boundary, diagnostics redaction, and validate-config workflow from 04-01 through 04-03
provides:
  - Operator-facing Claude Code smoke acceptance guide aligned to the local /v1/messages gateway path
  - Verified Claude Code base URL guidance using ANTHROPIC_BASE_URL at the gateway root without /v1
  - Focused README pointer to the smoke guide
affects: [phase-04-hardening, operator-docs, claude-code-acceptance]

tech-stack:
  added: []
  patterns:
    - Minimal operator guide reuses fixture-backed /v1/messages contract paths
    - Claude Code points at the gateway root while the gateway owns the /v1/messages ingress route
    - README changes stay limited to a single focused documentation pointer

key-files:
  created:
    - docs/claude-code-smoke.md
    - .planning/phases/04-hardening-claude-code-acceptance/04-04-SUMMARY.md
  modified:
    - README.md
    - tests/conftest.py

key-decisions:
  - "Claude Code endpoint configuration is documented with ANTHROPIC_BASE_URL set to the gateway root address, not the /v1/messages path."
  - "The smoke guide stays narrow and fixture-backed: config validation, local startup, non-stream success, streaming/advisor success, and one safe failure check."

patterns-established:
  - "Operator-facing acceptance docs should point Claude Code at the gateway root and let the gateway own /v1/messages routing."
  - "Documentation-only README updates should stay as a pointer rather than rewriting project overview content."

requirements-completed: [R20, R21, R22, R25]

duration: 24min
completed: 2026-06-03
---

# Phase 04 Plan 04: Claude Code Smoke Acceptance Path Summary

**A minimal Claude Code-first smoke guide now covers local gateway validation, root-base-url configuration, fixture-backed /v1/messages success paths, and a safe failure check.**

## Performance

- **Duration:** 24 min
- **Started:** 2026-06-03T11:06:00Z
- **Completed:** 2026-06-03T11:30:00Z
- **Tasks:** 2 completed, 1 checkpoint resolved
- **Files modified:** 4

## Accomplishments

- Added `docs/claude-code-smoke.md` with the full Phase 4 operator smoke path: config validation, local startup, Claude Code setup, non-stream smoke, streaming/advisor smoke, and safe failure smoke.
- Added a focused README pointer to the new smoke guide without rewriting unrelated project docs.
- Finalized the Claude Code configuration section with the verified `ANTHROPIC_BASE_URL` behavior: use the gateway root address without `/v1`.

## Task Commits

Each task was committed atomically:

1. **Task 1: Draft minimal smoke guide aligned to hardened gateway behavior** - `9d9d6cf` (docs)
2. **Task 2: Verify exact Claude Code custom endpoint configuration syntax** - checkpoint resolved by human decision (`ANTHROPIC_BASE_URL` uses gateway root, no `/v1`)
3. **Task 3: Finalize smoke guide after endpoint syntax verification** - `d827825` (docs)

**Plan metadata:** not committed separately per user instruction.

## Files Created/Modified

- `docs/claude-code-smoke.md` - Operator-facing smoke guide for config validation, local startup, Claude Code root base URL setup, non-stream/streaming requests, usage expectations, and safe failure validation.
- `README.md` - Adds a single pointer to the smoke guide.
- `tests/conftest.py` - Restores a local async pytest hook required for the selected fixture-backed verification command in this worktree.
- `.planning/phases/04-hardening-claude-code-acceptance/04-04-SUMMARY.md` - Documents execution results for this plan.

## Decisions Made

- Claude Code configuration is documented with `ANTHROPIC_BASE_URL=http://127.0.0.1:8000`; the `/v1/messages` path remains gateway-owned and is not appended to the environment variable value.
- The smoke guide remains intentionally narrow and reuses existing fixture-backed contract coverage instead of introducing new acceptance automation.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Restored local async pytest execution hook for plan verification**

- **Found during:** Task 1 (Draft minimal smoke guide aligned to hardened gateway behavior)
- **Issue:** The required verification command failed because async tests in `tests/test_messages_contract.py` were collected without an installed pytest asyncio plugin in this worktree.
- **Fix:** Added a minimal `pytest_pyfunc_call` hook in `tests/conftest.py` to run `pytest.mark.asyncio` tests with `asyncio.run()`.
- **Files modified:** `tests/conftest.py`
- **Verification:** `test -f docs/claude-code-smoke.md && grep -q "Claude Code" docs/claude-code-smoke.md && grep -q "/v1/messages" docs/claude-code-smoke.md && grep -q "validate-config" docs/claude-code-smoke.md && grep -q "safe failure" docs/claude-code-smoke.md && grep -q "claude-code-smoke" README.md && uv run --extra dev pytest tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_usage_aggregation.py -q`
- **Committed in:** `9d9d6cf`

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Required to execute the plan’s specified fixture-backed verification in this worktree. No scope expansion beyond test execution support.

## Issues Encountered

- The worktree did not initially contain the Phase 4 planning summary directory, so the summary path had to be created before writing `04-04-SUMMARY.md`.
- The required pytest command passed after restoring the local async hook, with existing warnings about unknown `asyncio` marks and FastAPI TestClient deprecation.

## Known Stubs

None.

## Threat Flags

None.

## User Setup Required

None - no external service configuration required beyond following `docs/claude-code-smoke.md` during manual smoke acceptance.

## Next Phase Readiness

- The project now has a minimal Claude Code-first operator smoke path that aligns to hardened `/v1/messages` behavior and the validated config workflow.
- Manual end-to-end acceptance can now use the documented local gateway root via `ANTHROPIC_BASE_URL` and the existing non-stream, streaming/advisor, and safe failure checks.

## Self-Check: PASSED

- Created summary file path: `.planning/phases/04-hardening-claude-code-acceptance/04-04-SUMMARY.md`
- Verified task commits exist: `9d9d6cf`, `d827825`
- Final verification command passed: `16 passed, 3 warnings`
- Shared orchestrator artifacts `STATE.md` and `ROADMAP.md` were not modified by this executor.

---

_Phase: 04-hardening-claude-code-acceptance_
_Completed: 2026-06-03_
