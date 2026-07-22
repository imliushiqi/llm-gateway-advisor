# Phase 01: Anthropic Messages Gateway Skeleton - Research

**Researched:** 2026-06-01
**Domain:** Anthropic Messages-compatible FastAPI skeleton, non-streaming adapter boundary, fake provider tests, config/auth/logging foundations
**Confidence:** MEDIUM

## User Constraints

No `01-CONTEXT.md` was available at `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/01-anthropic-messages-gateway-skeleton/01-CONTEXT.md`; therefore there are no additional locked decisions from `/gsd:discuss-phase` for this phase beyond `.planning/REQUIREMENTS.md`, `.planning/ROADMAP.md`, `.planning/STATE.md`, and the Phase 0 artifacts. [VERIFIED: filesystem lookup]

### Locked Decisions

- v1 primary ingress is Anthropic Messages API-compatible `POST /v1/messages`. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]
- Phase 1 must cover R1, R2, R4, R13, R21, and R23. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]
- All provider calls must cross a provider adapter boundary; ingress/orchestrator code must not couple directly to provider-specific implementations. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]
- Phase 1 exit criteria are stable non-streaming fake-upstream responses, locally replayable fake provider tests, and separated ingress/adapter boundary. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]

### Claude's Discretion

- Because the implementation stack is not globally locked, use the Phase 0 candidate path for planning: Python + FastAPI-style ingress + Pydantic models + pytest contract tests, but do not introduce LiteLLM in Phase 1 unless a task explicitly needs real provider substrate. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/config.json] [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/RESEARCH.md]
- Keep Phase 1 non-streaming only for runtime behavior; streaming remains roadmap Phase 2 even though configuration may reserve stream-related fields. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]

### Deferred Ideas (OUT OF SCOPE)

- SSE streaming implementation, advisor tool injection/interception, hold/resume orchestration, multi-turn ledger persistence, real Anthropic/OpenAI/LiteLLM provider integration, budget enforcement, and Claude Code full smoke acceptance are out of scope for Phase 1. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]

## Summary

Phase 1 should implement the smallest runtime skeleton that proves the Phase 0 contract boundary can become executable: a `POST /v1/messages` API route, Pydantic-style request/response normalization, a provider adapter interface, a deterministic fake provider, gateway-owned error mapping, minimal provider config, auth/header allowlist plumbing, and structured logs for request/provider/error events. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md] [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/api-contract-draft.md] [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md]

The planner should not spend Phase 1 building real provider integrations or streaming machinery. The fake provider is the acceptance-critical provider implementation for this phase because R23 requires stable local verification and the Phase 1 exit criteria require fake-upstream replay. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md] [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]

**Primary recommendation:** Plan a fixture-first, test-first FastAPI-compatible Python skeleton where `ingress -> normalizer -> adapter interface -> fake provider -> response formatter` is the only happy path, and every error exits through a single normalized error mapper. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md] [ASSUMED]

## Architectural Responsibility Map

| Capability                       | Primary Tier     | Secondary Tier     | Rationale                                                                                                                                                                                                                                                                                            |
| -------------------------------- | ---------------- | ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /v1/messages` ingress      | API / Backend    | —                  | The gateway owns the Anthropic-compatible HTTP boundary and normalizes request/response shapes. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]                                                              |
| Non-streaming response shape     | API / Backend    | Provider Adapter   | Ingress formats the client response; adapter supplies normalized message content, stop reason, and usage. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md]            |
| Provider config and routing      | API / Backend    | Config layer       | Config selects named provider routes and prevents arbitrary upstream passthrough. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/config-shape-draft.md]                                                  |
| Fake provider                    | Provider Adapter | Test suite         | The fake provider is an adapter implementation used for deterministic local verification, not ingress logic. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]                                                 |
| Basic error mapping              | API / Backend    | Provider Adapter   | Adapters normalize provider/internal exceptions; ingress converts normalized errors to client-safe API error shapes. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md] |
| Structured logging               | API / Backend    | Adapter and config | Logs must cover request, provider call, and error dimensions for R21; adapter supplies provider-family metadata. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]                                             |
| Auth/header allowlist foundation | API / Backend    | Config layer       | Phase 1 establishes the ingress boundary; full hardening continues in Phase 4. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]                                                                                    |

<phase_requirements>

## Phase Requirements

| ID  | Description                                                                        | Research Support                                                                                                                                                                                                                                                                                              |
| --- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| R1  | Gateway provides Anthropic Messages-compatible `POST /v1/messages`.                | Use one API route and Phase 0 API draft envelope; exact Anthropic field details remain provisional. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/api-contract-draft.md]                                         |
| R2  | Gateway supports `stream=false` non-streaming path.                                | Implement only `stream` absent/false in Phase 1 runtime; reject or return explicit not-implemented for `stream=true`. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]                                                      |
| R4  | Gateway maps upstream/internal errors to consistent API error shape.               | Use one gateway-owned error envelope and one exception-handler path; adapters expose `AdapterError`. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md]                          |
| R13 | All provider calls go through adapter boundary.                                    | Define `ProviderAdapter.complete()` and call only that from the request service; fake provider implements the same interface. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md] |
| R21 | Gateway emits structured observability data for request/provider/error dimensions. | Add request_id correlation and structured log events at ingress start/end, provider call start/end, and error mapping. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md] [ASSUMED]                                      |
| R23 | Gateway provides fake provider/test double for stable local verification.          | Build fake provider as first adapter implementation and drive it from fixtures, not network calls. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]                                                                    |

</phase_requirements>

## Project Constraints (from CLAUDE.md)

No project-local `./CLAUDE.md` exists in the worktree. [VERIFIED: filesystem lookup] The following global directives from `/home/seven/.claude/CLAUDE.md` still constrain planning:

- Use retrieval-led reasoning before making implementation recommendations. [CITED: /home/seven/.claude/CLAUDE.md]
- Break non-trivial work into atomic tasks with explicit acceptance criteria and verification. [CITED: /home/seven/.claude/CLAUDE.md]
- Follow TDD: write failing tests, implement, reach green, then refactor. [CITED: /home/seven/.claude/CLAUDE.md]
- Prefer minimal changes and avoid broad adjacent refactors. [CITED: /home/seven/.claude/CLAUDE.md]
- Treat ambiguity that affects architecture or scope as a decision point. [CITED: /home/seven/.claude/CLAUDE.md]
- Use direct, affirmative implementation steps and keep the touched surface small. [CITED: /home/seven/.claude/CLAUDE.md]

## Standard Stack

### Core

| Library                                          | Version | Purpose                                                                            | Why Standard                                                                                                                                                                                                                                                                                                                 |
| ------------------------------------------------ | ------- | ---------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `fastapi` [VERIFIED: PyPI + slopcheck]           | 0.136.3 | API route, request parsing, response serialization, exception handler integration. | Phase 0 already verified FastAPI official docs for response primitives and the project has FastAPI as a candidate stack. [CITED: https://fastapi.tiangolo.com/advanced/custom-response/] [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/config.json] |
| `pydantic` [ASSUMED]                             | 2.13.4  | Request/response/config model validation.                                          | FastAPI uses Pydantic models for request bodies and validation in the standard ecosystem. [ASSUMED]                                                                                                                                                                                                                          |
| `pydantic-settings` [VERIFIED: PyPI + slopcheck] | 2.14.1  | Provider config, ingress config, fixture-mode config.                              | Keeps environment/config parsing separate from request models and supports a typed config boundary. [ASSUMED]                                                                                                                                                                                                                |
| `pytest` [VERIFIED: PyPI + slopcheck]            | 9.0.3   | Fixture-first local contract tests.                                                | R23 needs deterministic local fake-provider replay; pytest is the conventional Python test runner. [ASSUMED]                                                                                                                                                                                                                 |

### Supporting

| Library               | Version | Purpose                                                                                     | When to Use                                                                                           |
| --------------------- | ------- | ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `httpx` [ASSUMED]     | 0.28.1  | HTTP client primitives used by FastAPI/Starlette testing patterns and future adapter tests. | Use if FastAPI TestClient or direct async client tests need it. [ASSUMED]                             |
| `structlog` [ASSUMED] | 25.5.0  | Structured JSON/event logging.                                                              | Use if planner wants context-bound structured logs instead of bare `logging` dict messages. [ASSUMED] |
| `uvicorn` [ASSUMED]   | 0.48.0  | Local ASGI server for manual smoke runs.                                                    | Use for local `POST /v1/messages` smoke checks; not required for pure in-process tests. [ASSUMED]     |

### Alternatives Considered

| Instead of            | Could Use                                            | Tradeoff                                                                                                                                                                                                                                                       |
| --------------------- | ---------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `structlog`           | Python stdlib `logging` with explicit JSON formatter | Fewer dependencies, but more custom context/correlation handling. [ASSUMED]                                                                                                                                                                                    |
| `pydantic-settings`   | Hand-written YAML/env parser                         | Avoids dependency, but hand-rolls validation and config precedence. [ASSUMED]                                                                                                                                                                                  |
| Real provider adapter | Fake provider adapter                                | Real providers prove network integration but violate Phase 1 exit focus; fake provider is required for stable local replay. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md] |
| LiteLLM in Phase 1    | Defer LiteLLM until adapter capability phase         | LiteLLM may help later provider breadth, but Phase 1 only needs the adapter seam and fake provider. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]                         |

**Installation:**

```bash
python -m venv .venv
. .venv/bin/activate
pip install fastapi pydantic pydantic-settings pytest httpx structlog uvicorn
```

**Version verification:**

```bash
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u http_proxy -u https_proxy -u all_proxy pip index versions fastapi
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u http_proxy -u https_proxy -u all_proxy pip index versions pydantic
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u http_proxy -u https_proxy -u all_proxy pip index versions pydantic-settings
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u http_proxy -u https_proxy -u all_proxy pip index versions pytest
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u http_proxy -u https_proxy -u all_proxy pip index versions httpx
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u http_proxy -u https_proxy -u all_proxy pip index versions structlog
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u http_proxy -u https_proxy -u all_proxy pip index versions uvicorn
```

## Package Legitimacy Audit

| Package           | Registry | Age                    | Downloads | Source Repo | slopcheck   | Disposition                           |
| ----------------- | -------- | ---------------------- | --------- | ----------- | ----------- | ------------------------------------- |
| fastapi           | PyPI     | [ASSUMED: mature]      | [ASSUMED] | [ASSUMED]   | OK          | Approved                              |
| pydantic          | PyPI     | [ASSUMED: mature]      | [ASSUMED] | [ASSUMED]   | ERR timeout | Flagged — planner must add checkpoint |
| pydantic-settings | PyPI     | [ASSUMED: established] | [ASSUMED] | [ASSUMED]   | OK          | Approved                              |
| pytest            | PyPI     | [ASSUMED: mature]      | [ASSUMED] | [ASSUMED]   | OK          | Approved                              |
| httpx             | PyPI     | [ASSUMED: established] | [ASSUMED] | [ASSUMED]   | ERR timeout | Flagged — planner must add checkpoint |
| structlog         | PyPI     | [ASSUMED: established] | [ASSUMED] | [ASSUMED]   | ERR timeout | Flagged — planner must add checkpoint |
| uvicorn           | PyPI     | [ASSUMED: established] | [ASSUMED] | [ASSUMED]   | ERR timeout | Flagged — planner must add checkpoint |

**Packages removed due to slopcheck [SLOP] verdict:** none. [VERIFIED: slopcheck output]
**Packages flagged as suspicious [SUS]:** none; however `pydantic`, `httpx`, `structlog`, and `uvicorn` timed out in slopcheck and require human/CI verification before install. [VERIFIED: slopcheck output]

Slopcheck needed proxy variables unset because the shell environment defines malformed `socks5h:proxy...` URLs for tools using Python requests. With proxy variables unset, `fastapi`, `pydantic-settings`, and `pytest` returned OK; `pydantic`, `httpx`, `structlog`, and `uvicorn` timed out. [VERIFIED: shell environment and slopcheck output]

## Architecture Patterns

### System Architecture Diagram

```text
Claude Code / local client
        |
        v
POST /v1/messages FastAPI-compatible route
        |
        v
Auth/header allowlist + request_id creation
        |
        v
Pydantic request model validation
        |
        v
Non-streaming guard
  |-- stream=true --> normalized gateway error: unsupported_in_phase_1
  |
  +-- stream absent/false
        |
        v
Message request normalizer
        |
        v
Provider route resolver from typed config
        |
        v
ProviderAdapter.complete(request)
        |
        +-- FakeProviderAdapter returns fixture-backed response
        |
        v
Response formatter -> Anthropic-compatible non-stream response
        |
        v
Structured logs: request.start/request.end/provider.call/error
```

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── app.py                 # FastAPI app factory and route registration
├── ingress/
│   ├── messages.py        # /v1/messages route and HTTP-facing models
│   └── errors.py          # normalized API error envelope + handlers
├── config/
│   └── settings.py        # typed provider/auth/logging config
├── adapters/
│   ├── base.py            # ProviderAdapter protocol and normalized types
│   └── fake.py            # deterministic fake provider implementation
├── services/
│   └── messages.py        # route-independent non-streaming request flow
├── observability/
│   └── logging.py         # request_id-aware structured logging setup
└── tests/
    ├── fixtures/          # copied/adapted Phase 0 non-stream/error fixtures
    ├── test_messages_non_stream.py
    ├── test_error_mapping.py
    └── test_fake_provider.py
```

### Pattern 1: App factory with injected adapter registry

**What:** Create the ASGI app through a function that accepts settings and adapter registry/test doubles. [ASSUMED]

**When to use:** Use for every test so the fake provider is injected explicitly instead of monkeypatching global provider code. [ASSUMED]

**Example:**

```python
# Source: [ASSUMED]
def create_app(settings: Settings, adapters: AdapterRegistry) -> FastAPI:
    app = FastAPI()
    app.state.settings = settings
    app.state.adapters = adapters
    app.include_router(messages_router)
    return app
```

### Pattern 2: ProviderAdapter protocol owns all provider calls

**What:** The service layer calls `adapter.complete()` with normalized request data and receives `AdapterMessageResponse`; no route handler imports provider SDKs. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md]

**When to use:** Use for fake provider first; later real providers must implement the same seam. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]

**Example:**

```python
# Source: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md
class ProviderAdapter:
    def capabilities(self) -> AdapterCapabilities: ...
    def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse: ...
    def stream(self, request: AdapterMessageRequest) -> Iterable[AdapterStreamEvent]: ...
    def extract_usage(self, raw: object) -> AdapterUsage: ...
    def normalize_error(self, error: Exception | object) -> AdapterError: ...
```

### Pattern 3: Single normalized error mapper

**What:** Convert validation, unsupported stream mode, config/provider lookup, fake provider failure, and internal exceptions into one gateway-owned error envelope. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md]

**When to use:** Every error path in Phase 1. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]

**Example:**

```python
# Source: [ASSUMED]
class GatewayError(Exception):
    def __init__(self, kind: str, status_code: int, message: str, retryable: bool | None = None): ...
```

### Pattern 4: Structured log events at boundaries

**What:** Emit stable event names and correlation fields instead of free-form strings. [ASSUMED]

**When to use:** At request start/end, provider call start/end, and error mapping to satisfy R21. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]

**Example:**

```python
# Source: [ASSUMED]
logger.info("provider.call.end", request_id=request_id, provider_route=route, status="ok")
```

### Anti-Patterns to Avoid

- **Provider SDK imports in route handlers:** This violates R13 and makes the fake provider less representative. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]
- **Implementing SSE now:** Phase 1 is non-streaming; `stream=true` should be rejected with a normalized error or left explicitly not implemented. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]
- **Fixture-only fields leaking into production request handling:** Phase 0 fixture metadata such as `fixture_id` is test-only. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/api-contract-draft.md]
- **Raw provider error passthrough:** Raw provider exceptions can leak secrets or provider-specific details; all errors must pass through the mapper. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md]
- **Config as untyped dicts:** Untyped config makes provider route controls and header allowlists hard to test. [ASSUMED]

## Don't Hand-Roll

| Problem                             | Don't Build                                | Use Instead                                                  | Why                                                                                                                                                                                                                          |
| ----------------------------------- | ------------------------------------------ | ------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| HTTP request parsing and validation | Manual JSON body parsing in route handlers | FastAPI + Pydantic-style models                              | Keeps ingress validation declarative and testable. [ASSUMED]                                                                                                                                                                 |
| Config precedence and validation    | Custom env/YAML parser                     | `pydantic-settings` or typed config layer                    | Provider URL/model controls must be explicit and testable. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/config-shape-draft.md] |
| Provider abstraction                | `if provider == ...` branches in route     | `ProviderAdapter` protocol + registry                        | Required by R13 and Phase 0 adapter draft. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md]   |
| Test provider behavior              | Live provider calls in skeleton tests      | Fake provider adapter + fixtures                             | R23 and Phase 1 exit criteria require stable local replay. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]                                |
| Structured observability            | Free-form string logs                      | Stable event names with request_id/provider_route/error_kind | R21 requires structured observability dimensions. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]                                    |

**Key insight:** The skeleton succeeds by proving boundaries, not provider completeness. The most important implementation invariant is that the fake provider exercises the same adapter seam that real providers will later use. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]

## Common Pitfalls

### Pitfall 1: Treating Anthropic field details as fully verified

**What goes wrong:** The implementation hard-codes exact field/value rules that Phase 0 explicitly marked assumed or gap. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md]
**Why it happens:** The skeleton needs concrete models, so provisional draft fields can be mistaken for official compatibility truth. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/api-contract-draft.md]
**How to avoid:** Implement permissive preservation for unknown content blocks/stop reasons where safe, and tag tests as project fixture tests rather than official conformance tests. [ASSUMED]
**Warning signs:** Tests assert exhaustive official stop reason lists or official streaming event names in Phase 1. [ASSUMED]

### Pitfall 2: Letting fake provider shortcuts bypass the adapter boundary

**What goes wrong:** Tests pass by calling fake-provider internals from ingress, while real adapters later need a different path. [ASSUMED]
**Why it happens:** Fake providers are easy to wire directly. [ASSUMED]
**How to avoid:** Make fake provider implement `ProviderAdapter.complete()` and write a test that route/service code depends only on the adapter protocol. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md]
**Warning signs:** Route tests import `FakeProvider` methods that real adapters will not have. [ASSUMED]

### Pitfall 3: Returning framework-default errors

**What goes wrong:** Validation, unsupported stream, and provider errors return different shapes, violating R4. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]
**Why it happens:** FastAPI/Pydantic have useful default validation responses, but this gateway needs a consistent API error shape. [ASSUMED]
**How to avoid:** Add tests first for each error family and route all error serialization through `GatewayError`/handler code. [ASSUMED]
**Warning signs:** Snapshot tests show unrelated `detail` arrays for validation and custom errors. [ASSUMED]

### Pitfall 4: Logging secrets or raw headers

**What goes wrong:** Structured logs accidentally include `authorization` or provider credentials. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]
**Why it happens:** Early skeleton logs request headers for debugging. [ASSUMED]
**How to avoid:** Log header names/categories, route names, and request IDs; never log raw authorization values. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/config-shape-draft.md]
**Warning signs:** Tests capture log output containing token-like strings. [ASSUMED]

### Pitfall 5: Overbuilding config in Phase 1

**What goes wrong:** Planner implements weighted routing, fallback chains, budgets, or real provider config before the skeleton seam is stable. [ASSUMED]
**Why it happens:** Phase 0 config draft includes future-looking fields. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/config-shape-draft.md]
**How to avoid:** Implement one executor route, header allowlist, fake-provider selection, and basic logging config only. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]
**Warning signs:** Tasks mention multi-provider load balancing or cost controls. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]

## Code Examples

Verified or cited planning patterns:

### Adapter seam pseudocode

```python
# Source: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md
class ProviderAdapter:
    def capabilities(self) -> AdapterCapabilities: ...
    def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse: ...
    def stream(self, request: AdapterMessageRequest) -> Iterable[AdapterStreamEvent]: ...
    def extract_usage(self, raw: object) -> AdapterUsage: ...
    def normalize_error(self, error: Exception | object) -> AdapterError: ...
```

### Minimal non-streaming response fields

```yaml
# Source: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/api-contract-draft.md
id: provider message id or gateway-generated id
type: message-provisional
role: assistant
content:
  - type: text|tool_use|tool_result|unknown-provisional
    text: optional text payload
    id: optional content block id
    tool_use_id: optional tool relationship id
stop_reason: normalized stop reason plus raw value when available
usage:
  input_tokens: normalized integer when available
  output_tokens: normalized integer when available
  raw_provider_usage: preserved provider usage metadata
```

### Phase 1 config minimum

```yaml
# Source: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/config-shape-draft.md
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
fixtures:
  enabled: false
observability:
  redact_secrets: true
```

## State of the Art

| Old Approach                                            | Current Approach                                                                     | When Changed                              | Impact                                                                                                                                                                                                        |
| ------------------------------------------------------- | ------------------------------------------------------------------------------------ | ----------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Generic LLM proxy that forwards provider parameters     | Advisor-orchestrating local gateway with Anthropic Messages-compatible ingress first | Project initialization, 2026-05-29        | Do not plan unrestricted parameter passthrough or generic provider proxying. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/STATE.md] |
| Provider-specific calls in route handlers               | Provider adapter boundary before any provider implementation                         | Project requirements baseline, 2026-05-29 | Phase 1 tasks must create and enforce the adapter seam. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]               |
| Live upstream tests for early skeleton                  | Fake provider replay tests                                                           | Roadmap Phase 1                           | Stable local validation is an exit criterion. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]                              |
| Streaming/advisor orchestration in first implementation | Non-streaming skeleton first, streaming/advisor orchestration in Phase 2             | Roadmap Phase ordering                    | Reject or explicitly defer `stream=true` in Phase 1 runtime. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]               |

**Deprecated/outdated:**

- Treating LiteLLM as mandatory in Phase 1 is outdated for this plan; it remains a candidate/provider-adapter question, while Phase 1 needs only a fake provider behind the adapter seam. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/STATE.md]

## Assumptions Log

| #   | Claim                                                                                                    | Section                       | Risk if Wrong                                                                      |
| --- | -------------------------------------------------------------------------------------------------------- | ----------------------------- | ---------------------------------------------------------------------------------- |
| A1  | FastAPI route + app-factory structure is the best skeleton shape.                                        | Architecture Patterns         | Planner may need to adjust if project chooses Starlette-only or another framework. |
| A2  | Pydantic is the request/response/config validation layer to use with FastAPI.                            | Standard Stack                | Implementation tasks may need different schemas or validators.                     |
| A3  | `structlog` is acceptable for structured logging.                                                        | Standard Stack                | Planner may choose stdlib logging to reduce dependencies.                          |
| A4  | Tests should use pytest-style fixture tests.                                                             | Standard Stack / Patterns     | Test plan may need to adapt if project locks another runner.                       |
| A5  | `stream=true` should return normalized unsupported error in Phase 1.                                     | Phase Requirements / Pitfalls | If user expects silent non-stream fallback, tests and API behavior must change.    |
| A6  | Fake provider fixtures should preserve unknown content/stop_reason data rather than reject aggressively. | Pitfalls                      | Could permit payloads that later official compatibility rejects.                   |

## Open Questions (RESOLVED)

1. **Should `stream=true` in Phase 1 return `501/400 unsupported` or be omitted from route behavior?**
   - Resolution: Phase 1 implemented and tested a normalized `unsupported_feature` error for `stream=true`, preserving the Phase 1 non-streaming boundary while exercising R4's shared error envelope. [RESOLVED: `01-04-SUMMARY.md`, `tests/test_auth_and_errors.py`, `src/llm_gateway_advisor/ingress/messages.py`]
   - Scope note: SSE streaming remains deferred to Phase 2; this resolution does not add stream execution behavior. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.planning/ROADMAP.md]

2. **Should Phase 1 use `structlog` or stdlib logging?**
   - Resolution: Phase 1 kept `structlog` in the approved dependency surface and implemented structured logging/redaction helpers with stable event names; the implementation can fall back to stdlib behavior if `structlog` is unavailable at runtime. [RESOLVED: `01-03-SUMMARY.md`, `pyproject.toml`, `src/llm_gateway_advisor/observability/logging.py`, `tests/test_logging_redaction.py`]
   - Scope note: The package legitimacy audit still required human approval evidence for `structlog` and other flagged packages; that evidence is tracked as a remaining verification checkpoint, not an unresolved research question. [CITED: `01-VERIFICATION.md`]

3. **Should the fake provider load fixtures from files or in-memory objects?**
   - Resolution: Phase 1 implemented in-repo JSON fixture loading through `FakeProviderAdapter`, preserving deterministic local replay without network calls. [RESOLVED: `01-03-SUMMARY.md`, `src/llm_gateway_advisor/adapters/fake.py`, `tests/fixtures/messages/*.json`, `tests/test_fake_provider.py`]
   - Scope note: Richer programmable fake-provider scenario stubs remain out of scope for Phase 1. [CITED: `01-CONTEXT.md`, `01-PATTERNS.md`]

## Environment Availability

| Dependency | Required By                            | Available | Version                                       | Fallback                                                                                       |
| ---------- | -------------------------------------- | --------- | --------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Python     | Implementation runtime                 | ✓         | 3.14.5                                        | Use project venv; verify dependency Python support before lock. [VERIFIED: `python --version`] |
| pip        | Package version checks/install in venv | ✓         | 26.1.1                                        | Use `uv` if pip proxy issues persist. [VERIFIED: `pip --version`]                              |
| uv         | Optional venv/package management       | ✓         | 0.11.16                                       | Python `venv` + pip. [VERIFIED: `uv --version`]                                                |
| pytest CLI | Test runner                            | ✓         | 9.0.3                                         | Install in project venv. [VERIFIED: `pytest --version`]                                        |
| ruff CLI   | Lint/format if project adopts it       | ✓         | 0.15.7                                        | Skip unless pyproject config adds it. [VERIFIED: `ruff --version`]                             |
| mypy CLI   | Static typing if project adopts it     | ✗         | —                                             | Use pyright/ruff typing checks later or install in venv. [VERIFIED: command lookup]            |
| ctx7 CLI   | Preferred library docs lookup          | ✗         | —                                             | Official docs fetch/WebFetch; network was restricted for some docs. [VERIFIED: command lookup] |
| slopcheck  | Package legitimacy                     | ✓         | installed, CLI does not support `--json` here | Run text-mode checks with proxy variables unset. [VERIFIED: slopcheck output]                  |

**Missing dependencies with no fallback:**

- None blocking Phase 1 planning. [VERIFIED: environment checks]

**Missing dependencies with fallback:**

- `ctx7` CLI is missing; official docs fetches via WebFetch/Python timed out for FastAPI/Pydantic pages in this environment, so planner should re-run docs verification when network is healthy. [VERIFIED: command lookup and fetch attempts]
- `mypy` is missing; planner can omit mypy until a Python typing toolchain is created, or install it in `.venv`. [VERIFIED: command lookup]

## Security Domain

### Applicable ASVS Categories

| ASVS Category                 | Applies | Standard Control                                                                                                                                                                                                                                                    |
| ----------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| V2 Authentication             | yes     | Implement minimal auth/header allowlist plumbing at ingress; full hardening is Phase 4. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]                                          |
| V3 Session Management         | no      | Phase 1 has no session ledger or persistent sessions. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md]                                                                            |
| V4 Access Control             | yes     | Provider routes must come from config; arbitrary client-supplied provider base URLs are rejected. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/config-shape-draft.md] |
| V5 Input Validation           | yes     | Use typed request/config models and normalized error mapping. [ASSUMED]                                                                                                                                                                                             |
| V6 Cryptography               | no      | No custom cryptography is needed; secrets are pass-through/redaction concerns only. [ASSUMED]                                                                                                                                                                       |
| V7 Error Handling and Logging | yes     | Single normalized error mapper and structured logs with secret redaction. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]                                                   |

### Known Threat Patterns for this stack

| Pattern                                  | STRIDE                              | Standard Mitigation                                                                                                                                                                                                                                 |
| ---------------------------------------- | ----------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Raw authorization header logged          | Information Disclosure              | Redact secrets; log allowlisted header names, not values. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md]                                                   |
| Arbitrary provider URL/model passthrough | Tampering / SSRF-like routing abuse | Resolve provider route/model from config only. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/config-shape-draft.md]                                    |
| Raw provider error exposed               | Information Disclosure              | Adapter `normalize_error()` plus HTTP error serializer. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md]             |
| Test fixture mode usable in production   | Tampering                           | `fixtures.enabled` false by default and fixture metadata rejected unless enabled. [CITED: /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/config-shape-draft.md] |

## Sources

### Primary (HIGH confidence)

- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/REQUIREMENTS.md` - R1, R2, R4, R13, R21, R23 requirements.
- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/ROADMAP.md` - Phase 1 goals, deliverables, traceability, exit criteria.
- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/STATE.md` - project state, candidate stack caveats, implementation risks.
- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/api-contract-draft.md` - Phase 0 API contract draft.
- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/provider-adapter-interface-draft.md` - adapter boundary and normalized type vocabulary.
- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/config-shape-draft.md` - provider/config/auth/logging draft shape.
- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/worktrees/agent-a5af678478eba1c00/.planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md` - contract verification gaps.
- `pip index versions ...` with proxy variables unset - verified current PyPI versions for recommended packages. [VERIFIED: pip output]
- `slopcheck install -e pypi ...` with proxy variables unset - partial package legitimacy results. [VERIFIED: slopcheck output]

### Secondary (MEDIUM confidence)

- `https://fastapi.tiangolo.com/advanced/custom-response/` - Phase 0 previously verified FastAPI response primitive docs; this session could not refetch due network timeouts.
- `/home/seven/.claude/CLAUDE.md` - global workflow constraints.

### Tertiary (LOW confidence)

- FastAPI/Pydantic/pytest/structlog implementation examples in this research are assumed patterns because Context7 is unavailable and official docs fetches timed out in this environment. [ASSUMED]

## Metadata

**Confidence breakdown:**

- Standard stack: MEDIUM - package versions were verified through PyPI, slopcheck was partially successful, but official docs fetches timed out and stack remains candidate-not-global-locked.
- Architecture: HIGH - ingress, non-streaming scope, adapter boundary, fake provider, and observability requirements are directly anchored in project docs and Phase 0 artifacts.
- Pitfalls: MEDIUM - major pitfalls are grounded in project constraints; detailed FastAPI/Pydantic mechanics need revalidation when docs access works.

**Research date:** 2026-06-01
**Valid until:** 2026-06-08
