# Architecture Research

**Domain:** 面向 Coding Agent 的本地多协议 LLM advisor-orchestrating gateway（v2.0 增量架构）
**Researched:** 2026-07-23
**Confidence:** HIGH（仓库集成点）/ MEDIUM（OpenAI 客户端的具体兼容子集需以 Codex/OpenCode fixture 验证）

## Executive Recommendation

v2.0 应保留单一 FastAPI 进程、单一 provider adapter boundary 与单一 canonical transcript / advisor orchestration 内核；新增的 OpenAI Chat Completions 支持必须做成**协议 ingress translator + protocol egress renderer**，而不是在 `services/` 或 `orchestration/` 内分叉为第二套 OpenAI 业务流。路由层负责将每种客户协议转换为一个明确的 gateway-internal request contract；服务层、adapter registry、canonical transcript、usage/budget 与 ledger 都只处理该内部 contract。

当前 Anthropic 路径确实仍有 HTTP schema 与服务耦合：`ingress/messages.py` 调用 `services/messages.py`，streaming 直接构建 `AdapterMessageRequest` 并调用 `orchestrate_stream`。v2.0 首个结构性改动应是提取共享的 `GatewayRequest` / `GatewayResponse` 和 `GatewayStreamEvent` service seam；随后让 Anthropic ingress 成为第一个 translator，OpenAI ingress 为第二个 translator。这样可以防止 `/v1/chat/completions` 的 `choices`、`finish_reason`、`tool_calls` 语义渗透进现有 orchestration。

持久化不应让 SQLite 表或 `aiosqlite` 类型泄漏进 ingress/orchestration。将当前同步、进程内的 `SessionLedger` 替换为 async `SessionStore` protocol，并提供 `MemorySessionStore`（测试及显式 ephemeral 模式）与默认 `SQLiteSessionStore`。SQLite 连接由 FastAPI lifespan 管理；官方 FastAPI 文档明确建议 lifespan 管理启动/关闭资源，aiosqlite 每连接使用一个排队的 worker thread，因此单实例本地 gateway 的单写者/短事务模式合理，但不要把长 streaming 生命周期包进事务。

硬 budget enforcement 必须是 gateway service 的明确 policy，而不是 usage object 的一个布尔值。它需要两个检查点：provider dispatch 前的可拒绝 gate，以及 streaming 每个 usage-bearing event / advisor 子调用完成后的 cutoff gate。由于 token usage 常在 provider 结束时才可知，所谓 mid-stream hard cutoff 只能在已收到可计量 usage 时精确执行；实现必须同时用 request `max_tokens` 做预留或上游输出上限，且将强制中止映射为各 ingress 自己的错误或终止帧。

## Standard Architecture

### System Overview

```text
                         Client protocol boundary
┌──────────────────────────────────────────────────────────────────────────┐
│ Claude Code                         Codex / OpenCode                      │
│ POST /v1/messages                   POST /v1/chat/completions             │
└───────────────┬──────────────────────────────────────────┬───────────────┘
                │                                          │
┌───────────────▼──────────────────────────────────────────▼───────────────┐
│ ingress/                                                                  │
│ messages.py (modified translator)      chat_completions.py (new translator)│
│ auth, request ID, allowlisted headers, protocol-local validation/errors    │
└───────────────┬──────────────────────────────────────────┬───────────────┘
                │        GatewayRequest / CanonicalTranscript               │
┌───────────────▼──────────────────────────────────────────────────────────┐
│ services/ + orchestration/                                                 │
│ route resolution → validation → BudgetPolicy → executor/advisor workflow  │
│ UsageAggregator → finalized turn record                                    │
│ Protocol-agnostic; never emits Anthropic or OpenAI wire JSON               │
└───────────────┬────────────────────────────┬─────────────────────────────┘
                │                            │
┌───────────────▼──────────────┐  ┌──────────▼─────────────────────────────┐
│ adapters/                     │  │ ledger/                                │
│ registry dual-gate            │  │ SessionStore protocol                  │
│ AnthropicAdapter              │  │ MemorySessionStore / SQLiteSessionStore│
│ OpenAICompatibleAdapter       │  │ safe transcript + finalized usage      │
└───────────────┬──────────────┘  └────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────────────────┐
│ provider APIs: Anthropic, DeepSeek, OpenRouter, GLM via config-owned URLs │
└──────────────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities and Real Integration Points

| Component | v2.0 action | Responsibility | Existing anchor / proposed location |
|---|---|---|---|
| App factory | Modify | Register both ingress routes; construct store/policy; use lifespan to open/close persistent resources. | `src/llm_gateway_advisor/app.py` |
| Anthropic ingress | Modify | Translate Messages request into internal request; render existing Messages JSON/SSE errors/events. Retain auth/header allowlist behavior. | `src/llm_gateway_advisor/ingress/messages.py` |
| OpenAI ingress | New | Validate Chat Completions subset, derive same safe identity, translate messages/tools to canonical form, render OpenAI completion/`chat.completion.chunk` SSE and OpenAI error envelopes. | `src/llm_gateway_advisor/ingress/chat_completions.py` |
| Ingress shared helpers | New | Request ID, authentication, forwarded-header allowlist, ledger identity, protocol-neutral exception classification; keep protocol serializers separate. | `src/llm_gateway_advisor/ingress/common.py` |
| Internal request/workflow service | New / extract | Own route resolution, transcript construction/validation, adapter capability checks, executor request creation, usage finalization and budget calls. | Extract from `services/messages.py` and streaming setup in `ingress/messages.py`, e.g. `services/gateway.py` |
| Non-stream response service | Modify | Accept internal request rather than `MessagesRequest`; return normalized adapter/canonical result, not a `MessagesResponse`. | `src/llm_gateway_advisor/services/messages.py` |
| Streaming orchestration | Modify | Receive budget controller and emit protocol-neutral normalized events / terminal reason; persist only after a finalized terminal outcome. | `src/llm_gateway_advisor/services/streaming.py` |
| Transcript conversion | Modify | Add explicit OpenAI chat-message and tool-call conversion functions, preserving ordered blocks and IDs. Do not overload generic `_content_to_blocks` with protocol guessing. | `src/llm_gateway_advisor/transcript/conversion.py`, `models.py`, `validation.py` |
| Advisor schema policy | New | Centralize injected advisor tool definition plus request/response compatibility mode; provider request builder consumes policy result. | `src/llm_gateway_advisor/orchestration/advisor_schema.py` |
| Adapter contract | Modify | Extend normalized stream events/content blocks as needed for tool calls, tool-call argument deltas, finish reasons and upstream cancellation. | `src/llm_gateway_advisor/adapters/base.py` |
| OpenAI-compatible adapter | Modify | Honor config-owned `base_url` / `api_key_env` and normalize tool-call response/stream events. Current implementation only forwards model/messages/basic generation fields and maps text or `message_stop`; it cannot currently drive advisor tool interception. | `src/llm_gateway_advisor/adapters/openai_compatible.py` |
| Registry/config | Modify | Keep config + registry fail-closed gate. Validate named provider presets and storage/budget/schema/ingress settings. | `adapters/registry.py`, `config/settings.py`, `config/validate.py`, `config/gateway.example.yaml` |
| Session storage | Replace / add | Async persistence seam; no raw headers or raw provider payloads. | Replace extension of `ledger/session.py`; add `ledger/base.py`, `ledger/memory.py`, `ledger/sqlite.py` |
| Budget control | New | Policy, reservations/remaining budget calculation, event accounting, cutoff decision/audit metadata. | `usage/budget.py`, extending `usage/aggregation.py` |
| CLI / package | Modify | Installable `llm-gateway-advisor` command with `serve`, `validate-config`, `smoke`; explicit config discovery/override. | `cli.py`, `pyproject.toml`; migrate behavior from `scripts/smoke_offline.py` |
| Acceptance fixtures | New / modify | OpenAI request/response/SSE golden contracts and Codex/OpenCode smoke profiles reuse fake adapter. | `tests/fixtures/chat_completions/`, `tests/test_chat_completions_*.py`, extend `scripts/smoke_offline.py` or package smoke command |

## Recommended Project Structure

```text
src/llm_gateway_advisor/
├── app.py                         # Factory, lifespan, route registration
├── cli.py                         # serve / validate-config / smoke command dispatch
├── ingress/
│   ├── common.py                  # Auth, IDs, allowed headers, identity helpers
│   ├── messages.py                # Anthropic protocol translator/renderer
│   ├── chat_completions.py        # OpenAI protocol translator/renderer
│   └── errors.py                  # Internal error taxonomy only, if possible
├── services/
│   ├── gateway.py                 # Protocol-neutral request execution facade
│   ├── messages.py                # Non-stream normalized execution helper
│   └── streaming.py               # Advisor workflow plus cutoff collaboration
├── transcript/
│   ├── models.py                  # Canonical transcript remains system of record
│   ├── conversion.py              # Explicit protocol ↔ canonical mappings
│   └── validation.py
├── orchestration/
│   ├── advisor_schema.py          # Behavioral/high-fidelity schema policy
│   └── ...                        # Existing graph/state/checkpoint files
├── ledger/
│   ├── base.py                    # Async SessionStore protocol and safe records
│   ├── memory.py                  # Existing bounded process-local behavior
│   ├── sqlite.py                  # Default persistent local backend/migrations
│   └── session.py                 # Compatibility exports only, then retire
├── usage/
│   ├── aggregation.py             # Existing provider usage normalization/totals
│   └── budget.py                  # Enforcement policy and decisions
└── adapters/                      # Existing provider boundary and registry
```

The boundary is deliberately small: ingress owns client wire compatibility; `services/gateway.py` owns lifecycle sequencing; adapters own upstream compatibility; `ledger` owns storage implementation; `usage/budget.py` owns enforcement decisions. The existing LangGraph declaration (`orchestration/graph.py`) is only a contract descriptor today, while the live state machine is `services/streaming.py`; do not move work into LangGraph merely because the dependency exists. A graph migration is out of scope unless it directly improves a v2.0 feature.

## Architectural Patterns

### Pattern 1: Protocol translation at both edges

**What:** Each ingress maps its wire schema to canonical messages and a small `GatewayRequest`; the workflow returns canonical/adapter-normalized results; each ingress renders its own protocol response. Internal code does not branch on `"anthropic"` vs `"openai"`.

**When to use:** Always for `/v1/messages` and `/v1/chat/completions`, including errors and SSE.

**Trade-offs:** Adds translators and fixture matrices, but prevents duplicated advisor, budget, ledger, registry, and security flows. The simpler alternative—calling current services from a new OpenAI route and translating only at the end—appears faster but keeps `MessagesRequest` and Anthropic SSE event shapes embedded in shared logic, causing divergence on budget and tool calls.

```python
@dataclass(frozen=True, slots=True)
class GatewayRequest:
    request_id: str
    client_model_alias: str
    transcript: CanonicalTranscript
    system: str | list[dict[str, object]] | None
    max_tokens: int | None
    stream: bool
    protocol: Literal["anthropic_messages", "openai_chat_completions"]
    session_identity: Mapping[str, str]
    forwarded_headers: Mapping[str, str]
```

The `protocol` value is retained only for boundary response policy (for example, budget error renderer), not to choose provider behavior. A separate serializer accepts the normalized result/event and produces its wire representation.

### Pattern 2: Async port-and-adapter persistence

**What:** Replace calls such as `ledger.append_finalized(...)` with awaited `SessionStore` methods. The application depends on a protocol that exposes identity resolution, budget/accounting snapshot lookup, finalized turn append, and close; SQLite is one implementation.

**When to use:** Persistent session recovery and durable per-session budget accounting.

**Trade-offs:** All existing ledger callers become async and storage failure semantics must be designed. This is preferable to adding file I/O inside the current `SessionLedger`, because a process-local dict cannot give restart recovery or cross-request transactional accounting.

Suggested minimum durable model:

- `sessions`: stable `lookup_key` (derived exclusively from configured body metadata/user fields), generated gateway session ID, timestamps, schema version.
- `turns`: monotonic turn number, safe canonical transcript JSON or separate normalized message/block rows, normalized usage/budget snapshots, terminal status, provider role metadata.
- Optional `budget_reservations`: session/request ID, reserved/consumed units, status. This is required if multiple requests may concurrently spend one session budget.

Use an atomic short transaction for `resolve-or-create session + reserve budget`; write finalized turn and settle/release its reservation in another short transaction. Never keep a SQLite transaction open while awaiting an upstream provider or yielding SSE. Persist canonical safe data only: `LedgerEntry.record_turn()` currently deliberately discards raw headers and provider payloads, and the persistent implementation must retain that boundary.

FastAPI lifecycle should own opening/closing the store. Official FastAPI documentation supports `asynccontextmanager` lifespan for resource initialization and cleanup; aiosqlite serializes operations through a queue per connection. For the local single-process target this supports a single connection/small pool and WAL migration evaluation, but deployment with multiple worker processes needs an explicit follow-up test because SQLite write contention, not Python async syntax, becomes the limit.

### Pattern 3: Budget as a two-stage policy with protocol renderers

**What:** `BudgetPolicy` calculates an allow/reject/cutoff decision against durable prior usage plus an in-flight reservation. `UsageAggregator` remains a factual collector; it must not itself decide policy. `BudgetController` passed into execution/orchestration observes actual usage and exposes a `should_cut_off()` result.

**When to use:** All executor and advisor provider calls. Advisor calls must count against the same request/session budget before they are dispatched.

**Trade-offs:** Exact dollar/token enforcement is impossible where the provider emits no timely usage data; pre-reserving `max_tokens` may reject requests that would have spent less. This is the only honest hard-limit design: document accounting unit and conservative reservation behavior instead of claiming arbitrary mid-stream precision.

```text
Ingress translator
  → session store atomically resolves session and reserves worst-case allowance
  → BudgetPolicy preflight: reject before executor/advisor dispatch if insufficient
  → executor/advisor calls report usage to UsageAggregator + BudgetController
  → controller observes threshold on streamed usage-bearing events
  → stop reading / close upstream stream, finalize a budget-cutoff terminal result
  → settle actual usage or keep conservative charge; append durable terminal turn
  → ingress renderer emits its protocol's pre-stream error or terminal stream form
```

Pre-stream rejection can use HTTP 429 (or the documented protocol-compatible budget error type) on both protocols. After HTTP streaming starts, a status cannot change: Anthropic must yield a valid terminal SSE error/stop sequence compatible with its contract, and OpenAI must yield an error-compatible SSE chunk/terminal `[DONE]` sequence according to the specifically tested client contract. Do not emit Anthropic `event: error` JSON to OpenAI clients or assume all clients interpret an OpenAI `error` SSE data frame identically. Golden fixtures must lock these choices.

### Pattern 4: Schema policy, not scattered compatibility flags

**What:** `AdvisorSchemaPolicy(mode="behavioral" | "high_fidelity")` owns the injected tool descriptor and any intercept/render rules required by the selected mode. Existing `_advisor_tool_definition()` is the extraction point; the builder in `_create_streaming_response()` is its current only consumer.

**When to use:** Every streaming executor request that enables advisor orchestration.

**Trade-offs:** A mode preserves v1 behavior and makes high-fidelity opt-in testable, but the two shapes must share semantic validation and result injection. Do not fork `orchestrate_stream`; only the provider request metadata and compatible tool-call normalization should vary.

## Data Flow

### Non-streaming request flow

```text
Anthropic Messages request / OpenAI Chat Completions request
  → protocol validation + gateway authentication + safe header allowlist
  → protocol translator builds CanonicalTranscript and GatewayRequest
  → SessionStore resolve-or-create (body metadata/user only; no session header)
  → BudgetPolicy preflight and short reservation transaction
  → shared service resolves route alias + registry dual-gate + adapter capability
  → transcript_to_adapter_request → provider adapter.complete()
  → UsageAggregator + BudgetController settlement
  → SessionStore append finalized safe canonical turn
  → protocol-specific serializer emits MessagesResponse / chat.completion response
```

### Streaming advisor flow

```text
Protocol translator
  → shared service resolves executor/advisor route and validates capabilities
  → AdvisorSchemaPolicy injects advisor tool descriptor into executor request
  → executor adapter.stream() emits normalized AdapterStreamEvent sequence
  → orchestrate_stream detects canonical advisor tool call
  → hold executor stream → BudgetPolicy gate for advisor → advisor complete()
  → inject normalized tool result → resume executor stream
  → each usage-bearing event checks BudgetController
       ├─ below limit: protocol renderer writes normal SSE event/chunk
       └─ cutoff: close upstream iterator, persist cutoff terminal state,
                  renderer writes protocol-correct terminal event(s)
  → finalized turn / settlement is committed exactly once
```

### OpenAI protocol translation details

1. OpenAI `system`/`developer`, `user`, `assistant`, and `tool` chat messages map explicitly to `CanonicalMessage` plus ordered `CanonicalContentBlock`; preserve `tool_call_id` in the canonical correlation/tool-use field. Reject unsupported multimodal or response-format fields initially with an OpenAI-shaped error rather than silently dropping them.
2. OpenAI tool calls must normalize to the same semantic `content_block_start` / incremental argument / `content_block_stop` representation that `orchestrate_stream()` consumes. Current `OpenAICompatibleAdapter._stream_event_from_raw()` only returns a text delta or `message_stop`, so it cannot yet trigger advisor interception; add fixture-driven mapping before enabling OpenAI-agent advisor acceptance.
3. The egress renderer maps normalized text, tool-call and terminal events to Chat Completion chunk `choices[].delta` and a final `finish_reason`, then emits `[DONE]`. It must maintain a per-request chunk ID/index and never expose internal marker events (`advisor_hold`, `advisor_result_injected`, `executor_resume`), consistent with the existing `_is_internal_marker()` behavior.
4. Incoming user-owned tools are not automatically a v2.0 feature. Decide and document the supported subset. If advisor injection coexists with user tools, namespacing/reserved-name validation must reject collision with the gateway-reserved advisor tool before provider dispatch.

## Provider Presets

Provider presets are configuration presets, not new adapter classes: DeepSeek, OpenRouter and GLM should select `adapter: openai_compatible` and define provider-owned `base_url`, `api_key_env`, model naming and capability overrides. The existing registry (`adapters/registry.py`) already has the intended two gates—settings `enabled` plus allowed adapter factory—and should remain fail-closed.

However, `OpenAICompatibleAdapter.from_config()` currently discards its configuration and `_request_kwargs()` reads only generic `LITELLM_OPENAI_COMPATIBLE_API_KEY` / `OPENAI_COMPATIBLE_API_KEY`; this must be changed before a preset is real. It should consume only validated provider config, resolve the declared secret env var at runtime, pass the config-owned endpoint/model options to LiteLLM, and never accept an endpoint or credential override from inbound client JSON/headers. Add a fixture capability matrix per preset for non-streaming, streaming, usage and tool calls; missing tool-call stream support must fail at registry capability check rather than corrupt advisor event order.

## Packaging and CLI

`pyproject.toml` has a build backend but no `[project.scripts]`; `cli.py` implements only `validate-config`; `scripts/smoke_offline.py` owns an independent argparse/uvicorn entrypoint. Consolidate under one installed command, for example:

```text
llm-gateway-advisor serve [--config PATH] [--host HOST] [--port PORT]
llm-gateway-advisor validate-config [PATH]
llm-gateway-advisor smoke [--protocol anthropic|openai|all] [--offline]
```

Add `[project.scripts]` mapping to `llm_gateway_advisor.cli:main`. Configuration discovery should have deterministic precedence: explicit `--config`, then documented environment variable, then documented project/local default; preserve the current example config as an example, not an invisible install-time dependency based on `Path(__file__).parents[3]`. `serve` owns `load_settings` and `create_app`; `smoke` reuses injectable fake adapters and protocol fixtures rather than duplicating business logic. Preserve the current rule that fake adapters are Python-injected only, never YAML-selectable.

## Suggested Build Order

1. **Establish shared internal gateway seam and test baseline.** Extract route/canonical transcript/capability/request construction from `ingress/messages.py` and `services/messages.py`; make the existing Anthropic test suite pass unchanged. Introduce protocol-specific serialization interfaces but keep only Anthropic active. This removes the primary coupling before feature breadth.
2. **Introduce async storage port plus memory compatibility backend.** Change live callers in non-streaming and `orchestrate_stream()` to await a `SessionStore`; retain `MemorySessionStore` semantics and fixtures. Define safe persisted schema, migration/version policy and app lifespan. This is prerequisite infrastructure for restart recovery and reliable session budget accounting.
3. **Ship SQLite default persistence and recovery tests.** Implement short transactional SQLite operations, config backend/path, startup migration, restart/reopen fixture tests, and storage failure policy. Do not add budget concurrency based on an in-memory ledger.
4. **Implement budget policy/enforcement on the shared workflow.** Add preflight reserve/reject and post-call accounting first; add streaming cutoff only with exact fixture-defined terminal behavior. Cover executor, advisor and missing/delayed usage. This order avoids a protocol-specific budget fork.
5. **Complete OpenAI-compatible provider preset correctness.** Make validated `base_url`/secret configuration effective, normalize OpenAI tool calls and stream events, and fixture-test DeepSeek/OpenRouter/GLM presets through the existing adapter registry gates. This is a dependency of reliable OpenAI advisor orchestration, even though the HTTP OpenAI ingress can be developed in parallel after step 1.
6. **Add OpenAI Chat Completions ingress/egress.** Build OpenAI request translators, non-stream and streaming serializers, OpenAI-shaped errors, and test tool-call/advisor/budget paths against fake adapter golden fixtures. Keep user-tool support narrowly specified.
7. **Add advisor high-fidelity schema policy.** Extract existing tool definition, introduce behavioral default/high-fidelity opt-in, test both through both ingresses and supported provider families. The policy is safer after both tool translation surfaces exist.
8. **Finish package CLI and agent acceptance.** Expose `serve`, `validate-config`, `smoke`, migrate the offline launcher behavior, and add Codex/OpenCode protocol-specific smoke profiles. Run package-install/uvx verification plus all fixture replay tests.

Steps 5 and 6 may have implementation overlap after step 1, but acceptance must not claim Codex/OpenCode advisor behavior until OpenAI adapter tool-call normalization is verified. Steps 2–4 should remain ordered because hard per-session budget behavior needs durable atomic accounting; a request-only limit can be delivered earlier only if requirements explicitly allow that narrower semantics.

## Anti-Patterns

### Add an OpenAI route that calls the Anthropic route/service contract

**What people do:** Parse a Chat Completions payload, manufacture a `MessagesRequest`, call `create_message()` or `handle_messages_create()`, then reshape the final JSON.

**Why it is wrong:** It imports Anthropic schema validation, error envelope, metadata assumptions and SSE events into OpenAI compatibility. It also cannot correctly translate tool-call argument deltas or streaming cutoff behavior.

**Do this instead:** Translate at ingress into a stable internal request and use separate egress renderers.

### Persist the current `SessionLedger` dictionary with incidental file writes

**What people do:** Serialize `entries` after every mutation or add SQLite operations to `LedgerEntry`.

**Why it is wrong:** It mixes persistence concerns into a domain record, has no transaction/reservation model for concurrent budget spending, and risks writing unsafe/raw values.

**Do this instead:** Use async `SessionStore` port with safe schema, short transactions, memory test backend, and app-lifespan owned SQLite implementation.

### Claim exact streaming cutoff without real-time usage

**What people do:** Check `UsageAggregator.summary()` after the stream ends and call it hard enforcement.

**Why it is wrong:** The client already received overspend. Many providers only emit usage on final chunks.

**Do this instead:** Preflight reserve using configured limits/max output, observe runtime usage where available, abort upstream when the policy can prove exhaustion, and document conservative/missing-usage behavior.

### Let presets bypass config/registry gates

**What people do:** Branch on a user-supplied provider/base URL in the ingress or add arbitrary LiteLLM model strings without validated provider configuration.

**Why it is wrong:** It defeats v1's config-owned target authority and creates SSRF/credential-routing risks.

**Do this instead:** Keep named provider entries, validate preset fields, and use the existing fail-closed adapter registry.

### Add high-fidelity advisor mode by forking streaming orchestration

**What people do:** Copy `orchestrate_stream()` for each schema mode or ingress.

**Why it is wrong:** Event ordering, injected block indexes, malformed JSON handling, usage and budget fixes will drift.

**Do this instead:** Policy-select the injected schema and normalization rules, then feed one canonical event workflow.

## Scaling Considerations

| Scale | Architecture adjustment |
|---|---|
| Single developer / local daemon | One FastAPI process, aiosqlite store, bounded session data, short writes, fixture-first smoke tests. This is v2.0's intended form. |
| Small team / several local processes | Give each process a separate DB path or test SQLite WAL/busy-timeout behavior explicitly; avoid sharing a local SQLite file casually across uvicorn workers. |
| Hosted/multi-instance product | Out of v2.0 scope. Replace SQLite store with a shared transactional database and introduce distributed request/session budget coordination before claiming cross-instance enforcement. |

The first operational bottleneck is SQLite writer contention if multiple processes share one file; the second is upstream streaming capacity/connection lifetime. Neither warrants splitting the monolith in v2.0. Preserve the adapter/service/store seams so a backend replacement later is localized.

## Sources

- Repository source: `src/llm_gateway_advisor/app.py`, `ingress/messages.py`, `services/messages.py`, `services/streaming.py`, `ledger/session.py`, `usage/aggregation.py`, `adapters/openai_compatible.py`, `adapters/registry.py`, `config/settings.py`, `cli.py`, `scripts/smoke_offline.py` (read 2026-07-23).
- FastAPI official documentation, lifecycle via `asynccontextmanager` lifespan and lifespan testing: https://fastapi.tiangolo.com/advanced/events and https://fastapi.tiangolo.com/advanced/testing-events (HIGH).
- aiosqlite official project/docs, one worker thread and queued operations per connection; transaction commit/rollback behavior: https://github.com/omnilib/aiosqlite and https://aiosqlite.omnilib.dev/ (HIGH).

---
*Architecture research for: llm-gateway-advisor v2.0 Production-Ready Multi-Agent Gateway*
*Researched: 2026-07-23*
