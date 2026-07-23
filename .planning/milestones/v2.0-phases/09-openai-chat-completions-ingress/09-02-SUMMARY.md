---
phase: 09-openai-chat-completions-ingress
plan: 02
subsystem: api
tags: [openai, chat-completions, fastapi, pydantic, gateway, budget]

requires:
  - phase: 05-shared-gateway-seam
    provides: Protocol-neutral GatewayRequest and shared complete() workflow
  - phase: 09-openai-chat-completions-ingress
    provides: OpenAI tool transcript conversion and neutral client-tool policy from plan 01
provides:
  - Strict POST /v1/chat/completions non-stream ingress over shared complete()
  - OpenAI chat.completion rendering with tool-call and zero-default usage support
  - Fixture-locked OpenAI JSON errors for validation, authentication, and budget preflight
affects: [09-03, 09-04, chat-completions-ingress, opencode]

tech-stack:
  added: []
  patterns:
    - Dedicated protocol-specific Pydantic translator and renderer over the shared gateway workflow
    - Local OpenAI error envelope rendering without changing Anthropic global handlers

key-files:
  created:
    - src/llm_gateway_advisor/ingress/chat_completions.py
    - tests/fixtures/chat_completions/success.text-non-stream.json
    - tests/fixtures/chat_completions/success.tool-non-stream.json
    - tests/fixtures/chat_completions/error.budget-preflight.json
    - tests/test_chat_completions_contract.py
    - tests/test_chat_completions_errors.py
  modified:
    - src/llm_gateway_advisor/app.py
    - src/llm_gateway_advisor/services/gateway.py

key-decisions:
  - "Render OpenAI failures locally as exactly error.message/type/param/code, preserving the separate Anthropic global error boundary."
  - "Permit non-stream client tool-call-only provider responses only when they have a non-advisor tool ID and name; preserve Anthropic text-only contract enforcement."

patterns-established:
  - "OpenAI non-stream requests validate their explicit supported subset before ledger context, route lookup, budget reservation, or provider dispatch."
  - "OpenAI completion responses use the client model alias and omit provider diagnostic and Anthropic fields."

requirements-completed: [OAI-01, OAI-03, OAI-05]
duration: 15min
completed: 2026-07-23
---

# Phase 09 Plan 02: OpenAI Non-Stream Ingress Summary

**A strict `/v1/chat/completions` translator now executes through the shared gateway and returns fixture-backed OpenAI completion, tool-call, usage, authentication, validation, and budget-preflight contracts.**

## Performance

- **Duration:** 15 min
- **Started:** 2026-07-23T06:41:05+08:00
- **Completed:** 2026-07-23T06:56:05+08:00
- **Tasks:** 2/2
- **Files modified:** 8
- **Verification:** `uv run pytest -q` — 259 passed, 1 existing third-party deprecation warning

## Accomplishments

- Added an independently registered literal `POST /v1/chat/completions` endpoint with strict Pydantic validation for the supported non-stream request subset.
- Translated OpenAI roles, assistant tool history, token-cap selection, temperature, stop sequences, headers, and body-derived ledger context into the shared `GatewayRequest` then called `complete()`.
- Rendered `chat.completion` responses using the client alias, supported finish reasons, zero-default OpenAI usage keys, and ordered `content: null` function tool calls.
- Locked validation, Bearer authentication, and preflight budget exhaustion to sanitized `{error:{message,type,param,code}}` responses with no provider dispatch.

## Task Commits

1. **Task 1: Lock non-streaming Chat Completions and OpenAI error contracts** — `bf4d2a2` (`test`)
2. **Task 2: Implement the OpenAI non-stream translator, renderer, and route** — `b2016d8` (`feat`)

## Files Created/Modified

- `src/llm_gateway_advisor/ingress/chat_completions.py` — Strict request translator, OpenAI completion renderer, and local error envelope renderer.
- `src/llm_gateway_advisor/app.py` — Registers the literal OpenAI Chat Completions route.
- `src/llm_gateway_advisor/services/gateway.py` — Recognizes valid client tool-call-only non-stream responses while retaining the existing text-only rejection for advisor-only malformed output.
- `tests/fixtures/chat_completions/success.text-non-stream.json` — Offline text completion contract.
- `tests/fixtures/chat_completions/success.tool-non-stream.json` — Ordered two-tool, null-content completion contract.
- `tests/fixtures/chat_completions/error.budget-preflight.json` — Exact 429 `budget_exceeded` envelope contract.
- `tests/test_chat_completions_contract.py` — Endpoint, renderer, model privacy, usage, and tool-order assertions.
- `tests/test_chat_completions_errors.py` — Pre-dispatch validation, authentication, and budget tests.

## Decisions Made

- The ingress maps all pre-stream gateway failures into OpenAI-only error objects locally, so the established Anthropic error handlers remain untouched.
- The shared non-stream gateway accepts tool-only output only if it is a complete non-advisor client tool call, preventing valid OpenAI tool completions from being discarded while retaining prior invalid-output protections.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Preserve valid client tool-call-only responses through the shared non-stream gateway**
- **Found during:** Task 2: Implement the OpenAI non-stream translator, renderer, and route
- **Issue:** `complete()` rejected every response lacking text, which made the required OpenAI `content: null` tool-only response unreachable.
- **Fix:** Allowed only named, ID-bearing, non-`advisor` tool-use blocks as a valid non-stream output alternative; malformed or advisor-only tool output remains a provider contract error.
- **Files modified:** `src/llm_gateway_advisor/services/gateway.py`
- **Verification:** Targeted OpenAI, Messages, and budget suites pass; full suite passes with 259 tests.
- **Committed in:** `b2016d8`

---

**Total deviations:** 1 auto-fixed (1 bug)
**Impact on plan:** Required to fulfill the explicitly planned tool-only completion contract without adding a separate execution path.

## Issues Encountered

- The initial RED suite failed with HTTP 404 for the planned endpoint, as expected before route registration.
- Full regression identified the shared text-only response guard as incompatible with the planned OpenAI tool-only response. The narrow shared-core correction above preserved the existing Anthropic assertions.
- The project-local `gsd-sdk` executable only supports `run`, `auto`, and `init`; state and roadmap were updated directly after its documented query subcommands were unavailable.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Plan 03 can add OpenAI SSE rendering over the existing strict request translator and shared `stream()` workflow.
- Plan 04 can add fixture-locked OpenAI mid-stream budget terminal rendering while retaining the preflight envelope established here.

## Self-Check: PASSED

- Found `src/llm_gateway_advisor/ingress/chat_completions.py`, all three additive Chat Completions fixtures, and both Chat Completions test modules.
- Verified task commits `bf4d2a2` and `b2016d8` exist in repository history.

---
*Phase: 09-openai-chat-completions-ingress*
*Completed: 2026-07-23*
