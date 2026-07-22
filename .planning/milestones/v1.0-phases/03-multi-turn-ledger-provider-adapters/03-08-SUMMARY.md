---
phase: 03-multi-turn-ledger-provider-adapters
plan: 08
subsystem: provider-adapters
tags: [provider-adapter, streaming, advisor-history, pytest, tdd]

requires:
  - phase: 03-multi-turn-ledger-provider-adapters
    provides: Phase 03 adapter registry, Anthropic adapter, OpenAI-compatible adapter, streaming advisor orchestration, and verification gap report
provides:
  - Sync/async-compatible non-streaming adapter capability checks after registry gate
  - Request-path regression coverage for real AnthropicAdapter and OpenAICompatibleAdapter instances
  - Malformed advisor tool JSON terminal error tool_result injection
  - Streaming regression coverage for unresolved advisor tool_use prevention
affects:
  [
    phase-03-verification,
    phase-04-hardening,
    provider-adapters,
    streaming-advisor-orchestration,
  ]

tech-stack:
  added: []
  patterns:
    - Use inspect.isawaitable for service-layer compatibility with sync and async adapter capability metadata
    - Route malformed advisor input through existing tool_result injection path instead of dropping invocation state

key-files:
  created:
    - .planning/phases/03-multi-turn-ledger-provider-adapters/03-08-SUMMARY.md
  modified:
    - src/llm_gateway_advisor/services/messages.py
    - src/llm_gateway_advisor/services/streaming.py
    - tests/test_messages_contract.py
    - tests/test_streaming_contract.py
    - tests/test_advisor_orchestration.py

key-decisions:
  - "Preserved AdapterRegistry.require_capability as the first non-streaming gate, then resolved sync or awaitable capabilities only for the follow-up R14 capability checks."
  - "Malformed advisor JSON now becomes a terminal error tool_result tied to the emitted tool_use_id, reusing the existing advisor injection/resume path."

patterns-established:
  - "Adapter capability checks above the registry boundary must accept both synchronous and awaitable metadata results."
  - "Every emitted advisor tool_use in a completed stream must receive a matching terminal tool_result, including malformed input cases."

requirements-completed: [R11, R14, R15]

duration: 35min
completed: 2026-06-03
---

# Phase 03 Plan 08: Multi-turn Ledger Provider Adapters Summary

**Real Anthropic/OpenAI-compatible request-path adapter gates now handle sync capabilities, and malformed streaming advisor JSON now emits a terminal error tool_result.**

## Performance

- **Duration:** 35 min
- **Started:** 2026-06-03T03:07:00Z
- **Completed:** 2026-06-03T03:42:15Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- Added TDD regression tests proving `handle_messages_create` can call real `AnthropicAdapter` and `OpenAICompatibleAdapter` instances behind the registry/config gates.
- Fixed the non-streaming service path so follow-up capability checks accept synchronous or awaitable `adapter.capabilities()` results while preserving the registry non-streaming gate first.
- Added streaming contract coverage for malformed advisor tool JSON and fixed orchestration to emit a matching `is_error` tool_result before resuming the executor stream.
- Updated the existing advisor orchestration malformed-JSON assertion to the new Phase 03 correctness requirement: unresolved advisor tool_use blocks are no longer allowed.

## Task Commits

Each task was committed atomically using TDD RED/GREEN commits:

1. **Task 1: Make non-streaming real adapter capability checks sync/async compatible**
   - `1412be5` test: add failing real adapter request-path regressions
   - `afe5a53` feat: accept sync adapter capabilities in request path
2. **Task 2: Emit terminal error tool_result for malformed advisor tool JSON**
   - `fd259cf` test: add failing malformed advisor JSON contract
   - `8e20b47` feat: emit error result for malformed advisor JSON

**Plan metadata:** pending final docs commit

## Files Created/Modified

- `src/llm_gateway_advisor/services/messages.py` - Added a local capability resolver using `inspect.isawaitable`; kept `AdapterRegistry.require_capability(..., "supports_non_streaming_messages")` as the first gate.
- `src/llm_gateway_advisor/services/streaming.py` - Changed malformed advisor JSON handling to inject an error `tool_result` and resume through the existing advisor result path.
- `tests/test_messages_contract.py` - Added real-adapter request-path regressions for Anthropic and gated OpenAI-compatible providers.
- `tests/test_streaming_contract.py` - Added malformed advisor JSON stream contract test asserting tool_use/tool_result pairing and no advisor subcall.
- `tests/test_advisor_orchestration.py` - Updated the existing malformed-JSON behavior assertion to require an error tool_result.
- `.planning/phases/03-multi-turn-ledger-provider-adapters/03-08-SUMMARY.md` - Execution summary and verification evidence.

## Decisions Made

- Preserve the registry/config gate as authoritative and only adapt the post-registry metadata shape to support both synchronous and awaitable capability methods.
- Treat malformed advisor tool input as a normalized advisor error result, not as a skipped advisor invocation, because the client already saw the `tool_use` block.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Updated pre-existing malformed JSON orchestration test expectation**

- **Found during:** Task 2 acceptance verification
- **Issue:** `tests/test_advisor_orchestration.py` still expected malformed advisor JSON to skip `tool_result`, which conflicted with the new Phase 03 verification blocker closure and caused the focused suite to fail.
- **Fix:** Updated the existing test to assert an error `tool_result` with the matching tool_use_id while preserving the assertion that the advisor adapter is not called.
- **Files modified:** `tests/test_advisor_orchestration.py`
- **Verification:** `uv run pytest tests/test_streaming_contract.py tests/test_advisor_orchestration.py -q`
- **Committed in:** `8e20b47`

---

**Total deviations:** 1 auto-fixed bug
**Impact on plan:** Required to align existing regression coverage with the planned correctness fix; no scope expansion.

## Issues Encountered

- The Task 2 production fix correctly changed behavior, but one earlier test encoded the old fallback behavior. It was updated as part of the same atomic fix and verified with the focused suite.

## User Setup Required

None - no external service configuration required.

## Known Stubs

None found in files modified by this plan.

## Threat Flags

None - changes stayed within the plan's declared service capability gate and streamed advisor input trust boundaries.

## Verification

- `uv run pytest tests/test_messages_contract.py tests/test_adapter_registry.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py -q` → 24 passed
- `uv run pytest tests/test_streaming_contract.py tests/test_advisor_orchestration.py -q` → 16 passed
- `uv run pytest tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_adapter_registry.py tests/test_advisor_orchestration.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py -q` → 40 passed
- `uv run pytest -q` → 95 passed

## Self-Check: PASSED

- Created/modified files exist in the worktree.
- Task commits exist: `1412be5`, `afe5a53`, `fd259cf`, `8e20b47`.
- Shared orchestrator artifacts were not modified: `.planning/STATE.md` and `.planning/ROADMAP.md` unchanged.

## Next Phase Readiness

Phase 03 verification blockers for R11, R14, and R15 are closed in this worktree. The orchestrator can merge this executor branch and run its unified STATE/ROADMAP update flow afterward.

---

_Phase: 03-multi-turn-ledger-provider-adapters_
_Completed: 2026-06-03_
