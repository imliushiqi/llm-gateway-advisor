---
phase: 03-multi-turn-ledger-provider-adapters
plan: 06
subsystem: testing
tags: [pytest, adapters, registry, langgraph-contracts, anthropic, litellm]

requires:
  - phase: 03-multi-turn-ledger-provider-adapters
    provides: Package/docs approval and Phase 3 adapter/LangGraph planning context
provides:
  - RED adapter registry tests for config plus registry allowlist gates
  - RED LangGraph orchestration contract tests for gateway-only runtime state and usage aggregation
  - RED Anthropic adapter contract tests
  - RED LiteLLM-backed OpenAI-compatible adapter contract tests
affects:
  [phase-03-adapter-implementation, phase-03-orchestration-implementation]

tech-stack:
  added: []
  patterns:
    [
      pytest RED contract tests,
      adapter capability assertions,
      gateway-only runtime context assertions,
    ]

key-files:
  created:
    - tests/test_adapter_registry.py
    - tests/test_orchestration_graph.py
    - tests/test_anthropic_adapter_contract.py
    - tests/test_litellm_openai_compatible_adapter_contract.py
  modified: []

key-decisions:
  - "Client-visible model aliases remain opaque; registry tests validate provider construction through settings and allowlist gates only."
  - "OpenAI-compatible secondary behavior is expressed as a LiteLLM-backed adapter contract behind explicit configuration and registry gates."
  - "Gateway session IDs are asserted as gateway-only runtime context, not provider/advisor metadata or outbound headers."

patterns-established:
  - "Adapter contracts cover complete, stream, capabilities, usage extraction, error normalization, and explicit unsupported capability rejection."
  - "Graph contracts separate validation routing, runtime context, and usage aggregation from provider transcript data."

requirements-completed: [R12, R14, R15, R20]

duration: 18min
completed: 2026-06-02
---

# Phase 03 Plan 06: Adapter Registry and LangGraph RED Contracts Summary

**Pytest RED contracts for gated provider adapter construction, LangGraph gateway state, Anthropic primary adapter, and LiteLLM-backed OpenAI-compatible secondary adapter**

## Performance

- **Duration:** 18 min
- **Started:** 2026-06-02T12:31:00Z
- **Completed:** 2026-06-02T12:49:09Z
- **Tasks:** 1
- **Files modified:** 4

## Accomplishments

- Added registry gate RED tests proving configuration enablement and registry allowlist are separate requirements before adapter construction.
- Added orchestration graph RED tests for planned `GatewayState`, `GatewayRuntimeContext`, validation routing, usage aggregation, and gateway-only session ID boundaries.
- Added Anthropic primary adapter and LiteLLM-backed OpenAI-compatible secondary adapter RED contract suites covering non-streaming, streaming, capability metadata, usage extraction, error normalization, and no fallback for unsupported streaming.

## Task Commits

Each task was committed atomically:

1. **Task 1: Add adapter registry and LangGraph RED tests** - `b48bbe9` (test)

**Plan metadata:** pending final docs commit

_Note: This plan is type `tdd`; the intended outcome is RED-only contract coverage before production implementation plans._

## Files Created/Modified

- `tests/test_adapter_registry.py` - Config gate, registry allowlist, feature-flagged `openai_compatible`, R14 capability, and explicit unsupported streaming rejection contracts.
- `tests/test_orchestration_graph.py` - Planned LangGraph state/graph contract coverage for validation routing, usage aggregation, and gateway-only session ID state.
- `tests/test_anthropic_adapter_contract.py` - Primary Anthropic adapter contract tests for complete, stream, capabilities, usage, error normalization, and unsupported streaming rejection.
- `tests/test_litellm_openai_compatible_adapter_contract.py` - Feature-flagged LiteLLM-backed OpenAI-compatible adapter contract tests for complete, stream, capabilities, usage, error normalization, and unsupported streaming rejection.

## Decisions Made

- Followed the plan's locked adapter decision: `anthropic` is primary and `openai_compatible` is the feature-flagged secondary path backed by LiteLLM.
- Kept tests focused on server-side provider construction and did not assert client-provided model names directly select provider types.
- Encoded `x-gateway-session-id` as gateway-only runtime context in graph contracts and asserted it is absent from outbound/provider/advisor-visible state.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- The task-level RED command failed during collection because the planned production identifiers do not exist yet. This is the expected RED state for this plan:
  - `llm_gateway_advisor.adapters.registry`
  - `llm_gateway_advisor.orchestration`
  - `llm_gateway_advisor.adapters.anthropic`
  - `llm_gateway_advisor.adapters.openai_compatible`
- Existing quick regression suite passed, confirming the new RED tests did not break current implemented behavior.

## Verification

- `uv run pytest tests/test_adapter_registry.py tests/test_orchestration_graph.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py -q`
  - Result: expected RED failure, 4 collection errors for missing planned production modules/identifiers only.
- `uv run pytest tests/test_streaming_contract.py tests/test_advisor_orchestration.py tests/test_fake_provider.py -q`
  - Result: 18 passed.

## Known Stubs

None. Empty lists in graph tests are intentional state fixtures, not runtime/UI stubs.

## Threat Flags

None. This plan adds tests only and introduces no new runtime network endpoints, auth paths, file access patterns, schema changes, or trust-boundary implementation.

## TDD Gate Compliance

- RED commit exists: `b48bbe9` (`test(03-06): add RED adapter registry and graph contracts`).
- GREEN commit is intentionally absent because Plan 03-06 is a RED-only contract plan and production implementation is deferred to later Phase 3 plans.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Ready for the adapter registry, orchestration graph, Anthropic adapter, and LiteLLM-backed OpenAI-compatible implementation plans to make these RED contracts pass.
- Production implementation should preserve the exact gate/error messages asserted here: `This adapter is disabled by configuration or registry gate.` and `Streaming is not supported by this adapter.`

## Self-Check: PASSED

- Created files exist:
  - `tests/test_adapter_registry.py`
  - `tests/test_orchestration_graph.py`
  - `tests/test_anthropic_adapter_contract.py`
  - `tests/test_litellm_openai_compatible_adapter_contract.py`
- Task commit exists: `b48bbe9`
- Shared orchestrator artifacts were not modified.

---

_Phase: 03-multi-turn-ledger-provider-adapters_
_Completed: 2026-06-02_
