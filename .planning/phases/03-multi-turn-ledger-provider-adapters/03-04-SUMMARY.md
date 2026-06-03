---
phase: 03-multi-turn-ledger-provider-adapters
plan: 04
subsystem: gateway-orchestration
tags:
  [
    fastapi,
    provider-adapters,
    session-ledger,
    canonical-transcript,
    usage-aggregation,
    streaming,
  ]
requires:
  - phase: 03-02
    provides: canonical transcript validation/conversion primitives
  - phase: 03-03
    provides: process-local session ledger and usage aggregation primitives
  - phase: 03-06
    provides: adapter registry/capability gate contracts
provides:
  - Non-streaming request path validation, registry capability gates, ledger writes, and executor usage summaries
  - Streaming/advisor usage aggregation and finalized-only ledger updates
  - Adapter registry implementation used by service and ingress paths
affects:
  [
    phase-04-hardening,
    provider-adapters,
    streaming-contract,
    ledger-correctness,
  ]
tech-stack:
  added: []
  patterns:
    - metadata-derived gateway-owned session identity
    - registry/capability gates before provider calls
    - finalized stream ledger append after message_stop only
key-files:
  created:
    - src/llm_gateway_advisor/adapters/registry.py
  modified:
    - src/llm_gateway_advisor/services/messages.py
    - src/llm_gateway_advisor/services/streaming.py
    - src/llm_gateway_advisor/ingress/messages.py
key-decisions:
  - "Use request-body metadata identity only for ledger session reuse; stateless requests do not write ledger state."
  - "Gate executor/advisor adapters through registry capabilities before provider calls instead of silent fallback."
  - "Write streaming ledger state only after message_stop finalization, not partial deltas."
patterns-established:
  - "Service paths consume canonical transcript conversion/validation before adapter calls."
  - "UsageAggregator records executor/advisor role, provider, and model dimensions for ledger summaries."
requirements-completed: [R10, R11, R12, R19, R20]
duration: 21min
completed: 2026-06-03
---

# Phase 03 Plan 04: Multi-turn Ledger Provider Adapter Wiring Summary

**Canonical transcript validation, metadata-derived session ledger reuse, provider capability gates, and executor/advisor usage aggregation are wired into Messages request paths.**

## Performance

- **Duration:** 21 min
- **Started:** 2026-06-03T01:50:00Z
- **Completed:** 2026-06-03T02:11:23Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- Non-streaming requests now build and validate canonical transcripts before adapter calls, map invalid transcript errors to `invalid_transcript`, and use registry/capability checks before `complete()`.
- Ingress now derives ledger identity from request body metadata/user fields, reuses gateway-generated internal session IDs, and keeps header-based session routing out of provider/model transcript state.
- Non-streaming and streaming paths record executor/advisor usage by role/provider/model and write finalized summaries to the process-local ledger only when an internal session is present.
- Streaming orchestration records executor stream usage and advisor subcall usage while preserving Phase 2 SSE ordering and appending ledger state only after `message_stop`.

## Task Commits

Each task was committed atomically:

1. **Task 1: Wire non-streaming transcript validation, ledger context, and usage summary** - `16d320b` (feat)
2. **Task 2: Wire streaming/advisor usage aggregation and finalized ledger updates** - `fec682f` (feat)

## Files Created/Modified

- `src/llm_gateway_advisor/adapters/registry.py` - Adapter registry with configuration/allowlist gates and capability checks.
- `src/llm_gateway_advisor/services/messages.py` - Canonical transcript validation, non-streaming registry gates, executor usage aggregation, and finalized ledger writes.
- `src/llm_gateway_advisor/services/streaming.py` - Streaming executor/advisor usage aggregation and finalized-only ledger append after `message_stop`.
- `src/llm_gateway_advisor/ingress/messages.py` - Body metadata ledger identity extraction, session context forwarding, and streaming registry/capability gates.

## Decisions Made

- Followed the plan’s user session decision: only request body metadata/user identifiers derive ledger identity; headers do not route sessions.
- Used registry fallback wrapping injected `app.state.adapters` so existing tests and direct adapter injection continue to work while service paths still pass through a registry/capability gate.
- Preserved compact client usage shape in non-streaming responses while storing richer role/provider/model usage summaries in ledger state.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added missing adapter registry module**

- **Found during:** Task 1 (baseline verification)
- **Issue:** `tests/test_adapter_registry.py` could not import `llm_gateway_advisor.adapters.registry`, blocking planned registry/capability gate wiring.
- **Fix:** Added `AdapterRegistry`, `AdapterRegistryError`, `build_adapter_registry`, and `registry_from_adapters` with disabled/allowlist and capability semantics.
- **Files modified:** `src/llm_gateway_advisor/adapters/registry.py`
- **Verification:** `uv run pytest tests/test_adapter_registry.py tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py tests/test_phase01_boundary_non_streaming.py -q`
- **Committed in:** `16d320b`

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Required to complete planned registry/capability gates. No scope expansion beyond the plan’s adapter registry dependency.

## Issues Encountered

- Initial worktree base assertion reset the worktree to orchestrator HEAD `30d324e`; branch remained in the expected `worktree-agent-*` namespace and execution continued.
- `git log --all | grep` did not find short hashes during self-check because the commits are on the current worktree branch not advertised through `--all` in this environment; direct `git log --oneline -3` confirmed both task commits.

## Known Stubs

None. Optional `None` defaults and empty local collections in changed files are control-flow defaults, not UI/data-source stubs.

## Threat Flags

| Flag                               | File                                           | Description                                                                                                                                        |
| ---------------------------------- | ---------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| threat_flag: adapter_registry_gate | `src/llm_gateway_advisor/adapters/registry.py` | New adapter construction/capability gate surface introduced to satisfy planned registry boundary; covered by mitigation intent T-03-04-01/T-03-SC. |

## User Setup Required

None - no external service configuration required.

## Verification

- `uv run pytest tests/test_adapter_registry.py tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py tests/test_phase01_boundary_non_streaming.py -q` — 21 passed.
- `uv run pytest tests/test_orchestration_graph.py tests/test_streaming_contract.py tests/test_advisor_orchestration.py tests/test_usage_aggregation.py -q` — 26 passed.
- `uv run pytest tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py tests/test_streaming_contract.py tests/test_advisor_orchestration.py -q` — 30 passed.

## Self-Check: PASSED

- Found files: `src/llm_gateway_advisor/adapters/registry.py`, `src/llm_gateway_advisor/services/messages.py`, `src/llm_gateway_advisor/services/streaming.py`, `src/llm_gateway_advisor/ingress/messages.py`.
- Found task commits via direct git log: `16d320b`, `fec682f`.

## Next Phase Readiness

- Phase 4 hardening can validate full request/stream behavior against real provider adapters and add broader negative coverage for disabled/unsupported capabilities.
- Orchestrator should update shared `STATE.md`/`ROADMAP.md` after all wave worktree agents complete.

---

_Phase: 03-multi-turn-ledger-provider-adapters_
_Completed: 2026-06-03_
