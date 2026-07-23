---
phase: 09-openai-chat-completions-ingress
plan: 03
subsystem: api
tags: [openai, chat-completions, sse, streaming, tools, advisor]

requires:
  - phase: 09-openai-chat-completions-ingress
    provides: Strict OpenAI request translator and shared stream gateway workflow
provides:
  - OpenAI chat.completion.chunk SSE rendering with literal DONE sentinel
  - Dense streamed tool-call indexing and raw argument fragment preservation
  - Optional usage-only terminal chunk and shared advisor hold/resume rendering
affects: [09-04, chat-completions-ingress, opencode]

tech-stack:
  added: []
  patterns:
    - Stateful ingress-local renderer over protocol-neutral GatewayStreamEvent values
    - Literal OpenAI DONE emission outside JSON SSE serialization

key-files:
  created:
    - tests/fixtures/chat_completions/stream.text-and-terminal.json
    - tests/fixtures/chat_completions/stream.multi-tool-fragments.json
    - tests/fixtures/chat_completions/stream.include-usage.json
    - tests/fixtures/chat_completions/stream.advisor-hold-resume.json
    - tests/test_chat_completions_streaming.py
  modified:
    - src/llm_gateway_advisor/ingress/chat_completions.py

key-decisions:
  - "Keep OpenAI SSE state, including dense client tool indices, exclusively in the ingress renderer."
  - "Suppress gateway-owned advisor tool and result events from OpenAI chunks while rendering the shared-core resumed output."

patterns-established:
  - "Every successful OpenAI stream ends with a normal terminal choice, optional empty-choice usage chunk, and literal data: DONE sentinel."
  - "Raw tool argument fragments remain strings and are never parsed by the OpenAI renderer."

requirements-completed: [OAI-02, OAI-03, OAI-04]
duration: 23min
completed: 2026-07-23
---

# Phase 09 Plan 03: OpenAI Streaming Chat Completions Summary

**The OpenAI ingress now turns shared gateway stream events into fixture-locked `chat.completion.chunk` SSE frames with dense tool indices, optional terminal usage, literal `[DONE]`, and transparent advisor hold/resume.**

## Performance

- **Duration:** 23 min
- **Started:** 2026-07-22T22:41:10Z
- **Completed:** 2026-07-22T23:04:10Z
- **Tasks:** 2/2
- **Files modified:** 6
- **Verification:** `uv run pytest -q` — 263 passed, 1 existing third-party deprecation warning

## Accomplishments

- Added additive OpenAI streaming golden fixtures for normal text, multi-tool fragments, usage-before-sentinel ordering, and shared advisor hold/resume.
- Added a per-request OpenAI SSE renderer that maps only `GatewayStreamEvent` values to protocol chunks, preserves raw function argument fragments, and assigns dense stable tool indexes independently of canonical block indexes.
- Enabled the existing Chat Completions route's `stream=true` branch to invoke shared `stream()` and emit the normal terminal choice, optional empty-choice usage frame, and literal unquoted `[DONE]` sentinel.
- Verified advisor tool interception continues through the shared orchestration core and its internal control events are not exposed to OpenAI clients.

## Task Commits

1. **Task 1: Freeze OpenAI stream chunks, tool fragments, usage ordering, and advisor resume** — `e3afb04` (`test`)
2. **Task 2: Implement stateful OpenAI SSE rendering over shared stream events** — `1c1dd26` (`feat`)

## Files Created/Modified

- `src/llm_gateway_advisor/ingress/chat_completions.py` — Stream request validation, shared gateway invocation, stateful OpenAI chunk rendering, optional usage chunk, and literal sentinel emission.
- `tests/fixtures/chat_completions/stream.text-and-terminal.json` — Text deltas, terminal choice, and literal sentinel contract.
- `tests/fixtures/chat_completions/stream.multi-tool-fragments.json` — One-chunk multi-call initialization and interleaved raw argument fragment contract.
- `tests/fixtures/chat_completions/stream.include-usage.json` — Usage-only empty-choice frame immediately before `[DONE]`.
- `tests/fixtures/chat_completions/stream.advisor-hold-resume.json` — Shared advisor subcall and resumed output contract without internal markers.
- `tests/test_chat_completions_streaming.py` — Offline endpoint tests and raw OpenAI SSE frame parser.

## Decisions Made

- The renderer holds client-visible tool-call state locally, so neutral gateway and orchestration services do not receive OpenAI `choices` or `delta` structures.
- Advisor tool-use and injected tool-result events are intentionally omitted from the OpenAI client stream; only the shared-core executor text before and after the hold is rendered.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Suppress shared advisor control tool events from OpenAI chunks**
- **Found during:** Task 2: Implement stateful OpenAI SSE rendering over shared stream events
- **Issue:** Rendering every gateway tool-use event would expose the reserved internal `advisor` invocation to the client, contradicting the specified hold/resume boundary.
- **Fix:** The renderer ignores `advisor` tool-start and tool-result events while continuing to render the shared orchestrator's resumed executor content.
- **Files modified:** `src/llm_gateway_advisor/ingress/chat_completions.py`
- **Verification:** Advisor endpoint golden test passes; raw SSE contains no internal marker or `tool_use` text.
- **Committed in:** `1c1dd26`

---

**Total deviations:** 1 auto-fixed (1 bug)
**Impact on plan:** Necessary to preserve the required non-leaking shared-advisor boundary with no new orchestration path.

## Issues Encountered

- The RED suite correctly returned HTTP 400 because the previous request validator rejected `stream=true` before any stream path existed.
- The original first implementation emitted two concurrent tool initialization chunks; fixture feedback exposed the required single multi-tool chunk, so the renderer now batches pending starts and their first fragments while preserving order.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Plan 04 can add the OpenAI post-start budget terminal error frame using this renderer's stable envelope and raw SSE mechanism.
- The route has a shared-stream-only OpenAI success path and no client-visible advisor control markers.

## Self-Check: PASSED

- Found `src/llm_gateway_advisor/ingress/chat_completions.py`, all four additive stream fixtures, and `tests/test_chat_completions_streaming.py`.
- Verified task commits `e3afb04` and `1c1dd26` exist in repository history.

---
*Phase: 09-openai-chat-completions-ingress*
*Completed: 2026-07-23*
