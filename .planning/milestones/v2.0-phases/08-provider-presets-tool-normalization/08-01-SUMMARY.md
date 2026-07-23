---
phase: 08-provider-presets-tool-normalization
plan: 01
subsystem: provider-adapter
tags: [litellm, openai-compatible, tool-calls, streaming, advisor, tdd]
requires:
  - phase: 05-shared-gateway-seam
    provides: Protocol-neutral adapter and advisor orchestration contracts
provides:
  - Config-owned LiteLLM endpoint and credential dispatch
  - Canonical OpenAI-compatible tool-call lifecycle normalization
  - Offline fragmented tool-stream replay coverage through advisor orchestration
affects: [phase-08-provider-presets-tool-normalization, phase-09-openai-ingress]
tech-stack:
  added: []
  patterns:
    - Resolve only the configured provider credential environment variable at dispatch
    - Correlate streamed tool calls by choice and provider tool-call index without parsing arguments
key-files:
  created: []
  modified:
    - src/llm_gateway_advisor/adapters/base.py
    - src/llm_gateway_advisor/adapters/openai_compatible.py
    - tests/test_litellm_openai_compatible_adapter_contract.py
    - tests/test_advisor_orchestration.py
key-decisions:
  - "Use LiteLLM api_base from the validated adapter configuration and never fall back to generic OpenAI-compatible credential environment variables."
  - "Represent usage-only provider chunks as non-content usage events so terminal semantics arise only from finish_reason."
  - "Keep raw tool argument fragments intact in the adapter; orchestrate_stream remains the sole JSON parser and advisor lifecycle owner."
patterns-established:
  - "OpenAI-shaped tool streaming emits start, fragment-preserving input_json_delta events, close, then canonical message_stop."
requirements-completed: [PROV-01]
duration: 6min
completed: 2026-07-22
---

# Phase 08 Plan 01: Config-Owned OpenAI Tool Normalization Summary

**OpenAI-compatible provider calls now use their validated LiteLLM endpoint and selected credential source while non-stream and fragmented tool-call streams normalize into canonical advisor-interceptable events.**

## Performance

- **Duration:** 6 min
- **Started:** 2026-07-22T22:00:00Z
- **Completed:** 2026-07-22T22:06:34Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- Added fake-LiteLLM contracts that assert config-owned `api_base`, configured credential selection, forwarded tools, non-stream tool blocks, fragmented multi-tool lifecycles, finish-attached usage, and usage-only chunks.
- Added an offline OpenAI-shaped advisor replay proving the canonical normalized `advisor` block invokes the existing orchestration flow once and then resumes executor text.
- Stored immutable validated adapter configuration, converted capabilities to booleans, forwarded request metadata tools, and eliminated generic credential fallbacks.
- Added stream-local choice/tool-call correlation that preserves raw argument fragments, closes tool blocks only on `finish_reason: tool_calls`, maps that reason to `tool_use`, and preserves usage independently of content or stops.

## Task Commits

Each task was committed atomically:

1. **Task 1: Specify fake-LiteLLM configuration and canonical tool-stream contracts** - `93e74be` (test)
2. **Task 2: Implement config-owned OpenAI normalization** - `117a9c8` (feat)
3. **Task 2 cleanup: Remove unused contract-test import** - `7b69017` (style)

## Files Created/Modified

- `src/llm_gateway_advisor/adapters/base.py` - Makes tool-use and usage capability declarations boolean.
- `src/llm_gateway_advisor/adapters/openai_compatible.py` - Owns validated provider dispatch configuration and translates OpenAI text, tool, stop, and usage chunk shapes into canonical adapter events.
- `tests/test_litellm_openai_compatible_adapter_contract.py` - Replays fake LiteLLM non-stream and fragmented multi-tool stream contracts without network access.
- `tests/test_advisor_orchestration.py` - Verifies normalized OpenAI advisor tool blocks enter the existing hold/result/resume orchestration path.

## Decisions Made

- Use `api_base` as the outbound LiteLLM endpoint keyword and source the API key solely from `api_key_env` in the validated adapter configuration.
- Emit a dedicated `usage` event for an empty-choice usage-only chunk; do not create text deltas or terminal stops from usage.
- Preserve function argument fragments exactly and defer JSON parsing to `orchestrate_stream()` after canonical block close.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- The RED contract run initially had a test-fixture syntax error. It was corrected before the required failing assertions were recorded; the ensuing focused run failed for the intended missing production behavior.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 08 preset work can instantiate this adapter with validated endpoint, credential reference, and boolean capability declarations.
- Phase 09 can consume the same canonical OpenAI tool lifecycle without adding advisor control flow to its ingress translator.

## Known Stubs

None.

## Self-Check: PASSED

- Confirmed all listed implementation and contract-test files exist.
- Confirmed task commits `93e74be`, `117a9c8`, and `7b69017` exist in Git history.
- `uv run pytest -q` passed with 226 tests.
- `git diff -- tests/fixtures` showed no golden fixture modifications.

---
*Phase: 08-provider-presets-tool-normalization*
*Completed: 2026-07-22*
