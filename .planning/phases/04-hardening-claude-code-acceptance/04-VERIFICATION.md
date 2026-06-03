---
phase: 04-hardening-claude-code-acceptance
verified: 2026-06-03T00:00:00Z
status: human_needed
score: 7/7 must-haves verified
overrides_applied: 0
human_verification:
  - test: "Follow docs/claude-code-smoke.md end-to-end with a real local gateway and Claude Code configured via ANTHROPIC_BASE_URL=http://127.0.0.1:8000"
    expected: "Claude Code reaches the local gateway root, the gateway serves /v1/messages, and the documented non-stream, streaming/advisor, and safe-failure checks behave as described"
    why_human: "The codebase contains the guide and fixture-backed anchors, but the actual Claude Code CLI/user flow against a running local gateway is an operator acceptance check"
---

# Phase 04: Hardening + Claude Code Acceptance Verification Report

**Phase Goal:** 增强 auth/header allowlist、secret redaction、provider URL/model controls。完善错误 taxonomy、dry-run config validation、可观测性。完成 Claude Code setup 与 smoke acceptance 文档及验证路径。
**Verified:** 2026-06-03T00:00:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| #   | Truth                                                                                                                                    | Status   | Evidence                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Only explicitly allowlisted inbound auth/header values cross the adapter boundary on both streaming and non-streaming paths.             | VERIFIED | `src/llm_gateway_advisor/ingress/messages.py` builds `forwarded_headers_from_allowlist(...)`; non-stream path passes the filtered subset into `handle_messages_create(...)`; streaming path injects the same subset into `AdapterMessageRequest`. `tests/test_provider_boundary.py` asserts only `authorization` and `anthropic-version` survive.                                                                                                                                                                                               |
| 2   | Client requests cannot override provider type, base URL, route target, or upstream model; provider targets remain config-owned aliases.  | VERIFIED | `MessagesRequest` uses `ConfigDict(extra="forbid")` in `src/llm_gateway_advisor/ingress/messages.py`, so `provider`, `base_url`, `provider_model`, `route_target`, and `upstream_model` are rejected before provider calls. Both `create_message(...)` and `handle_messages_create(...)` resolve only through `settings.resolve_route(...)`. `tests/test_provider_boundary.py` verifies adapter call count stays zero.                                                                                                                          |
| 3   | Logs, error responses, and observability payloads redact sensitive values while preserving safe diagnostics.                             | VERIFIED | `src/llm_gateway_advisor/observability/logging.py` recursively redacts bearer/API-key/secret-like values and sensitive URL query params. `src/llm_gateway_advisor/ingress/errors.py` emits gateway-owned envelopes with sanitized provider detail only. `tests/test_logging_redaction.py`, `tests/test_auth_and_errors.py`, and `tests/test_phase01_observability_contract.py` cover nested fragments, URL queries, and safe diagnostics such as `request_id`, `provider`, and token counts.                                                    |
| 4   | Provider/internal failures return a consistent gateway-owned error taxonomy.                                                             | VERIFIED | `src/llm_gateway_advisor/ingress/errors.py` defines the taxonomy (`invalid_request_error`, `authentication_error`, `unsupported_feature`, `route_not_found`, `provider_unavailable`, `provider_contract_error`, `invalid_transcript`, `internal_error`) and serializes them through `GatewayError.to_response()`. `tests/test_auth_and_errors.py` covers auth failure, streaming and non-stream unsupported `tools`, invalid schema, route-not-found, invalid transcript, provider unavailable, provider contract error, and internal error.    |
| 5   | Operators can run dry-run config validation that catches invalid semantic config without network calls.                                  | VERIFIED | `src/llm_gateway_advisor/config/validate.py` validates routes, providers, enabled gates, adapter types, base URLs, and header allowlist safety; `src/llm_gateway_advisor/cli.py` exposes `validate-config`. `tests/test_config_dry_run.py` verifies unknown providers, disabled providers, unsupported adapters, malformed base URLs, duplicate-normalized headers, redacted diagnostics, and no adapter/network invocation. Command verified: `uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml` exited 0. |
| 6   | Example config and smoke path no longer depend on a disabled advisor provider.                                                           | VERIFIED | `config/gateway.example.yaml` defines route `glm51-with-gpt55-advisor` with advisor `provider3`, and `provider3.enabled: true`. `tests/test_config_settings.py::test_example_smoke_route_uses_existing_enabled_providers` verifies both executor and advisor providers exist and are enabled.                                                                                                                                                                                                                                                   |
| 7   | The repository provides a Claude Code smoke acceptance guide with verified root-base-url guidance and fixture-backed validation anchors. | VERIFIED | `docs/claude-code-smoke.md` documents `ANTHROPIC_BASE_URL=http://127.0.0.1:8000` without `/v1`, plus non-stream, streaming/advisor, and safe-failure smoke steps. `README.md` links to the guide. The guide references `validate-config` and the contract suites `tests/test_messages_contract.py`, `tests/test_streaming_contract.py`, and `tests/test_usage_aggregation.py`.                                                                                                                                                                  |

**Score:** 7/7 truths verified

### Required Artifacts

| Artifact                                                                                                      | Expected                                                                  | Status   | Details                                                                                                                       |
| ------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py`      | Ingress validation, allowlist enforcement, streaming request construction | VERIFIED | Substantive route code; wired by FastAPI router; filters headers and rejects unsupported request shape before provider calls. |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/messages.py`     | Non-stream request construction with forwarded header subset              | VERIFIED | Builds `AdapterMessageRequest` with `forwarded_headers`; called by ingress non-stream path.                                   |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/adapters/base.py`         | Explicit adapter boundary shape                                           | VERIFIED | `AdapterMessageRequest.forwarded_headers` exists and is consumed by provider-path tests.                                      |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/observability/logging.py` | Central recursive redaction                                               | VERIFIED | Non-stub implementation; directly exercised by logging tests and used by `log_event(...)`.                                    |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/errors.py`        | Gateway-owned error envelope and taxonomy                                 | VERIFIED | Wired via app error handlers and direct `GatewayError` construction in ingress/service code.                                  |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/config/validate.py`       | Semantic dry-run validator                                                | VERIFIED | Non-trivial checks for providers/routes/base URLs/header names; called from CLI and tests.                                    |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/cli.py`                   | `validate-config` CLI entrypoint                                          | VERIFIED | Thin wrapper around `load_settings()` and `validate_settings()`; exercised by direct command and tests.                       |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/config/gateway.example.yaml`                      | Example static config for smoke path                                      | VERIFIED | Contains enabled executor/advisor providers and documented observability mode.                                                |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/docs/claude-code-smoke.md`                        | Claude Code setup and smoke guide                                         | VERIFIED | Substantive operator guide with setup, non-stream, streaming, and safe-failure steps.                                         |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_provider_boundary.py`                  | Boundary regression coverage                                              | VERIFIED | Exercises both streaming and non-streaming provider paths.                                                                    |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_config_dry_run.py`                     | Dry-run validation coverage                                               | VERIFIED | Covers error cases, redaction, and no-network behavior.                                                                       |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_logging_redaction.py`                  | Redaction coverage                                                        | VERIFIED | Covers nested provider fragments and sensitive URL query params.                                                              |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_auth_and_errors.py`                    | Error taxonomy coverage                                                   | VERIFIED | Covers client-visible error envelopes and explicit streaming `tools` rejection.                                               |

### Key Link Verification

| From                        | To                            | Via                                                            | Status | Details                                                                                                                                            |
| --------------------------- | ----------------------------- | -------------------------------------------------------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ingress/messages.py`       | `adapters/base.py`            | Streaming `AdapterMessageRequest(..., forwarded_headers=...)`  | WIRED  | `_create_streaming_response()` constructs `AdapterMessageRequest` with allowlisted `forwarded_headers`.                                            |
| `ingress/messages.py`       | `services/messages.py`        | Non-stream pass-through of allowlisted headers                 | WIRED  | `create_message()` calls `handle_messages_create(..., forwarded_headers=forwarded_headers_from_allowlist(...))`.                                   |
| `services/messages.py`      | `adapters/base.py`            | Non-stream `AdapterMessageRequest(..., forwarded_headers=...)` | WIRED  | `handle_messages_create()` passes `forwarded_headers` into `transcript_to_adapter_request(...)`.                                                   |
| `cli.py`                    | `config/validate.py`          | `validate-config` command                                      | WIRED  | `_validate_config()` loads settings then calls `validate_settings(settings)`.                                                                      |
| `docs/claude-code-smoke.md` | `config/gateway.example.yaml` | Setup and dry-run validation instructions                      | WIRED  | Guide instructs copying/editing example config and running `uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml`. |
| `docs/claude-code-smoke.md` | `/v1/messages`                | Non-stream and streaming smoke commands                        | WIRED  | Guide contains explicit `curl` commands targeting `/v1/messages`.                                                                                  |

### Data-Flow Trace (Level 4)

| Artifact                    | Data Variable                                      | Source                                                                 | Produces Real Data | Status  |
| --------------------------- | -------------------------------------------------- | ---------------------------------------------------------------------- | ------------------ | ------- |
| `ingress/messages.py`       | `forwarded_headers`                                | `request.headers` filtered by `settings.ingress.auth_header_allowlist` | Yes                | FLOWING |
| `services/messages.py`      | `route.executor.provider` / `route.executor.model` | `settings.resolve_route(body.model)`                                   | Yes                | FLOWING |
| `config/validate.py`        | `settings.routes` / `settings.providers`           | Loaded YAML config via `load_settings()`                               | Yes                | FLOWING |
| `docs/claude-code-smoke.md` | Smoke commands and base URL guidance               | Concrete config path, CLI command, and `/v1/messages` commands         | Yes                | FLOWING |

### Behavioral Spot-Checks

| Behavior                             | Command                                                                                                                                                                                                                                                                                                                               | Result                                      | Status |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- | ------ |
| Phase 4 targeted tests               | `uv run --extra dev pytest tests/test_provider_boundary.py tests/test_config_dry_run.py tests/test_config_settings.py tests/test_logging_redaction.py tests/test_auth_and_errors.py tests/test_phase01_observability_contract.py tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_usage_aggregation.py -q` | `69 passed, 3 warnings`                     | PASS   |
| Example config dry-run validation    | `uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml`                                                                                                                                                                                                                                                | `config validation passed` with diagnostics | PASS   |
| Smoke guide key instructions present | Python string check for `ANTHROPIC_BASE_URL=http://127.0.0.1:8000`, `/v1/messages`, `safe failure`, `validate-config`                                                                                                                                                                                                                 | All present                                 | PASS   |

### Probe Execution

| Probe                        | Command | Result                                                | Status |
| ---------------------------- | ------- | ----------------------------------------------------- | ------ |
| None documented for Phase 04 | N/A     | No `probe-*.sh` declared or discovered for this phase | SKIP   |

### Requirements Coverage

| Requirement | Source Plan         | Description                               | Status      | Evidence                                                                                                                                                                              |
| ----------- | ------------------- | ----------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| R4          | 04-02               | error mapping                             | SATISFIED   | `src/llm_gateway_advisor/ingress/errors.py`; `tests/test_auth_and_errors.py` verifies normalized gateway envelopes.                                                                   |
| R16         | 04-01               | auth/header allowlist                     | SATISFIED   | `forwarded_headers_from_allowlist(...)` and `tests/test_provider_boundary.py`.                                                                                                        |
| R17         | 04-02               | secret redaction                          | SATISFIED   | `src/llm_gateway_advisor/observability/logging.py`; `tests/test_logging_redaction.py`.                                                                                                |
| R18         | 04-01, 04-03        | provider URL/model controls               | SATISFIED   | `Settings.resolve_route(...)`, `MessagesRequest` extra-forbid rejection, `config/validate.py`, `tests/test_provider_boundary.py`, `tests/test_config_dry_run.py`.                     |
| R19         | 04-03               | usage limit / budget control minimal loop | SATISFIED   | Validation reports metadata-only budget posture; `tests/test_config_dry_run.py` and `tests/test_usage_aggregation.py` confirm explicit metadata handling without policy-engine creep. |
| R20         | 04-04               | usage/cost aggregation                    | SATISFIED   | `tests/test_usage_aggregation.py` verifies executor/advisor aggregation; smoke guide tells operators what usage signals to observe.                                                   |
| R21         | 04-02, 04-04        | structured observability                  | SATISFIED   | `log_event(...)` and observability contract tests preserve request/provider/error fields with redaction.                                                                              |
| R22         | 04-01, 04-02, 04-04 | golden/contract tests                     | SATISFIED   | Contract suites `tests/test_messages_contract.py`, `tests/test_streaming_contract.py`, `tests/test_usage_aggregation.py` pass.                                                        |
| R24         | 04-03               | dry-run config validation                 | SATISFIED   | `src/llm_gateway_advisor/cli.py`, `src/llm_gateway_advisor/config/validate.py`, direct CLI pass.                                                                                      |
| R25         | 04-04               | Claude Code smoke path                    | NEEDS HUMAN | `docs/claude-code-smoke.md` exists and is specific, but following it with a real Claude Code client and running gateway requires human/operator execution.                            |

### Anti-Patterns Found

| File                                                       | Line            | Pattern                                     | Severity | Impact                                                                                                                                          |
| ---------------------------------------------------------- | --------------- | ------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `tests/test_messages_contract.py`                          | 78, 105         | `pytest.mark.asyncio` unknown-mark warnings | Warning  | Tests still run because `tests/conftest.py` provides a local async hook; not a Phase 04 blocker, but pytest marker registration is still noisy. |
| `.venv/lib/python3.14/site-packages/fastapi/testclient.py` | runtime warning | Starlette/httpx deprecation warning         | Info     | External dependency warning only; does not invalidate Phase 04 behavior.                                                                        |

### Human Verification Required

### 1. Claude Code local smoke path

**Test:** Follow `/home/seven/data/coding/projects/seven/llm-gateway-advisor/docs/claude-code-smoke.md`: validate config, start the gateway, set `ANTHROPIC_BASE_URL=http://127.0.0.1:8000`, run the documented non-stream, streaming/advisor, and safe-failure checks through real Claude Code usage.

**Expected:** Claude Code targets the gateway root, requests land on `/v1/messages`, non-stream and streaming/advisor requests succeed as documented, and the failure-path response remains sanitized.

**Why human:** This is an operator workflow and real Claude Code integration path; repository tests verify contract anchors and docs content, but they do not exercise a real human-driven Claude Code session.

## Gaps Summary

No code gaps found in the current codebase for the Phase 04 deliverables. The phase is not marked `passed` only because the final Claude Code smoke acceptance remains a human/operator verification step by design.

---

_Verified: 2026-06-03T00:00:00Z_
_Verifier: Claude (gsd-verifier)_
