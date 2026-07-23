---
phase: 09-openai-chat-completions-ingress
plan: 01
subsystem: api
tags: [openai, chat-completions, canonical-transcript, tool-calls, gateway]

requires:
  - phase: 05-shared-gateway-seam
    provides: Protocol-neutral GatewayRequest and shared stream dispatch
  - phase: 08-provider-presets-tool-normalization
    provides: Canonical OpenAI-compatible tool event normalization
provides:
  - Reversible OpenAI assistant tool-call and role: tool canonical transcript conversion
  - Neutral client-tool policy that preserves client tools and tool selection at shared streaming dispatch
  - Reserved advisor-name rejection before provider dispatch
  - Fixture-backed multi-tool OpenAI history contract
affects: [09-02, 09-03, chat-completions-ingress, adapter-metadata]

tech-stack:
  added: []
  patterns:
    - OpenAI wire messages translate to canonical blocks before shared gateway execution
    - Client tool definitions append ahead of exactly one gateway-owned advisor tool

key-files:
  created:
    - tests/fixtures/chat_completions/request.tool-round-trip.json
    - tests/test_chat_completions_transcript.py
  modified:
    - src/llm_gateway_advisor/transcript/conversion.py
    - src/llm_gateway_advisor/services/gateway.py
    - tests/test_gateway_seam.py

key-decisions:
  - "Keep OpenAI tool arguments as raw strings in canonical tool_use data; parsing remains at the established orchestration boundary."
  - "Represent client tool policy with protocol-neutral GatewayRequest client_tool_definitions and tool_choice fields."
  - "Reject client tool name advisor before route resolution or provider dispatch; merge accepted declarations with one gateway-owned advisor tool in declaration order."

patterns-established:
  - "OpenAI tool history: assistant tool_calls become ordered canonical tool_use blocks; role: tool becomes a user-role canonical tool_result block."
  - "Gateway streaming validates canonical tool correlation before adapter capability checks and dispatch."

requirements-completed: [OAI-03, OAI-04]
duration: 14min
completed: 2026-07-22
---

# Phase 09 Plan 01: OpenAI Tool Policy and Transcript Contracts Summary

**OpenAI multi-tool history now maps losslessly into the canonical transcript, while the shared gateway retains client tools and reserves one advisor tool for orchestration.**

## Performance

- **Duration:** 14 min
- **Started:** 2026-07-22T22:33:40Z
- **Completed:** 2026-07-22T22:47:40Z
- **Tasks:** 2/2
- **Files modified:** 5
- **Verification:** `uv run pytest -q` — 253 passed, 1 existing third-party deprecation warning

## Accomplishments

- Added a versioned fixture for an OpenAI assistant turn with two tool calls and matching `role: tool` results, including orphan and duplicate result cases.
- Added explicit OpenAI-to-canonical conversion that preserves call IDs, function names, ordering, and raw argument strings; conversion applies existing transcript validation before any dispatch.
- Added protocol-neutral `client_tool_definitions` and `tool_choice` fields to `GatewayRequest`; accepted client tools merge in declaration order with exactly one reserved advisor tool.
- Rejected client-declared `advisor` tools before adapter dispatch and validated streaming transcript correlation before capability checks.

## Task Commits

1. **Task 1: Freeze OpenAI tool-history translation and neutral policy behavior** — `df8ef1f` (`test`)
2. **Task 2: Implement neutral tool policy and canonical OpenAI tool conversion** — `3605d24` (`feat`)

## Files Created/Modified

- `tests/fixtures/chat_completions/request.tool-round-trip.json` — Offline two-call OpenAI history and invalid correlation cases.
- `tests/test_chat_completions_transcript.py` — Canonical conversion and adapter-facing round-trip tests.
- `tests/test_gateway_seam.py` — Neutral tool metadata merge, collision, and pre-dispatch validation tests.
- `src/llm_gateway_advisor/transcript/conversion.py` — Explicit OpenAI message translator using canonical tool blocks.
- `src/llm_gateway_advisor/services/gateway.py` — Shared neutral client tool policy and pre-dispatch stream validation.

## Decisions Made

- Raw OpenAI `function.arguments` values remain strings in `CanonicalContentBlock.data["input"]`, including fragment-compatible incomplete JSON, so only the established advisor orchestration boundary parses them.
- `client_tool_definitions` and `tool_choice` deliberately use neutral mappings and avoid OpenAI response or stream wire types in shared services.
- The `advisor` tool name is a hard reservation: accepted client tool definitions precede the one gateway-owned advisor declaration, and collisions produce a 400 before provider interaction.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- The RED test command failed at collection as expected because `build_transcript_from_openai_messages()` did not exist. This created the required failing TDD gate; implementation then made the focused suite and full suite pass.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 09 plan 02 can construct strict OpenAI request models and call the explicit transcript translator without introducing a second gateway workflow.
- Phase 09 plan 03 can render shared `GatewayStreamEvent` values while relying on the existing neutral tool metadata dispatch contract.

## Self-Check: PASSED

- Found `tests/fixtures/chat_completions/request.tool-round-trip.json` and `tests/test_chat_completions_transcript.py`.
- Verified task commits `df8ef1f` and `3605d24` exist in repository history.

---
*Phase: 09-openai-chat-completions-ingress*
*Completed: 2026-07-22*
