---
phase: 07-hard-budget-enforcement
plan: 01
subsystem: usage-config
tags: [budget, pydantic, token-reservation, tdd]
requires:
  - phase: 06-durable-session-ledger
    provides: Async durable storage foundation for later budget persistence
provides:
  - Default-off, validated session token budget configuration
  - Protocol-neutral per-call reservation, observation, and settlement contracts
  - Deterministic `(session_id, request_id, call_id)` policy identity
affects: [07-02, 07-03, session-store, gateway-dispatch]
tech-stack:
  added: []
  patterns:
    - Conservative max_tokens reservation per provider dispatch
    - Monotonic cumulative usage reconciliation with unknown-usage retention
key-files:
  created:
    - src/llm_gateway_advisor/usage/budget.py
    - tests/test_budget_policy.py
  modified:
    - src/llm_gateway_advisor/config/settings.py
    - src/llm_gateway_advisor/config/validate.py
    - config/gateway.example.yaml
    - tests/test_config_settings.py
    - tests/test_config_dry_run.py
key-decisions:
  - "Use max_session_tokens as the operator allowance and reserve each dispatch by request max_tokens."
  - "Treat a provider call as `(session_id, request_id, call_id)` so executor, advisor, and retry settlements cannot collide."
  - "Retain a reservation when final provider usage is unknown; cumulative observations reconcile monotonically."
patterns-established:
  - "BudgetPolicy remains provider- and ingress-neutral; UsageAggregator continues to record factual usage only."
  - "Disabled enforcement is a no-op: no chargeable reservation or settlement side effect."
requirements-completed: [BUDG-01, BUDG-03]
duration: 11min
completed: 2026-07-22
---

# Phase 07 Plan 01: Default-Off Budget Configuration and Policy Contracts Summary

**Default-disabled session token budgets now use conservative `max_tokens` reservations and idempotent per-provider-call settlement contracts without coupling policy to an ingress or provider.**

## Performance

- **Duration:** 11 min
- **Started:** 2026-07-22T21:11:15Z
- **Completed:** 2026-07-22T21:22:15Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments

- Added `BudgetConfig` with default-off enforcement, a bounded `max_session_tokens` allowance, Pydantic cross-field validation, semantic dry-run diagnostics, and documented YAML defaults.
- Added frozen/slotted `usage.budget` contracts, `BudgetPolicy`, and `BudgetController` for deterministic provider-call admission, reconciliation, and idempotent settlement.
- Added offline fixture-first tests for disabled mode, enabled configuration, distinct executor/advisor/retry identities, duplicate settlement, cumulative usage, and missing usage.

## Task Commits

Each task was committed atomically:

1. **Task 1: Specify default-off configuration and budget-policy contracts** - `b7ed81b` (test)
2. **Task 2: Implement budget configuration and protocol-neutral policy** - `0292d59` (feat)

## Files Created/Modified

- `src/llm_gateway_advisor/config/settings.py` - Defines validated default-off `BudgetConfig` on `Settings`.
- `src/llm_gateway_advisor/config/validate.py` - Adds safe budget semantic validation and diagnostics.
- `src/llm_gateway_advisor/usage/budget.py` - Provides neutral identity, reservation, settlement, policy, and runtime observation contracts.
- `config/gateway.example.yaml` - Documents disabled enforcement and the `max_tokens` reservation unit.
- `tests/test_config_settings.py` - Covers BudgetConfig defaults and bounds.
- `tests/test_config_dry_run.py` - Covers offline invalid enabled-budget diagnostics.
- `tests/test_budget_policy.py` - Covers policy admission, identities, reconciliation, and conservative missing-usage behavior.

## Decisions Made

- Use `max_session_tokens` rather than price tables or tokenizers, because this phase has no authoritative model pricing or tokenizer source.
- Preserve unknown provider usage at the reserved allowance rather than converting it to a zero-cost call.
- Keep `UsageAggregator` factual-only; later storage and gateway plans consume `usage.budget` contracts for enforcement authority.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- Initial semantic-validation test construction was corrected to exercise the dry-run validator without bypassing Pydantic configuration validation. The final suite verifies both layers independently.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Plan 07-02 can implement the `SessionStore` atomic reservation and settlement persistence behind these contracts.
- Plan 07-03 can wire the policy into shared gateway executor/advisor dispatch and terminal budget errors.

## Self-Check: PASSED

- Confirmed all listed implementation and test files exist.
- Confirmed task commits `b7ed81b` and `0292d59` exist in Git history.
- Stub scan found no placeholders or unwired empty data in plan files.

---
*Phase: 07-hard-budget-enforcement*
*Completed: 2026-07-22*
