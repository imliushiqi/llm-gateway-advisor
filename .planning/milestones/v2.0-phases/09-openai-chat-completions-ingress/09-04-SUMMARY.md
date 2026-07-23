---
phase: 09-openai-chat-completions-ingress
plan: 04
subsystem: api
tags: [openai, chat-completions, sse, budget, errors]

requires:
  - phase: 09-openai-chat-completions-ingress
    provides: Stateful OpenAI streaming renderer and shared budget cutoff event
provides:
  - Fixture-locked OpenAI post-start budget terminal error chunk
  - Started-stream termination without success terminal, usage frame, or DONE sentinel
affects: [advisor-schema-modes, opencode, chat-completions-ingress]

tech-stack:
  added: []
  patterns:
    - Renderer-local terminal error branch for shared budget_exceeded events
    - Immediate SSE generator return after an in-band stream failure

key-files:
  created:
    - tests/fixtures/chat_completions/stream.budget-terminal.json
  modified:
    - src/llm_gateway_advisor/ingress/chat_completions.py
    - tests/test_chat_completions_errors.py

key-decisions:
  - "Map a shared budget_exceeded event to one sanitized OpenAI chunk with finish_reason error."
  - "Do not emit a successful terminal chunk, usage chunk, or literal DONE after a started-stream budget cutoff."

patterns-established:
  - "Post-start OpenAI failures are in-band SSE chunks because HTTP status is already committed."

requirements-completed: [OAI-05, OAI-02]
duration: 3min
completed: 2026-07-23
---

# Phase 09 Plan 04: OpenAI Budget Stream Terminal Summary

**Started OpenAI Chat Completions streams now turn shared budget exhaustion into exactly one sanitized `budget_exceeded` error chunk and close without any success completion marker.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-07-22T23:07:02Z
- **Completed:** 2026-07-22T23:10:00Z
- **Tasks:** 2/2
- **Files modified:** 3
- **Verification:** `uv run pytest -q` — 264 passed, 1 existing third-party deprecation warning

## Accomplishments

- Added an additive golden fixture for valid OpenAI prefix output followed by one error terminal chunk.
- Added raw-SSE endpoint coverage proving the HTTP 200 started stream contains no normal finish reason, usage-only frame, or `[DONE]` after budget exhaustion.
- Extended only the OpenAI renderer to serialize the shared budget cutoff with stable request envelope fields and a fixed public error object.

## Task Commits

1. **Task 1: Freeze the OpenAI post-start budget terminal error contract** — `c7ad91a` (`test`)
2. **Task 2: Render shared budget cutoff as one OpenAI terminal error frame** — `3f2f6f0` (`feat`)

## Files Created/Modified

- `tests/fixtures/chat_completions/stream.budget-terminal.json` — Exact valid-prefix and in-band budget terminal contract.
- `tests/test_chat_completions_errors.py` — Endpoint-level raw-SSE, upstream closure, and advisor-suppression assertions.
- `src/llm_gateway_advisor/ingress/chat_completions.py` — Sanitized budget error chunk rendering and immediate stream closure.

## Decisions Made

- The renderer owns only wire translation: shared streaming continues to detect the cutoff, close the upstream iterator, settle budget state, and suppress advisor work.
- `finish_reason: "error"` is retained as the fixture-defined interoperability extension for a post-start error, not represented as a normal OpenAI success enum.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- The RED test initially received the old success sentinel after the shared cutoff event, confirming that the missing renderer branch and early generator return were precisely the intended gap.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 09 now has both pre-stream OpenAI 429 errors and post-start fixture-locked terminal budget errors.
- The OpenAI ingress remains a wire-only layer over the shared gateway and budget enforcement workflow.

## Self-Check: PASSED

- Found `tests/fixtures/chat_completions/stream.budget-terminal.json`, `tests/test_chat_completions_errors.py`, and `src/llm_gateway_advisor/ingress/chat_completions.py`.
- Verified task commits `c7ad91a` and `3f2f6f0` exist in repository history.

---
*Phase: 09-openai-chat-completions-ingress*
*Completed: 2026-07-23*
