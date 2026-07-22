---
phase: 03-multi-turn-ledger-provider-adapters
plan: 01
subsystem: multi-turn-ledger-provider-adapters
tags: [red-tests, transcript, ledger, usage, pytest]
dependency_graph:
  requires: [03-00]
  provides: [R10, R11, R12, R19, R20]
  affects: [tests]
tech_stack:
  added: []
  patterns: [fixture-first pytest RED contracts]
key_files:
  created:
    - tests/fixtures/multi_turn/valid-advisor-session.json
    - tests/fixtures/multi_turn/invalid-orphan-tool-result.json
    - tests/fixtures/multi_turn/invalid-duplicate-tool-use-id.json
    - tests/fixtures/multi_turn/usage-executor-advisor.json
    - tests/test_transcript_model.py
    - tests/test_transcript_validation.py
    - tests/test_session_ledger.py
    - tests/test_usage_aggregation.py
  modified: []
decisions:
  - RED tests intentionally import planned transcript, ledger, and usage modules that do not exist yet; failures confirm implementation absence.
metrics:
  duration: unknown
  completed_date: 2026-06-02
---

# Phase 03 Plan 01: Wave 0 RED Tests and Fixtures Summary

Canonical transcript, advisor history validation, process-local ledger, and executor/advisor usage aggregation RED contracts were added as fixture-driven pytest tests.

## What Changed

- Added multi-turn transcript fixtures for a valid advisor session, orphan `tool_result`, duplicate `tool_use_id`, and executor/advisor usage records.
- Added canonical transcript model tests that require `CanonicalTranscript`, `CanonicalMessage`, `CanonicalContentBlock`, `CorrelationId`, and `build_transcript_from_messages` to preserve IDs, ordered blocks, `stop_reason`, raw usage, provider metadata, and gateway-generated correlation markers.
- Added advisor history validation tests that require orphan, duplicate, and misordered `tool_result` / `tool_use_id` histories to raise `TranscriptValidationError` before provider calls.
- Added process-local session ledger tests for stable explicit body metadata identity, stateless fallback without metadata, header-routing rejection, minimum safe storage, and suppression of `x-gateway-session-id` in provider/model transcript surfaces.
- Added usage aggregation tests for executor/advisor role records, provider/model/source metadata, missing usage copy, unavailable cost metadata, and `BudgetMetadata` without hard enforcement.

## Task Results

| Task | Name                                    | Commit  | Verification                                                                                                                                                                                                                 |
| ---- | --------------------------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1    | Add transcript and validation RED tests | 0601b06 | JSON fixtures parse; `uv run pytest tests/test_transcript_model.py tests/test_transcript_validation.py -q` fails only with `ModuleNotFoundError: llm_gateway_advisor.transcript`                                             |
| 2    | Add ledger and usage RED tests          | 3aa22c5 | Usage fixture parses; `uv run pytest tests/test_session_ledger.py tests/test_usage_aggregation.py -q` fails only with `ModuleNotFoundError` for planned `llm_gateway_advisor.ledger` and `llm_gateway_advisor.usage` modules |

## Verification Evidence

- `python -m json.tool tests/fixtures/multi_turn/valid-advisor-session.json >/dev/null`
- `python -m json.tool tests/fixtures/multi_turn/invalid-orphan-tool-result.json >/dev/null`
- `python -m json.tool tests/fixtures/multi_turn/invalid-duplicate-tool-use-id.json >/dev/null`
- `python -m json.tool tests/fixtures/multi_turn/usage-executor-advisor.json >/dev/null`
- `uv run pytest tests/test_transcript_model.py tests/test_transcript_validation.py -q` returned RED collection errors only for missing planned `llm_gateway_advisor.transcript` implementation.
- `uv run pytest tests/test_session_ledger.py tests/test_usage_aggregation.py -q` returned RED collection errors only for missing planned `llm_gateway_advisor.ledger` and `llm_gateway_advisor.usage` implementations.
- `uv run pytest tests/test_transcript_model.py tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py -q` returned the combined expected RED missing-module errors.
- `uv run pytest tests/test_streaming_contract.py tests/test_advisor_orchestration.py tests/test_fake_provider.py -q` passed: 18 passed in 0.15s.

## Deviations from Plan

None - plan executed exactly as written.

## Auth Gates

None.

## Known Stubs

None. The `usage=None` and `metadata_identity=None` assertions in tests are intentional RED contract inputs for missing provider usage and stateless ledger paths, not UI/runtime stubs.

## Threat Flags

None. Changes are test fixtures and RED contracts only; no runtime network endpoint, auth path, file access pattern, or schema trust boundary was added.

## Deferred Issues

None.

## Self-Check: PASSED

- Found all created fixture and test files.
- Found task commits `0601b06` and `3aa22c5` in git history.
- Existing quick suite remains green.
