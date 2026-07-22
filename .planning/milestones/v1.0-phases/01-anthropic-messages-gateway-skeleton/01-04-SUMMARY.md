---
phase: 01-anthropic-messages-gateway-skeleton
plan: 04
subsystem: anthropic-messages-ingress
tags: [fastapi, messages-api, auth, provider-adapter, fake-provider]
dependency_graph:
  requires: [01-03]
  provides:
    - FastAPI app factory with injected settings and adapter registry
    - POST /v1/messages non-streaming ingress route
    - Route-independent message service flow
  affects:
    - src/llm_gateway_advisor/app.py
    - src/llm_gateway_advisor/ingress/messages.py
    - src/llm_gateway_advisor/services/messages.py
tech_stack:
  added: []
  patterns:
    - FastAPI app factory
    - Pydantic request/response schemas with forbidden extras
    - ProviderAdapter boundary invocation
    - Gateway-owned sanitized error envelopes
key_files:
  created:
    - src/llm_gateway_advisor/ingress/messages.py
    - src/llm_gateway_advisor/services/messages.py
  modified:
    - src/llm_gateway_advisor/app.py
    - src/llm_gateway_advisor/adapters/base.py
    - tests/conftest.py
decisions:
  - POST /v1/messages rejects Phase 2 streaming/tool fields before provider adapter execution.
  - Client model remains an opaque config alias; service never parses provider delimiters from it.
  - AdapterError is an exception type so normalized provider failures can propagate through the service boundary.
metrics:
  started_at: 2026-06-01T00:00:00Z
  completed_at: 2026-06-01T00:00:00Z
  duration: not measured
  tasks_completed: 2
  files_changed: 5
---

# Phase 1 Plan 4: Non-streaming Messages Gateway Path Summary

## One-liner

FastAPI `POST /v1/messages` skeleton with optional bearer auth, opaque alias routing, provider-adapter invocation, normalized Anthropic Messages-compatible JSON responses, and redacted structured logging.

## What Changed

- Added `create_app(settings, adapters)` as the gateway app factory and registered sanitized error handlers plus the messages router.
- Added Pydantic HTTP schemas for the Phase 1 Messages subset, including required `model`, `messages`, `max_tokens`, optional `system`, default `stream=false`, and forbidden extras.
- Added `POST /v1/messages` auth, request ID, unsupported feature rejection, safe request/provider logging, and delegation to the service layer.
- Added `handle_messages_create` to resolve the client-visible model alias from `Settings.routes`, invoke the configured executor adapter through `ProviderAdapter.complete`, and return a normalized `MessagesResponse` that preserves the client alias.
- Converted `AdapterError` into an exception class so fake provider normalized failures can be caught and mapped through `GatewayError.from_adapter_error`.
- Adjusted test fixture settings to explicitly avoid ambient `LLM_GATEWAY_TOKEN` leakage and to set the authenticated fixture token through the configured settings alias.

## Tasks Completed

| Task | Name                                                                  | Commit  | Files                                                                                                                                                                                            |
| ---- | --------------------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1    | Implement app factory and Messages HTTP schemas/route                 | c3061d1 | `src/llm_gateway_advisor/app.py`, `src/llm_gateway_advisor/ingress/messages.py`, `src/llm_gateway_advisor/services/messages.py`, `src/llm_gateway_advisor/adapters/base.py`, `tests/conftest.py` |
| 2    | Implement non-streaming message service and full Phase 1 verification | b5e485c | Empty verification commit; service implementation was included in Task 1 commit                                                                                                                  |

## Verification

- `python -m pytest tests/test_messages_contract.py tests/test_auth_and_errors.py -q` — passed, 8 tests.
- `python -m pytest tests/test_messages_contract.py tests/test_auth_and_errors.py tests/test_fake_provider.py tests/test_logging_redaction.py -q` — passed, 12 tests.
- Source checks confirmed:
  - no imports of `anthropic`, `openai`, or `litellm` in ingress/service files;
  - no `StreamingResponse` in the messages ingress;
  - `MessagesRequest` uses `ConfigDict(extra="forbid")`;
  - service source contains `client_model_alias`, `provider_model`, and `.complete(`;
  - no `@` or `#` delimiter parsing in the message service.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Made normalized adapter failures catchable**

- **Found during:** Task 1 verification
- **Issue:** `AdapterError` was a dataclass that did not inherit from `BaseException`, so `except AdapterError` raised `TypeError` when the fake provider emitted a normalized provider error.
- **Fix:** Converted `AdapterError` into an exception class preserving the same attributes.
- **Files modified:** `src/llm_gateway_advisor/adapters/base.py`
- **Commit:** c3061d1

**2. [Rule 1 - Bug] Isolated auth tests from ambient environment settings**

- **Found during:** Task 1 verification
- **Issue:** Test settings could inherit `LLM_GATEWAY_TOKEN` from the environment, causing the unauthenticated fixture and authenticated fixture to behave inconsistently.
- **Fix:** Explicitly set the default fixture token to `None` and set authenticated fixture token through `LLM_GATEWAY_TOKEN` input.
- **Files modified:** `tests/conftest.py`
- **Commit:** c3061d1

**3. [Rule 2 - Missing critical functionality] Added pre-provider schema and unsupported-field gating**

- **Found during:** Task 1 verification
- **Issue:** The existing app route manually parsed raw JSON and allowed missing required fields to reach route resolution. Unsupported fields were not all deliberately rejected before adapter execution.
- **Fix:** Added `MessagesRequest` validation, forbidden extras, explicit unsupported field checks, and `stream=true` rejection in the ingress route before service execution.
- **Files modified:** `src/llm_gateway_advisor/ingress/messages.py`
- **Commit:** c3061d1

### Plan Execution Note

Task 2's service implementation landed in the Task 1 commit because Task 1 acceptance tests required an operational service seam. A separate empty Task 2 verification commit records the full Phase 1 verification gate without changing additional files.

## Auth Gates

None.

## Known Stubs

None detected in files created or modified for this plan.

## Threat Flags

No new threat surfaces beyond the plan threat model were introduced. The implemented surfaces match the planned client ingress, route-to-service, service-to-adapter, and logging boundaries.

## Self-Check: PASSED

- Found created files:
  - `src/llm_gateway_advisor/ingress/messages.py`
  - `src/llm_gateway_advisor/services/messages.py`
- Found task commits:
  - `c3061d1`
  - `b5e485c`
- Final verification passed with the full Phase 1 pytest command and source acceptance checks.
