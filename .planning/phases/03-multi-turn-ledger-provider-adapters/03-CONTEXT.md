# Phase 3: Multi-turn Ledger + Provider Adapters - Context

**Gathered:** 2026-06-02T15:27:59+08:00
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 3 delivers the multi-turn correctness and provider breadth foundation for the existing advisor-orchestrating gateway. It introduces a canonical transcript model, defines a process-local session ledger strategy, adds usage/cost aggregation across executor and advisor calls, completes the Anthropic adapter path, and enables one secondary adapter path behind explicit controls.

This phase is **not** durable transcript storage, a generic provider proxy, a full provider matrix, or Phase 4 hardening. Persistent ledger storage, rich budget enforcement, auth/header hardening, redaction hardening, provider URL/model controls, and Claude Code smoke acceptance remain outside this phase unless needed as a minimal hook for the Phase 3 decisions below.

</domain>

<decisions>
## Implementation Decisions

### Canonical Transcript Model

- **D-01:** Phase 3 should introduce canonical transcript as a first-class internal runtime/domain model, not reconstruct transcript semantics ad hoc from request messages and stream events.
- **D-02:** The canonical transcript model should cover all message paths consistently: non-streaming executor calls, streaming executor calls, advisor subcalls, and injected advisor `tool_result` history.
- **D-03:** Transcript conversion must preserve upstream/client IDs, `tool_use_id`, content block order, block type, `stop_reason`, usage metadata, and relevant provider metadata when available.
- **D-04:** If a required correlation ID is missing, the gateway may create a gateway-local correlation ID, but it must mark that ID as gateway-generated rather than pretending it came from the client or provider.
- **D-05:** Invalid multi-turn advisor history should fail hard with a consistent API error. Examples include `tool_result` without a corresponding `tool_use`, duplicate `tool_use_id`, or semantically invalid content block order.
- **D-06:** The planner should keep the transcript model minimal and testable; do not introduce durable transcript storage or complex query/audit behavior in Phase 3.

### Session Ledger Strategy

- **D-07:** Phase 3 should implement a process-local, gateway-owned session ledger. This satisfies R12 by defining process behavior and boundaries without adding durable storage.
- **D-08:** Session/thread association must use an explicit key, such as a gateway thread/session ID or a config-defined header. Do not infer sessions heuristically from `model`, request metadata, or other ambiguous fields.
- **D-09:** If a request has no explicit session key, the gateway should degrade to a stateless single-request path: validate only the current `messages`, do not read or write cross-turn ledger state, and mark observability/ledger metadata as a stateless path.
- **D-10:** The process-local ledger should store only minimum safe state: canonical transcript, advisor correlation data, usage aggregates, provider/model/role metadata, and other fields necessary for correctness. It must not store raw secrets, raw headers, or unnecessary raw provider payloads.
- **D-11:** Durable storage, restart recovery, multi-process synchronization, and long-lived audit ledger behavior are deferred beyond Phase 3.

### Adapter Enablement Boundary

- **D-12:** Adapter availability should be controlled by both config and an adapter registry gate. Config owns route activation; the registry controls which adapter types can be constructed and exposed.
- **D-13:** This preserves the earlier config-owned routing decision: client-visible `model` remains an opaque gateway alias resolved server-side, not a provider-selection escape hatch.
- **D-14:** A secondary adapter path must meet the full R14 capability bar before it can be enabled for Phase 3: non-streaming messages, streaming messages, capability metadata, usage extraction, and error normalization.
- **D-15:** If a provider path cannot support a requested capability, it must advertise that via capability metadata and reject unsupported paths explicitly rather than silently falling back.
- **D-16:** The Anthropic adapter is the primary real adapter path for Phase 3.
- **D-17:** The exact secondary adapter implementation should be selected during research/planning after current documentation is verified. Acceptable candidates are OpenAI-compatible or LiteLLM-backed, but neither is locked by this discussion.
- **D-18:** Any LiteLLM or OpenAI-compatible decision must account for the existing documentation verification gap before being treated as a final implementation fact.

### Usage and Cost Aggregation

- **D-19:** Phase 3 should aggregate executor and advisor usage together, not only return the executor usage.
- **D-20:** Aggregation should include token counts, raw provider usage where available, cost metadata where available, provider/model identity, and role dimension (`executor` vs `advisor`).
- **D-21:** Aggregated usage/cost should be written into the canonical transcript/session ledger and exposed as a response or stream-final usage summary. The ledger should retain role-level detail even if the client-visible summary is compact.
- **D-22:** Phase 3 should create a budget-control hook or metadata foundation only. It should not implement full budget enforcement unless the planner finds a tiny non-blocking check necessary; hard usage limit/control behavior belongs primarily to Phase 4.
- **D-23:** If an adapter does not return usage/cost metadata, the gateway should continue the request and mark usage source as missing/unavailable. It must not fabricate precise cost values.

### Claude's Discretion

Planner may choose exact module names, class names, schema definitions, in-memory data structures, test file layout, and error-code names, provided the decisions above remain intact and tests prove the transcript, ledger, adapter gate, and usage aggregation invariants.

</decisions>

<canonical_refs>

## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Product and Phase Scope

- `.planning/PROJECT.md` — product boundary, v1 scope, advisor-orchestrating local gateway positioning, and constraints around provider boundaries, transcript state, and usage/cost controls.
- `.planning/REQUIREMENTS.md` — Phase 3 requirement traceability, especially R10, R11, R12, R14, R15, R19, and R20.
- `.planning/ROADMAP.md` — Phase 3 goals, deliverables, exit criteria, dependency notes, and non-commitments.
- `.planning/STATE.md` — current snapshot, active risks, and implementation-before-validation cautions.

### Prior Phase Decisions

- `.planning/phases/01-anthropic-messages-gateway-skeleton/01-CONTEXT.md` — Phase 1 locked decisions: minimal Anthropic Messages compatibility, config-owned routing, opaque model aliases, optional local auth, fixture replay testing, and clean ingress/adapter seams.
- `.planning/phases/02-streaming-advisor-orchestration-mvp/02-CONTEXT.md` — Phase 2 locked decisions: advisor injection boundary, invocation completeness, client-visible stream compatibility, golden coverage, and explicit deferral of Phase 3 multi-turn ledger/session behavior.

### Existing Runtime and Tests

- `src/llm_gateway_advisor/adapters/base.py` — existing adapter primitives for normalized request/response, stream events, usage, capabilities, and provider error types.
- `src/llm_gateway_advisor/adapters/fake.py` — fake adapter fixture replay path for non-streaming and streaming tests; useful scaffold for adapter parity and usage behavior.
- `src/llm_gateway_advisor/config/settings.py` — existing route config and executor/advisor split; likely home for config-owned adapter enablement controls.
- `src/llm_gateway_advisor/app.py` — app-level dependency injection via app state; likely integration point for process-local ledger wiring.
- `src/llm_gateway_advisor/ingress/messages.py` — request ingestion and stream/non-stream branching; likely integration point for session key extraction and transcript validation errors.
- `src/llm_gateway_advisor/services/messages.py` — non-streaming service path and adapter request construction; likely integration point for canonical transcript construction before adapter calls.
- `src/llm_gateway_advisor/services/streaming.py` — streaming advisor orchestration, tool-use accumulation, hold/resume, injected result behavior, and advisor-side transcript updates.
- `tests/fixtures/streaming/stream-tool-use-advisor-hold.json` — existing advisor hold/resume fixture that can anchor transcript/event invariants.
- `tests/test_advisor_orchestration.py` — existing advisor orchestration ordering and interception tests.
- `tests/test_streaming_contract.py` — existing streaming contract tests and event-ordering expectations.

</canonical_refs>

<code_context>

## Existing Code Insights

### Reusable Assets

- `src/llm_gateway_advisor/adapters/base.py` already defines a provider adapter seam with `AdapterMessageRequest`, response/stream event primitives, capabilities, usage, and provider error types.
- `src/llm_gateway_advisor/adapters/fake.py` already supports deterministic `complete()` and `stream()` fixture replay and can be extended for Phase 3 adapter/usage parity checks.
- `src/llm_gateway_advisor/services/streaming.py` already centralizes advisor `tool_use` accumulation, executor hold, advisor result injection, and executor resume; this is the strongest foothold for transcript and ledger correctness.
- `src/llm_gateway_advisor/config/settings.py` already models executor/advisor route split and should inform config-owned adapter enablement.

### Established Patterns

- Provider-specific behavior belongs behind the adapter boundary, not in ingress or orchestration layers.
- Config owns routing; client-visible `model` is an opaque gateway alias.
- Fixture-first contract testing is already established for non-streaming and streaming paths.
- Existing tests emphasize event order and advisor interception semantics; Phase 3 should extend this into transcript and multi-turn invariants.
- Usage handling exists at the adapter boundary but is currently minimal and not yet aggregated across executor/advisor calls.

### Integration Points

- Canonical transcript construction and validation should connect before adapter calls in `src/llm_gateway_advisor/services/messages.py` and request handling in `src/llm_gateway_advisor/ingress/messages.py`.
- Advisor-side transcript updates should connect in `src/llm_gateway_advisor/services/streaming.py`, where advisor invocation and injected result behavior are already centralized.
- Process-local ledger wiring likely belongs in app-level state/dependencies via `src/llm_gateway_advisor/app.py`, with settings shape in `src/llm_gateway_advisor/config/settings.py`.
- Secondary adapter feature gating likely combines settings-level route activation with adapter registry/type construction controls.

### Current Gaps

- No runtime implementation yet for canonical transcript, session ledger, Anthropic adapter, secondary OpenAI-compatible/LiteLLM adapter, or feature-flag/registry gating.
- No current test fixtures for multi-turn request sequences.
- Existing usage data structures are ready for aggregation, but services currently expose only limited token usage and do not aggregate advisor usage/cost.

</code_context>

<specifics>
## Specific Ideas

- Preferred transcript direction: unified first-class model across all message paths, with strict preservation of IDs, content block order, stop reasons, and usage metadata.
- Preferred ledger direction: process-local, explicit-keyed, minimum safe state only; no key means stateless single-request validation.
- Preferred adapter direction: config plus registry gate, full R14 capability bar, research selects secondary adapter after documentation verification.
- Preferred usage direction: aggregate executor/advisor details into ledger and expose a compact response/stream summary while preserving role-level detail internally.

</specifics>

<deferred>
## Deferred Ideas

- Durable session transcript storage and restart recovery — future phase/post-v1.
- Multi-process or distributed ledger synchronization — future phase/post-v1.
- Full budget enforcement and hard usage limit controls — primarily Phase 4.
- Complete provider matrix and provider-specific optimization — post-v1 expansion.
- Full raw provider/client payload audit storage — deferred and likely undesirable unless a later security/privacy design explicitly permits it.

</deferred>

---

_Phase: 3-Multi-turn Ledger + Provider Adapters_
_Context gathered: 2026-06-02T15:27:59+08:00_
