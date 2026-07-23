---
phase: 10-advisor-schema-modes
plan: "02"
subsystem: shared-gateway-and-provider-adapters
tags: [advisor, schema-policy, streaming, anthropic, openai-compatible, tdd]
requires:
  - phase: 10-01
    provides: Immutable AdvisorSchemaPolicy and operator-selected schema mode
provides:
  - Settings-derived policy injection into the sole gateway stream workflow
  - Correlated recoverable high_fidelity validation failures
  - Native Anthropic custom-tool and OpenAI function-tool advisor rendering
affects: [10-03-advisor-schema-fixtures, gateway, provider-adapters]
tech-stack:
  added: []
  patterns:
    - Gateway passes policy as function context without expanding GatewayRequest
    - Adapters whitelist-render only the injected logical advisor while preserving client tools
key-files:
  created: []
  modified:
    - src/llm_gateway_advisor/services/gateway.py
    - src/llm_gateway_advisor/adapters/anthropic.py
    - src/llm_gateway_advisor/adapters/openai_compatible.py
    - tests/test_gateway_seam.py
    - tests/test_advisor_orchestration.py
    - tests/test_anthropic_adapter_contract.py
    - tests/test_litellm_openai_compatible_adapter_contract.py
key-decisions:
  - "Settings resolves exactly one AdvisorSchemaPolicy at gateway.stream(); GatewayRequest remains field-stable."
  - "The policy descriptor remains logical until each adapter emits its own native provider wire shape."
  - "Schema-invalid high_fidelity input raises through the existing builder exception recovery path rather than branching orchestration."
patterns-established:
  - "Policy-owned validation with a thin gateway builder delegate preserves the single orchestration state machine."
  - "Adapter renderers preserve client tool declarations and translate only the reserved injected advisor."
requirements-completed: [SCHM-01, SCHM-02]
duration: 9min
completed: 2026-07-23
---

# Phase 10 Plan 02: Shared Advisor Policy Wiring Summary

**A settings-selected AdvisorSchemaPolicy now injects one reserved advisor through the shared stream and renders it as native Anthropic custom or OpenAI function tools without forking orchestration.**

## Performance

- **Duration:** 9 min
- **Started:** 2026-07-23T00:07:24Z
- **Completed:** 2026-07-23T00:16:39Z
- **Tasks:** 2/2
- **Files modified:** 7

## Accomplishments

- Resolved `AdvisorSchemaPolicy` from validated settings at shared gateway stream dispatch, retained the exact frozen/slotted `GatewayRequest` field set, and delegated tool metadata plus advisor-request construction to the policy.
- Preserved one `orchestrate_stream()` workflow while proving blank, missing, extra-key, and non-object high_fidelity input emits a same-`tool_use_id`, error-marked `tool_result` and resumes executor events without calling the advisor adapter.
- Rendered the logical injected advisor as an Anthropic `{type: "custom", name, description, input_schema}` entry and as an OpenAI-compatible `{type: "function", function: {..., parameters}}` entry, excluding policy-only fields and preserving client tool declarations.

## Task Commits

Each task was committed atomically:

1. **Task 1: Wire one settings-derived policy through the shared gateway** — `5dd6ce0` (`feat`)
2. **Task 2: Render the logical advisor tool on each native provider wire** — `1908326` (`feat`)
3. **Task 1 regression guard: protect the single orchestration boundary** — `c507d15` (`test`)

## Files Created/Modified

- `src/llm_gateway_advisor/services/gateway.py` — Resolves and threads policy context, injects its logical descriptor, and delegates advisor request construction.
- `src/llm_gateway_advisor/adapters/anthropic.py` — Forwards tools and whitelists the injected advisor into Anthropic custom-tool syntax without forwarding arbitrary `tool_choice`.
- `src/llm_gateway_advisor/adapters/openai_compatible.py` — Converts only the injected advisor to an OpenAI function-tool envelope.
- `tests/test_gateway_seam.py` — Covers mode-specific policy injection, reserved-name rejection, fixed request fields, and source-level architecture constraints.
- `tests/test_advisor_orchestration.py` — Covers recoverable strict schema validation failures correlated to the original tool-use ID.
- `tests/test_anthropic_adapter_contract.py` — Locks native custom-tool rendering and retained client tool behavior.
- `tests/test_litellm_openai_compatible_adapter_contract.py` — Locks native function-tool rendering and excludes raw Anthropic custom descriptors.

## Decisions Made

- Gateway policy resolution occurs only in `stream()` from operator-owned `Settings`, preventing mode selection from ingress or request data.
- `orchestrate_stream()` and `services/streaming.py` remain unchanged; policy validation exceptions intentionally use its existing safe result-injection catch path.
- Anthropic receives no newly broadened arbitrary `tool_choice` forwarding because OpenAI choices are not universally compatible with Anthropic syntax.

## Verification

- `uv run pytest -q tests/test_gateway_seam.py tests/test_advisor_orchestration.py tests/test_streaming_contract.py` — 52 passed.
- `uv run pytest -q tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py tests/test_gateway_seam.py` — 43 passed.
- `uv run pytest -q tests/test_gateway_seam.py tests/test_advisor_orchestration.py tests/test_streaming_contract.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py` — 70 passed.
- `uv run pytest -q tests/ -x` — 287 passed.
- `uv run pytest -q` — 287 passed.
- `git diff --check` — passed.
- Source guard confirms one gateway `orchestrate_stream(` dispatch and no mode branch in streaming, adapter, ledger, or ingress modules.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Synchronized the declared development test extra.**
- **Found during:** Task 1
- **Issue:** The new worktree virtual environment lacked the declared `pytest` executable, so required test commands could not start.
- **Fix:** Ran `uv sync --extra dev`, using only dependencies already declared by the repository.
- **Files modified:** None
- **Verification:** All focused and full pytest commands completed successfully.
- **Committed in:** Not applicable (environment-only action)

**2. [Rule 1 - Bug] Restored client-tool name extraction after policy refactoring.**
- **Found during:** Task 1
- **Issue:** Replacing the hard-coded descriptor accidentally removed `_client_tool_name`, causing a `NameError` before tool dispatch.
- **Fix:** Restored the existing protocol-neutral helper before re-running focused tests.
- **Files modified:** `src/llm_gateway_advisor/services/gateway.py`
- **Verification:** Gateway focused tests passed and reserved-name rejection remained pre-dispatch.
- **Committed in:** `5dd6ce0`

**3. [Rule 2 - Missing Critical] Added the planned source-level orchestration regression guard.**
- **Found during:** Final Task 2 verification
- **Issue:** The task behavior requires a grep-safe proof that no schema-mode branch leaks into streaming, adapters, ledger, or ingress; initial tests did not enforce it.
- **Fix:** Added AST-based `if` inspection plus the sole gateway dispatch-count assertion.
- **Files modified:** `tests/test_gateway_seam.py`
- **Verification:** Architecture guard and full suite passed.
- **Committed in:** `c507d15`

---

**Total deviations:** 3 auto-fixed (1 blocking environment issue, 1 bug, 1 missing critical regression guard)
**Impact on plan:** All changes were necessary for testability, correctness, and the plan's explicit architecture invariant; no runtime scope expanded beyond the plan.

## Known Stubs

None — all modified source paths use policy- or request-provided data; no placeholder output affects the plan goal.

## Issues Encountered

- The available `gsd-sdk` installation exposes lifecycle commands but not executor `query` handlers, so the planning-state updates below are manually equivalent rather than SDK-generated.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Plan 10-03 can add its versioned mode × ingress fixtures on a stable policy-wired, provider-native path.
- Existing v1 fixtures were untouched; no blockers remain.

## Self-Check: PASSED

- Found all seven modified source and test files listed above.
- Found task commits `5dd6ce0`, `1908326`, and `c507d15` in git history.

---
*Phase: 10-advisor-schema-modes*
*Completed: 2026-07-23*
