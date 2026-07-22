---
phase: 03-multi-turn-ledger-provider-adapters
plan: 02
subsystem: api
tags: [transcript, langgraph, orchestration, validation, adapter-boundary]
requires:
  - phase: 03-01
    provides: transcript and usage expectations for Phase 3 multi-turn flow
  - phase: 03-06
    provides: adapter boundary patterns and LangGraph package baseline
provides:
  - Canonical transcript dataclasses with correlation ID provenance
  - Deterministic advisor history validator with normalized invalid_transcript errors
  - Minimal Phase 3 LangGraph state and graph contracts for downstream wiring
affects: [phase-03-04, transcript, orchestration, ingress]
tech-stack:
  added: []
  patterns:
    [
      frozen slotted dataclasses,
      canonical transcript conversion,
      minimal inspectable graph contract,
    ]
key-files:
  created:
    - src/llm_gateway_advisor/transcript/models.py
    - src/llm_gateway_advisor/transcript/conversion.py
    - src/llm_gateway_advisor/transcript/validation.py
    - src/llm_gateway_advisor/orchestration/state.py
    - src/llm_gateway_advisor/orchestration/graph.py
    - src/llm_gateway_advisor/orchestration/nodes.py
  modified:
    - src/llm_gateway_advisor/transcript/__init__.py
    - src/llm_gateway_advisor/ingress/errors.py
key-decisions:
  - "Keep the transcript layer runtime-only and provider-agnostic with frozen slotted dataclasses."
  - "Fail invalid tool_use/tool_result history deterministically before provider calls using invalid_transcript."
  - "Represent the LangGraph contract as minimal typed state plus an inspectable graph descriptor, keeping gateway session state out of transcript payloads."
patterns-established:
  - "Canonical transcript preserves IDs, ordered blocks, usage, and provider metadata before adapter conversion."
  - "Gateway-owned session metadata lives in runtime context instead of provider-facing transcript fields."
requirements-completed: [R10, R11]
duration: 1h 05m
completed: 2026-06-03
---

# Phase 03 Plan 02: Canonical Transcript and Validation Summary

**Canonical transcript dataclasses, deterministic advisor-history validation, and minimal LangGraph state contracts for downstream multi-turn orchestration**

## Performance

- **Duration:** 1h 05m
- **Started:** 2026-06-03T00:55:00Z
- **Completed:** 2026-06-03T02:00:53Z
- **Tasks:** 3
- **Files modified:** 9

## Accomplishments

- Added a first-class canonical transcript package that preserves roles, content block order, IDs, usage metadata, and provider metadata.
- Added deterministic advisor history validation that rejects orphaned, duplicate, and misordered tool links before any provider call path.
- Added Phase 3 orchestration contracts for runtime context, usage aggregation, and an inspectable graph shape aligned with LangGraph-oriented downstream wiring.

## Task Commits

Each task was committed atomically:

1. **Task 1: Implement canonical transcript dataclasses and conversion** - `75a0431` (feat)
2. **Task 2: Implement advisor history validator and normalized error type** - `6bf1a53` (feat)
3. **Task 3: Define LangGraph gateway state contracts** - `55fefbc` (feat)

**Plan metadata:** pending in this worktree summary commit

## Files Created/Modified

- `src/llm_gateway_advisor/transcript/models.py` - Frozen slotted canonical transcript, message, block, usage, and correlation ID models
- `src/llm_gateway_advisor/transcript/conversion.py` - Conversion from request-shaped messages into canonical transcript and then into `AdapterMessageRequest`
- `src/llm_gateway_advisor/transcript/validation.py` - Deterministic tool history validator and `TranscriptValidationError`
- `src/llm_gateway_advisor/transcript/__init__.py` - Stable exports for transcript package consumers
- `src/llm_gateway_advisor/ingress/errors.py` - Normalized `INVALID_TRANSCRIPT_ERROR` constant
- `src/llm_gateway_advisor/orchestration/state.py` - Gateway runtime context, usage entry, and state contracts
- `src/llm_gateway_advisor/orchestration/nodes.py` - Validation routing and usage aggregation helpers
- `src/llm_gateway_advisor/orchestration/graph.py` - Minimal inspectable graph contract for downstream graph wiring
- `src/llm_gateway_advisor/orchestration/__init__.py` - Stable orchestration exports

## Decisions Made

- Used frozen slotted dataclasses for transcript and orchestration contracts to match existing adapter-boundary patterns and keep the runtime model minimal.
- Kept `gateway_session_id` inside `GatewayRuntimeContext` only, ensuring no provider-facing transcript field or outbound header leaks that internal identifier.
- Implemented the graph contract as a small inspectable descriptor rather than full provider-calling graph execution, which satisfies the plan’s state-contract objective without pulling in service wiring prematurely.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Recovered completed transcript task commits into the current worktree**

- **Found during:** Resume before Task 3
- **Issue:** Prior completed task commits existed in repository history but were absent from the recovered worktree filesystem, preventing continuation.
- **Fix:** Cherry-picked the recovered Task 1 and Task 2 commits into the current worktree before continuing implementation.
- **Files modified:** `src/llm_gateway_advisor/transcript/__init__.py`, `src/llm_gateway_advisor/transcript/models.py`, `src/llm_gateway_advisor/transcript/conversion.py`, `src/llm_gateway_advisor/transcript/validation.py`, `src/llm_gateway_advisor/ingress/errors.py`
- **Verification:** `git log --oneline --all --grep 'feat(03-02)'`
- **Committed in:** `75a0431`, `6bf1a53`

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Recovery preserved previously completed atomic work and allowed the remaining task to finish without scope expansion.

## Issues Encountered

- The resumed worktree had been reset to the orchestrator base commit, so transcript files were missing even though the repository already contained the completed task commits.
- Initial orchestration state used `TypedDict`, but existing tests required attribute access. The contract was adjusted to frozen slotted dataclasses while preserving the minimal Phase 3 boundary.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Transcript package exports are stable for downstream service wiring in later Phase 3 plans.
- The gateway now has a canonical transcript model, normalized validation primitive, and graph-state contract ready for ledger and orchestration integration.
- No blocker remains for later plans that need to wire these contracts into ingress, ledger, or provider execution paths.

## Self-Check: PASSED

- Verified created files exist in the worktree.
- Verified task commits `75a0431`, `6bf1a53`, and `55fefbc` exist in git history.
- Verified plan checks passed via compile and pytest commands.

---

_Phase: 03-multi-turn-ledger-provider-adapters_
_Completed: 2026-06-03_
