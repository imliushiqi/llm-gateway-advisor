---
phase: 01-anthropic-messages-gateway-skeleton
plan: 02
subsystem: tests
tags: [contract-tests, fixtures, anthropic-messages, fake-provider, redaction]
dependency_graph:
  requires: [01-01]
  provides: [fixture-backed-red-contract-tests]
  affects: [tests, fake-provider-contract]
tech_stack:
  added: []
  patterns: [pytest, fixture-replay, app-factory-dependency-injection]
key_files:
  created:
    - tests/fixtures/messages/success.basic.json
    - tests/fixtures/messages/error.provider-unavailable.json
    - tests/fixtures/messages/edge.unknown-stop-reason.json
    - tests/conftest.py
    - tests/test_messages_contract.py
    - tests/test_auth_and_errors.py
    - tests/test_fake_provider.py
    - tests/test_logging_redaction.py
  modified: []
decisions:
  - Phase 1 RED tests are statically verified only; full pytest execution is deferred to Plan 04 after runtime implementation.
  - Fixtures remain JSON-only to avoid adding YAML parsing dependencies in the test layer.
metrics:
  completed_date: 2026-06-01T00:00:00Z
  duration: unknown
  tasks_completed: 2
  files_changed: 8
---

# Phase 01 Plan 02: Fixture-Backed Contract Test Suite Summary

## One-liner

Deterministic JSON fixtures and pytest RED sources now define the non-streaming Anthropic Messages gateway contract, auth/error behavior, fake-provider replay boundary, and log redaction expectations.

## What Changed

- Added three Phase 1 message fixtures for success, provider-unavailable normalization, and unknown stop reason preservation.
- Added pytest fixtures that describe the intended `create_app(settings, adapters)` dependency-injection path using configured route alias `glm51-with-gpt55-advisor` and fake adapter registry key `fake`.
- Added RED contract tests for `POST /v1/messages` success response shape, optional local auth, configured bearer-token enforcement, validation errors, unsupported `stream=true`, unsupported `tools`, route misses, provider 503 mapping, fake provider replay, and structured log redaction.

## Tasks Completed

| Task | Name                                                         | Commit  | Verification                                                   |
| ---- | ------------------------------------------------------------ | ------- | -------------------------------------------------------------- |
| 1    | Add deterministic Phase 1 message fixtures                   | 13b7800 | `python - <<'PY' ... fixture assertions ... PY` passed         |
| 2    | Add contract, auth/error, fake-provider, and redaction tests | f5f19fc | `python - <<'PY' ... RED test source assertions ... PY` passed |

## Verification Commands

```bash
python - <<'PY'
from pathlib import Path
import json
root = Path('tests/fixtures/messages')
for name in ['success.basic.json','error.provider-unavailable.json','edge.unknown-stop-reason.json']:
    assert (root/name).exists(), name
    json.loads((root/name).read_text())
success = json.loads((root/'success.basic.json').read_text())
assert success['fixture_id'] == 'non_stream_text_minimal'
assert success['input']['path'] == '/v1/messages'
assert success['input']['body']['stream'] is False
assert success['input']['body']['model'] == 'glm51-with-gpt55-advisor'
assert success['expected_output']['status'] == 200
err = json.loads((root/'error.provider-unavailable.json').read_text())
assert err['expected_output']['body']['error']['type'] == 'provider_unavailable'
assert err['provider_behavior']['error']['provider_code'] == 'upstream_overloaded'
edge = json.loads((root/'edge.unknown-stop-reason.json').read_text())
assert edge['fixture_id'] == 'unknown_stop_reason_preserved'
assert edge['provider_behavior']['response']['stop_reason']['raw'] not in {'end_turn','max_tokens','stop_sequence'}
all_text = '\n'.join(p.read_text() for p in root.glob('*.json'))
assert 'stream_tool_use_with_advisor_hold' not in all_text
print('fixture assertions passed')
PY
```

```bash
python - <<'PY'
from pathlib import Path
files = [
    Path('tests/conftest.py'),
    Path('tests/test_messages_contract.py'),
    Path('tests/test_auth_and_errors.py'),
    Path('tests/test_fake_provider.py'),
    Path('tests/test_logging_redaction.py'),
]
for path in files:
    assert path.exists(), path
text = '\n'.join(path.read_text() for path in files)
for token in [
    'llm_gateway_advisor.app', 'create_app', 'Settings', 'ProviderAdapter', 'FakeProviderAdapter',
    '/v1/messages', 'glm51-with-gpt55-advisor', 'provider_unavailable', 'authentication_error',
    'unsupported_feature', 'route_not_found', 'Bearer secret-token', 'sk-test-secret',
    'Explain the project goal in one sentence.', 'request.start', 'provider.call.end'
]:
    assert token in text, token
for field in ['id', 'type', 'role', 'model', 'content', 'stop_reason', 'stop_sequence', 'usage']:
    assert field in text, field
assert 'stream_tool_use_with_advisor_hold' not in text
print('RED test source assertions passed')
PY
```

## Verification Result Summary

Both plan-level static verification gates passed. The full pytest suite was intentionally not run because this plan only creates RED test sources for runtime symbols owned by later plans.

## Deviations from Plan

None - plan executed as written.

## Auth Gates

None.

## Known Stubs

None found in created or modified plan files.

## Threat Flags

None. The security-relevant surfaces are test assertions for auth, routing, validation, and redaction already covered by the plan threat model.

## Deferred Issues

- Full behavioral pytest execution is deferred to Plan 04, after `create_app`, HTTP ingress, `FakeProviderAdapter`, and structured logging implementations exist.

## Self-Check: PASSED

- Created files exist: passed.
- Task commits exist: `13b7800`, `f5f19fc`.
- Shared orchestrator artifacts `STATE.md` and `ROADMAP.md` were not modified.
