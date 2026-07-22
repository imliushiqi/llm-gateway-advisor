---
phase: 04-hardening-claude-code-acceptance
plan: 03
subsystem: config-validation
tags: [dry-run, config, cli, provider-boundary, tdd]

requires:
  - phase: 04-hardening-claude-code-acceptance
    provides: Provider boundary hardening and diagnostics redaction foundations from 04-01 and 04-02
provides:
  - Explicit dry-run config validation workflow before gateway startup
  - Semantic route/provider/header/base_url validation without adapter construction or network calls
  - Thin validate-config operator CLI entrypoint with safe actionable diagnostics
affects: [phase-04-hardening, operator-cli, config, provider-routing]

tech-stack:
  added: []
  patterns:
    - Settings-owned semantic validation via config.validate
    - CLI loads Settings then calls validate_settings without serving traffic
    - Dry-run diagnostics redact secret-like base_url query values

key-files:
  created:
    - src/llm_gateway_advisor/config/validate.py
    - src/llm_gateway_advisor/cli.py
    - tests/test_config_dry_run.py
    - .planning/phases/04-hardening-claude-code-acceptance/04-03-SUMMARY.md
  modified:
    - tests/test_config_settings.py
    - tests/conftest.py
    - config/gateway.example.yaml

key-decisions:
  - "validate_settings performs semantic checks only and never constructs provider adapters."
  - "validate-config is a thin module CLI that returns 0 on success and 1 with redacted diagnostics on validation failure."
  - "R19 remains metadata-only: usage and budget validation reports provider-reported usage metadata without adding a policy engine."

patterns-established:
  - "Dry-run config validation checks configured Settings rather than duplicating YAML parsing."
  - "Provider base URLs allow HTTPS and explicit local HTTP test URLs, while rejecting malformed non-local URLs and sensitive query parameters."

requirements-completed: [R18, R19, R24]

duration: 46min
completed: 2026-06-03
---

# Phase 04 Plan 03: Dry-Run Config Validation Summary

**Operator dry-run validation now checks static routes, provider gates, adapter types, base URLs, header allowlists, and usage metadata without provider network calls.**

## Performance

- **Duration:** 46 min
- **Started:** 2026-06-03T10:07:30Z
- **Completed:** 2026-06-03T10:53:33Z
- **Tasks:** 3
- **Files modified:** 7

## Accomplishments

- Added RED coverage for dry-run validation success, invalid route/provider settings, unsafe header allowlists, redacted diagnostics, and no-network behavior.
- Implemented `ConfigValidationError`, `validate_settings(settings)`, and `python -m llm_gateway_advisor.cli validate-config [path]`.
- Updated the example config so the documented static routes validate successfully while preserving established opaque aliases.
- Kept budget/usage scope minimal by surfacing provider-reported usage metadata as configuration metadata only.

## Task Commits

Each task was committed atomically:

1. **Task 1: RED dry-run config validation tests** - `c30162e` (test)
2. **Task 2: GREEN semantic validator and CLI entrypoint** - `8c82103` (feat)
3. **Task 3: REFACTOR validator diagnostics and example config** - `db96ed6` (refactor)

Additional auto-fix commit during Task 3 verification:

- **Task 3 blocking verification fix** - `88753d3` (fix)

**Plan metadata:** committed separately after this summary.

## Files Created/Modified

- `src/llm_gateway_advisor/config/validate.py` - Semantic dry-run validator for static routes, provider gates, adapters, base URLs, header allowlists, and metadata diagnostics.
- `src/llm_gateway_advisor/cli.py` - Thin `validate-config` CLI/module entrypoint that loads settings and prints safe diagnostics.
- `tests/test_config_dry_run.py` - Dry-run validation behavior coverage, including redaction and no-network assertions.
- `tests/test_config_settings.py` - Existing settings metadata regression coverage for R19.
- `tests/conftest.py` - Test-local asyncio hook needed by existing adapter registry verification.
- `config/gateway.example.yaml` - Example config now documents usage metadata mode and validates with enabled static providers.
- `.planning/phases/04-hardening-claude-code-acceptance/04-03-SUMMARY.md` - This execution summary.

## Decisions Made

- Dry-run validation validates `Settings` semantics rather than creating a second YAML parser.
- The validator uses a fixed adapter allowlist matching the current registry factories: `anthropic` and `openai_compatible`.
- `base_url` validation accepts HTTPS and explicit local HTTP endpoints for local/test workflows, while rejecting malformed URLs and secret-bearing query parameters.
- R19 stays metadata-only and does not introduce a budget policy engine or DSL.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added test-local asyncio execution hook**

- **Found during:** Task 3 (REFACTOR validator diagnostics and example config)
- **Issue:** The plan verification command includes existing `tests/test_adapter_registry.py` async tests marked `pytest.mark.asyncio`, but the environment has no pytest asyncio plugin, causing verification to fail before dry-run validation behavior could be confirmed.
- **Fix:** Added a minimal `pytest_pyfunc_call` hook in `tests/conftest.py` to run marked coroutine tests with `asyncio.run()`.
- **Files modified:** `tests/conftest.py`
- **Verification:** `uv run --extra dev pytest tests/test_config_dry_run.py tests/test_config_settings.py tests/test_adapter_registry.py -q && uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml`
- **Committed in:** `88753d3`

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Required to run the specified verification suite without package installs or scope expansion.

## Issues Encountered

- RED behaved as expected: dry-run tests failed because `llm_gateway_advisor.config.validate` and `llm_gateway_advisor.cli` did not exist.
- Initial GREEN implementation exposed two correctness gaps before commit: the example config still had a disabled routed provider, and secret-query redaction needed literal `[REDACTED]` output. Both were fixed before the GREEN commit.
- Final verification passes with existing warnings about unknown `asyncio` marks and FastAPI TestClient deprecation.

## Known Stubs

None.

## Threat Flags

None.

## User Setup Required

None - no external service configuration required.

## Verification

- `uv run --extra dev pytest tests/test_config_dry_run.py tests/test_config_settings.py tests/test_adapter_registry.py tests/test_usage_aggregation.py -q`
- `uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml`
- Result: 39 passed, 3 warnings; CLI validation passed.

## Self-Check: PASSED

- Created summary file path: `.planning/phases/04-hardening-claude-code-acceptance/04-03-SUMMARY.md`
- Verified task commits exist: `c30162e`, `8c82103`, `88753d3`, `db96ed6`
- Final verification command passed: `39 passed, 3 warnings`; `validate-config` exited 0 for the example config.
- Shared orchestrator artifacts `STATE.md` and `ROADMAP.md` were not modified by this executor.

## Next Phase Readiness

Dry-run config validation is ready for the remaining Phase 04 Claude Code acceptance work. Operators can now validate the static config before starting the gateway.

---

_Phase: 04-hardening-claude-code-acceptance_
_Completed: 2026-06-03_
