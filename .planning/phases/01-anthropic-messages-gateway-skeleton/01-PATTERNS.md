# Phase 01: Anthropic Messages Gateway Skeleton - Pattern Map

**Mapped:** 2026-06-01
**Files analyzed:** 18
**Analogs found:** 18 / 18

## File Classification

| New/Modified File                                   | Role               | Data Flow                 | Closest Analog                                                         | Match Quality  |
| --------------------------------------------------- | ------------------ | ------------------------- | ---------------------------------------------------------------------- | -------------- |
| `pyproject.toml`                                    | config             | request-response          | `.planning/config.json`                                                | partial-match  |
| `src/llm_gateway_advisor/__init__.py`               | config             | request-response          | `.planning/config.json`                                                | partial-match  |
| `src/llm_gateway_advisor/app.py`                    | route/config       | request-response          | `01-RESEARCH.md` Pattern 1                                             | research-match |
| `src/llm_gateway_advisor/ingress/messages.py`       | controller/route   | request-response          | `.planning/phases/phase-0/docs/api-contract-draft.md`                  | role-match     |
| `src/llm_gateway_advisor/ingress/errors.py`         | utility/middleware | request-response          | `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md`    | role-match     |
| `src/llm_gateway_advisor/config/settings.py`        | config             | request-response          | `.planning/phases/phase-0/docs/config-shape-draft.md`                  | exact-contract |
| `src/llm_gateway_advisor/adapters/base.py`          | service/model      | request-response          | `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md`    | exact-contract |
| `src/llm_gateway_advisor/adapters/fake.py`          | service            | file-I/O/request-response | `.planning/phases/phase-0/fixtures/non-stream-basic.yaml`              | role-match     |
| `src/llm_gateway_advisor/services/messages.py`      | service            | request-response          | `01-RESEARCH.md` architecture flow                                     | research-match |
| `src/llm_gateway_advisor/observability/logging.py`  | utility/config     | event-driven              | `01-RESEARCH.md` Pattern 4                                             | research-match |
| `config/gateway.example.yaml`                       | config             | request-response          | `.planning/phases/phase-0/docs/config-shape-draft.md`                  | exact-contract |
| `tests/fixtures/non-stream-basic.yaml`              | test               | file-I/O                  | `.planning/phases/phase-0/fixtures/non-stream-basic.yaml`              | exact          |
| `tests/fixtures/provider-error-normalized.yaml`     | test               | file-I/O                  | `.planning/phases/phase-0/fixtures/provider-error-normalized.yaml`     | exact          |
| `tests/fixtures/unknown-stop-reason-preserved.yaml` | test               | file-I/O                  | `.planning/phases/phase-0/fixtures/unknown-stop-reason-preserved.yaml` | exact          |
| `tests/conftest.py`                                 | test/config        | request-response          | `01-RESEARCH.md` Pattern 1                                             | research-match |
| `tests/test_messages_non_stream.py`                 | test               | request-response          | `.planning/phases/phase-0/fixtures/non-stream-basic.yaml`              | role-match     |
| `tests/test_error_mapping.py`                       | test               | request-response          | `.planning/phases/phase-0/fixtures/provider-error-normalized.yaml`     | role-match     |
| `tests/test_fake_provider.py`                       | test               | file-I/O/request-response | `.planning/phases/phase-0/scripts/verify_phase0_fixtures.py`           | role-match     |

## Pattern Assignments

### `pyproject.toml` (config, request-response)

**Analog:** `.planning/config.json`

**Project stack signal** (lines 21-29):

```json
"tech_stack_locked": false,
"tech_stack_candidates": [
  "Python",
  "FastAPI",
  "LiteLLM"
],
"provider_adapter_boundary_required": true,
"canonical_transcript_required": true
```

**Apply:** create the minimal Python packaging/tooling surface for FastAPI + Pydantic + pytest. Do not add LiteLLM in Phase 1 unless a later task explicitly introduces real provider substrate.

---

### `src/llm_gateway_advisor/app.py` (route/config, request-response)

**Analog:** `01-RESEARCH.md` Pattern 1

**App factory pattern** (lines 201-216):

```python
def create_app(settings: Settings, adapters: AdapterRegistry) -> FastAPI:
    app = FastAPI()
    app.state.settings = settings
    app.state.adapters = adapters
    app.include_router(messages_router)
    return app
```

**Apply:** expose a `create_app(...)` factory that injects settings and fake/registry dependencies for tests. Avoid global provider construction.

---

### `src/llm_gateway_advisor/ingress/messages.py` (controller/route, request-response)

**Analog:** `.planning/phases/phase-0/docs/api-contract-draft.md`

**Endpoint pattern** (lines 21-28):

```markdown
- Method/path: `POST /v1/messages`
- Request content type: JSON request body.
- Response modes:
  - Non-streaming when `stream` is absent or false according to the final validated compatibility rules.
  - Streaming when `stream` is true according to the final validated compatibility rules.
- Scope: v1 Anthropic Messages-compatible ingress for Claude Code first.
```

**Request model pattern** (lines 30-45):

```yaml
model: provider-visible model or gateway route alias
messages:
  - role: user|assistant|tool|system-equivalent-provisional
    content:
      - type: text|tool_use|tool_result|provider-specific-provisional
        text: optional text payload
        id: optional provider/content block id
        tool_use_id: required when linking tool result to tool use
max_tokens: provisional required/optional pending official validation
stream: false
```

**Response pattern** (lines 54-72):

```yaml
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

**Validation/normalization rules** (lines 74-79):

```markdown
1. Preserve content block order exactly as received or constructed.
2. Preserve IDs and `tool_use_id` relationships when present.
3. Preserve `stop_reason` and usage metadata even when the normalized value is unknown.
4. Do not expose unredacted provider secrets or unallowlisted provider parameters in response metadata.
```

**Apply:** route handler validates request, rejects or maps `stream=true` via the shared error path, calls service layer, and formats the non-streaming response. No provider SDK imports in this file.

---

### `src/llm_gateway_advisor/ingress/errors.py` (utility/middleware, request-response)

**Analog:** `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md`

**Adapter error shape** (lines 79-86):

```markdown
- `kind`: gateway-owned error category.
- `status_code`: HTTP-facing status candidate.
- `retryable`: boolean or unknown.
- `message`: sanitized client-safe message.
- `provider_code`: redacted raw provider code when safe.
- `raw_error_ref`: internal redacted diagnostic reference.
```

**Error normalization responsibility** (lines 106-108):

```markdown
`normalize_error()` converts provider-specific exceptions and error payloads into `AdapterError` without leaking secrets, raw headers, or unallowlisted provider details.
```

**Apply:** define `GatewayError`, API error response models, and FastAPI exception handlers. Ensure validation, auth, unsupported streaming, route lookup, adapter errors, and internal errors serialize through this module.

---

### `src/llm_gateway_advisor/config/settings.py` (config, request-response)

**Analog:** `.planning/phases/phase-0/docs/config-shape-draft.md`

**Top-level config pattern** (lines 19-57):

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
fixtures:
  enabled: false
  fixture_id: null
  allow_fixture_metadata: false
observability:
  redact_secrets: true
  include_raw_provider_usage: true
```

**Phase 1 required fields** (lines 63-76):

```markdown
| ingress | `path` | Keeps R1 anchored to `POST /v1/messages`. |
| ingress | `auth_header_allowlist` | Establishes the header boundary needed before provider calls. |
| provider | `default_route` | Determines which provider route executor calls use. |
| provider | `routes.*.adapter` | Ensures provider calls stay behind the adapter seam. |
| provider | `routes.*.model` | Provides explicit model routing without arbitrary passthrough. |
| provider | `routes.*.base_url` | Enables controlled provider target selection. |
| fixtures | `enabled` | Separates golden tests from production behavior. |
| observability | `redact_secrets` | Keeps secret handling visible even before hardening implementation. |
```

**Config validation expectations** (lines 129-135):

```markdown
- Reject missing required Phase 1 fields with actionable errors.
- Reject arbitrary provider base URLs not present in config.
- Reject unallowlisted header passthrough.
- Reject fixture-only metadata when `fixtures.enabled` is false.
- Preserve raw provider usage only after redaction and trust-boundary checks.
```

**Apply:** implement typed settings with pydantic/pydantic-settings if dependencies are approved. Add optional `gateway_token`; if absent, auth is disabled for local development.

---

### `src/llm_gateway_advisor/adapters/base.py` (service/model, request-response)

**Analog:** `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md`

**Boundary rule** (lines 12-15):

```markdown
Ingress and orchestration may know only normalized request, response, event, capability, usage, and error types. Provider-specific request parameters, SDK clients, auth headers, base URL handling, pagination, retry quirks, and raw streaming chunk formats stay below the adapter boundary.
```

**Interface shape** (lines 18-25):

```python
class ProviderAdapter:
    def capabilities(self) -> AdapterCapabilities: ...
    def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse: ...
    def stream(self, request: AdapterMessageRequest) -> Iterable[AdapterStreamEvent]: ...
    def extract_usage(self, raw: object) -> AdapterUsage: ...
    def normalize_error(self, error: Exception | object) -> AdapterError: ...
```

**Request/response data shapes** (lines 31-48):

```markdown
### AdapterMessageRequest

- `request_id`: gateway correlation id.
- `model`: configured provider model or route alias resolved before adapter call.
- `messages`: canonical transcript-derived message list.
- `tools`: behavior-equivalent advisor tool definitions when enabled.
- `stream`: boolean request mode.
- `metadata`: gateway-owned metadata allowed by config.
- `raw_compat`: optional provisional compatibility fields explicitly allowed by config.

### AdapterMessageResponse

- `message_id`: provider id or gateway id.
- `role`: normalized assistant role.
- `content_blocks`: ordered normalized content blocks.
- `stop_reason`: normalized value plus raw provider stop reason.
- `usage`: `AdapterUsage`.
- `raw_response_ref`: opaque reference or redacted raw metadata for debugging.
```

**Apply:** convert this pseudocode to Python Protocol/dataclasses/Pydantic models. Keep `stream()` present as a protocol seam but not implemented by fake runtime path in Phase 1.

---

### `src/llm_gateway_advisor/adapters/fake.py` (service, file-I/O/request-response)

**Analog:** `.planning/phases/phase-0/fixtures/non-stream-basic.yaml` and `provider-error-normalized.yaml`

**Happy fixture pattern** (`non-stream-basic.yaml` lines 0-37):

```yaml
fixture_id: non_stream_text_minimal
stream: false
input:
  method: POST
  path: /v1/messages
  body:
    model: executor-default
    stream: false
    max_tokens: 128
    messages:
      - role: user
        content:
          - type: text
            text: Explain the project goal in one sentence.
expected_output:
  status: 200
  body:
    role: assistant
    content:
      - type: text
        text: The gateway coordinates executor and advisor model calls behind an Anthropic-compatible local API.
    stop_reason:
      normalized: end_turn
      raw: end_turn
    usage:
      input_tokens: 12
      output_tokens: 16
```

**Provider error fixture pattern** (`provider-error-normalized.yaml` lines 19-41):

```yaml
provider_behavior:
  adapter: fake-provider
  error:
    provider_status: 503
    provider_code: upstream_overloaded
    provider_message: upstream temporarily unavailable
expected_output:
  status: 503
  body:
    type: error
    error:
      type: provider_unavailable
      message: Provider is temporarily unavailable.
      provider:
        name: fake-provider
        retryable: true
        raw_code: upstream_overloaded
assertions:
  - provider call stays behind adapter boundary
  - normalized error type is provider_unavailable
  - retryable provider metadata is preserved
  - raw provider code is preserved for diagnostics
  - raw provider message is not exposed verbatim
```

**Apply:** fake adapter loads in-repo fixtures or accepts fixture objects, implements `ProviderAdapter.complete()`, returns normalized adapter responses, and raises/normalizes configured fake provider errors without bypassing the adapter protocol.

---

### `src/llm_gateway_advisor/services/messages.py` (service, request-response)

**Analog:** `01-RESEARCH.md` architecture flow

**End-to-end flow pattern** (lines 145-174):

```text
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

**Apply:** route-independent service owns route alias resolution, non-streaming guard, adapter selection, adapter call, and response formatting input. It returns domain/ingress models and throws `GatewayError`-style exceptions.

---

### `src/llm_gateway_advisor/observability/logging.py` (utility/config, event-driven)

**Analog:** `01-RESEARCH.md` Pattern 4

**Structured logging pattern** (lines 251-262):

```python
logger.info("provider.call.end", request_id=request_id, provider_route=route, status="ok")
```

**Pitfall guard** (lines 307-312):

```markdown
**How to avoid:** Log header names/categories, route names, and request IDs; never log raw authorization values.
**Warning signs:** Tests capture log output containing token-like strings.
```

**Apply:** expose logger setup/helpers with stable event names for `request.start`, `request.end`, `provider.call.start`, `provider.call.end`, and `error`. Redact authorization and provider secrets.

---

### `config/gateway.example.yaml` (config, request-response)

**Analog:** `.planning/phases/phase-0/docs/config-shape-draft.md`

**Minimal local config pattern** (lines 100-127):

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

**Apply:** include named model aliases from Phase 1 decisions, for example `glm51-with-gpt55-advisor`, with executor/advisor provider+model pairs. Keep aliases opaque; do not parse `@` or `#`.

---

### `tests/fixtures/*.yaml` (test, file-I/O)

**Analog:** `.planning/phases/phase-0/fixtures/*.yaml`

**Fixture verifier file access pattern** (`verify_phase0_fixtures.py` lines 11-23):

```python
ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = ROOT / "fixtures"
MANIFEST = FIXTURE_DIR / "manifest.yaml"


def fail(message: str) -> None:
    raise SystemExit(message)


def read(path: Path) -> str:
    if not path.exists():
        fail(f"missing file: {path.relative_to(ROOT)}")
    return path.read_text(encoding="utf-8")
```

**Fixture completeness pattern** (`verify_phase0_fixtures.py` lines 119-128):

```python
required_ids = {
    "non_stream_text_minimal",
    "stream_text_minimal",
    "stream_tool_use_with_advisor_hold",
    "provider_error_normalized",
    "unknown_stop_reason_preserved",
}
missing = required_ids - seen
if missing:
    fail(f"manifest missing required fixture ids: {', '.join(sorted(missing))}")
```

**Apply:** copy/adapt only Phase 1 non-streaming fixtures: non-stream success, provider error, unknown stop reason. Leave streaming/advisor-hold fixtures out of Phase 1 runtime tests except as deferred artifacts if needed.

---

### `tests/conftest.py` (test/config, request-response)

**Analog:** `01-RESEARCH.md` Pattern 1

**Dependency injection pattern** (lines 201-216):

```python
def create_app(settings: Settings, adapters: AdapterRegistry) -> FastAPI:
    app = FastAPI()
    app.state.settings = settings
    app.state.adapters = adapters
    app.include_router(messages_router)
    return app
```

**Apply:** pytest fixtures create settings, fake adapter registry, and FastAPI TestClient through `create_app(...)`. Avoid monkeypatching module-level globals.

---

### `tests/test_messages_non_stream.py` (test, request-response)

**Analog:** `.planning/phases/phase-0/fixtures/non-stream-basic.yaml`

**Assertions to implement** (lines 33-37):

```yaml
assertions:
  - request path is POST /v1/messages
  - stream flag is false
  - response preserves one assistant text block
  - stop_reason is present
  - usage metadata is present and non-null
```

**Apply:** test `POST /v1/messages` with `stream=false` or absent, assert HTTP 200 and response body preserves role/content/stop_reason/usage from fake adapter fixture.

---

### `tests/test_error_mapping.py` (test, request-response)

**Analog:** `.planning/phases/phase-0/fixtures/provider-error-normalized.yaml`

**Assertions to implement** (lines 36-41):

```yaml
assertions:
  - provider call stays behind adapter boundary
  - normalized error type is provider_unavailable
  - retryable provider metadata is preserved
  - raw provider code is preserved for diagnostics
  - raw provider message is not exposed verbatim
```

**Apply:** test provider error, missing/invalid auth when gateway token configured, unsupported `stream=true`, and validation errors all serialize through one normalized envelope.

---

### `tests/test_fake_provider.py` (test, file-I/O/request-response)

**Analog:** `.planning/phases/phase-0/scripts/verify_phase0_fixtures.py`

**Static fixture parsing pattern** (lines 27-49):

```python
def manifest_blocks(text: str) -> list[str]:
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.startswith("  - fixture_id:"):
            if current:
                blocks.append("\n".join(current))
            current = [line]
        elif current:
            current.append(line)
    if current:
        blocks.append("\n".join(current))
    return blocks


def scalar(block: str, key: str) -> str | None:
    prefix = f"    {key}: "
    first_prefix = f"  - {key}: "
    for line in block.splitlines():
        if line.startswith(prefix):
            return line[len(prefix) :].strip()
        if line.startswith(first_prefix):
            return line[len(first_prefix) :].strip()
    return None
```

**Apply:** prefer using a YAML parser in runtime tests if dependency exists, but preserve the same invariant checks: fixture exists, `fixture_id` matches, required fields are present, and fake provider behavior maps to adapter responses/errors.

## Shared Patterns

### Authentication

**Source:** `01-CONTEXT.md`

**Apply to:** `ingress/messages.py`, `config/settings.py`, `tests/test_error_mapping.py`

**Decision excerpt** (lines 55-59):

```markdown
- **D-14:** Phase 1 auth should be local-development friendly: if no gateway token is configured, local requests may proceed without authentication.
- **D-15:** If a gateway token is configured, Phase 1 must require `Authorization: Bearer ...` and reject missing or invalid tokens consistently.
- **D-16:** Phase 1 should establish the auth hook and error behavior now, while leaving broader header allowlist and hardening work to later phases.
```

### Model Alias and Provider Routing

**Source:** `01-CONTEXT.md`

**Apply to:** `config/settings.py`, `services/messages.py`, `config/gateway.example.yaml`, route tests

**Decision excerpt** (lines 26-33):

```markdown
- **D-05:** Routing authority belongs to **gateway config**, not the coding agent.
- **D-06:** The coding agent is only allowed to pass a value through the Anthropic Messages `model` field; it does not directly choose provider internals.
- **D-07:** Phase 1 supports multiple named provider routes in config, including active configurations where executor and advisor use different provider/model pairs.
- **D-08:** The client-visible `model` value should be treated as an **opaque gateway alias** that resolves server-side to configured executor/advisor routes.
- **D-09:** Do **not** use client-visible composite model IDs such as `exec@glm-5.1#advisor@gpt-5.5` in Phase 1.
- **D-12:** Preferred Phase 1 gateway alias charset: lowercase letters, digits, `.`, `_`, and `-`.
```

### Adapter Boundary

**Source:** `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md`

**Apply to:** `ingress/messages.py`, `services/messages.py`, `adapters/base.py`, `adapters/fake.py`, all provider-related tests

**Boundary excerpt** (lines 12-24):

```python
class ProviderAdapter:
    def capabilities(self) -> AdapterCapabilities: ...
    def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse: ...
    def stream(self, request: AdapterMessageRequest) -> Iterable[AdapterStreamEvent]: ...
    def extract_usage(self, raw: object) -> AdapterUsage: ...
    def normalize_error(self, error: Exception | object) -> AdapterError: ...
```

### Error Handling

**Source:** `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md` and `.planning/phases/phase-0/fixtures/provider-error-normalized.yaml`

**Apply to:** `ingress/errors.py`, `ingress/messages.py`, `services/messages.py`, `adapters/fake.py`, `tests/test_error_mapping.py`

**Error shape excerpt** (`provider-adapter-interface-draft.md` lines 79-86):

```markdown
- `kind`: gateway-owned error category.
- `status_code`: HTTP-facing status candidate.
- `retryable`: boolean or unknown.
- `message`: sanitized client-safe message.
- `provider_code`: redacted raw provider code when safe.
- `raw_error_ref`: internal redacted diagnostic reference.
```

### Fixture-First Tests

**Source:** `.planning/phases/phase-0/fixtures/non-stream-basic.yaml`

**Apply to:** fake adapter and all tests

**Fixture excerpt** (lines 0-19):

```yaml
fixture_id: non_stream_text_minimal
scenario: Minimal non-streaming Anthropic-compatible message request and normalized response
stream: false
covered_requirements:
  - R1
  - R10
  - R22
input:
  method: POST
  path: /v1/messages
  body:
    model: executor-default
    stream: false
    max_tokens: 128
    messages:
      - role: user
        content:
          - type: text
            text: Explain the project goal in one sentence.
```

### Structured Logging and Secret Redaction

**Source:** `01-RESEARCH.md`

**Apply to:** `observability/logging.py`, ingress and service layers

**Logging excerpt** (lines 253-262):

```python
logger.info("provider.call.end", request_id=request_id, provider_route=route, status="ok")
```

**Redaction excerpt** (lines 307-312):

```markdown
Log header names/categories, route names, and request IDs; never log raw authorization values.
```

## No Analog Found

The repository is implementation-light; no existing runtime FastAPI source files, Python package config, or pytest tests were found. Planning artifacts and fixture verifier scripts provide the strongest analogs.

| File                                                   | Role                       | Data Flow                 | Reason                                                                                                                               |
| ------------------------------------------------------ | -------------------------- | ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Runtime FastAPI files under `src/llm_gateway_advisor/` | route/service/config/model | request-response          | No existing runtime source tree exists; use Phase 0 contracts and research patterns.                                                 |
| `pyproject.toml`                                       | config                     | batch/request-response    | No existing Python packaging file exists; use standard minimal Python project conventions plus `.planning/config.json` stack signal. |
| `tests/conftest.py` and pytest files                   | test                       | request-response/file-I/O | No existing pytest suite exists; use app-factory research pattern and Phase 0 fixture verifier invariants.                           |

## Metadata

**Analog search scope:** `/home/seven/data/coding/projects/seven/llm-gateway-advisor` excluding `.git` and `.claude/worktrees` for source/config scans; Phase 0 docs and fixtures included.
**Files scanned:** repository file listing plus 8 primary analog artifacts.
**Pattern extraction date:** 2026-06-01
