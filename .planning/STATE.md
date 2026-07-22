---
gsd_state_version: 1.0
milestone: v2.0
milestone_name: milestone
status: executing
stopped_at: Completed 08-02-PLAN.md
last_updated: "2026-07-22T22:13:04Z"
last_activity: 2026-07-22 -- Completed 08-02 static versioned provider presets
progress:
  total_phases: 7
  completed_phases: 3
  total_plans: 13
  completed_plans: 10
  percent: 43
---

# STATE

## Project Reference

See: `.planning/PROJECT.md` (updated 2026-07-23)

**Core value:** 让 Coding Agent 在不绑定单一 provider 的前提下获得跨 provider 的 advisor 编排能力。
**Current focus:** Phase 08 — Provider Presets & Tool Normalization

## Current Position

Phase: 08 (Provider Presets & Tool Normalization) — EXECUTING
Plan: 3 of 3
Status: Completed 08-02; ready for 08-03
Last activity: 2026-07-22 -- Completed 08-02 static versioned provider presets

Progress: [██████████] 100%

## Performance Metrics

**Velocity:**

- Total v2.0 plans completed: 11
- Average duration: 14.1 min
- Total execution time: 155 min

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| P5–P11 | 11 | 155 min | 14.1 min |
| 5 | 3 | - | - |
| 6 | 4 | - | - |
| 7 | 3 | - | - |

**Recent Trend:**

- v1.0 delivered 24 plans across P0–P4; v2.0 Phase 5 plans 01–03 established complete protocol-neutral gateway execution for non-streaming and streaming ingress flows.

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
- P10 follows both tool surfaces; `AdvisorSchemaPolicy` must not fork orchestration.
- P11 closes with installable CLI and OpenCode acceptance; Codex remains deferred pending a Responses-wire spike.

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

Last session: 2026-07-22
Stopped at: Completed 08-02-PLAN.md
Resume file: .planning/phases/08-provider-presets-tool-normalization/08-03-PLAN.md
