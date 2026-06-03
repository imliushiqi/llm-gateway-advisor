---
phase: 03-multi-turn-ledger-provider-adapters
reviewed: 2026-06-03T00:00:00Z
depth: standard
files_reviewed: 10
files_reviewed_list:
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/config/gateway.example.yaml
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/adapters/base.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/app.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/config/settings.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/ingress/errors.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/ingress/messages.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/services/messages.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/services/streaming.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/tests/test_auth_and_errors.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/tests/test_config_settings.py
findings:
  critical: 3
  warning: 2
  info: 0
  total: 5
status: issues_found
---

# Phase 03: Code Review Report

**Reviewed:** 2026-06-03T00:00:00Z
**Depth:** standard
**Files Reviewed:** 10
**Status:** issues_found

## Summary

Reviewed the gateway app factory, settings loader, request ingress, non-streaming service, and streaming orchestration. The submitted implementation has shipping-blocking correctness gaps: the default app starts without any provider adapters, the streaming endpoint silently discards client-supplied tool definitions, and malformed advisor tool input resumes the stream without emitting a required tool result. I also found robustness issues in lifecycle logging and config loading.

## Narrative Findings (AI reviewer)

## Critical Issues

### CR-01: Default app boot produces a configured route table with no usable providers

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/app.py:21-23`
**Issue:** `create_app()` loads route settings by default but never instantiates adapters from `settings.providers`; it always stores `app.state.adapters = {}` unless the caller injects adapters manually. That means the out-of-the-box app created by `create_app()` accepts configured model aliases yet every real request fails with `provider_unavailable` at runtime. This is a hard functional failure, not a test-only concern.
**Fix:** Build the adapter registry during app startup when adapters are not injected, or fail fast during startup if configured providers cannot be materialized.

```python
from llm_gateway_advisor.adapters.registry import build_adapters

resolved_settings = settings or load_settings()
app.state.settings = resolved_settings
app.state.adapters = dict(adapters) if adapters is not None else build_adapters(resolved_settings.providers)
```

### CR-02: Streaming requests can smuggle unsupported `tools` payloads and the gateway silently drops them

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/ingress/messages.py:172-184,244-245`
**Issue:** The unsupported-feature gate rejects `tools` only when `stream` is not `True`. For streaming requests, any client-supplied `tools` array is accepted, removed before validation, and replaced with the gateway's own advisor tool definition. The client receives a 200 response even though its declared tool contract was ignored. That breaks protocol semantics and can cause callers to believe their tools were registered when they were not.
**Fix:** Reject client-supplied `tools` consistently until the endpoint genuinely supports caller-controlled tools, or validate that the supplied list exactly matches the single supported advisor tool contract.

```python
unsupported_fields = ("tool_choice", "thinking", "metadata", "service_tier", "output_config")
if any(field in raw_body for field in unsupported_fields) or "tools" in raw_body:
    raise GatewayError(
        error_type=UNSUPPORTED_FEATURE,
        message="Requested feature is not supported in Phase 1.",
        status_code=400,
        request_id=request_id,
    )
```

### CR-03: Malformed advisor tool JSON resumes the stream without emitting a matching tool result

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/services/streaming.py:198-205`
**Issue:** When `advisor_request_builder(invocation)` hits `json.JSONDecodeError`, the code logs a warning, drops the invocation, and returns to `STREAMING` without yielding any `tool_result` block. That leaves a `tool_use` block unresolved and produces an invalid conversation transcript for Anthropic-style tool protocol consumers. Downstream transcript validators will correctly treat this as a broken session.
**Fix:** Convert malformed tool input into an error `tool_result` event so every emitted `tool_use` always has a terminal result.

```python
except json.JSONDecodeError as exc:
    error = exc
    state = AdvisorState.ADVISOR_INJECTING
    for result_event in _tool_result_events(invocation, response=None, error=error):
        yield result_event
    injected_block_count += 1
    invocation = None
    state = AdvisorState.STREAMING
    continue
```

## Warnings

### WR-01: Streaming requests are logged as completed before the stream actually runs

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/ingress/messages.py:193-196`
**Issue:** `request.end` is logged immediately after constructing `EventSourceResponse`, before the SSE generator is consumed and before provider/advisor failures can occur. Observability will report successful completion even for streams that later time out or error mid-flight.
**Fix:** Move the completion log into the generator/finalization path so it runs only after the stream ends, and log error termination separately.

### WR-02: Explicit config-path typos silently fall back to an empty in-memory configuration

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a8715ada94b2f7258/src/llm_gateway_advisor/config/settings.py:99-105`
**Issue:** `load_settings()` only reads the YAML file when `settings_path.exists()` is true. If a caller passes the wrong path, startup succeeds with default empty routes/providers instead of failing fast. The resulting service is misconfigured but only surfaces the problem later as route/provider runtime errors.
**Fix:** When `path` is explicitly provided, require the file to exist and raise a startup error otherwise.

```python
settings_path = Path(path) if path is not None else DEFAULT_SETTINGS_PATH
if path is not None and not settings_path.exists():
    raise FileNotFoundError(f"settings file not found: {settings_path}")
if settings_path.exists():
    data.update(_load_yaml_mapping(settings_path))
```

---

_Reviewed: 2026-06-03T00:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
