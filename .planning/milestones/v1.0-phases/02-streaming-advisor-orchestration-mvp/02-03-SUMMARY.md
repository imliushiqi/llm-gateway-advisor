---
phase: 02-streaming-advisor-orchestration-mvp
plan: 03
subsystem: testing
tags: [python, pytest, sse, streaming, advisor-orchestration, golden-tests]
requires:
  - phase: 02-streaming-advisor-orchestration-mvp
    provides: deterministic fake-provider streaming fixture replay and advisor-aware SSE branch
provides:
  - fixture-driven SSE contract tests for text pass-through and advisor hold/resume/failure flows
  - advisor orchestration state machine unit tests covering pass-through, injection, errors, remapping, and malformed input
  - regression coverage that internal advisor markers are not emitted to clients
affects:
  [streaming-orchestration, advisor-state-machine, ingress-contract-tests]
tech-stack:
  added: []
  patterns:
    - fixture-driven SSE parsing and event ordering assertions
    - isolated async generator state-machine tests with recording advisor adapter
key-files:
  created:
    - tests/test_streaming_contract.py
    - tests/test_advisor_orchestration.py
  modified:
    - tests/conftest.py
    - src/llm_gateway_advisor/services/streaming.py
key-decisions:
  - "Contract tests assert public SSE event order and semantic payload fields instead of brittle full-stream snapshots."
  - "Malformed advisor tool JSON skips advisor subcall and preserves the client-visible executor stream."
patterns-established:
  - "Streaming contract tests use streaming_client_factory plus checked-in streaming fixtures for network-free SSE verification."
  - "Advisor state-machine tests construct AdapterStreamEvent lists and collect orchestrate_stream output directly."
requirements-completed: [R3, R5, R6, R7, R8, R9, R22]
duration: 32min
completed: 2026-06-02
---

# Phase 02 Plan 03: Streaming Advisor Contract Tests Summary

**Golden SSE and state-machine tests proving streaming pass-through, advisor result injection, failure fallback, marker hiding, block remapping, and malformed tool-input handling**

## Performance

- **Duration:** 32 min
- **Started:** 2026-06-02T02:39:29Z
- **Completed:** 2026-06-02T03:11:25Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- Added seven fixture-driven SSE contract tests for text pass-through, advisor hold/resume, injected tool_result correlation, sequential block indices, hidden internal markers, and advisor failure result injection.
- Added seven isolated advisor orchestration unit tests for pass-through, advisor tool detection, partial JSON accumulation, advisor failure, block-index remapping, non-advisor tool pass-through, and malformed JSON fallback.
- Extended test fixtures with a streaming client factory that registers separate executor and advisor fake adapters while keeping all tests local and network-free.
- Hardened the streaming service so fixture `partial_input` tool deltas trigger advisor orchestration, internal marker events remain hidden from clients, and malformed advisor JSON skips advisor subcalls without aborting the stream.

## Task Commits

Each task was committed atomically:

1. **Task 1: Streaming SSE contract tests -- text pass-through and advisor hold/resume** - `4084eac` (test)
2. **Task 2 RED: Advisor orchestration state machine unit tests** - `decce43` (test)
3. **Task 2 GREEN: Malformed advisor JSON fallback implementation** - `f1f5533` (fix)

**Plan metadata:** this SUMMARY commit

_Note: Task 2 followed TDD with separate RED and GREEN commits._

## Files Created/Modified

- `tests/test_streaming_contract.py` - Fixture-driven SSE contract tests and SSE frame parser.
- `tests/test_advisor_orchestration.py` - Isolated async state-machine tests around `orchestrate_stream`.
- `tests/conftest.py` - Streaming fixture loaders and `streaming_client_factory` with separate executor/advisor adapters.
- `src/llm_gateway_advisor/services/streaming.py` - Marker filtering, fixture `partial_input` support, and malformed JSON fallback.

## Decisions Made

- Public SSE tests assert event names, key ordering constraints, tool correlation, marker absence, and block-index progression rather than full payload snapshots.
- Malformed advisor tool input is treated as a graceful fallback: no advisor subcall, no tool_result injection, and subsequent executor events continue.
- The fake streaming HTTP tests use one fake adapter for executor streaming fixtures and a separate fake adapter for advisor non-streaming completion/error behavior.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Hidden internal fixture markers from client-visible SSE**

- **Found during:** Task 1 (Streaming SSE contract tests)
- **Issue:** Streaming fixtures include internal `advisor_hold`, `advisor_result_injected`, and `executor_resume` markers for golden ordering, but these were forwarded to the client SSE stream.
- **Fix:** Filtered internal marker events inside `orchestrate_stream` before remapping/yielding public events.
- **Files modified:** `src/llm_gateway_advisor/services/streaming.py`
- **Verification:** `python -m pytest tests/test_streaming_contract.py -q` passed.
- **Committed in:** `4084eac`

**2. [Rule 1 - Bug] Recognized fixture `tool_name` and `partial_input` advisor deltas**

- **Found during:** Task 1 (Streaming SSE contract tests)
- **Issue:** The state machine only recognized `delta.name` plus `input_json_delta.partial_json`; Plan 01 fixtures used `tool_name` and `partial_input`, so advisor result injection did not occur.
- **Fix:** Added support for `tool_name` on tool-use starts and JSON serialization of `partial_input` deltas.
- **Files modified:** `src/llm_gateway_advisor/services/streaming.py`
- **Verification:** `python -m pytest tests/test_streaming_contract.py -q` passed.
- **Committed in:** `4084eac`

**3. [Rule 2 - Missing Critical] Added malformed advisor JSON graceful fallback**

- **Found during:** Task 2 (Advisor orchestration state machine unit tests)
- **Issue:** Malformed accumulated advisor input raised during request building and was converted into an injected advisor error result, contrary to D-17 graceful fallback requirements.
- **Fix:** Catch `json.JSONDecodeError`, log a warning, skip the advisor subcall, and resume forwarding executor events without tool_result injection.
- **Files modified:** `src/llm_gateway_advisor/services/streaming.py`
- **Verification:** `python -m pytest tests/test_advisor_orchestration.py -q` passed.
- **Committed in:** `f1f5533`

---

**Total deviations:** 3 auto-fixed (2 Rule 1, 1 Rule 2)
**Impact on plan:** Fixes were required to make the implemented streaming service satisfy the planned public SSE contract and D-17 malformed input behavior. No scope creep.

## Issues Encountered

- Task 1 RED surfaced that the Plan 01 fixtures used `tool_name`/`partial_input` fields while the Plan 02 state machine only handled `name`/`partial_json`; fixed as compatibility with existing golden fixtures.
- Task 2 RED surfaced malformed advisor JSON behavior was not yet graceful; fixed in the GREEN commit.

## Verification

- `python -m pytest tests/test_streaming_contract.py -q` — 7 passed.
- `python -m pytest tests/test_advisor_orchestration.py -q` — 7 passed.
- `python -m pytest tests/test_streaming_contract.py tests/test_advisor_orchestration.py -q` — 14 passed.
- `python -m pytest tests/ -q` — 44 passed.

## Known Stubs

None found in files created or modified by this plan.

## Threat Flags

None - changes add local tests and harden existing streaming orchestration behavior; no new endpoint, auth path, provider network surface, file-access trust boundary, or schema boundary was introduced.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Phase 2 now has golden coverage for the streaming advisor MVP path and key edge cases. Future phases can build multi-turn ledger/provider-adapter work on top of verified public SSE ordering and advisor state-machine behavior.

## Self-Check: PASSED

- Created/modified files exist: `tests/test_streaming_contract.py`, `tests/test_advisor_orchestration.py`, `tests/conftest.py`, `src/llm_gateway_advisor/services/streaming.py`, and this SUMMARY.
- Task commits exist: `4084eac`, `decce43`, `f1f5533`.
- Verification commands passed: plan-specific tests and full pytest suite.

---

_Phase: 02-streaming-advisor-orchestration-mvp_
_Completed: 2026-06-02_
