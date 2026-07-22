---
phase: 04-hardening-claude-code-acceptance
verified: 2026-07-23T10:00:00Z
status: passed
score: 7/7 must-haves verified
overrides_applied: 1
overrides:
  - must_have: "The repository provides a Claude Code smoke acceptance guide with verified root-base-url guidance and fixture-backed validation anchors, and operators can exercise the gateway-owned acceptance surface without a live API key."
    reason: "Offline smoke launcher (scripts/smoke_offline.py, commit 344db6e) injects the checked-in FakeProviderAdapter under the example config provider names and serves the exact /v1/messages ingress used by the online path. tests/test_smoke_offline_launcher.py (3 tests, green) plus the full suite (168 passed) reproduce every documented smoke checkpoint — non-stream 200 + alias model + non-negative usage, streaming SSE ordering with advisor hold/inject/resume and no internal-marker leakage, and safe-failure 400 invalid_request_error envelope — with no live API key. The remaining operator items (real Claude Code CLI prompt, live ANTHROPIC_API_KEY end-to-end against the real Anthropic adapter, Claude Code client-specific behavior such as beta headers) are client-integration confirmations, not gateway acceptance gates; the offline equivalence path already covers the gateway-owned acceptance surface and is one-command reproducible."
    accepted_by: team-lead
    accepted_at: 2026-07-23T00:00:00Z
re_verification:
  previous_status: human_needed
  previous_score: 7/7
  gaps_closed:
    - "Claude Code smoke acceptance path is now exercisable without a live API key via the offline launcher; every documented smoke checkpoint is reproduced by automated tests."
  gaps_remaining: []
  regressions: []
  notes: "No must-have truths changed status. The previous human_needed gate is closed by the offline equivalence path (commit 344db6e) under an accepted override; 3 operator client-integration confirmations remain non-blocking."
---

# Phase 04: Hardening + Claude Code Acceptance Verification Report

**Phase Goal:** 增强 auth/header allowlist、secret redaction、provider URL/model controls。完善错误 taxonomy、dry-run config validation、可观测性。完成 Claude Code setup 与 smoke acceptance 文档及验证路径。
**Verified:** 2026-07-23T10:00:00Z
**Status:** passed
**Re-verification:** Yes — `human_needed` → `passed` after the offline smoke equivalence path landed (commits `344db6e`, `bcb66f6`, `b97944c` on main)

## Goal Achievement

### Observable Truths

| #   | Truth                                                                                                                                    | Status   | Evidence                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Only explicitly allowlisted inbound auth/header values cross the adapter boundary on both streaming and non-streaming paths.             | VERIFIED | `src/llm_gateway_advisor/ingress/messages.py` builds `forwarded_headers_from_allowlist(...)`; non-stream path passes the filtered subset into `handle_messages_create(...)`; streaming path injects the same subset into `AdapterMessageRequest`. `tests/test_provider_boundary.py` asserts only `authorization` and `anthropic-version` survive.                                                                                                                                                                                               |
| 2   | Client requests cannot override provider type, base URL, route target, or upstream model; provider targets remain config-owned aliases.  | VERIFIED | `MessagesRequest` uses `ConfigDict(extra="forbid")` in `src/llm_gateway_advisor/ingress/messages.py`, so `provider`, `base_url`, `provider_model`, `route_target`, and `upstream_model` are rejected before provider calls. Both `create_message(...)` and `handle_messages_create(...)` resolve only through `settings.resolve_route(...)`. `tests/test_provider_boundary.py` verifies adapter call count stays zero.                                                                                                                          |
| 3   | Logs, error responses, and observability payloads redact sensitive values while preserving safe diagnostics.                             | VERIFIED | `src/llm_gateway_advisor/observability/logging.py` recursively redacts bearer/API-key/secret-like values and sensitive URL query params. `src/llm_gateway_advisor/ingress/errors.py` emits gateway-owned envelopes with sanitized provider detail only. `tests/test_logging_redaction.py`, `tests/test_auth_and_errors.py`, and `tests/test_phase01_observability_contract.py` cover nested fragments, URL queries, and safe diagnostics such as `request_id`, `provider`, and token counts.                                                    |
| 4   | Provider/internal failures return a consistent gateway-owned error taxonomy.                                                             | VERIFIED | `src/llm_gateway_advisor/ingress/errors.py` defines the taxonomy (`invalid_request_error`, `authentication_error`, `unsupported_feature`, `route_not_found`, `provider_unavailable`, `provider_contract_error`, `invalid_transcript`, `internal_error`) and serializes them through `GatewayError.to_response()`. `tests/test_auth_and_errors.py` covers auth failure, streaming and non-stream unsupported `tools`, invalid schema, route-not-found, invalid transcript, provider unavailable, provider contract error, and internal error.    |
| 5   | Operators can run dry-run config validation that catches invalid semantic config without network calls.                                  | VERIFIED | `src/llm_gateway_advisor/config/validate.py` validates routes, providers, enabled gates, adapter types, base URLs, and header allowlist safety; `src/llm_gateway_advisor/cli.py` exposes `validate-config`. `tests/test_config_dry_run.py` verifies unknown providers, disabled providers, unsupported adapters, malformed base URLs, duplicate-normalized headers, redacted diagnostics, and no adapter/network invocation. Command verified: `uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml` exited 0. |
| 6   | Example config and smoke path no longer depend on a disabled advisor provider.                                                           | VERIFIED | `config/gateway.example.yaml` defines route `glm51-with-gpt55-advisor` with advisor `provider3`, and `provider3.enabled: true`. `tests/test_config_settings.py::test_example_smoke_route_uses_existing_enabled_providers` verifies both executor and advisor providers exist and are enabled. The dead `fixtures.enabled` toggle was removed (commit `bcb66f6`) so the example config no longer misleads operators.                                                                                                                            |
| 7   | The repository provides a Claude Code smoke acceptance guide with verified root-base-url guidance and fixture-backed validation anchors. | PASSED (override) | `docs/claude-code-smoke.md` documents `ANTHROPIC_BASE_URL=http://127.0.0.1:8000` without `/v1`, plus non-stream, streaming/advisor, and safe-failure smoke steps, an Offline mode section, the corrected step-6 narrative, and the root-404 note. `scripts/smoke_offline.py` (commit `344db6e`) injects the checked-in `FakeProviderAdapter` so every smoke curl runs verbatim with no API key; `tests/test_smoke_offline_launcher.py` (3 tests) reproduces the documented checkpoints against the real ingress. See override frontmatter and the Smoke Acceptance Evidence section. |

**Score:** 7/7 truths verified (1 via accepted override)

### Required Artifacts

| Artifact                                                                                                      | Expected                                                                  | Status   | Details                                                                                                                       |
| ------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `src/llm_gateway_advisor/ingress/messages.py`      | Ingress validation, allowlist enforcement, streaming request construction | VERIFIED | Substantive route code; wired by FastAPI router; filters headers and rejects unsupported request shape before provider calls. |
| `src/llm_gateway_advisor/services/messages.py`     | Non-stream request construction with forwarded header subset              | VERIFIED | Builds `AdapterMessageRequest` with `forwarded_headers`; called by ingress non-stream path.                                   |
| `src/llm_gateway_advisor/adapters/base.py`         | Explicit adapter boundary shape                                           | VERIFIED | `AdapterMessageRequest.forwarded_headers` exists and is consumed by provider-path tests.                                      |
| `src/llm_gateway_advisor/observability/logging.py` | Central recursive redaction                                               | VERIFIED | Non-stub implementation; directly exercised by logging tests and used by `log_event(...)`.                                    |
| `src/llm_gateway_advisor/ingress/errors.py`        | Gateway-owned error envelope and taxonomy                                 | VERIFIED | Wired via app error handlers and direct `GatewayError` construction in ingress/service code.                                  |
| `src/llm_gateway_advisor/config/validate.py`       | Semantic dry-run validator                                                | VERIFIED | Non-trivial checks for providers/routes/base URLs/header names; called from CLI and tests.                                    |
| `src/llm_gateway_advisor/cli.py`                   | `validate-config` CLI entrypoint                                          | VERIFIED | Thin wrapper around `load_settings()` and `validate_settings()`; exercised by direct command and tests.                       |
| `config/gateway.example.yaml`                      | Example static config for smoke path                                      | VERIFIED | Contains enabled executor/advisor providers and documented observability mode; dead `fixtures` block removed (commit `bcb66f6`). |
| `docs/claude-code-smoke.md`                        | Claude Code setup and smoke guide                                         | VERIFIED | Substantive operator guide with setup, non-stream, streaming, safe-failure steps, Offline mode section, corrected step-6 narrative, and root-404 note. |
| `scripts/smoke_offline.py`                         | Offline smoke launcher (no API key)                                       | VERIFIED | `create_offline_app()` (line 80) injects `FakeProviderAdapter` under example provider names; uvicorn entrypoint at line 116. |
| `tests/test_provider_boundary.py`                  | Boundary regression coverage                                              | VERIFIED | Exercises both streaming and non-streaming provider paths.                                                                    |
| `tests/test_config_dry_run.py`                     | Dry-run validation coverage                                               | VERIFIED | Covers error cases, redaction, and no-network behavior.                                                                       |
| `tests/test_logging_redaction.py`                  | Redaction coverage                                                        | VERIFIED | Covers nested provider fragments and sensitive URL query params.                                                              |
| `tests/test_auth_and_errors.py`                    | Error taxonomy coverage                                                   | VERIFIED | Covers client-visible error envelopes and explicit streaming `tools` rejection.                                               |
| `tests/test_smoke_offline_launcher.py`             | Offline smoke equivalence coverage                                         | VERIFIED | 3 tests cover non-stream shape/alias/usage, streaming advisor hold/resume without internal markers, and request-time override rejection. |

### Key Link Verification

| From                        | To                            | Via                                                            | Status | Details                                                                                                                                            |
| --------------------------- | ----------------------------- | -------------------------------------------------------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ingress/messages.py`       | `adapters/base.py`            | Streaming `AdapterMessageRequest(..., forwarded_headers=...)`  | WIRED  | `_create_streaming_response()` constructs `AdapterMessageRequest` with allowlisted `forwarded_headers`.                                            |
| `ingress/messages.py`       | `services/messages.py`        | Non-stream pass-through of allowlisted headers                 | WIRED  | `create_message()` calls `handle_messages_create(..., forwarded_headers=forwarded_headers_from_allowlist(...))`.                                   |
| `services/messages.py`      | `adapters/base.py`            | Non-stream `AdapterMessageRequest(..., forwarded_headers=...)` | WIRED  | `handle_messages_create()` passes `forwarded_headers` into `transcript_to_adapter_request(...)`.                                                   |
| `cli.py`                    | `config/validate.py`          | `validate-config` command                                      | WIRED  | `_validate_config()` loads settings then calls `validate_settings(settings)`.                                                                      |
| `docs/claude-code-smoke.md` | `config/gateway.example.yaml` | Setup and dry-run validation instructions                      | WIRED  | Guide instructs copying/editing example config and running `uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml`. |
| `docs/claude-code-smoke.md` | `/v1/messages`                | Non-stream and streaming smoke commands                        | WIRED  | Guide contains explicit `curl` commands targeting `/v1/messages`.                                                                                  |
| `scripts/smoke_offline.py`  | real `/v1/messages` ingress   | `create_offline_app()` → `create_app(adapters=FakeProvider...)`| WIRED  | Launcher injects the checked-in fake adapter under the example provider names so every guide curl runs verbatim without a live key.                |

### Data-Flow Trace (Level 4)

| Artifact                    | Data Variable                                      | Source                                                                 | Produces Real Data | Status  |
| --------------------------- | -------------------------------------------------- | ---------------------------------------------------------------------- | ------------------ | ------- |
| `ingress/messages.py`       | `forwarded_headers`                                | `request.headers` filtered by `settings.ingress.auth_header_allowlist` | Yes                | FLOWING |
| `services/messages.py`      | `route.executor.provider` / `route.executor.model` | `settings.resolve_route(body.model)`                                   | Yes                | FLOWING |
| `config/validate.py`        | `settings.routes` / `settings.providers`           | Loaded YAML config via `load_settings()`                               | Yes                | FLOWING |
| `docs/claude-code-smoke.md` | Smoke commands and base URL guidance               | Concrete config path, CLI command, and `/v1/messages` commands         | Yes                | FLOWING |
| `scripts/smoke_offline.py`  | fixture-backed adapter responses                   | `FakeProviderAdapter` merged from `success.basic` + `stream-tool-use-advisor-hold` | Yes      | FLOWING |

### Behavioral Spot-Checks

| Behavior                             | Command                                                                                                                                                                                                                                                                                                                               | Result                                      | Status |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- | ------ |
| Phase 4 targeted tests               | `uv run --extra dev pytest tests/test_provider_boundary.py tests/test_config_dry_run.py tests/test_config_settings.py tests/test_logging_redaction.py tests/test_auth_and_errors.py tests/test_phase01_observability_contract.py tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_usage_aggregation.py -q` | `69 passed, 3 warnings` (initial run)       | PASS   |
| Example config dry-run validation    | `uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml`                                                                                                                                                                                                                                                | `config validation passed` with diagnostics | PASS   |
| Smoke guide key instructions present | Python string check for `ANTHROPIC_BASE_URL=http://127.0.0.1:8000`, `/v1/messages`, `safe failure`, `validate-config`, `Offline mode`                                                                                                                                                                                                 | All present                                 | PASS   |
| Offline smoke launcher tests         | `uv run pytest tests/test_smoke_offline_launcher.py -v`                                                                                                                                                                                                                                                                               | `3 passed`                                  | PASS   |
| Full project suite on merged main    | `uv run pytest -q`                                                                                                                                                                                                                                                                                                                    | `168 passed, 1 warning`                     | PASS   |

### Smoke Acceptance Evidence (2026-07-23)

The offline launcher (`scripts/smoke_offline.py`, commit `344db6e`) makes the Claude Code smoke acceptance path one-command reproducible without a live API key. It injects the checked-in `FakeProviderAdapter` under the example config provider names (executor `provider1`, advisor `provider3`) via `create_offline_app()`, then serves the real `/v1/messages` ingress on `http://127.0.0.1:8000`. `tests/test_smoke_offline_launcher.py` exercises the same ingress through a `TestClient` and reproduces every documented smoke checkpoint.

| # | Smoke checkpoint (per `docs/claude-code-smoke.md`) | Expected | Reproduced by | Result |
|---|----------------------------------------------------|----------|---------------|--------|
| 1 | `validate-config` dry-run (step 1)                 | exit 0, validation success message | `uv run python -m llm_gateway_advisor.cli validate-config config/gateway.example.yaml` (existing spot-check) + `tests/test_config_dry_run.py` no-network assertion | PASS |
| 2 | Non-stream `/v1/messages` (step 4)                 | HTTP 200; `type=message`, `role=assistant`; `model` = alias `glm51-with-gpt55-advisor`; text content block present; non-negative `usage.input_tokens`/`output_tokens` | `test_offline_non_stream_returns_message_with_alias_model` (real ingress + fake adapter via `create_offline_app`) | PASS |
| 3 | Streaming/advisor `/v1/messages` (step 5)          | `text/event-stream`; SSE ordering `message_start` → content blocks → `message_delta` → `message_stop`; advisor `tool_use` → injected `tool_result` → resumed text; no internal markers (`advisor_hold`/`advisor_result_injected`/`executor_resume`) leaked | `test_offline_stream_emits_advisor_hold_resume_without_internal_markers` | PASS |
| 4 | Safe failure (step 6)                              | gateway-owned `400` rejection; `type=error` envelope with `error.type=invalid_request_error` (unknown top-level field denied by strict schema); no secrets/tokens/raw body/stack traces | `test_offline_rejects_request_time_provider_override` | PASS |
| 5 | Contract verification bundle (step 7)              | `tests/test_messages_contract.py` + `tests/test_streaming_contract.py` + `tests/test_usage_aggregation.py` all pass | included in full suite `uv run pytest -q` → `168 passed` | PASS |

Relevant commits on main:

- `344db6e` feat(smoke): add offline smoke launcher and guide section — `scripts/smoke_offline.py` (`create_offline_app`), `tests/test_smoke_offline_launcher.py`, Offline mode section, corrected step-6 narrative, root-404 note.
- `bcb66f6` refactor(config): remove dead `fixtures.enabled` toggle — drops `FixtureConfig`/`Settings.fixtures`, the example-YAML `fixtures` block, and the matching test assertion.
- `b97944c` test: split nested streaming test and register `asyncio` mark — extracts the stalled-executor timeout assertions into an independent test and registers the `asyncio` pytest mark, removing the prior `PytestUnknownMarkWarning`.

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
| R25         | 04-04               | Claude Code smoke path                    | SATISFIED (override) | `docs/claude-code-smoke.md` + offline launcher reproduce the gateway-owned acceptance surface without a live key (see override frontmatter and Smoke Acceptance Evidence).            |

### Anti-Patterns Found

| File                                                       | Line            | Pattern                                     | Severity | Impact / Status                                                                                                                                          |
| ---------------------------------------------------------- | --------------- | ------------------------------------------- | -------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `tests/test_messages_contract.py` (and others)             | 78, 105         | (was) `pytest.mark.asyncio` unknown-mark warnings | RESOLVED | Commit `b97944c` registers the `asyncio` pytest mark in `pyproject.toml`; warnings cleared.                                                              |
| `tests/test_streaming_contract.py`                          | 120-139         | (was) stalled-executor timeout test nested inside malformed-JSON test | RESOLVED | Commit `b97944c` extracts it into `test_streaming_stalled_executor_times_out_without_events`.                                                            |
| `.venv/lib/python3.14/site-packages/fastapi/testclient.py` | runtime warning | Starlette/httpx deprecation warning         | Info     | External dependency warning only; does not invalidate Phase 04 behavior.                                                                                 |

### Human Verification Required (non-blocking operator follow-up)

The items below are **operator client-integration confirmations, not v1 milestone blockers**. The gateway-owned acceptance surface (non-stream shape, streaming/advisor ordering, safe-failure envelope, usage reporting) is already reproduced by the offline equivalence path (`scripts/smoke_offline.py` + `tests/test_smoke_offline_launcher.py`, see Smoke Acceptance Evidence). These three remain human-only because they depend on a real Claude Code client session or live provider credentials that cannot be exercised in an automated, credential-free run.

### 1. Real Claude Code CLI session against the local gateway

**Test:** Start the offline (or live) gateway, set `ANTHROPIC_BASE_URL=http://127.0.0.1:8000` in a real Claude Code CLI session, and send a real prompt through the documented non-stream and streaming flows.
**Expected:** Claude Code targets the gateway root, requests land on `/v1/messages`, and the session completes as documented.
**Why human:** Requires the real Claude Code client binary and a human-driven session; the offline launcher proves the gateway side of this flow but cannot drive the Claude Code client itself. Non-blocking: the gateway `/v1/messages` contract is already verified offline.

### 2. Live Anthropic adapter end-to-end

**Test:** Configure a live `ANTHROPIC_API_KEY` matching `config/gateway.example.yaml` and run one non-stream and one streaming request through the real `AnthropicAdapter`.
**Expected:** Real provider responses normalize to the same Anthropic-compatible shape the fake adapter produces offline.
**Why human:** Requires a live provider credential and incurs real spend; cannot run in the credential-free automated gate. Non-blocking: the adapter normalization is covered by `tests/test_anthropic_adapter_contract.py` and the offline path exercises the same ingress wiring.

### 3. Claude Code client-specific behavior

**Test:** Observe any Claude Code-specific request characteristics (e.g., beta headers, extra fields) against the gateway and confirm the allowlist/strict-schema behavior holds.
**Expected:** Only allowlisted headers cross the boundary; any unsupported fields are rejected cleanly via the documented taxonomy.
**Why human:** Depends on the real client's emitted headers/fields, which are not reproducible from fixtures alone. Non-blocking: header allowlist and strict-schema rejection are covered by `tests/test_provider_boundary.py` and `tests/test_auth_and_errors.py`.

## Gaps Summary

No code gaps remain. All seven Phase 04 truths are verified (truth 7 via an accepted override). The prior `human_needed` gate is closed: the offline smoke launcher makes the Claude Code acceptance path one-command reproducible without a live API key, and `tests/test_smoke_offline_launcher.py` plus the full suite (168 passed) reproduce every documented smoke checkpoint — non-stream shape/alias/usage, streaming advisor hold/inject/resume with no internal-marker leakage, and safe-failure 400 `invalid_request_error` envelope. The dead `fixtures.enabled` toggle is removed and the smoke guide is corrected (Offline mode section, step-6 narrative, root-404 note). The three remaining human items are client-integration confirmations (real Claude Code CLI, live Anthropic key, client-specific headers) explicitly marked non-blocking for the v1 milestone.

---

_Verified: 2026-07-23T10:00:00Z_
_Verifier: Claude (gsd-verifier)_
