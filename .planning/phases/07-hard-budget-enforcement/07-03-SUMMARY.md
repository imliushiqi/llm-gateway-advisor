---
phase: 07-hard-budget-enforcement
plan: 03
subsystem: gateway-budget-enforcement
tags: [budget, gateway, streaming, sse, anthropic, tdd]
requires:
  - phase: 07-01
    provides: Default-off budget policy and per-call reservation contracts
  - phase: 07-02
    provides: Atomic durable SessionStore budget admission and settlement
provides:
  - Shared executor and advisor provider-call budget admission and settlement
  - Anthropic HTTP 429 budget taxonomy and terminal SSE error rendering
  - Stream cutoff that closes upstream work and records a safe budget outcome
affects: [phase-09-openai-ingress, gateway-dispatch, streaming]
tech-stack:
  added: []
  patterns:
    - Reserve before provider dispatch and settle through the shared SessionStore lifecycle
    - Render protocol-neutral budget terminal events only in the Anthropic ingress
key-files:
  created:
    - tests/test_budget_gateway.py
    - tests/fixtures/streaming/stream-budget-exceeded-mid-stream.json
  modified:
    - src/llm_gateway_advisor/services/gateway.py
    - src/llm_gateway_advisor/services/streaming.py
    - src/llm_gateway_advisor/ingress/errors.py
    - src/llm_gateway_advisor/ingress/messages.py
    - tests/test_streaming_contract.py
key-decisions:
  - "Reserve executor calls as executor:0 before stream iterator creation or non-stream adapter invocation."
  - "Render the neutral budget_exceeded event as one final Anthropic event: error frame, never as a successful terminal frame."
  - "Keep OpenAI budget-error rendering deferred to Phase 9."
patterns-established:
  - "Budget enforcement remains in protocol-neutral services; ingress only maps the terminal event to its wire shape."
requirements-completed: [BUDG-02, BUDG-03, BUDG-04]
duration: 15min
completed: 2026-07-23
---

# Phase 07 Plan 03: Shared Gateway Budget Enforcement Summary

**Shared gateway dispatch now reserves executor and advisor calls against durable session budgets, rejects preflight overages with `budget_exceeded`, and turns observed stream exhaustion into one final Anthropic error frame.**

## Performance

- **Duration:** 15 min
- **Started:** 2026-07-23T00:00:00Z
- **Completed:** 2026-07-23T00:15:00Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments

- Added fake-adapter contracts for executor preflight rejection, disabled compatibility, runtime stream exhaustion, upstream closure, and final raw SSE budget-error ordering.
- Reserved executor calls before any provider I/O and settled executor/advisor calls with the shared `SessionStore` lifecycle.
- Added the stable `budget_exceeded` taxonomy, HTTP 429 envelope support, and Anthropic-only terminal `event: error` rendering with no later successful stop frames.
- Recorded a safe `budget_exceeded_mid_stream` outcome when observed cumulative stream usage crosses the configured allowance.

## Task Commits

Each task was committed atomically:

1. **Task 1: Lock shared gateway budget behavior with fake-adapter contracts** - `014d2f7` (test)
2. **Task 2: Enforce reservation settlement and terminal cutoff in the shared workflow** - `387bce4` (feat)

## Files Created/Modified

- `src/llm_gateway_advisor/services/gateway.py` - Reserves executor dispatches before adapter work and settles them when execution completes.
- `src/llm_gateway_advisor/services/streaming.py` - Detects observed overages, closes upstream streams, gates advisor admission, and persists safe cutoff outcomes.
- `src/llm_gateway_advisor/ingress/errors.py` - Defines the stable `BUDGET_EXCEEDED` error taxonomy.
- `src/llm_gateway_advisor/ingress/messages.py` - Maps the neutral cutoff event to the final Anthropic SSE error frame.
- `tests/test_budget_gateway.py` - Exercises fake-adapter budget admission, cutoff, settlement, and disabled-mode behavior.
- `tests/test_streaming_contract.py` - Asserts the exact Anthropic terminal-error shape and absence of success-only frames.
- `tests/fixtures/streaming/stream-budget-exceeded-mid-stream.json` - Versioned terminal error ordering contract.

## Decisions Made

- Use `executor:0` as the deterministic executor call identity, reserving before adapter invocation or stream iterator creation.
- Keep provider-independent admission and cutoff decisions in shared services; Anthropic ingress only renders the neutral terminal event.
- Keep OpenAI protocol rendering intentionally deferred to Phase 9.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- The RED test initially failed at collection because `BUDGET_EXCEEDED` did not yet exist; this confirmed the missing error taxonomy before production wiring.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 7's Anthropic hard-budget workflow is complete and Phase 9 can add its own OpenAI wire rendering without duplicating gateway business flow.

## Known Stubs

None.

## Self-Check: PASSED

- Confirmed all listed implementation, test, and fixture files exist.
- Confirmed task commits `014d2f7` and `387bce4` exist in Git history.
- `uv run pytest -q` passed with 222 tests.
- Existing golden streaming fixtures were not modified; the budget terminal fixture is additive.

---
*Phase: 07-hard-budget-enforcement*
*Completed: 2026-07-23*
