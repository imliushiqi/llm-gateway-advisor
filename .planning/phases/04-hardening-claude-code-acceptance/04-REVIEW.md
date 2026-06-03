---
phase: 04-hardening-claude-code-acceptance
reviewed: 2026-06-03T00:00:00Z
depth: standard
files_reviewed: 11
files_reviewed_list:
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/README.md
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/config/gateway.example.yaml
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/src/llm_gateway_advisor/adapters/base.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/src/llm_gateway_advisor/ingress/errors.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/src/llm_gateway_advisor/ingress/messages.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/src/llm_gateway_advisor/observability/logging.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/src/llm_gateway_advisor/services/messages.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/src/llm_gateway_advisor/transcript/conversion.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/tests/conftest.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/tests/test_auth_and_errors.py
  - /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/tests/test_config_settings.py
findings:
  critical: 2
  warning: 2
  info: 0
  total: 4
status: issues_found
---

# Phase 04-hardening-claude-code-acceptance: Code Review Report

**Reviewed:** 2026-06-03T00:00:00Z
**Depth:** standard
**Files Reviewed:** 11
**Status:** issues_found

## Summary

Reviewed the requested gateway, ingress, logging, transcript, and related test/config files that actually exist in this worktree. Several requested paths do not exist in the submitted tree (`docs/claude-code-smoke.md`, `src/llm_gateway_advisor/cli.py`, `src/llm_gateway_advisor/config/validate.py`, `tests/test_config_dry_run.py`, `tests/test_provider_boundary.py`), so they could not be reviewed.

High-confidence defects remain in the streaming ingress path and default configuration. The most serious issue is that streaming requests accept a client `tools` field and then silently discard it before calling the executor, which breaks legitimate tool-using clients while returning 200. The shipped example config also points the default route at a disabled advisor provider, so the documented default route cannot complete streaming advisor orchestration.

## Narrative Findings (AI reviewer)

## Critical Issues

### CR-01: Streaming requests silently drop client tools

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/src/llm_gateway_advisor/ingress/messages.py:225-227,301-312`
**Issue:** When `stream=true`, the handler explicitly removes `tools` from `validation_body` and later builds the executor request with `metadata={"tools": [_advisor_tool_definition()]}`. That means any client-supplied tools are accepted at the HTTP boundary but never forwarded to the executor. Clients that rely on tool use will get incorrect behavior with no error, which is a contract-breaking bug for Claude Code style tool-calling flows.
**Fix:** Preserve validated client tools and merge the advisor tool instead of replacing them. If Phase 1 truly does not support arbitrary tools, reject `tools` for streaming requests too instead of silently stripping them.

```python
client_tools = raw_body.get("tools")
if client_tools is not None and not isinstance(client_tools, list):
    raise GatewayError(...)

merged_tools = [*client_tools, _advisor_tool_definition()] if client_tools else [_advisor_tool_definition()]
...
executor_request = AdapterMessageRequest(
    ...,
    metadata={"tools": merged_tools},
)
```

### CR-02: Default route references a disabled advisor provider

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/config/gateway.example.yaml:8-14,29-33`
**Issue:** The default alias `glm51-with-gpt55-advisor` routes its advisor to `provider2`, but `provider2.enabled` is `false`. The streaming ingress always resolves both executor and advisor capabilities before orchestration, so the shipped example/default configuration fails closed for the advertised route. This makes the documented default route unusable for the main advisor flow.
**Fix:** Either enable `provider2`, point the route at an enabled provider, or remove the route from the example config until a working advisor provider is configured.

```yaml
routes:
  glm51-with-gpt55-advisor:
    executor:
      provider: provider1
      model: glm-5.1
    advisor:
      provider: provider3
      model: claude-opus-4-8

providers:
  provider3:
    enabled: true
    adapter: anthropic
    api_key_env: ANTHROPIC_API_KEY
    base_url: https://api.anthropic.com
```

## Warnings

### WR-01: Advisor capability failures are reported against the wrong provider

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/src/llm_gateway_advisor/ingress/messages.py:293-300`
**Issue:** `_create_streaming_response()` resolves both executor and advisor adapters inside one `try` block, but the shared `except AdapterRegistryError` always calls `_registry_error(..., route.executor.provider)`. If the advisor provider is disabled or lacks the required capability, the returned error envelope names the executor provider instead of the failing advisor provider. That misdirects debugging and incident response.
**Fix:** Split executor/advisor capability checks into separate `try` blocks or carry the active provider name into the exception handling path.

```python
try:
    executor_adapter = await registry.require_capability(... route.executor.provider ...)
except AdapterRegistryError as exc:
    raise _registry_error(exc, request_id, route.executor.provider) from exc

try:
    advisor_adapter = await registry.require_capability(... route.advisor.provider ...)
    advisor_capabilities = await advisor_adapter.capabilities()
except AdapterRegistryError as exc:
    raise _registry_error(exc, request_id, route.advisor.provider) from exc
```

### WR-02: Streaming advisor logs lose the request_id correlation key

**File:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a758ad428b4f0dc4a/src/llm_gateway_advisor/services/streaming.py:55-58,185,233,250-251`
**Issue:** `_request_id_from_builder()` looks for `advisor_request_builder.__self__.request_id`, but `advisor_request_builder` is a nested function, not a bound method. In the reviewed call site it has no `__self__`, so `request_id` is always `None`. As a result, `advisor.hold`, `advisor.result`, and `advisor.resume` log lines lose the main correlation identifier exactly where operators need it most.
**Fix:** Pass `request_id` into `orchestrate_stream()` explicitly and use that value for structured logs, or attach it as a normal attribute on the builder callable before invocation.

```python
async def orchestrate_stream(..., request_id: str | None = None, ...):
    ...
    log_event(logger, EVENT_ADVISOR_HOLD, request_id=request_id, ...)
```

---

_Reviewed: 2026-06-03T00:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
