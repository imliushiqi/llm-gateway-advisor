---
phase: 04-hardening-claude-code-acceptance
plan: 01
subsystem: api-security
tags: [provider-boundary, header-allowlist, adapter-boundary, tdd, fastapi]

requires:
  - phase: 03-multi-turn-ledger-provider-adapters
    provides: Adapter registry, canonical transcript conversion, streaming/non-streaming provider paths
provides:
  - Explicit AdapterMessageRequest.forwarded_headers boundary
  - Allowlisted inbound header forwarding for streaming and non-streaming provider calls
  - Regression coverage for request-time provider target override rejection
affects: [phase-04-hardening, provider-adapters, ingress, transcript]

tech-stack:
  added: []
  patterns:
    - Lowercased auth/header allowlist creates the only adapter-visible forwarded header subset
    - Settings.resolve_route remains the authority for provider/model target selection
    - Test-local asyncio hook runs existing async contract tests without new package installs

key-files:
  created:
    - tests/test_provider_boundary.py
  modified:
    - src/llm_gateway_advisor/adapters/base.py
    - src/llm_gateway_advisor/ingress/messages.py
    - src/llm_gateway_advisor/services/messages.py
    - src/llm_gateway_advisor/transcript/conversion.py
    - tests/conftest.py

key-decisions:
  - "Forwarded provider headers are represented as an explicit AdapterMessageRequest.forwarded_headers mapping instead of raw request headers."
  - "Streaming and non-streaming paths both derive provider targets through Settings.resolve_route and never from request body override fields."

patterns-established:
  - "Provider boundary requests include only lowercased allowlisted headers selected at ingress."
  - "Provider target authority remains static settings route resolution before adapter calls."

requirements-completed: [R16, R18, R22]

duration: 5m54s
completed: 2026-06-03
---

# Phase 04 Plan 01: Provider Boundary Hardening Summary

**Explicit adapter request boundary with allowlisted header forwarding and config-owned provider target authority**

## Performance

- **Duration:** 5m54s
- **Started:** 2026-06-03T10:36:37Z
- **Completed:** 2026-06-03T10:42:31Z
- **Tasks:** 3
- **Files modified:** 6

## Accomplishments

- Added provider boundary regression tests covering streaming and non-streaming adapter-visible header forwarding.
- Added `AdapterMessageRequest.forwarded_headers` and populated it only from `settings.ingress.auth_header_allowlist`.
- Preserved static, config-owned provider routing through `Settings.resolve_route` while request-time override fields remain rejected before adapter calls.

## Task Commits

Each task was committed atomically:

1. **Task 1: RED provider boundary tests for allowlist and static targets** - `70723b0` (test)
2. **Task 2: GREEN enforce allowlisted forwarding and static provider target authority** - `3a56601` (feat)
3. **Task 3: REFACTOR boundary seams without broadening scope** - `c5f6e99` (refactor)

**Plan metadata:** committed separately after this summary.

## Files Created/Modified

- `tests/test_provider_boundary.py` - Regression tests for allowlisted forwarded headers and rejected provider target override fields on both provider paths.
- `src/llm_gateway_advisor/adapters/base.py` - Adds explicit `forwarded_headers` adapter request boundary field.
- `src/llm_gateway_advisor/ingress/messages.py` - Builds lowercased allowlisted forwarded header subsets and applies them to streaming adapter requests.
- `src/llm_gateway_advisor/services/messages.py` - Accepts and applies forwarded header subsets to non-streaming adapter requests.
- `src/llm_gateway_advisor/transcript/conversion.py` - Carries forwarded header subsets through canonical transcript conversion into adapter requests.
- `tests/conftest.py` - Adds a small pytest hook for existing `pytest.mark.asyncio` tests without installing new dependencies.

## Decisions Made

- Forwarded headers cross the adapter boundary only through an explicit `forwarded_headers` mapping, never as raw request header objects.
- Route resolution in both streaming and non-streaming provider paths uses `Settings.resolve_route`, preserving gateway-owned provider/model authority.
- Existing async adapter contract tests are supported with a tiny test hook instead of adding a new dev package.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added test-local asyncio execution hook**

- **Found during:** Task 2 (GREEN enforce allowlisted forwarding and static provider target authority)
- **Issue:** The plan verification suite includes async adapter contract tests marked `pytest.mark.asyncio`, but the dev dependency set does not include an asyncio pytest plugin, causing those tests to fail before boundary behavior could be verified.
- **Fix:** Added a minimal `pytest_pyfunc_call` hook in `tests/conftest.py` to run marked async tests with `asyncio.run()`.
- **Files modified:** `tests/conftest.py`
- **Verification:** `uv run --extra dev pytest tests/test_provider_boundary.py tests/test_config_settings.py tests/test_adapter_registry.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py -q`
- **Committed in:** `3a56601`

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Required to execute the specified verification suite without package installs or scope expansion.

## Issues Encountered

- RED behaved as expected: the new provider boundary tests failed because `AdapterMessageRequest` did not yet expose `forwarded_headers`.
- Final verification passes, with pre-existing pytest warnings about unknown `asyncio` marks and FastAPI TestClient deprecation.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Provider boundary hardening is ready for follow-on Phase 4 redaction, error taxonomy, dry-run config validation, and Claude Code smoke acceptance work.

## Self-Check: PASSED

- Created summary file path: `.planning/phases/04-hardening-claude-code-acceptance/04-01-SUMMARY.md`
- Verified task commits exist: `70723b0`, `3a56601`, `c5f6e99`
- Final verification command passed: `35 passed, 9 warnings`

---

_Phase: 04-hardening-claude-code-acceptance_
_Completed: 2026-06-03_
