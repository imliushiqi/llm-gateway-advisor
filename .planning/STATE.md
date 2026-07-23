---
gsd_state_version: 1.0
milestone: v2.0
milestone_name: milestone
status: milestone_audit
stopped_at: Phase 11 verified and complete; ready for v2.0 milestone audit
last_updated: "2026-07-23T09:48:16+08:00"
last_activity: 2026-07-23 -- Phase 11 verification passed (5/5; 310 tests)
progress:
  total_phases: 7
  completed_phases: 7
  total_plans: 23
  completed_plans: 23
  percent: 100
---

# STATE

## Project Reference

See: `.planning/PROJECT.md` (updated 2026-07-23)

**Core value:** 让 Coding Agent 在不绑定单一 provider 的前提下获得跨 provider 的 advisor 编排能力。
**Current focus:** v2.0 milestone audit and archive

## Current Position

Phase: 11 (complete)
Plan: Complete (3/3)
Status: Phase 11 verified — ready for v2.0 milestone audit
Last activity: 2026-07-23 -- Phase 11 verification passed (5/5; 310 tests)

Progress: [██████████] 100%

## Performance Metrics

**Velocity:**

- Total v2.0 plans completed: 22
- Average duration: 12.8 min
- Total execution time: 243 min

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| P5–P11 | 18 | 230 min | 12.8 min |
| 5 | 3 | - | - |
| 6 | 4 | - | - |
| 7 | 3 | - | - |
| 8 | 3 | - | - |
| 9 | 4 | - | - |
| 10 | 3 | - | - |
| 11 | 3 | - | - |

**Recent Trend:**

- v1.0 delivered 24 plans across P0–P4; v2.0 Phase 5 plans 01–03 established complete protocol-neutral gateway execution for non-streaming and streaming ingress flows.

| Phase 11 P02 | 20min | 2 tasks | 9 files |
| Phase 11 P03 | 16min | 2 tasks | 4 files |

## Accumulated Context

### Decisions

- P5 first: extract protocol-neutral gateway seam before OpenAI ingress; ingress translators cannot own business flow.
- P5 non-streaming: `gateway.complete()` owns route resolution, canonical validation, registry gates, adapter execution, usage aggregation, and safe ledger finalization; ingress owns translation and Anthropic rendering.
- P5 streaming: `gateway.stream()` owns route resolution, capability gates, adapter request construction, advisor orchestration, usage aggregation, and terminal ledger finalization; ingress only translates and renders Anthropic SSE frames.
- P6–P7: async storage port plus SQLite durability precedes hard budget reservation/settlement.
- P6 ledger port: retain synchronous `SessionLedger` as a compatibility adapter while new callers target async `SessionStore`.
- P6 safe records: omit raw secret/payload-bearing fields and redact remaining nested values before storage.
- P6 SQLite: append-only safe finalized turns are the durable source of truth; aggregate observed usage with SQL.
- P6 migrations: reject unsupported future schema versions before mutation; never downgrade or overwrite.
- P6 runtime store: FastAPI lifespan exclusively owns a config-selected SessionStore; SQLite defaults to a user-data path, errors fail startup, and memory remains explicit.
- P6 CLI: `ledger sessions` and `ledger session <gateway_session_id>` use the serving configuration's SQLite read model, explicit safe projections, and final stdout redaction.
- P7 budget foundation: `BudgetConfig` is default-off, uses bounded `max_session_tokens`, reserves each provider dispatch by `max_tokens`, and retains the conservative reservation when provider usage is absent.
- P7 call identity: reservation and settlement keys are `(session_id, request_id, call_id)` so executor, advisor, and retry dispatches remain distinct.
- P7 budget authority: SessionStore atomically reserves per dispatch and retains active or unknown-usage calls conservatively across SQLite restart.
- P7 enforcement: shared services reserve executor/advisor dispatches, settle through SessionStore, and stop an observed over-budget Anthropic stream with one terminal `event: error` frame.
- P8 before P9 acceptance: OpenAI-compatible adapter must normalize tool-call streams and presets must fail closed before OpenAI advisor claims.
- P8 adapter boundary: provider endpoint and credential reference belong to immutable adapter configuration; tool fragments stay raw until `orchestrate_stream()` closes the block and parses them.
- P8 preset boundary: versioned immutable catalog entries own endpoints, secret environment references, approved model aliases, and boolean capabilities; semantic validation rejects contradiction before registry construction.
- P8 capability enforcement: selected preset declarations reject unavailable streaming tool/usage routes before adapter construction, and advisor injection requires executor streaming-tool support.
- P9 OpenAI tool policy: GatewayRequest carries neutral client_tool_definitions and tool_choice; shared stream merges them in declaration order with exactly one reserved advisor tool.
- P9 OpenAI non-stream ingress: use a dedicated strict Pydantic translator and local OpenAI error renderer over `gateway.complete()`; render client model aliases, zero-default usage, and only supported finish reasons.
- P9 OpenAI streaming: renderer-local state maps only `GatewayStreamEvent` values into chunks, batches initial client tool calls with dense indexes, and writes the literal `[DONE]` outside JSON SSE serialization.
- P9 OpenAI budget terminal: a started stream emits one sanitized `chat.completion.chunk` error frame with `finish_reason: error`, then closes without a usage chunk or `[DONE]`.
- P10 follows both tool surfaces; `AdvisorSchemaPolicy` must not fork orchestration.
- P10 policy/config: behavioral returns the exact legacy logical descriptor; high_fidelity is the gateway-owned `advisor-tool-schema/v1` strict generic custom-tool subset with closed local `question` validation, while Settings defaults behavioral and fails closed through Pydantic Literal plus offline validation.
- P10 shared wiring: resolve policy only in `gateway.stream()`, keep `GatewayRequest` field-stable and one `orchestrate_stream()` workflow, route strict validation failures through its correlated recovery, and render the injected advisor natively at each provider adapter boundary.
- P10 acceptance: behavioral and high_fidelity select only through Settings and replay the same shared lifecycle through Messages and Chat Completions; high_fidelity fixtures are additive `advisor-tool-schema/v1` gateway-owned generic custom-tool subset contracts, while SHA-256 guards freeze v1 advisor fixture bytes.
- P11 closes with installable CLI and OpenCode acceptance; Codex remains deferred pending a Responses-wire spike.
- P11 OpenCode acceptance: use an official OpenAI-compatible provider example and test the actual Chat Completions ingress with fixture-injected adapters; do not require an OpenCode binary, credentials, network access, or imply Codex support.
- P11 Claude documentation: installed CLI commands replace checkout-relative setup while `ANTHROPIC_BASE_URL=http://127.0.0.1:8000` remains the root-base contract.
- [Phase 11]: Use isolated executor/advisor fixture scopes so FakeProviderAdapter fixture globbing cannot make non_stream_text_minimal ambiguous. — Each fake adapter requires an unambiguous Path.glob fixture directory.
- [Phase 11]: Use in-process TestClient smoke scenarios and local-wheel uv tool offline execution from a clean cwd; do not bind sockets or permit online fallbacks. — This preserves real ingress coverage while proving installation without source or network dependencies.

### Pending Todos

None yet.

### Blockers/Concerns

- P7 requires `--research-phase` to lock per-ingress mid-stream budget terminal contracts.
- P8 requires `--research-phase` because provider preset capabilities drift.
- P9 requires `--research-phase` to freeze OpenAI stream terminal, usage and tool-call-fragment details.

## Deferred Items

| Category | Item | Status | Deferred At |
|----------|------|--------|-------------|
| Codex | Responses-wire compatibility spike before Codex support claim | v2.1+ candidate | v2.0 planning |
| Scaling | Multi-worker shared SQLite validation | v2.1+ candidate | v2.0 planning |
| Operator integration | Real Claude Code session, live key, client-specific headers | Out-of-band | v1.0 close |

## Session Continuity

Last session: 2026-07-23
Stopped at: Phase 11 verified and complete; ready for v2.0 milestone audit
Resume file: None
