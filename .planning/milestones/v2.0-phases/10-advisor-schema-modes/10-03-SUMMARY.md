---
phase: 10-advisor-schema-modes
plan: "03"
subsystem: testing
tags: [pytest, fixtures, streaming, anthropic, openai, advisor-schema]
requires:
  - phase: 10-02
    provides: Settings-selected schema policy in the single shared gateway stream workflow
provides:
  - Additive high_fidelity advisor hold/resume fixtures for Messages and Chat Completions ingress
  - Settings-parameterized dual-ingress acceptance matrix for behavioral and high_fidelity modes
  - SHA-256 frozen-fixture regression guard for v1 advisor goldens
affects: [phase-11-agent-acceptance, advisor-schema-regressions]
tech-stack:
  added: []
  patterns:
    - Parameterize mode at Settings construction, never at ingress implementation
    - Preserve frozen fixtures with deterministic SHA-256 guards and additive versioned contracts
key-files:
  created:
    - tests/fixtures/streaming/stream-tool-use-advisor-hold-high-fidelity.json
    - tests/fixtures/chat_completions/stream.advisor-hold-resume-high-fidelity.json
  modified:
    - tests/conftest.py
    - tests/test_streaming_contract.py
    - tests/test_chat_completions_streaming.py
key-decisions:
  - "High fidelity fixtures identify the gateway-owned advisor-tool-schema/v1 strict generic custom-tool subset and make no official Claude Code schema claim."
  - "Both ingress acceptance paths select schema mode through Settings and prove the shared hold/result/resume lifecycle."
patterns-established:
  - "Use fake-provider fixture IDs with Settings parameterization to cover a compatibility-mode × ingress matrix without ingress branches."
requirements-completed: [SCHM-01, SCHM-02]
duration: 9min
completed: 2026-07-23
---

# Phase 10 Plan 03: Dual-Ingress Advisor Schema Fixture Coverage Summary

**Additive advisor-tool-schema/v1 high_fidelity goldens now replay the same shared hold/result/resume lifecycle as behavioral mode through both Messages and Chat Completions ingress, with v1 fixtures cryptographically frozen.**

## Performance

- **Duration:** 9 min
- **Started:** 2026-07-23T00:16:39Z
- **Completed:** 2026-07-23T00:25:23Z
- **Tasks:** 2/2
- **Files modified:** 5

## Accomplishments

- Added separate, versioned high_fidelity fixture contracts alongside untouched behavioral goldens for Anthropic Messages and OpenAI Chat Completions flows.
- Parameterized real ingress acceptance through `Settings.advisor.schema_mode`; both modes prove one advisor subcall, correlated `tool_use_id`/`tool_result`, resumption, and Messages terminal `message_stop`.
- Asserted OpenAI raw SSE matches its protocol fixture, terminates with literal `[DONE]`, and never exposes `advisor_hold`, `advisor_result_injected`, `executor_resume`, tool-use events, or internal delta names.
- Locked the two v1 advisor fixtures to deterministic SHA-256 baselines and verified fixture changes are exactly the two additive high_fidelity files.

## Task Commits

Each task was committed atomically:

1. **Task 1: Add additive high_fidelity fixture contracts and reusable mode setup** — `a4eb68e` (`feat`)
2. **Task 2: Enforce frozen-fixture and full-regression exit gates** — `26134cd` (`test`)

## Files Created/Modified

- `tests/conftest.py` — Supports per-case schema-mode construction in the shared fake-provider setup.
- `tests/test_streaming_contract.py` — Covers the Messages mode matrix, one advisor call, correlated result IDs, strict fixture metadata, internal lifecycle ordering, and frozen fixture hashes.
- `tests/test_chat_completions_streaming.py` — Covers the OpenAI mode matrix, one advisor call, raw-wire marker suppression, expected frames, and `[DONE]` termination.
- `tests/fixtures/streaming/stream-tool-use-advisor-hold-high-fidelity.json` — Versioned Messages strict-contract fixture with fake-provider lifecycle evidence.
- `tests/fixtures/chat_completions/stream.advisor-hold-resume-high-fidelity.json` — Versioned OpenAI strict-contract fixture with protocol-correct marker-free frames.

## Decisions Made

- High fidelity is accurately labeled as the gateway-owned `advisor-tool-schema/v1` strict generic custom-tool subset; fixtures do not claim to reproduce an official Claude Code advisor schema.
- Mode remains configuration-selected in `Settings`; acceptance exercises each real ingress and its shared gateway path rather than adding ingress-specific behavior.
- Existing behavioral v1 fixture bytes are asserted by SHA-256, while new mode coverage is only additive.

## Verification

- `uv run pytest -q tests/test_streaming_contract.py tests/test_chat_completions_streaming.py` — 22 passed, 1 pre-existing Starlette/httpx TestClient deprecation warning.
- `uv run pytest -q` — 293 passed, 1 pre-existing Starlette/httpx TestClient deprecation warning.
- `git diff --exit-code -- tests/fixtures/streaming/stream-tool-use-advisor-hold.json tests/fixtures/chat_completions/stream.advisor-hold-resume.json` — passed.
- `git diff --check` — passed.
- Fixture diff gate — exactly two added fixture paths: `tests/fixtures/streaming/stream-tool-use-advisor-hold-high-fidelity.json` and `tests/fixtures/chat_completions/stream.advisor-hold-resume-high-fidelity.json`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Synchronized declared development test dependencies.**
- **Found during:** Task 1
- **Issue:** The freshly created worktree virtual environment did not include the repository's declared `pytest` executable, preventing the specified acceptance command from starting.
- **Fix:** Ran `uv sync --extra dev` using only dependencies already declared in the repository.
- **Files modified:** None
- **Verification:** Focused ingress suites and the full 293-test suite completed successfully.
- **Committed in:** Not applicable (environment-only action)

---

**Total deviations:** 1 auto-fixed (1 blocking environment issue)
**Impact on plan:** No source scope expansion or dependency change; the declared test environment was made runnable.

## Known Stubs

None — fixture contracts contain real replay events and expected protocol frames; no placeholder or empty data path prevents the plan goal.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 10 is complete: the complete mode × ingress fixture matrix is offline, fixture-first, and guarded against behavioral baseline rewrites.
- Phase 11 can rely on the shared lifecycle evidence and frozen dual-protocol advisor behavior.

## Self-Check: PASSED

- Found both high_fidelity fixture files and all three modified acceptance/setup files.
- Found task commits `a4eb68e` and `26134cd` in git history.

---
*Phase: 10-advisor-schema-modes*
*Completed: 2026-07-23*
