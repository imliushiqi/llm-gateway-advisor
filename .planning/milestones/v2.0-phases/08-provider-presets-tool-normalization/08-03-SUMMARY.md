---
phase: 08-provider-presets-tool-normalization
plan: 03
subsystem: provider-adapters
tags: [provider-presets, capability-gates, streaming-tools, fixtures, tdd]
requires:
  - phase: 08-provider-presets-tool-normalization
    provides: Versioned provider catalog and normalized OpenAI-compatible adapter
provides:
  - Fixture-backed offline capability evidence for DeepSeek, OpenRouter, and GLM presets
  - Fail-closed selected-preset gates for streaming tool use and streaming usage
  - Executor-side streaming tool admission before advisor-enabled streams dispatch
affects: [phase-08-provider-presets-tool-normalization, phase-09-openai-ingress]
tech-stack:
  added: []
  patterns:
    - Check selected-preset capability declarations before constructing an adapter
    - Require executor streaming-tool support when injecting the advisor tool
key-files:
  created:
    - tests/fixtures/providers/deepseek-v1.json
    - tests/fixtures/providers/openrouter-v1.json
    - tests/fixtures/providers/glm-v1.json
  modified:
    - src/llm_gateway_advisor/adapters/base.py
    - src/llm_gateway_advisor/adapters/openai_compatible.py
    - src/llm_gateway_advisor/adapters/registry.py
    - src/llm_gateway_advisor/config/settings.py
    - src/llm_gateway_advisor/services/gateway.py
    - tests/test_provider_presets.py
    - tests/test_adapter_registry.py
    - tests/test_gateway_seam.py
key-decisions:
  - "Expose streaming tool-use and streaming-usage as explicit AdapterCapabilities, defaulted for compatibility and derived from selected presets."
  - "Reject a false selected-preset capability before adapter creation, while preserving injected test adapter instances."
  - "Gate the executor rather than the advisor for streaming tool use because the executor emits the injected advisor tool block."
requirements-completed: [PROV-03, PROV-01, PROV-02]
duration: 7min
completed: 2026-07-22
---

# Phase 08 Plan 03: Provider Capability Matrix and Gates Summary

**DeepSeek, OpenRouter, and GLM presets now have offline replay evidence, and selected-preset capability gates reject unsupported tool or usage streams before adapter/provider dispatch.**

## Performance

- **Duration:** 7 min
- **Completed:** 2026-07-22T22:20:35Z
- **Tasks:** 2
- **Files modified:** 11

## Accomplishments

- Added versioned, provider-shaped JSON replay matrices for DeepSeek, OpenRouter, and GLM, covering non-stream output, text streaming, fragmented multi-tool calls where supported, usage behavior or explicit denial, and safe normalized errors.
- Extended fixture tests to require exact catalog schema/capability agreement and replay expected canonical adapter event sequences without network access.
- Added `supports_streaming_tool_use` and `supports_streaming_usage` to the shared adapter capability contract, with preset-derived values on `OpenAICompatibleAdapter` instances.
- Made the registry reject false preset capability declarations before factory construction; GLM's unavailable tool-stream and usage paths now fail with stable client-safe errors and a zero factory/client dispatch count.
- Updated gateway streaming admission so an advisor-injected executor must support both streaming messages and streaming tool use, while the advisor retains its non-streaming capability check.

## Task Commits

1. **Task 1: Lock each preset's fake-provider matrix and fail-closed dispatch behavior** - `54546b7` (test)
2. **Task 2: Wire preset capabilities into adapter construction and registry/gateway gates** - `f4823c9` (feat)

## Files Created/Modified

- `tests/fixtures/providers/deepseek-v1.json` - DeepSeek v1 offline non-stream, stream, tool, usage, and error matrix.
- `tests/fixtures/providers/openrouter-v1.json` - OpenRouter v1 adapter-boundary replay, including a safe stream-error expectation.
- `tests/fixtures/providers/glm-v1.json` - GLM v1 text contract plus explicit tool-stream and usage denials.
- `tests/test_provider_presets.py` - Matrix/catalog consistency and adapter replay coverage.
- `tests/test_adapter_registry.py` - Pre-construction false-capability rejection coverage.
- `tests/test_gateway_seam.py` - Executor-side advisor-tool stream gating coverage.
- `src/llm_gateway_advisor/adapters/base.py` - Explicit streaming-tool and streaming-usage capability flags.
- `src/llm_gateway_advisor/adapters/openai_compatible.py` - Preset-derived streaming capability reporting.
- `src/llm_gateway_advisor/adapters/registry.py` - Fail-closed selected-preset capability admission before construction.
- `src/llm_gateway_advisor/config/settings.py` - Maps static preset declarations to runtime adapter configuration.
- `src/llm_gateway_advisor/services/gateway.py` - Checks executor streaming tool capability before creating its stream.

## Decisions Made

- Model streaming-tool and streaming-usage separately from general tool blocks and usage metadata, so a provider's non-stream support cannot imply a stream capability.
- Evaluate selected-preset false declarations before building a non-injected adapter, but preserve test/runtime injected adapter instances and their established registry behavior.
- Treat OpenRouter keep-alives and post-start errors as adapter-boundary behavior; no raw SSE parser was introduced.

## Deviations from Plan

None - plan executed exactly as written.

## Known Stubs

None.

## Self-Check: PASSED

- Confirmed all 11 listed implementation, fixture, and test files exist.
- Confirmed task commits `54546b7` and `f4823c9` exist in Git history.
- Focused capability suite passed: 58 passed.
- Full regression suite passed: 247 passed.
- No tracked files were deleted, and no pre-existing golden fixture was edited.
- All listed files and commits were verified after the metadata commit.

---
*Phase: 08-provider-presets-tool-normalization*
*Completed: 2026-07-22*
