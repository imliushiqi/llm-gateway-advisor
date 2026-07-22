# Phase 3: Multi-turn Ledger + Provider Adapters - Research

**Researched:** 2026-06-02
**Domain:** Python/FastAPI Anthropic-compatible gateway, canonical transcript, process-local ledger, provider adapters, usage aggregation
**Confidence:** MEDIUM

## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Canonical Transcript Model

- **D-01:** Phase 3 should introduce canonical transcript as a first-class internal runtime/domain model, not reconstruct transcript semantics ad hoc from request messages and stream events.
- **D-02:** The canonical transcript model should cover all message paths consistently: non-streaming executor calls, streaming executor calls, advisor subcalls, and injected advisor `tool_result` history.
- **D-03:** Transcript conversion must preserve upstream/client IDs, `tool_use_id`, content block order, block type, `stop_reason`, usage metadata, and relevant provider metadata when available.
- **D-04:** If a required correlation ID is missing, the gateway may create a gateway-local correlation ID, but it must mark that ID as gateway-generated rather than pretending it came from the client or provider.
- **D-05:** Invalid multi-turn advisor history should fail hard with a consistent API error. Examples include `tool_result` without a corresponding `tool_use`, duplicate `tool_use_id`, or semantically invalid content block order.
- **D-06:** The planner should keep the transcript model minimal and testable; do not introduce durable transcript storage or complex query/audit behavior in Phase 3.

#### Session Ledger Strategy

- **D-07:** Phase 3 should implement a process-local, gateway-owned session ledger. This satisfies R12 by defining process behavior and boundaries without adding durable storage.
- **D-08:** Session/thread association must use an explicit key, such as a gateway thread/session ID or a config-defined header. Do not infer sessions heuristically from `model`, request metadata, or other ambiguous fields.
- **D-09:** If a request has no explicit session key, the gateway should degrade to a stateless single-request path: validate only the current `messages`, do not read or write cross-turn ledger state, and mark observability/ledger metadata as a stateless path.
- **D-10:** The process-local ledger should store only minimum safe state: canonical transcript, advisor correlation data, usage aggregates, provider/model/role metadata, and other fields necessary for correctness. It must not store raw secrets, raw headers, or unnecessary raw provider payloads.
- **D-11:** Durable storage, restart recovery, multi-process synchronization, and long-lived audit ledger behavior are deferred beyond Phase 3.

#### Adapter Enablement Boundary

- **D-12:** Adapter availability should be controlled by both config and an adapter registry gate. Config owns route activation; the registry controls which adapter types can be constructed and exposed.
- **D-13:** This preserves the earlier config-owned routing decision: client-visible `model` remains an opaque gateway alias resolved server-side, not a provider-selection escape hatch.
- **D-14:** A secondary adapter path must meet the full R14 capability bar before it can be enabled for Phase 3: non-streaming messages, streaming messages, capability metadata, usage extraction, and error normalization.
- **D-15:** If a provider path cannot support a requested capability, it must advertise that via capability metadata and reject unsupported paths explicitly rather than silently falling back.
- **D-16:** The Anthropic adapter is the primary real adapter path for Phase 3.
- **D-17:** The exact secondary adapter implementation should be selected during research/planning after current documentation is verified. Acceptable candidates are OpenAI-compatible or LiteLLM-backed, but neither is locked by this discussion.
- **D-18:** Any LiteLLM or OpenAI-compatible decision must account for the existing documentation verification gap before being treated as a final implementation fact.

#### Usage and Cost Aggregation

- **D-19:** Phase 3 should aggregate executor and advisor usage together, not only return the executor usage.
- **D-20:** Aggregation should include token counts, raw provider usage where available, cost metadata where available, provider/model identity, and role dimension (`executor` vs `advisor`).
- **D-21:** Aggregated usage/cost should be written into the canonical transcript/session ledger and exposed as a response or stream-final usage summary. The ledger should retain role-level detail even if the client-visible summary is compact.
- **D-22:** Phase 3 should create a budget-control hook or metadata foundation only. It should not implement full budget enforcement unless the planner finds a tiny non-blocking check necessary; hard usage limit/control behavior belongs primarily to Phase 4.
- **D-23:** If an adapter does not return usage/cost metadata, the gateway should continue the request and mark usage source as missing/unavailable. It must not fabricate precise cost values.

### Claude's Discretion

Planner may choose exact module names, class names, schema definitions, in-memory data structures, test file layout, and error-code names, provided the decisions above remain intact and tests prove the transcript, ledger, adapter gate, and usage aggregation invariants.

### Deferred Ideas (OUT OF SCOPE)

- Durable session transcript storage and restart recovery — future phase/post-v1.
- Multi-process or distributed ledger synchronization — future phase/post-v1.
- Full budget enforcement and hard usage limit controls — primarily Phase 4.
- Complete provider matrix and provider-specific optimization — post-v1 expansion.
- Full raw provider/client payload audit storage — deferred and likely undesirable unless a later security/privacy design explicitly permits it.

## Project Constraints (from CLAUDE.md)

No project-local `CLAUDE.md` exists in the repository root. [VERIFIED: Read]
Global instructions require atomic TDD tasks, verification after each task, retrieval-led reasoning, minimal changes, and decision-grade summaries. [CITED: /home/seven/.claude/CLAUDE.md]
No project `SKILL.md` files were found under `.claude/skills` or `.agents/skills`. [VERIFIED: Bash find]

## Summary

Phase 3 should be planned as a domain-model-first change: introduce a minimal canonical transcript and validator, then wire non-streaming, streaming, advisor subcall, and injected `tool_result` paths through that model. Existing adapter primitives already cover normalized requests, responses, stream events, usage, capabilities, and errors; existing streaming orchestration already centralizes advisor `tool_use` accumulation and result injection. [VERIFIED: Read `adapters/base.py`, `services/streaming.py`, `03-CONTEXT.md`]

Session ledger should be process-local, gateway-owned, app-state-owned, and safe-minimal. The gateway extracts user/session intent from request body metadata when present, generates its own internal session ID, and keeps that ID only in request/session context plus ledger. It must not forward session IDs to provider/advisor/model transcripts or outbound headers. Requests without usable body metadata use a stateless validation-only path. Durable storage, restart recovery, multi-process synchronization, and audit ledger behavior are out of scope. [RESOLVED: user decision 2026-06-02]

Adapter planning should preserve the existing provider boundary. Anthropic is locked as the primary real adapter. The secondary adapter final choice is a LiteLLM-backed OpenAI-compatible path behind a feature flag: gateway behavior remains OpenAI-compatible at the adapter boundary, while implementation uses LiteLLM underneath. All new package names remain `[ASSUMED]` because `slopcheck` could not verify PyPI in this environment. Real adapter implementation must be preceded by official docs/wire-shape verification for Anthropic non-stream, stream, tool_use/tool_result, usage, error mapping and LiteLLM OpenAI-compatible non-stream, stream, usage, error mapping. [RESOLVED: user decision 2026-06-02]

**Primary recommendation:** Plan TDD waves: canonical transcript/validator; LangGraph state/graph orchestration; usage aggregation; process-local ledger; config+registry adapter gate; Anthropic adapter; LiteLLM-backed LiteLLM-backed OpenAI-compatible secondary adapter behind feature flag. [RESOLVED: AI-SPEC + user decision 2026-06-02]

## Phase Requirements

| ID  | Description                                                                                                            | Research Support                                                                                                  |
| --- | ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| R10 | Maintain canonical transcript preserving roles, content order/type, IDs, `tool_use_id`, `stop_reason`, usage metadata. | Add first-class transcript models and conversion before adapter calls. [VERIFIED: REQUIREMENTS.md, 03-CONTEXT.md] |
| R11 | Keep multi-turn advisor history semantically self-consistent.                                                          | Validator rejects missing/duplicate/misordered tool links. [VERIFIED: 03-CONTEXT.md]                              |
| R12 | Define session ledger strategy and in-process boundaries if not persistent.                                            | Implement explicit-keyed in-memory ledger; absent key is stateless. [VERIFIED: 03-CONTEXT.md]                     |
| R14 | Adapter v1 covers non-streaming, streaming, capabilities, usage extraction, error normalization.                       | Existing `ProviderAdapter` protocol already declares these. [VERIFIED: `adapters/base.py`]                        |
| R15 | Support Anthropic plus feature-flagged OpenAI-compatible or LiteLLM-backed adapter.                                    | Anthropic primary locked; secondary path is OpenAI-compatible behavior implemented through LiteLLM behind feature flag. [RESOLVED: user decision 2026-06-02] |
| R19 | Provide minimal usage limit / budget-control loop.                                                                     | Build metadata hook/status only; no full hard enforcement. [VERIFIED: 03-CONTEXT.md]                              |
| R20 | Aggregate executor and advisor usage/cost metadata.                                                                    | Add role-level aggregate records from every provider call/event. [VERIFIED: 03-CONTEXT.md, `AdapterUsage`]        |

## Architectural Responsibility Map

| Capability             | Primary Tier  | Secondary Tier     | Rationale                                                                                 |
| ---------------------- | ------------- | ------------------ | ----------------------------------------------------------------------------------------- |
| Canonical transcript   | API / Backend | —                  | Gateway internal domain state before/after adapters. [VERIFIED: 03-CONTEXT.md]            |
| Multi-turn validation  | API / Backend | —                  | Must fail hard before provider calls. [VERIFIED: 03-CONTEXT.md]                           |
| Session ledger         | API / Backend | In-process storage | Phase 3 locks process-local state. [VERIFIED: 03-CONTEXT.md]                              |
| Usage/cost aggregation | API / Backend | Provider adapters  | Adapters extract; backend aggregates roles. [VERIFIED: `adapters/base.py`]                |
| Provider adapters      | API / Backend | External APIs      | Provider-specific behavior stays behind adapter boundary. [VERIFIED: REQUIREMENTS.md]     |
| Feature gating         | API / Backend | Config             | Config activates routes; registry allows construction/exposure. [VERIFIED: 03-CONTEXT.md] |

## Standard Stack

### Core

| Library               | Version              | Purpose                             | Why Standard                                                                                                                                                                                            |
| --------------------- | -------------------- | ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Python                | >=3.14               | Runtime                             | Project requires Python `>=3.14`. [VERIFIED: pyproject.toml]                                                                                                                                            |
| FastAPI               | 0.136.3 via `uv run` | HTTP ingress/app state              | Existing app uses FastAPI. [VERIFIED: Bash, `app.py`]                                                                                                                                                   |
| Pydantic              | 2.13.4 via `uv run`  | Request/domain validation           | Existing schemas use Pydantic v2. [VERIFIED: Bash, code]                                                                                                                                                |
| pydantic-settings     | 2.14.1 via `uv run`  | Typed config                        | Existing `Settings` uses it. [VERIFIED: Bash, `settings.py`]                                                                                                                                            |
| httpx                 | 0.28.1 via `uv run`  | SDK fallback transport              | Existing dependency; avoid broad hand-rolled provider clients. [VERIFIED: Bash]                                                                                                                         |
| structlog             | 25.5.0 via `uv run`  | Structured logging                  | Existing observability helpers use it. [VERIFIED: Bash, code]                                                                                                                                           |
| `anthropic` [ASSUMED] | 0.105.2 PyPI JSON    | Anthropic adapter SDK               | Official README states `pip install anthropic` and `messages.create`; slopcheck failed. [CITED: https://raw.githubusercontent.com/anthropics/anthropic-sdk-python/main/README.md] [VERIFIED: PyPI JSON] |
| `openai` [ASSUMED]    | 2.40.0 PyPI JSON     | Secondary OpenAI-compatible adapter | Official README documents install, streaming, `base_url`, error classes; slopcheck failed. [CITED: https://raw.githubusercontent.com/openai/openai-python/main/README.md] [VERIFIED: PyPI JSON]         |

### Supporting

| Library             | Version          | Purpose                        | When to Use                                                                                                                                                               |
| ------------------- | ---------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| pytest              | 9.0.3 global CLI | Tests                          | Existing tests use pytest; ensure available in `uv run` env. [VERIFIED: Bash, pyproject.toml]                                                                             |
| uv                  | 0.11.16          | Dependency/test runner         | Use project env; bare `python3` lacked project packages. [VERIFIED: Bash]                                                                                                 |
| `litellm` [ASSUMED] | 1.87.0 PyPI JSON | Optional secondary abstraction | Choose only if broad provider abstraction is prioritized over narrow OpenAI-compatible path. [CITED: https://docs.litellm.ai/docs/completion/input] [VERIFIED: PyPI JSON] |

### Alternatives Considered

| Instead of                    | Could Use              | Tradeoff                                                                                                           |
| ----------------------------- | ---------------------- | ------------------------------------------------------------------------------------------------------------------ |
| OpenAI-compatible SDK adapter | LiteLLM-backed adapter | LiteLLM broadens provider reach but adds abstraction surface and had weaker docs extraction. [CITED: LiteLLM docs] |
| SDKs                          | Direct `httpx`         | Less dependency risk but hand-rolls protocol/error/event mapping. [ASSUMED]                                        |
| Process-local ledger          | Durable DB             | Durability is explicitly deferred. [VERIFIED: 03-CONTEXT.md]                                                       |

**Installation:**

```bash
uv add anthropic litellm
uv add "langgraph>=1.0,<2" "langchain>=1.0,<2" "langchain-core>=1.0,<2"
```

## Package Legitimacy Audit

| Package               | Registry | Age                      | Downloads   | Source Repo                                | slopcheck                                | Disposition                            |
| --------------------- | -------- | ------------------------ | ----------- | ------------------------------------------ | ---------------------------------------- | -------------------------------------- |
| `anthropic` [ASSUMED] | PyPI     | latest upload 2026-05-29 | Not checked | github.com/anthropics/anthropic-sdk-python | ERR registry unreachable / SOCKS support | Flagged — planner must add checkpoint  |
| `openai` [ASSUMED]    | PyPI     | latest upload 2026-06-01 | Not checked | github.com/openai/openai-python            | ERR registry unreachable / SOCKS support | Flagged — planner must add checkpoint  |
| `litellm` [ASSUMED]   | PyPI     | latest upload 2026-06-02 | Not checked | github.com/BerriAI/litellm                 | ERR registry unreachable / SOCKS support | Alternative only; checkpoint if chosen |

**Packages removed due to slopcheck [SLOP] verdict:** none; no verdict produced. [VERIFIED: Bash]
**Packages flagged as suspicious [SUS]:** none by verdict; all are `[ASSUMED]` because slopcheck failed. [VERIFIED: Bash]

## Architecture Patterns

### System Architecture Diagram

```text
Client /v1/messages
  -> ingress schema/auth/error wrapper
  -> explicit session key? yes: in-memory SessionLedger; no: StatelessContext
  -> CanonicalTranscript builder + validator
  -> config route resolution (opaque alias)
  -> adapter registry gate
  -> executor adapter stream/complete
       -> advisor adapter complete when advisor tool_use detected
  -> role-level UsageAggregator
  -> transcript append + ledger update when session key exists
  -> response or stream-final compact usage summary
```

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── transcript/              # canonical model, conversion, validation
├── ledger/                  # process-local session ledger
├── usage/                   # role-level aggregation and budget hook metadata
└── adapters/
    ├── registry.py          # config + registry gate
    ├── anthropic.py         # primary adapter
    └── openai_compatible.py # secondary feature-flagged adapter
```

### Pattern 1: Canonical transcript before adapter request

**What:** Convert request/history/events into a canonical transcript before provider-specific adapter calls. [VERIFIED: 03-CONTEXT.md]
**When to use:** Non-streaming executor, streaming executor, advisor subcalls, injected `tool_result`. [VERIFIED: 03-CONTEXT.md]
**Example:**

```python
# Source: 03-CONTEXT.md decisions and existing AdapterMessageRequest seam.
transcript = CanonicalTranscript.from_messages(request_id, body.messages)
validate_advisor_history(transcript)
adapter_request = transcript.to_adapter_request(route.executor.model, stream=body.stream)
```

### Pattern 2: Explicit session key with stateless fallback

**What:** Use a configured header such as `x-gateway-session-id`; absent key means no ledger read/write. [VERIFIED: 03-CONTEXT.md]
**Example:**

```python
# Source: 03-CONTEXT.md D-08/D-09.
session_key = request.headers.get(settings.ledger.session_header_name)
context = ledger.get_or_create(session_key) if session_key else StatelessLedgerContext()
```

### Pattern 3: Adapter capabilities are request gates

**What:** `capabilities()` must drive explicit rejection for unsupported stream/tool/usage/error behavior. [VERIFIED: `adapters/base.py`, 03-CONTEXT.md]
**Example:**

```python
caps = await adapter.capabilities()
if body.stream and not caps.supports_streaming_messages:
    raise GatewayError(error_type=UNSUPPORTED_FEATURE, message="Adapter does not support streaming.")
```

### Anti-Patterns to Avoid

- Reconstructing transcript semantics ad hoc in services. [VERIFIED: 03-CONTEXT.md]
- Inferring session from model/provider/metadata. [VERIFIED: 03-CONTEXT.md]
- Letting client `model` select provider directly. [VERIFIED: `settings.py`, 03-CONTEXT.md]
- Silent fallback when an adapter lacks capability. [VERIFIED: 03-CONTEXT.md]
- Fabricating cost values when provider metadata is missing. [VERIFIED: 03-CONTEXT.md]

## Don't Hand-Roll

| Problem                       | Don't Build                  | Use Instead                    | Why                                                              |
| ----------------------------- | ---------------------------- | ------------------------------ | ---------------------------------------------------------------- |
| Provider SDK transport/errors | Broad custom HTTP client     | Official SDKs after checkpoint | Reduces protocol/error mapping mistakes. [CITED: SDK READMEs]    |
| Multi-turn validation         | Scattered service checks     | Central transcript validator   | R10/R11 are cross-path invariants. [VERIFIED: REQUIREMENTS.md]   |
| Usage aggregation             | Executor-only response usage | Role-level aggregate           | R20 requires executor+advisor details. [VERIFIED: 03-CONTEXT.md] |
| Ledger persistence            | SQLite/Redis                 | In-memory process-local ledger | Durable storage deferred. [VERIFIED: 03-CONTEXT.md]              |

## Common Pitfalls

### Pitfall 1: Current ingress is text-only

**What goes wrong:** `MessageParam` accepts only `str | list[TextBlock]`, but Phase 3 needs `tool_use`/`tool_result`. [VERIFIED: `ingress/messages.py`]
**How to avoid:** Expand through canonical block types first, then ingress schema.

### Pitfall 2: Tool ID mismatch across turns

**What goes wrong:** `tool_result` attaches to no or wrong `tool_use`. [VERIFIED: 03-CONTEXT.md]
**How to avoid:** Validator indexes assistant `tool_use` and consumes matching user `tool_result` exactly once. [ASSUMED]

### Pitfall 3: Unbounded in-memory ledger

**What goes wrong:** Long-running gateway memory grows. [ASSUMED]
**How to avoid:** Add minimal caps/eviction metadata without durable storage. [ASSUMED]

### Pitfall 4: Streaming usage missed

**What goes wrong:** Usage only read from non-streaming responses. [ASSUMED]
**How to avoid:** Aggregate all `AdapterStreamEvent.usage` values. [VERIFIED: `AdapterStreamEvent.usage`]

### Pitfall 5: Feature flag only in config

**What goes wrong:** Disabled adapters can still be constructed. [VERIFIED: 03-CONTEXT.md]
**How to avoid:** Test settings gate and registry allowlist gate separately.

## Code Examples

### Anthropic SDK basic call

```python
# Source: https://raw.githubusercontent.com/anthropics/anthropic-sdk-python/main/README.md
from anthropic import Anthropic
client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
message = client.messages.create(
    max_tokens=1024,
    messages=[{"role": "user", "content": "Hello, Claude"}],
    model="claude-opus-4-6",
)
```

### OpenAI SDK `base_url` and streaming

```python
# Source: https://raw.githubusercontent.com/openai/openai-python/main/README.md
from openai import OpenAI
client = OpenAI(base_url="http://my.test.server.example.com:8083/v1")
stream = client.responses.create(model="gpt-5.5", input="Write one sentence.", stream=True)
for event in stream:
    print(event)
```

## State of the Art

| Old Approach                 | Current Approach                    | Impact                                                          |
| ---------------------------- | ----------------------------------- | --------------------------------------------------------------- |
| Text-only request schema     | Canonical typed transcript          | Supports R10/R11. [VERIFIED: REQUIREMENTS.md]                   |
| Executor-only usage          | Executor+advisor role aggregate     | Supports R20. [VERIFIED: REQUIREMENTS.md]                       |
| Config-only route resolution | Config + registry gate              | Prevents accidental adapter exposure. [VERIFIED: 03-CONTEXT.md] |
| Fake-only provider path      | Anthropic + gated OpenAI-compatible | Supports R15. [VERIFIED: REQUIREMENTS.md]                       |

## Assumptions Log

| #   | Claim                                                                      | Section      | Risk if Wrong                                          |
| --- | -------------------------------------------------------------------------- | ------------ | ------------------------------------------------------ |
| A1  | Official `anthropic` SDK is usable for Phase 3 adapter.                    | Stack        | Anthropic streaming/tool docs still need verification. |
| A2  | Official `openai` SDK is best secondary path.                              | Stack        | Target OpenAI-compatible provider may differ.          |
| A3  | LiteLLM should be deferred unless broad provider coverage is required now. | Alternatives | Could miss easier multi-provider support.              |
| A4  | Ledger needs bounded eviction.                                             | Pitfalls     | Memory growth if omitted.                              |
| A5  | Streaming usage may arrive late/final.                                     | Pitfalls     | Aggregation tests need provider fixtures.              |

## Open Questions

1. **RESOLVED — Session identity/session id:** Do not use a session header. Extract session/user identifiers from request body metadata when present and have the gateway generate its own internal session ID. That session ID is allowed only in gateway request/session context and the ledger; it must not be forwarded to provider/advisor/model transcript/outbound headers. [RESOLVED: user decision 2026-06-02]
2. **RESOLVED — Anthropic exact streaming/tool-use mapping:** Real Anthropic implementation requires a blocking official docs/wire-shape checkpoint covering non-stream messages, stream events, `tool_use`, `tool_result`, usage, and error mapping. If docs cannot be verified, execution must stop for human decision before adapter implementation. [RESOLVED: checker issue + user decision 2026-06-02]
3. **RESOLVED — Secondary adapter final choice:** Use LiteLLM to implement the OpenAI-compatible adapter path behind a feature flag. Real implementation requires a blocking official docs/wire-shape checkpoint covering LiteLLM OpenAI-compatible non-stream, stream, usage, and error mapping. If docs cannot be verified, execution must stop for human decision. [RESOLVED: user decision 2026-06-02]
4. **RESOLVED — LangGraph framework:** AI-SPEC LangGraph selection remains valid and Phase 3 plans must add LangGraph state, graph/nodes, orchestration integration, and tests. [RESOLVED: user decision 2026-06-02]

## Environment Availability

| Dependency            | Required By   | Available      | Version                           | Fallback                                                             |
| --------------------- | ------------- | -------------- | --------------------------------- | -------------------------------------------------------------------- |
| Python                | Runtime       | ✓              | `python` 3.14.5; `python3` 3.12.9 | Use `uv run`. [VERIFIED: Bash]                                       |
| uv                    | Runner        | ✓              | 0.11.16                           | venv/pip. [VERIFIED: Bash]                                           |
| pytest CLI            | Tests         | ✓ global       | 9.0.3                             | Ensure in uv env. [VERIFIED: Bash]                                   |
| FastAPI/Pydantic/etc. | App           | ✓ via `uv run` | FastAPI 0.136.3, Pydantic 2.13.4  | None. [VERIFIED: Bash]                                               |
| ctx7                  | Docs          | ✗              | —                                 | Official raw docs via Bash; Anthropic docs blocked. [VERIFIED: Bash] |
| slopcheck             | Package audit | Partial        | installed, registry failed        | Human verify packages. [VERIFIED: Bash]                              |

**Missing dependencies with no fallback:** effective slopcheck verification for new packages. [VERIFIED: Bash]
**Missing dependencies with fallback:** ctx7; use official docs fetch, but Anthropic API docs still need later verification. [VERIFIED: Bash]

## Validation Architecture

### Test Framework

| Property           | Value                                                                                   |
| ------------------ | --------------------------------------------------------------------------------------- |
| Framework          | pytest; global 9.0.3, project dev dependency unpinned. [VERIFIED: Bash, pyproject.toml] |
| Config file        | `pyproject.toml` `[tool.pytest.ini_options]`. [VERIFIED: Read]                          |
| Quick run command  | `uv run pytest tests/test_transcript_model.py tests/test_session_ledger.py -q`          |
| Full suite command | `uv run pytest -q`                                                                      |

### Phase Requirements → Test Map

| Req ID | Behavior                               | Test Type        | Automated Command                                                                      | File Exists?             |
| ------ | -------------------------------------- | ---------------- | -------------------------------------------------------------------------------------- | ------------------------ |
| R10    | Transcript field preservation          | unit             | `uv run pytest tests/test_transcript_model.py -q`                                      | ❌ Wave 0                |
| R11    | Invalid advisor history rejected       | unit             | `uv run pytest tests/test_transcript_validation.py -q`                                 | ❌ Wave 0                |
| R12    | Explicit-keyed ledger/stateless path   | unit/integration | `uv run pytest tests/test_session_ledger.py -q`                                        | ❌ Wave 0                |
| R14    | Adapter capabilities and normalization | unit             | `uv run pytest tests/test_adapter_boundary.py tests/test_adapter_registry.py -q`       | Partial ✅ / ❌ registry |
| R15    | Anthropic + gated secondary path       | integration      | `uv run pytest tests/test_adapter_registry.py -q`                                      | ❌ Wave 0                |
| R19    | Budget metadata hook                   | unit             | `uv run pytest tests/test_usage_aggregation.py -q`                                     | ❌ Wave 0                |
| R20    | Executor+advisor usage aggregate       | unit/integration | `uv run pytest tests/test_usage_aggregation.py tests/test_advisor_orchestration.py -q` | ❌ Wave 0                |

### Sampling Rate

- **Per task commit:** `uv run pytest <new_or_touched_test_file> -q`
- **Per wave merge:** `uv run pytest -q`
- **Phase gate:** Full suite green before verification.

### Wave 0 Gaps

- [ ] `tests/test_transcript_model.py`
- [ ] `tests/test_transcript_validation.py`
- [ ] `tests/test_session_ledger.py`
- [ ] `tests/test_usage_aggregation.py`
- [ ] `tests/test_adapter_registry.py`
- [ ] `tests/fixtures/multi_turn/`

## Security Domain

### Applicable ASVS Categories

| ASVS Category         | Applies       | Standard Control                                                                              |
| --------------------- | ------------- | --------------------------------------------------------------------------------------------- |
| V2 Authentication     | Limited       | Preserve existing optional bearer auth; no scope expansion. [VERIFIED: `ingress/messages.py`] |
| V3 Session Management | Yes           | Explicit session key, stateless fallback, process-local boundaries. [VERIFIED: 03-CONTEXT.md] |
| V4 Access Control     | Yes           | Opaque aliases plus registry gate. [VERIFIED: 03-CONTEXT.md]                                  |
| V5 Input Validation   | Yes           | Pydantic plus semantic transcript validator. [VERIFIED: code, REQUIREMENTS.md]                |
| V6 Cryptography       | No new crypto | Do not store raw secrets/headers. [VERIFIED: 03-CONTEXT.md]                                   |

### Known Threat Patterns for Python/FastAPI gateway

| Pattern                        | STRIDE                 | Standard Mitigation                                                   |
| ------------------------------ | ---------------------- | --------------------------------------------------------------------- |
| Cross-session transcript bleed | Tampering              | Explicit session key and namespaced ledger. [VERIFIED: 03-CONTEXT.md] |
| Provider route escape          | Tampering              | Opaque alias resolution. [VERIFIED: `settings.py`]                    |
| Secret retention in ledger     | Information Disclosure | Minimum safe state only. [VERIFIED: 03-CONTEXT.md]                    |
| Disabled adapter reachable     | Elevation              | Config + registry gate. [VERIFIED: 03-CONTEXT.md]                     |

## Sources

### Primary (HIGH confidence)

- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.planning/phases/03-multi-turn-ledger-provider-adapters/03-CONTEXT.md` — locked decisions. [VERIFIED: Read]
- `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.planning/REQUIREMENTS.md` — R10/R11/R12/R14/R15/R19/R20. [VERIFIED: Read]
- Existing code: `adapters/base.py`, `adapters/fake.py`, `config/settings.py`, `app.py`, `ingress/messages.py`, `services/messages.py`, `services/streaming.py`. [VERIFIED: Read]
- `pyproject.toml` — stack and pytest config. [VERIFIED: Read]

### Secondary (MEDIUM confidence)

- `https://raw.githubusercontent.com/anthropics/anthropic-sdk-python/main/README.md` — SDK install/basic call. [CITED]
- `https://raw.githubusercontent.com/openai/openai-python/main/README.md` — SDK install/streaming/base_url/errors. [CITED]
- `https://docs.litellm.ai/docs/completion/input` and `/token_usage` — LiteLLM docs reachable but extraction limited. [CITED]
- PyPI JSON for `anthropic`, `openai`, `litellm`. [VERIFIED: Bash]

### Tertiary (LOW confidence)

- Anthropic exact Messages streaming/tool-use docs: `docs.anthropic.com` returned HTTP 403 during research; blocking official docs/wire-shape checkpoint is mandatory before implementation. [RESOLVED: checker issue 2026-06-02]
- Package legitimacy: slopcheck failed to reach registry; all new packages are `[ASSUMED]`. [VERIFIED: Bash]

## Metadata

**Confidence breakdown:**

- Standard stack: MEDIUM — existing stack verified; new SDKs assumed pending slopcheck/human check.
- Architecture: HIGH — locked decisions and existing seams are clear.
- Pitfalls: MEDIUM — core pitfalls verified; memory/streaming usage details are assumed and need tests.

**Research date:** 2026-06-02
**Valid until:** 2026-06-09 for provider SDK/API details; 2026-07-02 for internal architecture decisions.
