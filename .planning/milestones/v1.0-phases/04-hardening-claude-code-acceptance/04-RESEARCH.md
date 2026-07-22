# Phase 4: Hardening + Claude Code Acceptance - Research

**Researched:** 2026-06-03
**Domain:** Python/FastAPI local Anthropic Messages-compatible gateway hardening, config validation, redaction, provider controls, Claude Code smoke acceptance
**Confidence:** MEDIUM

<user_constraints>

## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Header and Auth Allowlist Boundary

- **D-01:** Phase 4 should enforce a **minimum-forwarding** posture by default: only explicitly allowlisted request headers/auth values may be forwarded upstream.
- **D-02:** The gateway should behave like a strict boundary, not a permissive compatibility shim; anything not explicitly permitted should be dropped before provider calls.
- **D-03:** Any future route-specific exceptions should be explicit config additions, not implied passthrough.
- **D-04:** The planner should preserve the existing config-owned routing model while making allowlist enforcement real in the provider forwarding path.

#### Secret Redaction Boundary

- **D-05:** Phase 4 should use **broad redaction** rather than only masking obvious secret keys.
- **D-06:** Logs, errors, and observability payloads should redact credentials, API keys, bearer tokens, authorization values, and sensitive URL query parameters.
- **D-07:** Provider-specific error fragments or nested context that may leak credentials should also be covered by the redaction policy.
- **D-08:** Redaction should still preserve non-sensitive structural context so operators can diagnose failures without exposing secrets.

#### Provider URL / Model / Route Controls

- **D-09:** Provider target selection should be **fully locked to static config**.
- **D-10:** Clients continue to send only opaque gateway model aliases; they must not override provider base URL, provider type, route target, or upstream model at request time.
- **D-11:** Reachable provider/model pairs should come only from declared config routes, not free-form passthrough fields.
- **D-12:** Phase 4 should turn the existing “routing authority belongs to gateway config” principle into explicit validation and enforcement behavior.

#### Claude Code Smoke Acceptance

- **D-13:** R25 should be satisfied by a **minimal but complete** operator-facing acceptance path.
- **D-14:** The smoke guide should cover: gateway setup/configuration, starting the service, pointing Claude Code at the gateway, one non-stream smoke request, one streaming/advisor smoke request, and one expected safe failure-path check.
- **D-15:** The acceptance path should stay narrow and realistic for local operators; it does not need to become a broad automation framework in this phase.
- **D-16:** Existing fixture-backed happy paths and the current `/v1/messages` route should be reused where possible so the smoke path aligns with actual contract-tested behavior.

#### Error Taxonomy and Validation Direction

- **D-17:** Error hardening in this phase should prioritize a more consistent gateway-owned taxonomy at ingress, while still allowing provider-specific detail to remain internal for diagnosis.
- **D-18:** Dry-run config validation should be an explicit workflow/entrypoint, not merely implicit validation during normal app startup.
- **D-19:** The planner may keep budget control focused on observability/metadata and normalized error/reporting behavior unless a tiny hard guard is necessary; this discussion did not expand Phase 4 into a broad policy engine.

### Claude's Discretion

- Planner may choose exact config field names, CLI/module entrypoint names for dry-run validation, exact normalized error-code names, and precise test/doc structure, as long as the implementation preserves minimum forwarding, broad redaction, config-locked provider targets, and the minimal-complete Claude Code smoke path.

### Deferred Ideas (OUT OF SCOPE)

- Broader model passthrough or request-time provider overrides — out of scope because Phase 4 strengthens config-owned routing rather than relaxing it.
- Large automation framework for acceptance beyond the minimal-complete smoke path — deferred unless planning finds a tiny helper necessary.
- Broad budget-policy engine or complex enforcement DSL — outside the decisions captured here; Phase 4 may harden observability and basic validation without expanding into a full policy platform.
- Generic multi-provider compatibility expansion — belongs to later phases, not this hardening pass.
  </user_constraints>

## Project Constraints (from CLAUDE.md)

- No project-local `CLAUDE.md` exists in the active worktree root. [VERIFIED: Read]
- Global instructions require retrieval-led reasoning before action, atomic TDD tasks, verification after each task, minimal surface changes, and decision-grade summaries. [CITED: /home/seven/.claude/CLAUDE.md]
- No project skill directories were found under `.claude/skills/` or `.agents/skills/` in the active worktree. [VERIFIED: Bash find]
- `.planning/config.json` has `workflow.nyquist_validation: true`, so validation architecture is required. [VERIFIED: Read]
- `security_enforcement` is absent, so GSD security domain handling is enabled by default. [VERIFIED: Read]

<phase_requirements>

## Phase Requirements

| ID  | Description                                                                          | Research Support                                                                                                                                                                                |
| --- | ------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| R4  | Map upstream provider/internal errors into a consistent API error shape.             | Extend `GatewayError`, adapter normalization, and request validation handlers without exposing raw provider fragments. [VERIFIED: REQUIREMENTS.md, `ingress/errors.py`, `adapters/base.py`]     |
| R16 | Support auth/header allowlist.                                                       | Enforce `IngressConfig.auth_header_allowlist` at the ingress-to-adapter boundary and test dropped unallowlisted headers. [VERIFIED: REQUIREMENTS.md, `config/settings.py`, 04-CONTEXT.md]       |
| R17 | Provide secret redaction for logs/errors.                                            | Harden `redact_value` for broad keys, values, nested structures, and URL query parameters. [VERIFIED: REQUIREMENTS.md, `observability/logging.py`, 04-CONTEXT.md]                               |
| R18 | Restrict provider base URL/model/route target access.                                | Validate that routes reference enabled config providers and that request-time fields cannot override targets. [VERIFIED: REQUIREMENTS.md, `settings.py`, `gateway.example.yaml`, 04-CONTEXT.md] |
| R19 | Support usage limit or budget control minimum loop.                                  | Keep scope to existing usage/budget metadata and normalized report/error behavior unless a tiny explicit guard is needed. [VERIFIED: REQUIREMENTS.md, `usage/aggregation.py`, 04-CONTEXT.md]    |
| R20 | Aggregate executor/advisor usage/cost metadata.                                      | Preserve existing Phase 3 usage aggregation and ensure hardening does not regress it. [VERIFIED: `services/messages.py`, `services/streaming.py`, `usage/aggregation.py`]                       |
| R21 | Output structured observability for request/provider/advisor/error.                  | Existing `log_event` covers request/provider/advisor/error event names; Phase 4 should harden redaction and consistency. [VERIFIED: `observability/logging.py`, tests]                          |
| R22 | Provide golden contract tests for non-streaming and streaming key protocol behavior. | Extend existing fixture-backed tests and smoke docs rather than introducing network-dependent acceptance. [VERIFIED: `tests/fixtures/messages`, `tests/fixtures/streaming`]                     |
| R24 | Provide dry-run config validation.                                                   | Add explicit command/module that loads settings and validates route/provider/header/URL/model invariants without network calls. [VERIFIED: `settings.py`, 04-CONTEXT.md]                        |
| R25 | Provide Claude Code setup/smoke path.                                                | Document setup using local gateway endpoint, one non-stream request, one streaming/advisor path, and one sanitized failure check. [VERIFIED: REQUIREMENTS.md, `claude --help`, 04-CONTEXT.md]   |

</phase_requirements>

## Summary

Phase 4 should be planned as a hardening pass over existing seams, not a provider-routing or automation expansion. Existing code centralizes ingress auth/validation/route branching, settings-owned routes/providers, adapter registry gates, normalized gateway errors, structured logging, and usage aggregation. [VERIFIED: `ingress/messages.py`, `config/settings.py`, `adapters/registry.py`, `ingress/errors.py`, `observability/logging.py`, `usage/aggregation.py`]

The key planning move is to make declared boundaries executable: headers are minimum-forwarded, redaction is broad and recursive, provider targets are accepted only from static settings, and dry-run config validation gives operators a preflight check before starting the gateway. [VERIFIED: 04-CONTEXT.md, `gateway.example.yaml`, `settings.py`]

Claude Code acceptance should remain documentation-first and narrow: use the current `/v1/messages` Anthropic-compatible route, fixture-backed known-good paths, `uv`/`uvicorn` service startup, and installed `claude` CLI print/debug/settings capabilities. Exact Claude Code custom endpoint syntax could not be verified from official docs due blocked docs access, so the smoke guide must include a checkpoint for precise endpoint configuration syntax. [VERIFIED: `claude --help`; LOW confidence for endpoint setting]

**Primary recommendation:** Plan four TDD waves: (1) header/provider target validation, (2) redaction + error taxonomy, (3) explicit dry-run config validator, (4) Claude Code smoke guide and verification checklist. [VERIFIED: 04-CONTEXT.md; ASSUMED planning decomposition]

## Architectural Responsibility Map

| Capability                        | Primary Tier      | Secondary Tier          | Rationale                                                                                                                                                                         |
| --------------------------------- | ----------------- | ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Auth/header allowlist enforcement | API / Backend     | Provider adapters       | Ingress receives headers; backend must reduce them to an explicit safe subset before adapter/provider calls. [VERIFIED: 04-CONTEXT.md, `ingress/messages.py`, `adapters/base.py`] |
| Secret redaction                  | API / Backend     | Observability           | Logs/errors are emitted by backend services and should be scrubbed before leaving process boundaries. [VERIFIED: `observability/logging.py`, `ingress/errors.py`]                 |
| Provider URL/model/route controls | API / Backend     | Config                  | Static settings own routes/providers; client request only carries opaque model aliases. [VERIFIED: `settings.py`, `gateway.example.yaml`, 04-CONTEXT.md]                          |
| Error taxonomy                    | API / Backend     | Provider adapters       | Adapters normalize provider errors; ingress returns gateway-owned envelopes. [VERIFIED: `adapters/base.py`, `ingress/errors.py`]                                                  |
| Dry-run config validation         | API / Backend     | CLI / Operator workflow | Validator loads config and checks internal invariants without serving traffic or calling networks. [VERIFIED: `settings.py`, 04-CONTEXT.md]                                       |
| Structured observability          | API / Backend     | Observability           | Service paths emit request/provider/advisor/error events through logging helper. [VERIFIED: `services/messages.py`, `services/streaming.py`, `observability/logging.py`]          |
| Claude Code smoke acceptance      | Operator workflow | API / Backend           | Smoke path starts local gateway and points Claude Code/curl at `/v1/messages`; implementation remains backend. [VERIFIED: README.md, `claude --help`, 04-CONTEXT.md]              |

## Standard Stack

### Core

| Library / Tool                    | Version                 | Purpose                                            | Why Standard                                                                                                                                              |
| --------------------------------- | ----------------------- | -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Python                            | `>=3.14`; active 3.14.5 | Runtime                                            | Project declares Python `>=3.14`; active environment provides 3.14.5. [VERIFIED: `pyproject.toml`, Bash]                                                  |
| FastAPI                           | 0.136.3 in `uv run` env | HTTP ingress and exception handlers                | Existing app/route code uses FastAPI. [VERIFIED: `pyproject.toml`, `ingress/messages.py`, `uv run`]                                                       |
| Pydantic                          | 2.13.4 in `uv run` env  | Request/settings validation                        | Existing schemas/settings use Pydantic models and validators. [VERIFIED: `pyproject.toml`, `settings.py`, `ingress/messages.py`, `uv run`]                |
| pydantic-settings                 | 2.14.1 in `uv run` env  | Typed environment/config loading                   | Existing `Settings` extends `BaseSettings`. [VERIFIED: `pyproject.toml`, `settings.py`, `uv run`]                                                         |
| structlog / stdlib logging helper | structlog 25.5.0        | Structured observability events                    | Existing dependency/helper define event constants and redaction. [VERIFIED: `pyproject.toml`, `observability/logging.py`, `uv run`]                       |
| Uvicorn                           | 0.48.0 in `uv run` env  | Local ASGI service startup for smoke docs          | Existing dependency supports running FastAPI locally. [VERIFIED: `pyproject.toml`, `uv run`]                                                              |
| Anthropic SDK                     | 0.105.2 in `uv run` env | Primary real adapter dependency                    | Existing adapter imports `AsyncAnthropic`; package is already in dependencies. [VERIFIED: `pyproject.toml`, `adapters/anthropic.py`, `uv run`]            |
| LiteLLM                           | 1.87.0 in `uv run` env  | LiteLLM-backed OpenAI-compatible secondary adapter | Existing adapter calls `litellm.acompletion`; package is already in dependencies. [VERIFIED: `pyproject.toml`, `adapters/openai_compatible.py`, `uv run`] |
| Claude Code CLI                   | 2.1.161                 | Operator smoke acceptance                          | Installed CLI provides `--print`, `--settings`, `--debug-file`, `--model`. [VERIFIED: `claude --help`, `claude --version`]                                |

### Supporting

| Library / Tool | Version                                     | Purpose                    | When to Use                                                                                                                   |
| -------------- | ------------------------------------------- | -------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `uv`           | 0.11.16                                     | Dependency/env/test runner | Use for project commands and smoke docs. [VERIFIED: Bash]                                                                     |
| pytest         | 9.0.3 global; missing in fresh `uv run` env | Automated verification     | Planner should ensure `uv run --extra dev pytest` or equivalent if using uv-only commands. [VERIFIED: Bash, `pyproject.toml`] |
| curl           | 8.20.0                                      | HTTP smoke requests        | Use for deterministic non-Claude gateway smoke checks. [VERIFIED: Bash]                                                       |
| jq             | 1.8.1                                       | Smoke output inspection    | Use to validate response/error shape in docs. [VERIFIED: Bash]                                                                |

### Alternatives Considered

| Instead of                              | Could Use                                              | Tradeoff                                                                                                      |
| --------------------------------------- | ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------- |
| New validation framework                | Existing Pydantic settings + explicit validator module | Smaller change and no new package risk. [VERIFIED: `settings.py`; ASSUMED]                                    |
| Broad CLI automation framework          | Markdown smoke guide plus shell snippets               | Meets D-13–D-16 while avoiding out-of-scope automation. [VERIFIED: 04-CONTEXT.md]                             |
| Raw provider error passthrough          | `GatewayError` + sanitized `AdapterError`              | Keeps diagnostics consistent and prevents secret leakage. [VERIFIED: `ingress/errors.py`, `adapters/base.py`] |
| Request-time model/base_url passthrough | Static route/provider config                           | Locked decision requires config-owned targets. [VERIFIED: 04-CONTEXT.md, `settings.py`]                       |

**Installation:** No new external package installation is recommended for Phase 4. [VERIFIED: `pyproject.toml`; ASSUMED recommendation]

## Package Legitimacy Audit

> Phase 4 should not install new external packages. Existing packages were version-checked because they are part of the active stack. [VERIFIED: `pyproject.toml`, `uv run`, PyPI JSON]

| Package           | Registry | Age         | Downloads   | Source Repo                                | slopcheck                                | Disposition                         |
| ----------------- | -------- | ----------- | ----------- | ------------------------------------------ | ---------------------------------------- | ----------------------------------- |
| fastapi           | PyPI     | Not checked | Not checked | github.com/fastapi/fastapi                 | ERR registry unreachable / SOCKS support | Existing dependency; no new install |
| pydantic          | PyPI     | Not checked | Not checked | github.com/pydantic/pydantic               | ERR registry unreachable / SOCKS support | Existing dependency; no new install |
| pydantic-settings | PyPI     | Not checked | Not checked | github.com/pydantic/pydantic-settings      | ERR registry unreachable / SOCKS support | Existing dependency; no new install |
| httpx             | PyPI     | Not checked | Not checked | github.com/encode/httpx                    | ERR registry unreachable / SOCKS support | Existing dependency; no new install |
| structlog         | PyPI     | Not checked | Not checked | Source not returned by PyPI JSON           | ERR registry unreachable / SOCKS support | Existing dependency; no new install |
| uvicorn           | PyPI     | Not checked | Not checked | github.com/Kludex/uvicorn                  | ERR registry unreachable / SOCKS support | Existing dependency; no new install |
| anthropic         | PyPI     | Not checked | Not checked | github.com/anthropics/anthropic-sdk-python | ERR registry unreachable / SOCKS support | Existing dependency; no new install |
| litellm           | PyPI     | Not checked | Not checked | litellm.ai                                 | ERR registry unreachable / SOCKS support | Existing dependency; no new install |

**Packages removed due to slopcheck [SLOP] verdict:** none; slopcheck produced registry errors rather than SLOP/SUS/OK verdicts. [VERIFIED: Bash]
**Packages flagged as suspicious [SUS]:** none by verdict; slopcheck was unable to verify. [VERIFIED: Bash]

## Architecture Patterns

### System Architecture Diagram

```text
Operator / Claude Code / curl
  -> Local gateway POST /v1/messages
     -> request_id + optional local bearer auth
     -> strict inbound schema validation
     -> reject request-time provider/base_url/model override fields
     -> resolve opaque client model alias from Settings.routes
     -> validate route provider references and enabled adapter gate
     -> build explicit forwarded header/auth subset from allowlist
     -> build AdapterMessageRequest with config-owned provider model only
     -> provider adapter complete()/stream()
        -> normalize provider errors to AdapterError
        -> extract usage metadata
     -> UsageAggregator + structured log_event()
        -> recursive redaction for logs/errors/observability
     -> GatewayError / MessagesResponse / SSE stream
```

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── config/
│   ├── settings.py              # extend route/provider/header/base_url invariants
│   └── validate.py              # new explicit dry-run validation entrypoint
├── ingress/
│   ├── messages.py              # enforce request boundary and forwarded header subset
│   └── errors.py                # extend normalized error taxonomy
├── observability/
│   └── logging.py               # harden recursive redaction and URL query redaction
├── adapters/
│   ├── base.py                  # only if forwarded metadata/header seam is needed
│   ├── anthropic.py             # consume config-owned base_url/model/header subset only
│   └── openai_compatible.py     # consume config-owned base_url/model/header subset only
└── cli.py or __main__.py         # optional thin dry-run command, if planner chooses

docs/
└── claude-code-smoke.md          # minimal operator smoke path
```

### Pattern 1: Minimum-forwarded headers

**What:** Convert inbound headers into a new explicit dictionary containing only lowercase names from `settings.ingress.auth_header_allowlist`, and pass only that subset across the adapter boundary if a header seam is needed. [VERIFIED: 04-CONTEXT.md, `settings.py`]
**When to use:** Before provider request construction. [VERIFIED: `ingress/messages.py`, `services/messages.py`]

```python
allowed = {name.lower() for name in settings.ingress.auth_header_allowlist}
forwarded_headers = {
    name.lower(): value
    for name, value in request.headers.items()
    if name.lower() in allowed
}
```

### Pattern 2: Config-locked provider target validation

**What:** Dry-run should reject routes that reference unknown providers, disabled providers, missing adapter type, malformed base URLs, or invalid aliases. [VERIFIED: `settings.py`, `gateway.example.yaml`, 04-CONTEXT.md]

```python
for alias, route in settings.routes.items():
    for endpoint in (route.executor, route.advisor):
        if endpoint.provider not in settings.providers:
            raise ConfigValidationError(f"route {alias} references unknown provider")
        if settings.provider_gate(endpoint.provider).enabled is not True:
            raise ConfigValidationError(f"route {alias} references disabled provider")
```

### Pattern 3: Redact first, then log or serialize diagnostics

**What:** Apply recursive redaction to every structured event field and provider/client error detail before emission. [VERIFIED: `observability/logging.py`, `ingress/errors.py`]

```python
safe_fields = {key: redact_value(value) for key, value in fields.items()}
safe_fields["event"] = event
logger.info(json.dumps(safe_fields, sort_keys=True, default=str))
```

### Anti-Patterns to Avoid

- **Raw header passthrough:** violates D-01/D-02. [VERIFIED: 04-CONTEXT.md]
- **Request-time provider controls:** violates static config-owned routing. [VERIFIED: 04-CONTEXT.md, `settings.py`]
- **Only regexing obvious API keys:** redaction must cover nested error context and URL query parameters. [VERIFIED: 04-CONTEXT.md]
- **Dry-run by starting the server:** R24 calls for explicit validation before normal startup. [VERIFIED: 04-CONTEXT.md]
- **Claude Code smoke as broad framework:** D-15 keeps acceptance narrow and local. [VERIFIED: 04-CONTEXT.md]

## Don't Hand-Roll

| Problem                           | Don't Build                               | Use Instead                                                       | Why                                                                                                         |
| --------------------------------- | ----------------------------------------- | ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Config schema validation          | Custom dictionary walkers for every field | Existing Pydantic settings/models plus a small semantic validator | Keeps validation typed and close to current config shape. [VERIFIED: `settings.py`]                         |
| Provider error surface            | Raw exception text in API responses       | `AdapterError` -> `GatewayError` sanitized envelope               | Existing envelope is client-safe and consistent. [VERIFIED: `adapters/base.py`, `ingress/errors.py`]        |
| Logging serialization/redaction   | Ad hoc string formatting at call sites    | Central `log_event` + recursive `redact_value`                    | Central hardening is testable. [VERIFIED: `observability/logging.py`, services]                             |
| Provider target routing           | Dynamic passthrough/router DSL            | Static `routes` + `providers` config and adapter registry         | Product boundary is controlled local gateway, not generic proxy. [VERIFIED: REQUIREMENTS.md, 04-CONTEXT.md] |
| Claude Code acceptance automation | Large E2E harness                         | Minimal smoke guide plus deterministic curl/fixture checks        | Meets R25 without expanding phase scope. [VERIFIED: 04-CONTEXT.md]                                          |

**Key insight:** Phase 4’s complexity is preventing boundary erosion; the safest plan touches central seams once and adds regression tests around every boundary. [ASSUMED]

## Common Pitfalls

### Pitfall 1: Header allowlist exists but is not enforced

**What goes wrong:** `auth_header_allowlist` is present in config, but no explicit safe subset is passed into provider calls. [VERIFIED: `settings.py`, `ingress/messages.py`, `adapters/base.py`]
**How to avoid:** Add tests proving unallowlisted inbound headers never appear in adapter request metadata or provider client kwargs. [ASSUMED]

### Pitfall 2: Provider base_url configured but not validated or used consistently

**What goes wrong:** `gateway.example.yaml` includes provider `base_url`, but current `ProviderEndpoint` only contains provider/model, and read adapter snippets do not consume `base_url`. [VERIFIED: `gateway.example.yaml`, `settings.py`, `adapters/anthropic.py`, `adapters/openai_compatible.py`]
**How to avoid:** Dry-run validates provider `base_url`; adapter factories pass config-owned base URL to SDK/LiteLLM client construction if supported. [ASSUMED]

### Pitfall 3: Redaction misses URLs and nested provider errors

**What goes wrong:** Current redaction catches sensitive keys and strings like `bearer `, `sk-`, and `secret`, but does not explicitly parse URL query parameters. [VERIFIED: `observability/logging.py`]
**How to avoid:** Add tests for nested dict/list provider errors and URLs containing `api_key`, `token`, `key`, and `secret` query params. [ASSUMED]

### Pitfall 4: Error taxonomy drifts by path

**What goes wrong:** Ingress validation, adapter registry errors, adapter errors, transcript validation, streaming generator exceptions, and uncaught exceptions can produce inconsistent error shapes or status codes. [VERIFIED: `ingress/errors.py`, `ingress/messages.py`, `services/messages.py`]
**How to avoid:** Create a single error-code table and tests for auth failure, invalid request, unknown route, disabled provider, unsupported capability, provider unavailable, provider contract error, invalid transcript, internal error. [ASSUMED]

### Pitfall 5: Dry-run validator accidentally performs network calls

**What goes wrong:** A dry-run that constructs real SDK clients or probes providers can fail due credentials/network and no longer means “config shape is valid.” [ASSUMED]
**How to avoid:** Validate configuration and registry metadata without calling `complete`, `stream`, or provider network APIs. [VERIFIED: 04-CONTEXT.md]

### Pitfall 6: Claude Code endpoint configuration is documented from memory

**What goes wrong:** Smoke docs tell operators to use the wrong Claude Code setting/env var for a local Anthropic-compatible endpoint. [LOW: official docs inaccessible]
**How to avoid:** Add a human/doc-verification checkpoint for exact Claude Code custom endpoint configuration before locking the guide. [ASSUMED]

## Code Examples

### Error response envelope currently available

```python
# Source: src/llm_gateway_advisor/ingress/errors.py
return ErrorResponse(
    error=ErrorDetail(type=self.error_type, message=self.message, provider=provider),
    request_id=self.request_id,
)
```

### Adapter request currently excludes raw headers

```python
# Source: src/llm_gateway_advisor/adapters/base.py
@dataclass(frozen=True, slots=True)
class AdapterMessageRequest:
    request_id: str
    client_model_alias: str
    provider_model: str
    messages: Sequence[Mapping[str, Any]]
    metadata: Mapping[str, Any] = field(default_factory=dict)
```

## State of the Art

| Old Approach                             | Current Approach                       | When Changed                           | Impact                                                                                         |
| ---------------------------------------- | -------------------------------------- | -------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Permissive proxy-style header forwarding | Minimum-forwarding explicit allowlist  | Phase 4 locked decision                | Prevents accidental credential/header leakage upstream. [VERIFIED: 04-CONTEXT.md]              |
| Request-time provider/model passthrough  | Opaque alias resolved by static config | Phase 1/4 locked decisions             | Prevents arbitrary upstream traversal. [VERIFIED: 04-CONTEXT.md, `settings.py`]                |
| Startup-only config errors               | Explicit dry-run config validation     | Phase 4 requirement                    | Operators can fail fast before running gateway. [VERIFIED: REQUIREMENTS.md R24, 04-CONTEXT.md] |
| Raw provider/internal exception leakage  | Gateway-owned error taxonomy           | Existing baseline, hardened in Phase 4 | Client sees consistent shape and safe provider diagnostics. [VERIFIED: `ingress/errors.py`]    |
| Manual Claude Code guesswork             | Minimal setup + smoke path             | Phase 4 requirement                    | R25 becomes verifiable by local operator steps. [VERIFIED: REQUIREMENTS.md R25, 04-CONTEXT.md] |

## Assumptions Log

| #   | Claim                                                                           | Section                   | Risk if Wrong                                                        |
| --- | ------------------------------------------------------------------------------- | ------------------------- | -------------------------------------------------------------------- |
| A1  | Four TDD waves are the best planning decomposition.                             | Summary                   | Planner may choose different wave boundaries.                        |
| A2  | Central seam hardening is safer than broad per-call-site edits.                 | Don't Hand-Roll           | Could miss a path if a call site bypasses central helpers.           |
| A3  | Header subset should be passed via adapter metadata if a header seam is needed. | Architecture Patterns     | Adapter APIs may need a dedicated `forwarded_headers` field instead. |
| A4  | Dry-run should avoid constructing real SDK clients.                             | Pitfalls                  | Conservative if constructors are side-effect-free.                   |
| A5  | Claude Code custom endpoint syntax needs human/doc verification.                | Pitfalls / Planning Resolutions | Smoke guide finalization is blocked on a human/doc checkpoint rather than unresolved research.                      |

## Planning Resolutions

All research questions are resolved for execution planning. Items below are implementation constraints or checkpoint inputs, not unresolved research blockers.

1. **Exact Claude Code local endpoint configuration — resolved as a blocking execution-time human/doc verification checkpoint**
   - What we know: Installed Claude Code 2.1.161 supports `--settings`, `--model`, `--print`, `--debug-file`, and `--betas`. [VERIFIED: `claude --help`]
   - Research limitation: Official docs for custom Anthropic-compatible base URL configuration were inaccessible during research. [VERIFIED: WebFetch/Bash HTTP 403]
   - Planning resolution: Phase 4 Plan 04 keeps R25 in scope by drafting the complete smoke path and requiring a blocking `checkpoint:human-verify` before finalizing the exact Claude Code endpoint setting/env var/CLI syntax. The executor must not invent syntax; the human supplies approval or corrected source-backed syntax during execution. [RESOLVED]

2. **Provider `base_url` runtime semantics — resolved for planning**
   - What we know: Example config declares provider base URLs, current settings model stores provider config as `dict[str, Any]`, and adapter snippets read during research did not show base URL passed into SDK/LiteLLM calls. [VERIFIED: `gateway.example.yaml`, `settings.py`, `adapters/anthropic.py`, `adapters/openai_compatible.py`]
   - Planning resolution: Plans must make base URL semantics explicit in config validation and adapter/provider factory use where the existing seams support it, while preserving static config ownership and rejecting request-time target overrides. [RESOLVED]

3. **Budget-control minimum bar for R19 — resolved for planning**
   - What we know: Phase 4 context says budget control may stay focused on observability/metadata and normalized reporting unless a tiny guard is necessary. [VERIFIED: 04-CONTEXT.md]
   - Planning resolution: Phase 4 must not build a policy engine; it preserves and regression-tests usage/cost metadata and only adds a small explicit validation/reporting check if the executor finds an existing hook directly in the touched code path. [RESOLVED]

## Environment Availability

| Dependency            | Required By               | Available                               | Version                          | Fallback                                                                                 |
| --------------------- | ------------------------- | --------------------------------------- | -------------------------------- | ---------------------------------------------------------------------------------------- |
| Python                | Runtime/tests             | ✓                                       | 3.14.5                           | Use `uv run`. [VERIFIED: Bash]                                                           |
| uv                    | Env/test/service commands | ✓                                       | 0.11.16                          | Bare Python less reproducible. [VERIFIED: Bash]                                          |
| FastAPI/Pydantic deps | Gateway runtime           | ✓ via `uv run`                          | FastAPI 0.136.3, Pydantic 2.13.4 | None. [VERIFIED: `uv run`]                                                               |
| pytest                | Tests                     | ✓ global; missing in fresh `uv run` env | 9.0.3 global                     | Use global pytest or install dev extra in uv env. [VERIFIED: Bash]                       |
| uvicorn               | Local smoke startup       | ✓ via `uv run`                          | 0.48.0                           | FastAPI TestClient for automated tests. [VERIFIED: `uv run`]                             |
| Claude Code CLI       | R25 smoke docs            | ✓                                       | 2.1.161                          | Curl-only gateway smoke until endpoint config verified. [VERIFIED: Bash]                 |
| curl                  | Smoke docs                | ✓                                       | 8.20.0                           | Python/httpx smoke script. [VERIFIED: Bash]                                              |
| jq                    | Smoke docs                | ✓                                       | 1.8.1                            | Python JSON assertions. [VERIFIED: Bash]                                                 |
| ctx7                  | Official docs lookup      | ✗                                       | —                                | Official docs fetch attempted; many docs blocked by HTTP 403. [VERIFIED: Bash/WebFetch]  |
| slopcheck             | Package legitimacy        | Partial                                 | 0.6.1 installed                  | Registry unreachable due SOCKS dependency; no new packages recommended. [VERIFIED: Bash] |

**Missing dependencies with no fallback:** None blocking research output. [VERIFIED: environment probes]
**Missing dependencies with fallback:** ctx7 unavailable; official docs fetch and CLI help were used where possible. [VERIFIED: Bash]

## Validation Architecture

### Test Framework

| Property           | Value                                                                                                                                                     |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Framework          | pytest 9.0.3 global; project dev dependency is `pytest` unpinned and was not present in fresh `uv run` env after sync. [VERIFIED: Bash, `pyproject.toml`] |
| Config file        | `pyproject.toml` `[tool.pytest.ini_options]` with `pythonpath = ["src"]`. [VERIFIED: Read]                                                                |
| Quick run command  | `uv run --extra dev pytest tests/test_auth_and_errors.py tests/test_logging_redaction.py tests/test_config_settings.py -q` [ASSUMED command adjustment]   |
| Full suite command | `uv run --extra dev pytest -q` [ASSUMED command adjustment]                                                                                               |

### Phase Requirements → Test Map

| Req ID | Behavior                                                                                          | Test Type        | Automated Command                                                                                           | File Exists?             |
| ------ | ------------------------------------------------------------------------------------------------- | ---------------- | ----------------------------------------------------------------------------------------------------------- | ------------------------ |
| R4     | Consistent errors for auth/schema/route/provider/capability/internal paths                        | unit/integration | `uv run --extra dev pytest tests/test_auth_and_errors.py -q`                                                | ✅                       |
| R16    | Only allowlisted headers/auth values reach adapter/provider boundary                              | unit/integration | `uv run --extra dev pytest tests/test_auth_and_errors.py tests/test_adapter_registry.py -q`                 | ✅ extend                |
| R17    | Redact secrets in logs/errors/nested provider context/URL query params                            | unit             | `uv run --extra dev pytest tests/test_logging_redaction.py -q`                                              | ✅ extend                |
| R18    | Reject request-time provider/base_url/model override and invalid static route/provider config     | unit/integration | `uv run --extra dev pytest tests/test_config_settings.py tests/test_adapter_registry.py -q`                 | ✅ extend                |
| R19    | Budget/usage minimum reports/guard remains consistent                                             | unit             | `uv run --extra dev pytest tests/test_usage_aggregation.py -q`                                              | ✅ extend if guard added |
| R20    | Executor/advisor usage aggregation not regressed                                                  | unit/integration | `uv run --extra dev pytest tests/test_usage_aggregation.py tests/test_advisor_orchestration.py -q`          | ✅                       |
| R21    | Structured request/provider/advisor/error observability is emitted and redacted                   | unit/integration | `uv run --extra dev pytest tests/test_phase01_observability_contract.py tests/test_logging_redaction.py -q` | ✅ extend                |
| R22    | Non-streaming and streaming golden paths still pass                                               | contract         | `uv run --extra dev pytest tests/test_messages_contract.py tests/test_streaming_contract.py -q`             | ✅                       |
| R24    | Dry-run config validator returns success/failure with actionable diagnostics and no network calls | unit/CLI         | `uv run --extra dev pytest tests/test_config_dry_run.py -q`                                                 | ❌ Wave 0                |
| R25    | Claude Code smoke guide commands and safe failure path documented                                 | docs/smoke       | Manual: follow `docs/claude-code-smoke.md`                                                                  | ❌ Wave 0                |

### Sampling Rate

- **Per task commit:** touched test file plus one adjacent boundary test. [ASSUMED]
- **Per wave merge:** `uv run --extra dev pytest tests/test_auth_and_errors.py tests/test_logging_redaction.py tests/test_config_settings.py tests/test_adapter_registry.py tests/test_phase01_observability_contract.py tests/test_usage_aggregation.py -q` [ASSUMED]
- **Phase gate:** `uv run --extra dev pytest -q` plus manual Claude Code smoke checklist after endpoint config is verified. [ASSUMED]

### Wave 0 Gaps

- [ ] `tests/test_config_dry_run.py` — covers R24 dry-run success/failure and no-network behavior.
- [ ] Extend `tests/test_auth_and_errors.py` — covers R16 forwarded header allowlist and R4 taxonomy paths.
- [ ] Extend `tests/test_logging_redaction.py` — covers R17 URL query/nested provider fragments.
- [ ] Extend `tests/test_config_settings.py` — covers R18 static provider/model/base_url invariants.
- [ ] `docs/claude-code-smoke.md` — covers R25 setup, non-stream, streaming/advisor, safe failure path.

## Security Domain

### Applicable ASVS Categories

| ASVS Category                 | Applies                         | Standard Control                                                                                                                                                                         |
| ----------------------------- | ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| V2 Authentication             | Yes, local optional bearer auth | Keep gateway token comparison at ingress and redact authorization everywhere else. [VERIFIED: `ingress/messages.py`, `observability/logging.py`]                                         |
| V3 Session Management         | Limited                         | Preserve Phase 3 process-local ledger safe-state; do not forward session/identity headers outside the gateway. [VERIFIED: 04-CONTEXT.md canonical refs]                                  |
| V4 Access Control             | Yes                             | Static config routes/providers and adapter registry gates control provider exposure. [VERIFIED: `settings.py`, `adapters/registry.py`]                                                   |
| V5 Input Validation           | Yes                             | Pydantic request/settings validation plus semantic dry-run validator for cross-field route/provider invariants. [VERIFIED: `settings.py`, `ingress/messages.py`; ASSUMED dry-run design] |
| V6 Cryptography               | No new crypto                   | Do not hand-roll crypto; rely on bearer token comparison only and do not store raw secrets. [VERIFIED: `ingress/messages.py`, 04-CONTEXT.md]                                             |
| V7 Error Handling and Logging | Yes                             | Gateway-owned error envelope and centralized redaction/logging. [VERIFIED: `ingress/errors.py`, `observability/logging.py`]                                                              |
| V9 Communications             | Limited                         | Provider URLs are statically configured and should be validated as HTTPS unless explicitly local/test. [ASSUMED security recommendation]                                                 |

### Known Threat Patterns for Python/FastAPI Local Gateway

| Pattern                                                                 | STRIDE                         | Standard Mitigation                                                                                                                  |
| ----------------------------------------------------------------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------ |
| Credential/header leakage to upstream provider                          | Information Disclosure         | Minimum-forwarded header allowlist and tests proving unallowlisted headers are dropped. [VERIFIED: 04-CONTEXT.md]                    |
| Secret leakage in logs/error payloads                                   | Information Disclosure         | Recursive redaction for keys, values, nested structures, and URL query params. [VERIFIED: 04-CONTEXT.md, `observability/logging.py`] |
| Arbitrary upstream traversal via client `base_url` or model passthrough | Tampering / SSRF-like          | Reject request-time provider target fields; resolve only opaque aliases from static config. [VERIFIED: 04-CONTEXT.md, `settings.py`] |
| Disabled provider reachable through registry/factory                    | Elevation of Privilege         | Fail-closed adapter registry and dry-run route/provider checks. [VERIFIED: `adapters/registry.py`]                                   |
| Inconsistent error codes obscure incident diagnosis                     | Repudiation / Operational risk | Error taxonomy table and regression tests for each main failure path. [VERIFIED: `ingress/errors.py`; ASSUMED]                       |
| Dry-run leaks credentials in diagnostics                                | Information Disclosure         | Redact dry-run errors before printing and avoid requiring actual API keys. [ASSUMED]                                                 |

## Sources

### Primary (HIGH confidence)

- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.planning/phases/04-hardening-claude-code-acceptance/04-CONTEXT.md` — locked Phase 4 decisions and canonical refs. [VERIFIED: Read]
- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.planning/REQUIREMENTS.md` — R4/R16/R17/R18/R19/R20/R21/R22/R24/R25. [VERIFIED: Read]
- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.planning/STATE.md` — project state and risks. [VERIFIED: Read]
- Existing code: `config/settings.py`, `ingress/messages.py`, `ingress/errors.py`, `observability/logging.py`, `adapters/base.py`, `adapters/registry.py`, `adapters/anthropic.py`, `adapters/openai_compatible.py`, `services/messages.py`, `services/streaming.py`. [VERIFIED: Read]
- `pyproject.toml`, `config/gateway.example.yaml`, `claude --help`, `claude --version`, selected tests. [VERIFIED: Read/Bash]

### Secondary (MEDIUM confidence)

- PyPI JSON for existing packages — latest versions/source metadata. [VERIFIED: Bash]

### Tertiary (LOW confidence)

- Claude Code exact custom endpoint configuration: official docs were inaccessible via WebFetch/Bash HTTP 403 and WebSearch returned no usable source. [VERIFIED: WebFetch/Bash/WebSearch failure]
- FastAPI/Pydantic official docs: Context7 CLI unavailable and official docs fetch returned HTTP 403, so framework usage relies on existing project code. [VERIFIED: Bash/WebFetch]

## Metadata

**Confidence breakdown:**

- Standard stack: HIGH for existing project stack/local versions; LOW for external official docs currency due Context7/docs failure. [VERIFIED: `pyproject.toml`, `uv run`, docs failures]
- Architecture: HIGH because Phase 4 decisions and existing seams are explicit. [VERIFIED: 04-CONTEXT.md, code]
- Pitfalls: MEDIUM because most are visible in current code, while exact Claude Code endpoint syntax is resolved as an execution-time human/doc checkpoint. [VERIFIED: code, CLI help, docs failure]

**Research date:** 2026-06-03
**Valid until:** 2026-06-10 for Claude Code CLI/provider SDK details; 2026-07-03 for internal hardening architecture decisions.
