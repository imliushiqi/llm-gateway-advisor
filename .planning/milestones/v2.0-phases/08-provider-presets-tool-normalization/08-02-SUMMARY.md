---
phase: 08-provider-presets-tool-normalization
plan: 02
subsystem: provider-configuration
tags: [provider-presets, pydantic, validation, litellm, tdd]
requires:
  - phase: 08-provider-presets-tool-normalization
    provides: Config-owned OpenAI-compatible adapter configuration boundary
provides:
  - Immutable DeepSeek, OpenRouter, and GLM v1 provider contracts
  - Offline preset, endpoint, auth-reference, and model-alias validation
  - Operator-facing preset selection in the example gateway configuration
affects: [phase-08-provider-presets-tool-normalization, phase-09-openai-ingress]
tech-stack:
  added: []
  patterns:
    - Resolve provider endpoint, secret environment reference, and capabilities exclusively from static catalog entries
    - Validate preset selections before adapter construction or any provider interaction
key-files:
  created:
    - src/llm_gateway_advisor/config/presets.py
    - tests/test_provider_presets.py
  modified:
    - src/llm_gateway_advisor/config/settings.py
    - src/llm_gateway_advisor/config/validate.py
    - src/llm_gateway_advisor/adapters/registry.py
    - config/gateway.example.yaml
key-decisions:
  - "Use an immutable in-package catalog for versioned provider endpoint, auth reference, model alias, and capability contracts."
  - "Treat preset endpoint and authentication references as server-owned values, rejecting contradictory operator configuration."
patterns-established:
  - "A preset route resolves only declared aliases and passes catalog-derived adapter configuration through the registry."
requirements-completed: [PROV-02]
duration: 5min
completed: 2026-07-22
---

# Phase 08 Plan 02: Static Provider Presets Summary

**DeepSeek, OpenRouter, and GLM now have immutable v1 endpoint, authentication-reference, model-alias, and capability contracts that offline validation resolves before any adapter or provider interaction.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-07-22T22:08:36Z
- **Completed:** 2026-07-22T22:13:04Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- Added immutable, slotted `PresetV1` catalog entries for `deepseek@v1`, `openrouter@v1`, and `glm@v1`, including explicit aliases and boolean capability declarations.
- Preserved GLM's fail-closed declaration: text streaming is supported, while tool-call streaming and streaming usage are explicitly false.
- Added pure offline semantic validation for malformed or unknown presets, unsupported aliases, contradictory endpoint/auth overrides, and secret-bearing URL diagnostics.
- Routed catalog-derived adapter configuration through `Settings` and the registry, and documented static preset selection using an opaque route alias.

## Task Commits

Each task was committed atomically:

1. **Task 1: Specify versioned preset and semantic-validation contracts** - `3b67201` (test)
2. **Task 2: Implement the preset catalog and offline selection validation** - `8684812` (feat)

## Files Created/Modified

- `src/llm_gateway_advisor/config/presets.py` - Defines frozen versioned provider catalog entries and strict model-alias resolution.
- `src/llm_gateway_advisor/config/settings.py` - Resolves preset-owned provider configuration and route models.
- `src/llm_gateway_advisor/config/validate.py` - Performs offline preset integrity, alias, endpoint, auth-reference, and diagnostic-redaction checks.
- `src/llm_gateway_advisor/adapters/registry.py` - Supplies resolved catalog configuration to adapter factories.
- `config/gateway.example.yaml` - Shows a DeepSeek preset behind an opaque route alias.
- `tests/test_provider_presets.py` - Locks the static catalog and safety semantics without provider I/O.

## Decisions Made

- Use an in-package frozen catalog rather than a YAML-loaded provider catalog so reviewed endpoint, secret-reference, and capability contracts cannot be changed at runtime.
- Reject all endpoint and authentication-environment overrides for a selected preset; only the catalog owns those values.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- The GSD SDK installed on this environment does not expose the documented `query` handlers, so planning state and requirement metadata were updated directly using the established repository format.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Plan 08-03 can consume the selected preset's capability declarations for fixture capability matrices and registry fail-closed gates.
- `uv run pytest -q` passes with 241 tests; `git diff -- tests/fixtures` is empty, so protected golden fixtures remain untouched.

## Known Stubs

None.

## Self-Check: PASSED

- Confirmed all six listed implementation and contract-test files exist.
- Confirmed task commits `3b67201` and `8684812` exist in Git history.
- `uv run pytest -q` passed with 241 tests.
- `git diff -- tests/fixtures` showed no golden fixture modifications.

---
*Phase: 08-provider-presets-tool-normalization*
*Completed: 2026-07-22*
