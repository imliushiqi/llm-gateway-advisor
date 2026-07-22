---
phase: 02-streaming-advisor-orchestration-mvp
plan: 02
subsystem: api
tags: [python, fastapi, sse, streaming, advisor-orchestration]
requires:
  - phase: 02-streaming-advisor-orchestration-mvp
    provides: deterministic fake-provider streaming fixture replay and golden streaming event fixtures
provides:
  - advisor orchestration async state machine over adapter streaming events
  - stream=true SSE branch for POST /v1/messages
  - advisor hold/result/resume structured logging constants
affects: [streaming-orchestration, ingress, observability, provider-adapters]
tech-stack:
  added: []
  patterns:
    - gateway-owned async generator wraps provider adapter stream
    - FastAPI EventSourceResponse branch emits Anthropic-compatible SSE event names
key-files:
  created:
    - src/llm_gateway_advisor/services/streaming.py
  modified:
    - src/llm_gateway_advisor/ingress/messages.py
    - src/llm_gateway_advisor/observability/logging.py
    - tests/test_auth_and_errors.py
    - tests/test_logging_redaction.py
key-decisions:
  - "Advisor tool invocations remain client-visible while the gateway accumulates input_json_delta internally."
  - "Injected advisor results are emitted as tool_result content blocks before executor streaming resumes."
  - "SSE serialization is rendered explicitly from ServerSentEvent objects for compatibility with the installed FastAPI SSE shim."
patterns-established:
  - "orchestrate_stream accepts an executor AsyncIterator, advisor ProviderAdapter, and advisor request builder."
  - "stream=true ingress uses the same route/adapters resolution pattern as non-streaming Messages handling."
requirements-completed: [R3, R5, R6, R7, R8, R9]
duration: 68min
completed: 2026-06-02
---

# Phase 02 Plan 02: Streaming Advisor Orchestration Summary

**Advisor-aware SSE streaming path that detects tool_use blocks, runs non-streaming advisor subcalls, injects tool_result events, and resumes executor streaming**

## Performance

- **Duration:** 68 min
- **Started:** 2026-06-02T02:51:48Z
- **Completed:** 2026-06-02T03:00:09Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- Created `orchestrate_stream` with `AdvisorState`, `AdvisorToolBlock`, advisor input JSON accumulation, hold/result/resume logging, advisor failure result injection, and block index remapping after result injection.
- Wired `POST /v1/messages` to accept `stream=true`, resolve executor/advisor adapters, inject the gateway advisor tool definition, and return `EventSourceResponse` SSE output.
- Updated existing tests so streaming is now asserted as supported behavior while preserving non-streaming tool rejection and redaction checks.

## Task Commits

Each task was committed atomically:

1. **Task 1: Create streaming service with advisor orchestration state machine** - `493bb86` (feat)
2. **Task 2: Wire SSE streaming branch into ingress route handler** - `821310b` (feat)

**Plan metadata:** this SUMMARY commit

## Files Created/Modified

- `src/llm_gateway_advisor/services/streaming.py` - Advisor orchestration async generator and state/data structures.
- `src/llm_gateway_advisor/observability/logging.py` - Advisor hold/result/resume event constants.
- `src/llm_gateway_advisor/ingress/messages.py` - stream=true validation, SSE response branch, advisor request builder, and SSE payload rendering.
- `tests/test_auth_and_errors.py` - Updated streaming rejection regression to assert supported SSE behavior.
- `tests/test_logging_redaction.py` - Kept error redaction coverage on unsupported non-streaming tools after stream=true became supported.

## Decisions Made

- Kept provider-specific streaming details behind `AdapterStreamEvent`; ingress converts only normalized adapter events into client SSE output.
- Treated advisor subcall failures as client-visible `tool_result` errors instead of terminating the executor stream.
- Used explicit SSE string rendering from `ServerSentEvent` because the installed `fastapi.sse.EventSourceResponse` inherits `StreamingResponse` and expects string/bytes chunks.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Rendered SSE chunks explicitly for installed FastAPI SSE shim**

- **Found during:** Task 2 (Wire SSE streaming branch into ingress route handler)
- **Issue:** Yielding `ServerSentEvent` objects directly raised `AttributeError: 'ServerSentEvent' object has no attribute 'encode'` under the installed FastAPI SSE implementation.
- **Fix:** Added `_render_sse()` to convert `ServerSentEvent` objects into valid SSE text chunks before yielding them from `EventSourceResponse`.
- **Files modified:** `src/llm_gateway_advisor/ingress/messages.py`
- **Verification:** `python -m pytest tests/ -q` passed.
- **Committed in:** `821310b`

**2. [Rule 1 - Bug] Updated stale stream=true rejection tests after streaming support landed**

- **Found during:** Task 2 (Wire SSE streaming branch into ingress route handler)
- **Issue:** Existing Phase 1 regression tests still expected `stream=true` to return `unsupported_feature`, contradicting the Phase 2 requirement that streaming be supported.
- **Fix:** Replaced the stream rejection assertion with an SSE success assertion and moved error redaction coverage to unsupported non-streaming `tools` input.
- **Files modified:** `tests/test_auth_and_errors.py`, `tests/test_logging_redaction.py`
- **Verification:** `python -m pytest tests/ -q` passed.
- **Committed in:** `821310b`

---

**Total deviations:** 2 auto-fixed (2 Rule 1)
**Impact on plan:** All auto-fixes were required for correctness and test-suite alignment with the new streaming contract. No scope creep.

## Issues Encountered

- `ctx7` CLI was not installed, so FastAPI SSE docs could not be fetched through the configured documentation fallback. The installed runtime was inspected directly to confirm `fastapi.sse` imports and response behavior.
- The plan verification command needed `PYTHONPATH=src` for direct `python -c` imports outside pytest; pytest itself uses the configured `pythonpath` setting and passed normally.

## Verification

- `PYTHONPATH=/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-aa35d8e5621a5946a/src python -c "from llm_gateway_advisor.services.streaming import orchestrate_stream, AdvisorState, AdvisorToolBlock; print('Streaming service imports OK'); assert hasattr(AdvisorState, 'STREAMING'); assert hasattr(AdvisorState, 'ADVISOR_HOLD'); print('AdvisorState states OK')"` — passed.
- `PYTHONPATH=/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-aa35d8e5621a5946a/src python -c "from llm_gateway_advisor.observability.logging import EVENT_ADVISOR_HOLD, EVENT_ADVISOR_RESULT, EVENT_ADVISOR_RESUME; print('Logging constants OK')"` — passed.
- `PYTHONPATH=/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-aa35d8e5621a5946a/src python -c "from llm_gateway_advisor.ingress.messages import create_message, MessagesRequest; req = MessagesRequest(model='test', messages=[{'role':'user','content':'hi'}], max_tokens=10, stream=True); print('stream=True accepted:', req.stream)"` — passed.
- `python -m pytest tests/ -q` — 30 passed.

## Known Stubs

None found in files created or modified by this plan.

## Threat Flags

| Flag                                   | File                                          | Description                                                                                                                                                         |
| -------------------------------------- | --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| threat_flag: streaming_network_surface | `src/llm_gateway_advisor/ingress/messages.py` | `POST /v1/messages` now exposes the previously rejected `stream=true` SSE response path. Existing gateway auth is still enforced before streaming branch execution. |

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Plan 03 can add focused advisor orchestration contract tests against the streaming service and ingress branch using the deterministic fixtures from Plan 01 and the state machine/SSE branch from this plan.

## Self-Check: PASSED

- Created/modified files exist: `src/llm_gateway_advisor/services/streaming.py`, `src/llm_gateway_advisor/ingress/messages.py`, `src/llm_gateway_advisor/observability/logging.py`, `tests/test_auth_and_errors.py`, `tests/test_logging_redaction.py`, and this SUMMARY.
- Task commits exist: `493bb86`, `821310b`.
- Verification commands passed: imports, `stream=True` model validation, and full pytest suite.

---

_Phase: 02-streaming-advisor-orchestration-mvp_
_Completed: 2026-06-02_
