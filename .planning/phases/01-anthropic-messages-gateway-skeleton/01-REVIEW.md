---
phase: 01-anthropic-messages-gateway-skeleton
reviewed: 2026-06-01T09:19:17Z
depth: standard
files_reviewed: 22
files_reviewed_list:
  - config/gateway.example.yaml
  - src/llm_gateway_advisor/__init__.py
  - src/llm_gateway_advisor/adapters/base.py
  - src/llm_gateway_advisor/adapters/fake.py
  - src/llm_gateway_advisor/app.py
  - src/llm_gateway_advisor/config/settings.py
  - src/llm_gateway_advisor/ingress/__init__.py
  - src/llm_gateway_advisor/ingress/errors.py
  - src/llm_gateway_advisor/ingress/messages.py
  - src/llm_gateway_advisor/observability/__init__.py
  - src/llm_gateway_advisor/observability/logging.py
  - src/llm_gateway_advisor/services/messages.py
  - tests/conftest.py
  - tests/fixtures/messages/edge.unknown-stop-reason.json
  - tests/fixtures/messages/error.provider-unavailable.json
  - tests/fixtures/messages/success.basic.json
  - tests/test_adapter_boundary.py
  - tests/test_auth_and_errors.py
  - tests/test_config_settings.py
  - tests/test_fake_provider.py
  - tests/test_logging_redaction.py
  - tests/test_messages_contract.py
findings:
  critical: 3
  warning: 2
  info: 0
  total: 5
status: issues_found
---

# Phase 01: Code Review Report

**Reviewed:** 2026-06-01T09:19:17Z
**Depth:** standard
**Files Reviewed:** 22
**Status:** issues_found

## Summary

Reviewed the gateway skeleton, config loading, fake adapter, ingress, and service normalization paths. The implementation has several correctness defects: config loading is cwd-sensitive, the response contract drops raw stop-reason data promised by the checked-in fixture, and provider roles are silently coerced instead of validated. I also found config surface that is currently ineffective and an uncaught fixture-parse path in the fake adapter.

## Narrative Findings (AI reviewer)

## Critical Issues

### CR-01: `load_settings(path=...)` breaks for relative paths outside the repo root

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/config/settings.py:94-100`
**Issue:** `load_settings()` converts an explicit `path` with `Path(path)` and reads it as-is. That makes relative paths depend on the caller's current working directory instead of the project root. In this review environment, `load_settings(Path("config/gateway.example.yaml"))` loads nothing and returns empty routes, which already causes `test_load_settings_reads_example_config_and_environment_token` to fail. Any production entrypoint launched from another directory will hit the same misconfiguration and reject every model alias at runtime.
**Fix:** Resolve relative paths against a stable project root before reading.

```python
settings_path = Path(path) if path is not None else DEFAULT_SETTINGS_PATH
if not settings_path.is_absolute():
    settings_path = (DEFAULT_SETTINGS_PATH.parent / settings_path).resolve()
```

### CR-02: Unknown stop reasons are flattened, losing the raw provider value promised by the contract fixture

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/adapters/fake.py:132-143`
**Also affects:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/adapters/base.py:54-55`, `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:76-78`, `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/messages.py:129-130`
**Issue:** The checked-in fixture `tests/fixtures/messages/edge.unknown-stop-reason.json` defines `stop_reason` as an object containing both `normalized` and `raw`. The adapter currently strips that mapping down to a single string (`normalized`) and the response schema only permits `str | None`. This means the gateway cannot preserve adapter-specific stop reasons even though the submitted contract artifact says it must, so client-visible behavior diverges from the documented fixture.
**Fix:** Model stop reason as a structured object and carry both fields through normalization.

```python
@dataclass(frozen=True, slots=True)
class AdapterStopReason:
    normalized: str | None = None
    raw: str | None = None

# parse mapping in fake adapter
raw_stop = raw_response.get("stop_reason")
stop_reason = AdapterStopReason(
    normalized=raw_stop.get("normalized") if isinstance(raw_stop, Mapping) else raw_stop,
    raw=raw_stop.get("raw") if isinstance(raw_stop, Mapping) else None,
)
```

Then update the FastAPI response model and `handle_messages_create()` to serialize both fields.

### CR-03: The service rewrites any provider role to `assistant` instead of rejecting contract violations

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/messages.py:123-128`
**Issue:** `handle_messages_create()` ignores `adapter_response.role` and always emits `role="assistant"`. If an adapter returns an invalid role because of a provider bug or mapping regression, the gateway silently fabricates a valid-looking response instead of surfacing a provider contract error. That masks boundary failures and can make downstream debugging impossible.
**Fix:** Validate the adapter role before building the response and fail closed on anything other than `assistant`.

```python
if adapter_response.role != "assistant":
    raise GatewayError(
        error_type=PROVIDER_CONTRACT_ERROR,
        message="Provider response did not match the expected contract.",
        status_code=502,
        request_id=request_id,
        provider_name=route.executor.provider,
    )
```

Then set `role=adapter_response.role` in the response.

## Warnings

### WR-01: `ingress.path` is exposed in config but never used to register the route

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:94-99`
**Also affects:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/config/settings.py:19-23`, `/home/seven/data/coding/projects/seven/llm-gateway-advisor/config/gateway.example.yaml:1-5`, `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/app.py:23-24`
**Issue:** The config advertises an `ingress.path`, but the router hardcodes `@router.post("/v1/messages")` and `create_app()` includes it with no configurable prefix. Changing `ingress.path` in YAML has no effect, so operators can believe they moved the endpoint when the server still serves the old path.
**Fix:** Register the route from settings, or include the router with a settings-derived prefix/path instead of a hardcoded decorator value.

### WR-02: Malformed fixture JSON escapes the fake adapter normalization path as an internal 500

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/adapters/fake.py:102-110`
**Issue:** `_load_fixture()` calls `json.loads()` directly while scanning fixtures. A malformed checked-in fixture raises `JSONDecodeError`, which is not converted with `normalize_error()` and will bubble into the generic 500 handler. For a fixture-backed adapter whose entire job is deterministic replay, invalid fixture content should fail as a normalized provider contract error rather than an unclassified internal exception.
**Fix:** Catch decode/read errors and raise `self.normalize_error(...)` with contract-failure semantics.

```python
try:
    data = json.loads(path.read_text(encoding="utf-8"))
except (OSError, json.JSONDecodeError) as exc:
    raise self.normalize_error(exc) from exc
```

---

_Reviewed: 2026-06-01T09:19:17Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
