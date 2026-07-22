# Phase 2: Streaming + Advisor Orchestration MVP - Context

**Gathered:** 2026-06-01T00:00:00Z
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 2 delivers the first end-to-end streaming advisor orchestration MVP for the existing Anthropic Messages-compatible `/v1/messages` gateway. It adds SSE streaming pass-through, gateway-controlled advisor capability injection, complete advisor invocation interception, executor stream pause/hold, non-streaming advisor subcalls, atomic advisor result/history injection, executor stream resume, and golden event tests proving the critical ordering behavior.

This phase does **not** broaden the product into a generic proxy, does not require Claude Code to natively understand advisor behavior, does not implement Phase 3 multi-turn ledger/session persistence, and does not expose gateway-specific advisor events to clients by default.

</domain>

<decisions>
## Implementation Decisions

### Tool 注入边界

- **D-01:** Phase 2 should always inject advisor capability for streaming executor requests that route through an advisor-enabled model alias. The client-facing model remains an opaque gateway alias resolved by gateway config.
- **D-02:** Claude Code should see a normal model call, for example `glm-5.1[medium]-advisor-gpt-5.5[1m][high]`; the gateway parses the alias so `glm-5.1[medium]` acts as executor and `gpt-5.5[1m][high]` acts as advisor.
- **D-03:** Do not assume Claude Code can automatically initiate advisor requests. The project exists to make advisor orchestration work through gateway-owned alias parsing, executor prompting/tooling, and gateway orchestration.
- **D-04:** The advisor tool shape should be minimal behavior-equivalent, not a full official schema reproduction.
- **D-05:** For Anthropic executor upstreams, Phase 2 should support native advisor header/tool injection where available and verified.
- **D-06:** For non-Anthropic executor upstreams, Phase 2 should use fallback advisor tool injection plus executor prompt guidance; those upstream providers see ordinary executor requests.
- **D-07:** The fallback/native split should follow the conceptual model in `docs/advisor-middleware.md`, adapted to this gateway rather than DeepAgents middleware.

### Invocation 完整性

- **D-08:** The gateway should wait for a complete advisor `tool_use` block, including enough ID/name/input data to normalize it, before holding the executor stream and starting the advisor subcall.
- **D-09:** Phase 2 should normalize advisor invocation into a structured object, not a bare question string and not raw tool input passthrough.
- **D-10:** The normalized invocation must preserve the correlation needed to inject a result back into the executor flow, especially `tool_use_id` or the gateway-equivalent correlation ID.
- **D-11:** Phase 2 state should be a per-request advisor orchestration state machine. Do not implement Phase 3 session/thread ledger or persistent multi-turn history as a Phase 2 requirement.
- **D-12:** If a complete advisor invocation is recognized but the advisor subcall fails, inject a failure result/advice back to the executor and resume the stream instead of aborting the client-visible stream by default.

### Stream 可见性

- **D-13:** Client-visible SSE should hide advisor hold/resume internals by default. Claude Code should consume an Anthropic Messages-compatible stream, not gateway-specific orchestration events.
- **D-14:** Client-visible SSE event families should remain Anthropic Messages-compatible. Internal adapter/orchestration events should be mapped before output.
- **D-15:** Golden fixtures may include internal markers such as `advisor_hold`, `advisor_result_injected`, and `executor_resume` to prove orchestration order, but these markers are test/internal artifacts and must not be emitted to clients by default.
- **D-16:** Advisor subcalls are non-streaming in Phase 2. The gateway waits for the complete advisor result, atomically injects result/history into the executor flow, then resumes executor streaming.

### Golden 覆盖深度

- **D-17:** Phase 2 golden event tests should cover core happy path plus the main edge cases: plain streaming pass-through, advisor happy path, advisor failure result injection, and malformed/partial advisor tool block handling.
- **D-18:** Golden tests should use fake adapter fixture replay as the primary strategy. They must run locally without network access or real provider secrets.
- **D-19:** Golden assertions should focus on public SSE event order, internal marker order, and injected result position. Avoid brittle snapshots of irrelevant payload fields.
- **D-20:** Phase 2 tests should prove a single streaming request can complete one advisor orchestration. Multi-turn history/ledger correctness belongs to Phase 3 and must not become a Phase 2 blocker.

### Claude's Discretion

Planner may choose exact module boundaries, helper names, schema class names, and matcher implementation, provided the decisions above remain intact and downstream research verifies current Anthropic native advisor details before treating them as final API facts.

</decisions>

<canonical_refs>

## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Product and Phase Scope

- `.planning/PROJECT.md` — product boundary: advisor-orchestrating local gateway, not a generic LLM proxy; Claude Code first; behavior-equivalent advisor compatibility.
- `.planning/REQUIREMENTS.md` — Phase 2 requirement traceability, especially R3, R5, R6, R7, R8, R9, and R22.
- `.planning/ROADMAP.md` — Phase 2 goals, deliverables, exit criteria, and dependency/risk notes.
- `.planning/STATE.md` — current snapshot, active risks, and implementation-before-validation cautions.

### Prior Phase Decisions

- `.planning/phases/01-anthropic-messages-gateway-skeleton/01-CONTEXT.md` — Phase 1 locked decisions: minimal Anthropic Messages compatibility, config-owned routing, model alias constraints, optional local auth, fixture replay testing, clean ingress/adapter seams.

### Phase 0 Contract Drafts and Fixtures

- `.planning/phases/phase-0/docs/api-contract-draft.md` — draft `POST /v1/messages` contract, SSE event families, and ordering rules.
- `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md` — adapter seam for non-streaming, streaming, capabilities, usage, and error normalization.
- `.planning/phases/phase-0/docs/canonical-transcript-model-draft.md` — transcript invariants and stream-to-transcript mapping that inform advisor result/history injection.
- `.planning/phases/phase-0/docs/streaming-orchestration-risk-register.md` — known Phase 2 risk hotspots around hold/resume and event ordering.
- `.planning/phases/phase-0/fixtures/stream-text-minimal.yaml` — baseline streaming fixture for pass-through behavior.
- `.planning/phases/phase-0/fixtures/stream-hold-resume.yaml` — advisor hold/resume golden fixture and internal marker reference.
- `.planning/phases/phase-0/fixtures/manifest.yaml` — fixture inventory and intended verification coverage.

### Advisor Design Reference

- `docs/advisor-middleware.md` — conceptual reference for native Anthropic advisor mode, cross-provider fallback mode, executor prompt guidance, usage limits, context curation, and advisor state/event concepts. Use as design context; adapt to gateway architecture.

</canonical_refs>

<code_context>

## Existing Code Insights

### Reusable Assets

- `src/llm_gateway_advisor/adapters/base.py` already defines a provider adapter streaming seam through `AdapterStreamEvent` and `ProviderAdapter.stream()`.
- `src/llm_gateway_advisor/services/messages.py` already normalizes non-streaming requests into `AdapterMessageRequest` with resolved route/provider model; Phase 2 should factor or reuse this request-building logic.
- `src/llm_gateway_advisor/app.py` establishes app-level dependency injection via `app.state.settings` and `app.state.adapters`.
- `src/llm_gateway_advisor/observability/logging.py` provides structured redacted logging that can cover stream/orchestration events without leaking secrets.
- `src/llm_gateway_advisor/adapters/fake.py` already provides deterministic fake provider behavior and is the natural base for streaming fixture replay.

### Established Patterns

- Provider specifics stay below the adapter boundary; tests already enforce no direct concrete SDK coupling in gateway layers.
- Ingress performs preflight rejection of unsupported request shapes before provider calls; Phase 2 should replace the current `stream=true` rejection with an SSE branch while preserving consistent validation/error behavior.
- Error translation is centralized through gateway error mapping.
- Config owns executor/advisor routing; client-visible `model` remains an opaque gateway alias.
- Fixture-driven validation is preferred for early implementation and should remain local/network-free.

### Integration Points

- `src/llm_gateway_advisor/ingress/messages.py` is the expected integration point for the `stream=true` branch and SSE response framing.
- `src/llm_gateway_advisor/services/messages.py` or a sibling streaming/orchestration service should own shared request normalization and gateway-owned advisor state machine logic.
- `ProviderAdapter.stream()` is the adapter-level streaming contract to implement or fake for Phase 2.
- `log_event()` should be reused for internal advisor hold/resume observability.

### Creative Options

- Minimal-change path: keep one `/v1/messages` route and branch on `stream`, reusing existing auth, validation, and error patterns.
- Cleaner service path: create a dedicated streaming/advisor orchestration service that shares request normalization helpers with the non-streaming service.
- Test-first path: implement fake adapter streaming fixture replay and golden order matchers before touching real provider behavior.

</code_context>

<specifics>
## Specific Ideas

- Model alias examples should remain user-facing ordinary model names, e.g. `glm-5.1[medium]-advisor-gpt-5.5[1m][high]`, with gateway config interpreting executor/advisor roles internally.
- Anthropic upstream can receive native advisor header/tool only when current documentation confirms the details; most other model providers should see a normal executor request with fallback advisor tool/prompt behavior.
- Internal fixture markers are explicitly acceptable for proving orchestration, as long as they do not become default client-visible SSE events.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

_Phase: 2-Streaming + Advisor Orchestration MVP_
_Context gathered: 2026-06-01T00:00:00Z_
