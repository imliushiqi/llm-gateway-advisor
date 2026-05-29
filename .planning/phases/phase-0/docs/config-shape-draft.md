# Config Shape Draft

Purpose: define the minimum Phase 1 configuration surface for the advisor-orchestrating local gateway. This is a planning artifact that describes draft shapes, constraints, and examples only.

## Scope

The configuration shape supports:

- Anthropic-compatible ingress behavior.
- provider routing selection behind the adapter boundary.
- candidate adapter settings without locking the final technology stack.
- advisor orchestration controls needed for later hold/resume planning.
- stream behavior knobs needed for SSE ordering tests.
- fixture/test toggles for golden contract validation.

It does not implement config loading, validation code, runtime gateway behavior, real adapters, or an SSE endpoint.

## Draft Top-Level Shape

```yaml
ingress:
  bind_host: 127.0.0.1
  bind_port: 8080
  path: /v1/messages
  compatibility: anthropic-messages-v1-provisional
  auth_header_allowlist:
    - authorization
    - anthropic-version
    - anthropic-beta
provider:
  default_route: executor
  routes:
    executor:
      adapter: anthropic-compatible-provisional
      model: deepseek-chat-or-provider-model
      base_url: https://provider.example/v1
    advisor:
      adapter: openai-compatible-or-litellm-provisional
      model: advisor-model
      base_url: https://provider.example/v1
advisor:
  enabled: true
  tool_name: advisor
  subcall_streaming: false
  max_invocations_per_turn: 1
stream:
  enabled: true
  event_ordering: strict
  hold_timeout_ms: 30000
  heartbeat_interval_ms: deferred
fixtures:
  enabled: false
  fixture_id: null
  allow_fixture_metadata: false
observability:
  redact_secrets: true
  include_raw_provider_usage: true
```

## Required for Phase 1

The following fields are required for Phase 1 planning and later implementation validation.

| Area          | Field                   | Reason                                                                 |
| ------------- | ----------------------- | ---------------------------------------------------------------------- |
| ingress       | `path`                  | Keeps R1 anchored to `POST /v1/messages`.                              |
| ingress       | `auth_header_allowlist` | Establishes the header boundary needed before provider calls.          |
| provider      | `default_route`         | Determines which provider route executor calls use.                    |
| provider      | `routes.*.adapter`      | Ensures provider calls stay behind the adapter seam.                   |
| provider      | `routes.*.model`        | Provides explicit model routing without arbitrary passthrough.         |
| provider      | `routes.*.base_url`     | Enables controlled provider target selection.                          |
| advisor       | `enabled`               | Allows Phase 1 skeleton to know whether advisor injection is in scope. |
| advisor       | `subcall_streaming`     | Captures the v1 assumption that advisor subcalls are non-streaming.    |
| stream        | `enabled`               | Gates R3 streaming path behavior.                                      |
| stream        | `event_ordering`        | Makes R9 ordering strictness explicit.                                 |
| fixtures      | `enabled`               | Separates golden tests from production behavior.                       |
| observability | `redact_secrets`        | Keeps secret handling visible even before hardening implementation.    |

## Deferred Beyond Phase 1

The following fields are deferred beyond Phase 1 and should remain outside the skeleton contract until later validation.

| Area     | Field                                | Reason for deferral                                                                                    |
| -------- | ------------------------------------ | ------------------------------------------------------------------------------------------------------ |
| stream   | `heartbeat_interval_ms`              | Useful for production SSE robustness, but exact helper/transport remains a spike decision.             |
| provider | weighted routing and fallback chains | Provider breadth is post-skeleton; Phase 1 should keep one executor route and one advisor route shape. |
| advisor  | complex multi-invocation policies    | Multi-turn/session behavior belongs to later orchestration phases.                                     |
| storage  | persistent session ledger            | Project scope defers persistence beyond early v1 skeleton.                                             |
| cost     | budget enforcement policies          | Usage/cost controls are required later but not part of this protocol artifact.                         |
| tenants  | multi-tenant control plane           | Out of scope for v1 local gateway initialization.                                                      |

## Constraints

1. Provider routes must be selected from configured names; clients cannot supply arbitrary upstream base URLs.
2. Headers forwarded to providers must pass through an allowlist and redaction policy.
3. `advisor.subcall_streaming` defaults to false for v1 planning.
4. `stream.event_ordering` defaults to strict; relaxed mode is not part of Phase 1.
5. Fixture metadata such as `fixture_id` is disabled by default and must not affect production request handling.
6. Candidate adapter names are provisional until the provider adapter spike validates exact capabilities.

## Example: Minimal Phase 1 Local Config

```yaml
ingress:
  path: /v1/messages
  auth_header_allowlist: [authorization, anthropic-version]
provider:
  default_route: executor
  routes:
    executor:
      adapter: anthropic-compatible-provisional
      model: executor-model
      base_url: https://provider.example/v1
    advisor:
      adapter: anthropic-compatible-provisional
      model: advisor-model
      base_url: https://provider.example/v1
advisor:
  enabled: true
  subcall_streaming: false
stream:
  enabled: true
  event_ordering: strict
fixtures:
  enabled: false
observability:
  redact_secrets: true
```

## Validation Expectations for Later Implementation

- Reject missing required Phase 1 fields with actionable errors.
- Reject arbitrary provider base URLs not present in config.
- Reject unallowlisted header passthrough.
- Reject fixture-only metadata when `fixtures.enabled` is false.
- Preserve raw provider usage only after redaction and trust-boundary checks.

## Phase 0 Non-Implementation Boundary

This document names the configuration contract for later code. It does not create configuration files consumed by runtime code, validation schemas, provider clients, or test harnesses.
