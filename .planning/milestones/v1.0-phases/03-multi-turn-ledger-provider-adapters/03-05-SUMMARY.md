---
phase: 03-multi-turn-ledger-provider-adapters
plan: 05
subsystem: adapters
tags: [provider-adapters, anthropic, litellm, registry, pydantic]

requires:
  - phase: 03-multi-turn-ledger-provider-adapters
    provides: Provider adapter boundary, registry contract tests, and Plan 03-00 package approval context.
provides:
  - Config-gated adapter registry with fail-closed construction.
  - Anthropic provider adapter for complete, stream, usage, capabilities, and error normalization.
  - LiteLLM-backed OpenAI-compatible adapter behind config and registry gates.
affects:
  [phase-03-request-path-wiring, phase-03-example-config, phase-04-hardening]

tech-stack:
  added: [anthropic, litellm]
  patterns:
    [
      adapter-registry-gate,
      provider-boundary-normalization,
      fail-closed-provider-config,
    ]

key-files:
  created:
    - src/llm_gateway_advisor/adapters/anthropic.py
    - src/llm_gateway_advisor/adapters/openai_compatible.py
  modified:
    - src/llm_gateway_advisor/adapters/registry.py
    - src/llm_gateway_advisor/config/settings.py
    - src/llm_gateway_advisor/app.py
    - tests/test_adapter_registry.py
    - pyproject.toml
    - uv.lock

key-decisions:
  - "Provider gate settings fail closed: absent providers, including openai_compatible, resolve to enabled=false."
  - "App factory attaches adapter_registry while preserving existing injected adapters for request-path ownership by Plan 03-04."
  - "Provider SDK payload and error handling stay contained in adapter files and expose only normalized adapter boundary types."

patterns-established:
  - "Adapter construction requires both settings.provider_gate(...).enabled and AdapterRegistry allowlist membership."
  - "Real provider adapters normalize complete responses, stream events, usage metadata, and sanitized errors at the provider boundary."

requirements-completed: [R14, R15, R19, R20]

duration: 45min
completed: 2026-06-03
---

# Phase 03 Plan 05: Adapter Registry and Real Provider Adapters Summary

**Config-gated Anthropic and LiteLLM OpenAI-compatible provider adapters with normalized usage, streaming, capabilities, and error boundaries.**

## Performance

- **Duration:** 45 min
- **Started:** 2026-06-03T01:37:00Z
- **Completed:** 2026-06-03T02:22:25Z
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments

- Added fail-closed provider gate settings and registry construction so adapter exposure requires both config enablement and registry allowlist membership.
- Attached `app.state.adapter_registry` in `create_app` without changing request-path service or ingress ownership.
- Implemented Anthropic and LiteLLM-backed OpenAI-compatible adapters for non-streaming messages, streaming events, capability metadata, usage extraction, and sanitized error normalization.
- Added approved runtime dependencies `anthropic` and `litellm` with lockfile updates.

## Task Commits

Each task was committed atomically:

1. **Task 1 RED: adapter registry gate tests** - `ed18a49` (test)
2. **Task 1 GREEN: adapter registry gates** - `c392ba0` (feat)
3. **Task 2 GREEN: real provider adapters** - `42b5553` (feat)

**Plan metadata:** pending final docs commit

_Note: TDD tasks may have multiple commits (test → feat → refactor). Task 2 already had contract tests present from dependent RED plans, so implementation was committed as the GREEN step._

## Files Created/Modified

- `src/llm_gateway_advisor/adapters/anthropic.py` - Anthropic adapter with normalized complete, stream, usage, capabilities, and errors.
- `src/llm_gateway_advisor/adapters/openai_compatible.py` - LiteLLM-backed OpenAI-compatible adapter with normalized complete, stream, usage, capabilities, and errors.
- `src/llm_gateway_advisor/adapters/registry.py` - Adapter registry now uses fail-closed provider gates and concrete adapter factories.
- `src/llm_gateway_advisor/config/settings.py` - Added `AdapterGateConfig` and `Settings.provider_gate` for server-owned provider construction gates.
- `src/llm_gateway_advisor/app.py` - App factory attaches `adapter_registry` while preserving existing adapter injection.
- `tests/test_adapter_registry.py` - Added RED coverage for absent-provider fail-closed defaults and app-state registry injection.
- `pyproject.toml` - Added `anthropic` and `litellm` dependencies.
- `uv.lock` - Locked provider adapter dependency graph.

## Decisions Made

- Provider gates are fail-closed: absent provider config means `enabled=false`, including the secondary `openai_compatible` adapter.
- `build_adapter_registry` registers factory names for `anthropic` and `openai_compatible` without constructing SDK clients until a gated provider is built.
- Request-path files remained untouched; registry consumption remains owned by Plan 03-04.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] Added app-state registry injection test and implementation**

- **Found during:** Task 1 (Implement adapter registry gate and settings)
- **Issue:** Existing tests covered registry construction but did not prove `create_app` attached the registry required by the plan.
- **Fix:** Added RED test for `app.state.adapter_registry` and implemented factory injection.
- **Files modified:** `tests/test_adapter_registry.py`, `src/llm_gateway_advisor/app.py`
- **Verification:** `uv run pytest tests/test_adapter_registry.py -q`
- **Committed in:** `ed18a49`, `c392ba0`

**2. [Rule 1 - Bug] Supported synchronous capability implementations in registry gate**

- **Found during:** Task 2 (Implement Anthropic and LiteLLM-backed OpenAI-compatible adapters)
- **Issue:** Real adapter contract tests call `capabilities()` synchronously while earlier registry helper awaited async-only capability methods.
- **Fix:** Made `AdapterRegistry.require_capability` accept synchronous or awaitable capability results.
- **Files modified:** `src/llm_gateway_advisor/adapters/registry.py`
- **Verification:** `uv run pytest tests/test_adapter_registry.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py tests/test_fake_provider.py -q`
- **Committed in:** `42b5553`

---

**Total deviations:** 2 auto-fixed (1 missing critical, 1 bug)
**Impact on plan:** Both fixes were required to satisfy the plan's app-state registry and adapter capability contract. No request-path or example-config scope was added.

## Issues Encountered

- `ctx7` CLI was unavailable in the worktree environment, so current docs lookup could not be performed through the required fallback. Implementation stayed within checked-in contract tests and approved dependencies.
- Initial branch assertion reset the worktree to the expected orchestrator base and exited non-zero after reset; subsequent inspection confirmed the worktree was on `worktree-agent-a7d3b0b50a510d147` at `61536e2` before edits.

## User Setup Required

External service credentials are needed only for live provider calls:

- `ANTHROPIC_API_KEY` for Anthropic SDK construction when configured.
- `LITELLM_OPENAI_COMPATIBLE_API_KEY` or `OPENAI_COMPATIBLE_API_KEY` for LiteLLM OpenAI-compatible calls.

## Known Stubs

None. Stub scan found only Pydantic's intentional empty environment prefix (`env_prefix=""`) in `src/llm_gateway_advisor/config/settings.py`.

## Threat Flags

| Flag                                    | File                                                                                                     | Description                                                                            |
| --------------------------------------- | -------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| threat_flag: package-runtime            | `pyproject.toml`, `uv.lock`                                                                              | Added approved `anthropic` and `litellm` runtime dependencies for provider SDK access. |
| threat_flag: external-provider-boundary | `src/llm_gateway_advisor/adapters/anthropic.py`, `src/llm_gateway_advisor/adapters/openai_compatible.py` | External provider responses and errors now enter the normalized adapter boundary.      |

## Verification

- `uv run pytest tests/test_adapter_registry.py -q` — 9 passed.
- `uv run pytest tests/test_adapter_registry.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py tests/test_fake_provider.py -q` — 23 passed.
- `uv run pytest -q` — 94 passed.

## Self-Check: PASSED

- Created files exist: `src/llm_gateway_advisor/adapters/anthropic.py`, `src/llm_gateway_advisor/adapters/openai_compatible.py`.
- Modified files committed in task commits: `tests/test_adapter_registry.py`, `src/llm_gateway_advisor/adapters/registry.py`, `src/llm_gateway_advisor/config/settings.py`, `src/llm_gateway_advisor/app.py`, `pyproject.toml`, `uv.lock`.
- Task commits exist: `ed18a49`, `c392ba0`, `42b5553`.
- Shared orchestrator artifacts `STATE.md` and `ROADMAP.md` were not modified.

## Next Phase Readiness

- Registry and adapters are ready for Plan 03-04 request-path registry/capability consumption.
- Plan 03-07 can document provider gate config examples without retroactive code changes.

---

_Phase: 03-multi-turn-ledger-provider-adapters_
_Completed: 2026-06-03_
