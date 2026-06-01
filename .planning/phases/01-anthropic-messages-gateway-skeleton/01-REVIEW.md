---
phase: 01-anthropic-messages-gateway-skeleton
status: concerns
review_depth: standard
files_reviewed: 22
findings:
  critical: 2
  warning: 2
  info: 0
  total: 4
reviewer: gsd-code-reviewer
---

# Phase 01 Code Review

## Summary

Standard-depth review completed for Phase 01 source files. The reviewer reported 2 blocker findings and 2 warning findings. This gate is advisory in `execute-phase`; phase verification should account for these concerns before marking the phase complete.

## Findings

### CR-001: Default app startup does not load route configuration

**Severity:** Critical  
**Files:**

- `src/llm_gateway_advisor/app.py`
- `src/llm_gateway_advisor/config/settings.py`

`create_app()` falls back to `load_settings()` with no path, but `load_settings()` only loads YAML when an explicit path is provided. The resulting default `Settings` has an empty `routes` map, so a normally started app rejects every configured model alias with `route_not_found`.

**Recommendation:** Load a real default config path inside `create_app()` / `load_settings()`, or fail fast when `settings` is omitted and no config file was supplied.

### CR-002: Provider responses with no text blocks become generic 500 errors

**Severity:** Critical  
**File:** `src/llm_gateway_advisor/services/messages.py`

The service drops non-`text` blocks and then constructs `MessagesResponse`. If the adapter returns only unsupported blocks or an empty normalized content list, Pydantic validation can escape as an uncaught exception and be mapped to `internal_error` instead of a provider contract error.

**Recommendation:** Validate normalized content before building `MessagesResponse` and raise a sanitized provider-contract `GatewayError` when no supported content blocks remain.

### WR-001: Bearer auth scheme matching is case-sensitive

**Severity:** Warning  
**File:** `src/llm_gateway_advisor/ingress/messages.py`

The code requires exactly `Bearer {token}`. HTTP auth schemes are case-insensitive, so valid headers such as `bearer secret-token` are rejected.

**Recommendation:** Parse the scheme/token pair, compare the scheme case-insensitively, and compare token value safely.

### WR-002: Documented ingress configuration is currently unused

**Severity:** Warning  
**Files:**

- `config/gateway.example.yaml`
- `src/llm_gateway_advisor/config/settings.py`
- `src/llm_gateway_advisor/ingress/messages.py`

`ingress.path` and `auth_header_allowlist` are exposed in config/settings, but the route is hard-coded to `/v1/messages` and the allowlist is not consulted.

**Recommendation:** Register the ingress path from settings at app setup time and either enforce or remove the unused header allowlist setting.
