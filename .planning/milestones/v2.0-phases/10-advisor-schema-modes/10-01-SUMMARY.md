---
phase: 10-advisor-schema-modes
plan: "01"
subsystem: configuration-and-schema-policy
tags: [pydantic, advisor, schema-policy, validation, tdd]
requires:
  - phase: 09-openai-chat-completions-ingress
    provides: Protocol-neutral GatewayRequest and shared advisor orchestration seam
provides:
  - Immutable advisor schema policy with exact behavioral and strict high_fidelity logical contracts
  - Fail-closed operator schema-mode configuration with offline diagnostics
affects: [10-02-advisor-schema-wiring, 10-03-advisor-schema-fixtures, gateway]
tech-stack:
  added: []
  patterns:
    - Frozen slotted policy as the sole future owner of advisor schema, name, input validation, and request construction
    - Nested Pydantic Literal configuration with a pure semantic diagnostic
key-files:
  created:
    - src/llm_gateway_advisor/services/advisor_schema.py
    - tests/test_advisor_schema_policy.py
  modified:
    - src/llm_gateway_advisor/config/settings.py
    - src/llm_gateway_advisor/config/validate.py
    - config/gateway.example.yaml
    - tests/test_config_settings.py
    - tests/test_config_dry_run.py
key-decisions:
  - "Behavioral retains the legacy descriptor verbatim; high_fidelity is a gateway-owned advisor-tool-schema/v1 generic-custom-tool subset."
  - "Advisor mode stays operator-owned in Settings and validation remains adapter/network-free."
patterns-established:
  - "AdvisorSchemaPolicy: frozen/slotted policy surfaces isolate schema semantics before later gateway wiring."
  - "AdvisorConfig: default-safe nested config follows BudgetConfig with a Literal fail-closed mode."
requirements-completed: [SCHM-01, SCHM-02]
duration: 1min
completed: 2026-07-23
---

# Phase 10 Plan 01: Advisor Schema Policy and Config Summary

**Frozen AdvisorSchemaPolicy preserves the legacy behavioral descriptor while defining a locally validated, gateway-owned strict high_fidelity custom-tool subset and fail-closed operator configuration.**

## Performance

- **Duration:** 1 min
- **Started:** 2026-07-23T00:05:29Z
- **Completed:** 2026-07-23T00:07:24Z
- **Tasks:** 2/2
- **Files modified:** 7

## Accomplishments

- Added the frozen, slotted `AdvisorSchemaPolicy` and `AdvisorSchemaMode`, including the exact legacy behavioral descriptor, a stable `advisor` name, strict high_fidelity input validation, and non-streaming advisor request building.
- Defined high_fidelity only as the internal `advisor-tool-schema/v1` gateway-owned generic custom-tool subset; it rejects non-object, missing, blank, non-string, and unknown-key input without beta passthrough or an official Claude Code schema claim.
- Added nested `AdvisorConfig` with a behavioral default and a fail-closed Pydantic `Literal`, plus an adapter/network-free `validate-config` diagnostic and documented example YAML.

## Task Commits

Each task was committed atomically:

1. **Task 1: Define and lock the immutable advisor schema policy contract** — `0a04444` (`feat`)
2. **Task 2: Add fail-closed operator configuration and offline diagnostics** — `34f4715` (`feat`)

## Files Created/Modified

- `src/llm_gateway_advisor/services/advisor_schema.py` — Immutable policy authority for tool descriptor, stable name, high_fidelity validation, and advisor subrequest construction.
- `tests/test_advisor_schema_policy.py` — Policy contract tests for legacy compatibility, strict high_fidelity schema, rejection paths, and request construction.
- `src/llm_gateway_advisor/config/settings.py` — `AdvisorConfig` nested under `Settings` with behavioral default and literal validation.
- `src/llm_gateway_advisor/config/validate.py` — Pure fail-closed advisor-mode semantic check and deterministic selected-mode diagnostic.
- `config/gateway.example.yaml` — Behavioral default and an accurate high_fidelity opt-in explanation.
- `tests/test_config_settings.py` — Default, opt-in, invalid-mode, and example-config coverage.
- `tests/test_config_dry_run.py` — Offline diagnostics for both accepted modes, while retaining the no-adapter/no-network guard.

## Decisions Made

- Behavioral mode returns the old logical descriptor with the same ordered keys and values, preserving the legacy contract before gateway wiring.
- High fidelity is deliberately constrained to `type`, `name`, `description`, and a closed object `input_schema`; it has no `strict`, beta, optional, or passthrough fields and does not claim to be an official Claude Code schema.
- The plan intentionally did not modify `GatewayRequest`, gateway dispatch, adapters, ingress, or `orchestrate_stream`; those are explicitly deferred to later plans.

## Verification

- `uv run pytest -q tests/test_advisor_schema_policy.py` — 11 passed.
- `uv run pytest -q tests/test_config_settings.py tests/test_config_dry_run.py tests/test_advisor_schema_policy.py` — 42 passed.
- `uv run pytest -q tests/ -x` — 277 passed; one pre-existing Starlette/httpx TestClient deprecation warning.
- No tracked files were deleted and no stub markers were found in plan-created or plan-modified files.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Synchronized the declared development test extra before TDD execution.**
- **Found during:** Task 1
- **Issue:** The worktree environment initially had no `pytest` executable, so the specified test command could not start.
- **Fix:** Ran `uv sync --extra dev`, using only dependencies already declared in `pyproject.toml`; no package was added or substituted.
- **Files modified:** None
- **Verification:** The policy, focused config, and full test commands all completed successfully.
- **Committed in:** Not applicable (environment-only action)

---

**Total deviations:** 1 auto-fixed (1 blocking environment issue)
**Impact on plan:** No source scope expansion and no new dependency; required verification became runnable.

## TDD Gate Compliance

- Tests were written and run red before implementation for both tasks, then run green after implementation.
- The RED and GREEN changes were retained together in each task’s required atomic task commit, rather than separate `test(...)` and `feat(...)` commits. This is a process-only exception to the executor TDD commit convention; behavioral verification is complete.

## Issues Encountered

- The local `gsd-sdk` binary does not expose the executor `query` subcommands, so automated state-handler updates were unavailable. Planning-state updates are recorded in the final metadata commit as a manual equivalent.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 10 Plan 02 can thread `AdvisorSchemaPolicy` from `Settings` into the existing shared gateway stream without adding fields to `GatewayRequest` or forking orchestration.
- The currently added policy is intentionally unconnected to dispatch; later plans must consume it rather than recreate a descriptor or request builder.

## Self-Check: PASSED

- Found `src/llm_gateway_advisor/services/advisor_schema.py` and `tests/test_advisor_schema_policy.py`.
- Found task commits `0a04444` and `34f4715` in git history.

---
*Phase: 10-advisor-schema-modes*
*Completed: 2026-07-23*
