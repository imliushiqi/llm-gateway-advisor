---
phase: 01
slug: anthropic-messages-gateway-skeleton
status: verified
threats_open: 0
asvs_level: 1
created: 2026-06-02
---

# Phase 01 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

| Boundary                                          | Description                                                                                                    | Data Crossing                                                   |
| ------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| client config/model alias -> gateway config       | Untrusted client `model` remains an opaque alias resolved only through checked-in route configuration.         | User-supplied model alias                                       |
| client -> `POST /v1/messages`                     | Untrusted request bodies and optional bearer token enter the gateway ingress.                                  | Request body, `Authorization` header                            |
| route/service -> adapter                          | Validated request data and config-resolved provider/model values cross the adapter boundary.                   | Normalized request payload, route config                        |
| adapter response/failure -> client response       | Provider outputs and failures become client-visible responses only after contract validation and sanitization. | Normalized content, sanitized error envelope                    |
| request/provider metadata -> logs                 | Operational metadata reaches observability output only after redaction.                                        | Request ID, route alias, usage/error metadata                   |
| fixture files -> fake adapter                     | Checked-in JSON fixtures influence deterministic fake-provider behavior.                                       | Local fixture content                                           |
| filesystem config -> settings                     | Checked-in YAML default config becomes runtime route authority during startup.                                 | Route mappings, provider config                                 |
| package legitimacy checkpoint -> execution record | Human approval evidence closes the dependency-legitimacy gate before Phase 01 closure.                         | Approval record for `pydantic`, `httpx`, `structlog`, `uvicorn` |

---

## Threat Register

| Threat ID | Category               | Component                                | Disposition         | Mitigation                                                                                                                                                                                                                                          | Status |
| --------- | ---------------------- | ---------------------------------------- | ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| T-01-01   | Tampering              | `Settings.routes` alias resolution       | mitigate            | Alias validation restricts values to `^[a-z0-9._-]+$`; rejects `@` and `#`; resolves only configured aliases. Evidence: `src/llm_gateway_advisor/config/settings.py`, `tests/test_config_settings.py`.                                              | closed |
| T-01-02   | Spoofing               | `gateway_token` config                   | mitigate            | Optional token gate requires exact `Authorization: Bearer {token}` when configured. Evidence: `src/llm_gateway_advisor/ingress/messages.py`, `tests/test_auth_and_errors.py`.                                                                       | closed |
| T-01-03   | Information Disclosure | config + observability config            | mitigate            | Secret redaction is enabled and tests assert tokens, prompts, bodies, and provider secrets do not leak to logs. Evidence: `src/llm_gateway_advisor/observability/logging.py`, `tests/test_logging_redaction.py`.                                    | closed |
| T-01-04   | Elevation of Privilege | provider route config                    | mitigate            | Client requests may select only opaque aliases; provider internals come from `RouteConfig` only. Evidence: `src/llm_gateway_advisor/services/messages.py`, `tests/test_messages_contract.py`.                                                       | closed |
| T-01-05   | Spoofing               | auth tests                               | mitigate            | Regression tests require 401 `authentication_error` for missing/invalid bearer tokens when auth is configured. Evidence: `tests/test_auth_and_errors.py`.                                                                                           | closed |
| T-01-06   | Tampering              | route alias tests                        | mitigate            | Unknown aliases and delimiter semantics do not reach adapters. Evidence: `tests/test_messages_contract.py`, `tests/test_auth_and_errors.py`.                                                                                                        | closed |
| T-01-07   | Information Disclosure | logging redaction tests                  | mitigate            | Tests fail if logs contain bearer tokens, key-like values, raw prompts, request bodies, or provider payloads. Evidence: `tests/test_logging_redaction.py`.                                                                                          | closed |
| T-01-08   | Repudiation            | structured log tests                     | mitigate            | Stable event names and request correlation fields are emitted for request/provider/error paths. Evidence: `src/llm_gateway_advisor/observability/logging.py`, `tests/test_logging_redaction.py`.                                                    | closed |
| T-01-09   | Denial of Service      | validation tests                         | mitigate            | Invalid payloads, unsupported stream mode, and missing required fields are rejected before adapter execution. Evidence: `src/llm_gateway_advisor/ingress/messages.py`, `tests/test_messages_contract.py`, `tests/test_auth_and_errors.py`.          | closed |
| T-01-10   | Information Disclosure | `ingress/errors.py`                      | mitigate            | Error responses serialize only sanitized fields and exclude headers, prompts, traces, payloads, and secrets. Evidence: `src/llm_gateway_advisor/ingress/errors.py`, `01-03-SUMMARY.md`, `01-04-SUMMARY.md`.                                         | closed |
| T-01-11   | Tampering              | `adapters/fake.py`                       | mitigate            | Fake adapter loads only checked-in JSON fixtures by fixture ID and validates the resulting shape. Evidence: `src/llm_gateway_advisor/adapters/fake.py`, `tests/test_fake_provider.py`.                                                              | closed |
| T-01-12   | Repudiation            | `observability/logging.py`               | mitigate            | Stable request/provider/error event names with request correlation are emitted. Evidence: `src/llm_gateway_advisor/observability/logging.py`, `tests/test_logging_redaction.py`.                                                                    | closed |
| T-01-13   | Information Disclosure | `observability/logging.py`               | mitigate            | Bearer tokens, `sk-` values, prompts, request bodies, payloads, and secret-like fields are redacted. Evidence: `tests/test_logging_redaction.py`.                                                                                                   | closed |
| T-01-14   | Spoofing               | `ingress/messages.py` auth               | mitigate            | Ingress enforces exact bearer token match before adapter calls. Evidence: `src/llm_gateway_advisor/ingress/messages.py`, `tests/test_auth_and_errors.py`.                                                                                           | closed |
| T-01-15   | Tampering              | `MessagesRequest` validation             | mitigate            | `ConfigDict(extra="forbid")` plus explicit unsupported-field and `stream=true` rejection stop unsupported input paths. Evidence: `src/llm_gateway_advisor/ingress/messages.py`, `tests/test_messages_contract.py`, `tests/test_auth_and_errors.py`. | closed |
| T-01-16   | Elevation of Privilege | `services/messages.py` route resolution  | mitigate            | Service resolves only configured aliases and never parses provider internals from the client model. Evidence: `src/llm_gateway_advisor/services/messages.py`, `tests/test_messages_contract.py`.                                                    | closed |
| T-01-17   | Information Disclosure | ingress/service logging                  | mitigate            | Logs keep request ID, alias, status/error type, and usage counts only. Evidence: `src/llm_gateway_advisor/ingress/messages.py`, `src/llm_gateway_advisor/services/messages.py`, `tests/test_logging_redaction.py`.                                  | closed |
| T-01-18   | Denial of Service      | request validation                       | mitigate            | `max_tokens > 0`, non-empty messages, and unsupported streaming are enforced before provider work. Evidence: `src/llm_gateway_advisor/ingress/messages.py`, `tests/test_messages_contract.py`.                                                      | closed |
| T-01-19   | Tampering              | `load_settings()` default config loading | mitigate            | Default startup loads only in-repo `config/gateway.example.yaml` and preserves validation constraints. Evidence: `src/llm_gateway_advisor/config/settings.py`, `tests/test_config_settings.py`.                                                     | closed |
| T-01-20   | Elevation of Privilege | model alias route resolution             | mitigate            | Client `model` remains an opaque alias and cannot select provider internals or delimiter-based routes. Evidence: `src/llm_gateway_advisor/config/settings.py`, `src/llm_gateway_advisor/services/messages.py`, `tests/test_messages_contract.py`.   | closed |
| T-01-21   | Information Disclosure | provider contract failure envelope       | mitigate            | Non-text-only adapter output is converted into sanitized `provider_contract_error` before response validation leaks internals. Evidence: `src/llm_gateway_advisor/services/messages.py`, `tests/test_auth_and_errors.py`.                           | closed |
| T-01-22   | Denial of Service      | non-text-only provider response          | mitigate            | Gateway fails fast with bounded 502 response instead of an unhandled exception path. Evidence: `src/llm_gateway_advisor/services/messages.py`, `tests/test_auth_and_errors.py`.                                                                     | closed |
| T-01-SC   | Tampering              | package legitimacy gate / pip installs   | mitigate / transfer | Human approval evidence exists for `pydantic`, `httpx`, `structlog`, and `uvicorn`; later plans added no new packages. Evidence: `01-VERIFICATION.md`, `01-05-SUMMARY.md`, `01-HUMAN-UAT.md`.                                                       | closed |

_Status: open · closed_
_Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party)_

---

## Accepted Risks Log

No accepted risks.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By                               |
| ---------- | ------------- | ------ | ---- | ------------------------------------ |
| 2026-06-02 | 23            | 23     | 0    | Claude Code (`/gsd:secure-phase 01`) |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-06-02
