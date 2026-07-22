# Project Research Summary

**Project:** llm-gateway-advisor v2.0 — Production-Ready Multi-Agent Gateway
**Domain:** Local-first, multi-agent, cross-provider LLM advisor-orchestrating API gateway (increment over shipped v1.0)
**Researched:** 2026-07-23
**Confidence:** HIGH (overall)

## Executive Summary

v2.0 turns the already-shipped Anthropic-only advisor gateway into a multi-agent gateway that also speaks the OpenAI Chat Completions protocol, persists a durable session ledger, and enforces a hard per-session budget. The single most important architectural decision in the research is unanimous across all four files: **the OpenAI surface must be a protocol translator, not a second business flow.** Today `ingress/messages.py` still calls `services/messages.py` with Anthropic-shaped request/streaming objects; before any feature breadth lands, that coupling must be extracted into a protocol-neutral `GatewayRequest` / `GatewayResponse` / `GatewayStreamEvent` seam so each ingress becomes "wire → canonical transcript → shared workflow → wire." Adding OpenAI as a thin wrapper that manufactures a `MessagesRequest` and rewrites the final JSON is the #1 anti-pattern the research warns against — it would leak Anthropic semantics into tool loops, errors, budget, usage and SSE, and is the cheapest-looking path that will force a rewrite.

The second theme is that **hard budget and durable recovery are the same problem.** A process-local dict cannot give restart recovery or concurrent-session accounting, and "exact mid-stream token cutoff" is impossible because many providers only emit usage on the final chunk. The honest design is a two-stage `BudgetPolicy`: preflight reservation before any executor/advisor dispatch (rejectable HTTP 429 + stable `budget_exceeded` machine code while still pre-stream), then runtime observation that stops scheduling new gateway-managed work when exhaustion is provable — never masquerading a failed stream as `finish_reason: stop` / `[DONE]`. This requires durable, atomic, short SQLite transactions owned by the FastAPI lifespan. The stack addition to enable it is exactly one dependency: `aiosqlite==0.22.1`. Everything else stays on the locked v1 versions (FastAPI `0.136.3`, LiteLLM `1.87.0`, Pydantic, httpx, Hatchling `1.31.0`, Python `>=3.14`).

**Key risk to surface prominently: Codex is NOT proven by Chat Completions work.** Codex's current public config documents `responses` as the only supported custom-provider `wire_api`; OpenCode is the OpenAI-compatible client (`@ai-sdk/openai-compatible` over `/v1/chat/completions`). Shipping Chat Completions acceptance legitimately proves **OpenCode** but **cannot be claimed as Codex support**. v2.0 must deliver OpenCode acceptance; Codex acceptance is deferred to v2.1 behind a Responses-wire compatibility spike. The other persistent cross-cutting risk is regression: v1.0's 168-test offline golden suite must be frozen as an immutable baseline gate that every phase re-runs unchanged — persistence must not leave stray DB files, and no phase widens v1's fail-closed header/model/provider allowlists.

## Key Findings

### Recommended Stack

The v2.0 stack is deliberately tiny: **one** new runtime dependency, no new frameworks. All protocol adaptation, budget enforcement, provider presets and advisor-schema modes are gateway-owned logic built on the locked v1 foundation. No OpenAI SDK, no Typer, no SQLAlchemy/Alembic, no generic proxy/router product, no hosted DB.

**Core technologies:**
- `aiosqlite==0.22.1` — async SQLite access for the default persistent ledger; one worker thread + queue per connection, fits the single-process local daemon without an ORM/migration subsystem.
- FastAPI `0.136.3` (locked) `fastapi.sse` — SSE response boundary for both ingresses; each ingress renders its own protocol wire events, no new SSE package.
- LiteLLM `1.87.0` (locked) `openai_compatible` adapter — DeepSeek/OpenRouter/GLM are config presets routed through the existing adapter and registry, not new adapter families.
- Hatchling `1.31.0` (locked) + PEP 621 `[project.scripts]` — exposes `llm-gateway-advisor` console entry point reusing the existing `argparse` CLI.
- Python stdlib `sqlite3` (via aiosqlite) — explicit versioned DDL, `PRAGMA foreign_keys=ON`, busy timeout; schema owned in-repo, never leaked to an ORM.

### Expected Features

**Must have (table stakes / v2.0 P1):**
- Full `POST /v1/chat/completions` non-streaming + SSE mapping with tool-call round-trip fidelity (`tool_calls` ID/name/arguments, `role: tool` backfill, correct `finish_reason`, `stream_options.include_usage` empty-choices final chunk).
- Default local persistent ledger (SQLite) with session/request inspection and redacted persistence.
- Hard session-scoped budget: preflight reservation → 429 + `budget_exceeded`, post-call settlement, explicit mid-stream terminal-error contract.
- Versioned provider presets (DeepSeek/OpenRouter/GLM) with capability matrix and fake-provider fixtures.
- Installable pip/uvx CLI: `init`, `serve`, `validate-config`, `smoke`.
- First-party **OpenCode** offline fixture acceptance (stream/non-stream/tool/error/usage).
- Advisor compatibility-mode high-fidelity opt-in (minimal strict subset, default stays behavioral).

**Should have (differentiators):**
- One canonical transcript serving both ingresses' advisor orchestration — no duplicated advisor/budget/ledger flow.
- Cross executor + advisor session-level budget reservation/settlement (limits the real cost of the whole advisor loop).
- Local transcript inspection with default redaction/minimization.
- Preset capability matrix + fixture-backed provider quirks (report actual supported streaming/tool/reasoning, not vague "OpenAI compatible").

**Defer (v2.1+) / anti-features:**
- Codex acceptance — **blocked on Responses-wire spike**; must not be claimed by Chat Completions work.
- Full OpenAI Responses API ingress (different protocol/event model) — v3+.
- Lossless field passthrough, exact mid-stream cutoff, session-header ledger routing, default un-redacted persistence, auto model/capability detection — explicitly rejected.

### Architecture Approach

One FastAPI process, one provider-adapter boundary, one canonical transcript / advisor-orchestration core. New OpenAI support is ingress translator + egress renderer against a shared internal contract; persistence is an async `SessionStore` port (`MemorySessionStore` for tests, `SQLiteSessionStore` default) owned by the FastAPI lifespan; budget is a two-stage `BudgetPolicy` (preflight gate + runtime `BudgetController`) distinct from the factual `UsageAggregator`.

**Major components:**
1. `ingress/` — per-protocol wire translators/renderers (`messages.py` Anthropic, `chat_completions.py` OpenAI) + shared `common.py` (auth, IDs, allowlisted headers, identity).
2. `services/gateway.py` (new extract) — protocol-neutral lifecycle: route resolution → transcript construction → capability checks → executor request → usage finalization → budget calls.
3. `ledger/` — async `SessionStore` protocol + memory/sqlite backends; safe canonical records only, no raw headers/secrets.
4. `usage/budget.py` (new) — `BudgetPolicy` + `BudgetController`: reservation, accounting, cutoff decisions.
5. `orchestration/advisor_schema.py` (new) — `AdvisorSchemaPolicy(mode)` owns the injected tool descriptor and compatibility rules; never forks `orchestrate_stream`.
6. `adapters/openai_compatible.py` (modified) — must actually consume validated preset config (`base_url`/`api_key_env`) and normalize OpenAI tool-call stream events; currently discards config and only emits text/`message_stop`, so it cannot yet drive advisor interception.

### Critical Pitfalls

1. **OpenAI Chat Completions as a thin Anthropic wrapper** — translate to a stable internal `GatewayRequest` and use separate egress renderers; the internal workflow must never emit `choices`/`delta`/Anthropic event names.
2. **Returning HTTP 4xx after SSE has started / faking success on failure** — preflight budget reservation while pre-stream; once streaming, use each protocol's fixture-locked terminal error frame, persist `budget_exceeded_mid_stream`, never emit `[DONE]`/`finish_reason: stop` for a failure.
3. **Process-local or non-atomic SQLite for "hard" session budget** — atomic short transactions for resolve-session + reserve; provider await and SSE yields must never sit inside a transaction; use request ID as reservation/settlement idempotency key.
4. **Executor/advisor/retry usage mix-counting and double-charging** — `UsageAggregator` records facts only; `BudgetPolicy` decides on durable snapshot + reservation + observed usage; reconcile provisional vs final per call ID, never blind-add; cap retries.
5. **Assuming DeepSeek/OpenRouter/GLM share one capability set** — versioned preset + per-preset fake-provider capability matrix; missing tool-stream support must fail closed at registry capability check, not silently degrade to text.
6. **High-fidelity schema mode forking v1 orchestration** — `AdvisorSchemaPolicy` selects injected schema/normalization into one canonical event workflow; default stays behavioral; v1 golden fixtures must not change.
7. **Packaging still depending on the source tree** — importable `cli:main` + `[project.scripts]`; package templates/fixtures via `importlib.resources`; deterministic config precedence; `init` refuses overwrite, writes env-var templates; CI verifies wheel install + uvx in a clean temp dir, smoke stays offline.
8. **Mistaking OpenCode acceptance for Codex acceptance** — see scope risk above; keep them as two independent acceptances.
9. **Sacrificing v1's 168-test golden regression** — freeze the existing suite as an immutable baseline gate every phase re-runs; persistence tests use per-test temp DB files with explicit cleanup, no network.

## Implications for Roadmap

The architecture research provides a dependency-ordered 8-step build order that is well-grounded in the current repo coupling; this maps directly to suggested phases. The strict prerequisites are: the gateway seam (Phase 1) must precede OpenAI ingress; the async storage port (Phase 2) must precede SQLite (Phase 3) which must precede budget enforcement (Phase 4); provider preset correctness (Phase 5) must precede any claim of OpenAI-agent advisor behavior.

### Phase 1: Shared Gateway Seam + Test Baseline
**Rationale:** Removes the Anthropic-protocol coupling that is the root cause of the #1 pitfall before any breadth is added.
**Delivers:** Extracted `GatewayRequest`/`GatewayResponse`/`GatewayStreamEvent` service seam; `ingress/messages.py` becomes the first translator; v1's 168-test suite frozen as an immutable baseline gate and passing unchanged.
**Addresses:** Foundation for Chat Completions ingress; single-canonical-transcript differentiator.
**Avoids:** OpenAI-as-thin-wrapper protocol pollution (Pitfall 1); refactor regression (Pitfall 9).

### Phase 2: Async Storage Port + Memory Backend
**Rationale:** Prerequisite infrastructure for both restart recovery and reliable session budget accounting; converting live callers to await a `SessionStore` is needed before SQLite or budget can be correct.
**Delivers:** Async `SessionStore` protocol, `MemorySessionStore` (preserves current process-local semantics/fixtures), safe persisted schema + migration/version policy, app lifespan skeleton.
**Addresses:** Pluggable ledger backend boundary.
**Avoids:** Persisting the current `SessionLedger` dict with incidental file writes; persistence concerns leaking into domain records (Pitfall 3).

### Phase 3: SQLite Default Persistence + Recovery
**Rationale:** Recovery and durable accounting cannot exist without real storage; memory-only cannot serve "hard" budget across restarts/concurrency.
**Delivers:** `SQLiteSessionStore` (config-owned absolute/user-data DB path, startup migration, `PRAGMA foreign_keys=ON`/busy timeout), restart/reopen fixtures, rollback and storage-failure policy, per-test temp DB cleanup.
**Addresses:** Default local persistent ledger + inspection (table stakes).
**Avoids:** Non-atomic persistence, unbounded transcript growth, raw-secret persistence (Pitfalls 3, 9 + performance traps).

### Phase 4: Budget Policy + Enforcement on the Shared Workflow
**Rationale:** Depends on durable atomic accounting (Phase 3). Must be built on the shared workflow, not per-ingress, to avoid a protocol-specific budget fork.
**Delivers:** `BudgetPolicy` preflight reserve/reject (429 + `budget_exceeded`), `BudgetController` runtime observation + cutoff, post-call settlement with idempotency keys, executor + advisor + retry + missing/delayed-usage fake-adapter matrix, mid-stream terminal-error contract definitions.
**Addresses:** Hard session budget table stake; cross executor+advisor reservation differentiator.
**Avoids:** Post-stream 4xx, faked success, double-charging, late-usage miscalculation (Pitfalls 2, 4).

### Phase 5: Provider Preset Correctness + Adapter Normalization
**Rationale:** The current `OpenAICompatibleAdapter` discards its config and only emits text/`message_stop`, so it cannot yet trigger advisor interception. This must be fixed before any OpenAI-agent advisor claim, and can run in parallel with Phase 6 after Phase 1.
**Delivers:** `from_config()` consuming validated `base_url`/`api_key_env`, OpenAI tool-call stream-event normalization, versioned DeepSeek/OpenRouter/GLM presets, per-preset fake-provider capability matrices, registry fail-closed negative tests.
**Addresses:** Provider presets table stake; preset capability-matrix differentiator.
**Avoids:** Silent capability degradation, config-bypass SSRF/credential-routing, OpenRouter implicit routing (Pitfall 5).

### Phase 6: OpenAI Chat Completions Ingress/Egress
**Rationale:** Builds on the shared seam (Phase 1) and validated adapter (Phase 5). The most fixture-heavy phase.
**Delivers:** `ingress/chat_completions.py` request translator, non-stream + SSE serializers, OpenAI-shaped errors, golden fixtures for multi-tool-call / fragmented arguments / `content: null` / `role: tool` / usage-only final chunk / terminal ordering.
**Addresses:** Chat Completions table stakes; single-canonical-transcript dual-ingress differentiator.
**Avoids:** Anthropic/internal-marker leakage, terminal-order bugs, tool-call ID loss (Pitfalls 1, 2).

### Phase 7: Advisor High-Fidelity Schema Policy
**Rationale:** Safest after both tool-translation surfaces exist; must not fork orchestration.
**Delivers:** `AdvisorSchemaPolicy(mode="behavioral" | "high_fidelity")` extracted from `_advisor_tool_definition()`, strict-subset high-fidelity opt-in, versioned fixtures for both modes through both ingresses.
**Addresses:** High-fidelity advisor mode differentiator.
**Avoids:** Schema-mode orchestration fork, v1 golden drift, beta-field leakage (Pitfall 6).

### Phase 8: Package CLI + Agent Acceptance
**Rationale:** Packaging surfaces all prior work; acceptance is the proof of compatibility claims.
**Delivers:** `[project.scripts]` `init`/`serve`/`validate-config`/`smoke`, migrated offline launcher, `importlib.resources` packaging, **OpenCode** offline acceptance profile (with explicit model `limit.context`/`limit.output`), clean-temp-dir wheel/uvx CI, network-free smoke.
**Addresses:** Installable CLI table stake; OpenCode acceptance table stake; uvx zero-repo differentiator.
**Avoids:** Repo-tree dependency, init overwriting configs, network-gated release, OpenCode/Codex conflation (Pitfalls 7, 8).

### Phase Ordering Rationale
- Phases 1→2→3→4 are strictly ordered: seam → async port → SQLite → budget, because hard per-session budget needs durable atomic accounting, and persistence must not be bolted onto the in-memory ledger.
- Phases 5 and 6 share the dependency on Phase 1 and may overlap in implementation, but acceptance cannot claim OpenAI-agent advisor behavior until Phase 5's tool-call normalization is verified.
- Phase 7 follows 5+6 so both tool-translation surfaces exist before schema policy is extracted.
- Phase 8 closes the loop and produces the installable artifact + acceptance evidence; Codex acceptance is explicitly **out** of v2.0.
- Every phase keeps the v1 168-test suite green as an exit criterion.

### Research Flags

**Needs deeper research during planning (`/gsd:plan-phase --research-phase`):**
- **Phase 6 (OpenAI ingress):** The OpenAI API reference page returned HTTP 403 in the research environment; exact stream-terminal and `stream_options.include_usage` empty-choices behavior must be frozen by golden fixtures before implementation. Exact `finish_reason` enum and tool-call fragment semantics need a contract spike.
- **Phase 4 (budget):** Mid-stream terminal contract differs per client contract; needs per-ingress fixture research to lock pre-stream 429 vs mid-stream terminal frame ordering.
- **Phase 5 (presets):** DeepSeek/OpenRouter/GLM reasoning/tool-stream/usage fields drift by model and provider; needs a per-preset capability-matrix spike against current provider docs.

**Standard patterns (skip research-phase):**
- **Phase 1 (gateway seam):** established refactor of existing code; repo integration points already mapped.
- **Phase 2/3 (storage port + SQLite):** well-documented aiosqlite/FastAPI lifespan patterns.
- **Phase 8 (packaging):** standard PEP 621 console-script + Hatchling.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | Only one new dependency (`aiosqlite`); all else locked at v1 versions with verified integration points. |
| Features | MEDIUM | OpenAI/OpenCode/Codex compatibility subset rests on public docs; Codex scope specifically uncertain (Responses-only `wire_api`). |
| Architecture | HIGH | Grounded in direct reads of current repo files (`ingress/messages.py`, `services/messages.py`, `adapters/openai_compatible.py`, etc.). |
| Pitfalls | HIGH | Repo facts + official protocol docs (OpenAI/OpenRouter/OpenCode/Codex/FastAPI/aiosqlite). |

**Overall confidence:** HIGH

### Gaps to Address

- **Codex support scope:** Current Codex docs list `responses` as the only custom-provider `wire_api`, and provider config must be user-level (not project-overridable). Needs a Responses-wire spike before any Codex commitment; keep v2.0 claim to OpenCode only.
- **OpenAI stream wire details:** Reference page was 403-blocked; terminal chunk/usage/`[DONE]` ordering and `include_usage` empty-choices must be locked by golden fixtures during Phase 6 planning.
- **Provider capability drift:** DeepSeek/OpenRouter/GLM reasoning/tool-stream/usage fields vary by model and provider; capabilities must be asserted from per-preset fixtures, not assumed.
- **Multi-worker SQLite:** v2.0 assumes a single FastAPI process; multiple uvicorn workers sharing one SQLite file is untested (WAL/busy-timeout) — out of scope but documented as the first scaling bottleneck.

## Sources

### Primary (HIGH confidence)
- OpenAI Chat Completions API reference (via Context7) — `POST /chat/completions`, `finish_reason` values, `delta`, `stream_options.include_usage` final-chunk behavior.
- FastAPI lifespan/SSE/StreamingResponse documentation — `EventSourceResponse`, `asynccontextmanager` lifespan, async-generator cancellation.
- aiosqlite documentation + repo — one worker thread / queued operations per connection, explicit commit/rollback.
- OpenCode providers documentation — `@ai-sdk/openai-compatible` over `/v1/chat/completions`, custom model `limit.context`/`limit.output`.
- OpenRouter API overview / streaming / provider-routing documentation — OpenAI-compatible endpoint, SSE, pre-stream JSON error vs 200 + error SSE + `finish_reason: error`, `max_price`.
- DeepSeek API documentation, GLM OpenAI-compatible introduction — base endpoints, Bearer auth, stream/tool calling.
- Codex config reference — `model_providers.*`, `base_url`, auth/header, user-level scope, `responses` as only supported custom `wire_api`.
- Repository source reads (2026-07-23): `app.py`, `ingress/messages.py`, `services/messages.py`, `services/streaming.py`, `ledger/session.py`, `usage/aggregation.py`, `adapters/openai_compatible.py`, `adapters/registry.py`, `config/settings.py`, `cli.py`, `scripts/smoke_offline.py`, `pyproject.toml`.

### Secondary (MEDIUM confidence)
- LiteLLM cost-tracking/budget documentation — supports pre-call reservation + `429 budget_exceeded`; exact locked-version behavior needs fake-adapter verification.
- Typer 0.27.0 / uv tools docs — evaluated and intentionally not adopted; `uvx` console-script mechanism needs wheel-install verification.

---
*Research completed: 2026-07-23*
*Ready for roadmap: yes*
