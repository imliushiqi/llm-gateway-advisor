---
phase: 04-hardening-claude-code-acceptance
plan: 02
subsystem: diagnostics
tags: [redaction, errors, observability, fastapi, pytest]

requires:
  - phase: 01-anthropic-messages-gateway-skeleton
    provides: gateway-owned error envelope and structured observability baseline
  - phase: 03-multi-turn-ledger-provider-adapters
    provides: provider adapter error normalization and transcript validation paths
provides:
  - broad recursive diagnostics redaction coverage for nested provider fragments
  - sensitive URL query parameter redaction in centralized logging helpers
  - stable gateway-owned error taxonomy regression coverage
affects: [phase-04-hardening, diagnostics, provider-errors, observability]

tech-stack:
  added: []
  patterns:
    - central redact_value-based sanitization
    - gateway-owned ErrorResponse envelopes
    - TDD red/green/refactor commits

key-files:
  created:
    - .planning/phases/04-hardening-claude-code-acceptance/04-02-SUMMARY.md
  modified:
    - src/llm_gateway_advisor/observability/logging.py
    - src/llm_gateway_advisor/ingress/errors.py
    - tests/test_logging_redaction.py
    - tests/test_auth_and_errors.py

key-decisions:
  - "Sensitive URL query parameter values are redacted centrally in redact_value while preserving scheme, host, path, and non-sensitive query fields."
  - "Client error responses remain gateway-owned and only expose safe provider name, retryable, and raw_code fields."

patterns-established:
  - "Use redact_value/log_event as the only diagnostics redaction boundary."
  - "Provider exception text and raw provider fragments stay out of client error envelopes."

requirements-completed: [R4, R17, R21, R22]

duration: 35min
completed: 2026-06-03
---

# Phase 04 Plan 02: Diagnostics Hardening Summary

**Centralized diagnostics redaction now masks nested provider secrets and sensitive URL query values while preserving safe operator context and gateway-owned error envelopes.**

## Performance

- **Duration:** 35 min
- **Started:** 2026-06-03T10:07:00Z
- **Completed:** 2026-06-03T10:42:05Z
- **Tasks:** 3
- **Files modified:** 5

## Accomplishments

- Added RED regression coverage for nested provider error fragments containing authorization, bearer, api_key, token, secret, and sensitive URL query parameters.
- Implemented centralized URL query redaction in `redact_value`, preserving URL structure and non-sensitive query parameters.
- Extended gateway error regression coverage for safe provider diagnostics and fallback internal error envelopes without raw exception leakage.
- Refactored query sensitivity handling into a focused helper while keeping redaction centralized.

## Task Commits

Each task was committed atomically:

1. **Task 1: RED diagnostics tests for broad redaction and taxonomy consistency** - `3ae992b` (test)
2. **Task 2: GREEN central redaction and normalized gateway errors** - `61d4f6f` (feat)
3. **Task 3: REFACTOR diagnostics helpers with regression guard** - `bbe1378` (refactor)

**Plan metadata:** pending final docs commit

## Files Created/Modified

- `tests/test_logging_redaction.py` - Adds broad recursive redaction and sensitive URL query regression tests.
- `tests/test_auth_and_errors.py` - Adds safe provider diagnostics and fallback internal error envelope coverage.
- `src/llm_gateway_advisor/observability/logging.py` - Implements centralized sensitive URL query parameter redaction.
- `src/llm_gateway_advisor/ingress/errors.py` - Sanitizes provider raw codes before including them in error envelopes.
- `.planning/phases/04-hardening-claude-code-acceptance/04-02-SUMMARY.md` - Documents execution results.

## Decisions Made

- Sensitive URL query parameter values are redacted centrally in `redact_value`; URL scheme, host, path, fragment, and non-sensitive query fields remain available for diagnosis.
- Gateway client errors continue to expose only gateway-owned taxonomy plus safe provider diagnostics: provider name, retryable flag, and safe raw code.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- During RED setup, the new test class insertion accidentally replaced the existing `NonTextOnlyAdapter` test fixture. This was corrected before the RED commit so failures represented only intended diagnostics hardening gaps.

## Known Stubs

None.

## Threat Flags

None.

## User Setup Required

None - no external service configuration required.

## Verification

- `uv run --extra dev pytest tests/test_logging_redaction.py tests/test_auth_and_errors.py tests/test_phase01_observability_contract.py -q`
- Result: 19 passed, 1 existing Starlette/httpx deprecation warning.

## Self-Check: PASSED

- Created/modified files exist.
- Task commits found: `3ae992b`, `61d4f6f`, `bbe1378`.
- Shared orchestrator artifacts `STATE.md` and `ROADMAP.md` were not modified by this executor.

## Next Phase Readiness

Diagnostics redaction and error taxonomy hardening are ready for the remaining Phase 04 acceptance hardening plans.

---

_Phase: 04-hardening-claude-code-acceptance_
_Completed: 2026-06-03_
