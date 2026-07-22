# Phase 7: Hard Budget Enforcement - Research

**Researched:** 2026-07-23  
**Domain:** Session-scoped token-budget reservation, durable settlement, and Anthropic Messages SSE failure semantics  
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

### Enforcement 架构（来自研究，非可选）
- 两段式：preflight reservation（可拒绝，尚未开流时 429）+ 运行时观测 cutoff（可证明耗尽时停止调度新调用）。不承诺精确 mid-stream token cutoff。
- `UsageAggregator` 只记事实；`BudgetPolicy` 基于 durable snapshot + reservation + observed usage 做决策 —— 职责分离。
- settlement 以 request ID 为幂等 key；provisional vs final per call ID 对账，不盲加；retry 有上限。
- 预算记账走 Phase 6 的 durable store，事务短小原子；provider await/SSE yield 不在事务内。
- 流中 cutoff：以协议合法 terminal error frame 结束（Anthropic SSE error event），持久化 `budget_exceeded_mid_stream` 结构化事件，绝不 emit 成功的 `message_stop` 语义伪装。

### 配置
- `enforcement_enabled` 默认 False（v1 行为不变）；session 级预算额度可配置；`validate-config` 校验。

### Claude's Discretion
模块命名（建议 `usage/budget.py`）、reservation 估算策略、错误 envelope 细节在遵循研究与既有 error taxonomy 约定下自行决定。

### Deferred Ideas (OUT OF SCOPE)

- OpenAI ingress 的 429/terminal frame 渲染（Phase 9）。
- 精确 token-level mid-stream cutoff（明确拒绝，anti-feature）。
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| BUDG-01 | 可配置 session 级硬预算，enforcement 默认关闭，`validate-config` 校验。 | `BudgetConfig` 的 Pydantic 约束、配置样例、CLI dry-run 测试和 disabled fast path。 |
| BUDG-02 | 耗尽的 pre-stream 请求返回 HTTP 429 和稳定 `budget_exceeded`，各 ingress 采用正确 error shape。 | shared workflow preflight；本阶段的 Anthropic renderer 使用既有 envelope；Phase 9 映射 OpenAI renderer。 |
| BUDG-03 | reservation + 幂等 settlement；executor/advisor/retry 共享预算，含 usage 延迟或缺失。 | durable store 的原子 reserve/finalize port、确定性 call ID、fake-adapter 情景矩阵。 |
| BUDG-04 | 流中耗尽时停止新 provider 调度、以合法 terminal error frame 结束并记录，不伪装成功。 | `BudgetController` 在 event loop 和 advisor dispatch 前的 gate；Anthropic `event:error` fixture、终止事件和持久化记录。 |
</phase_requirements>

## Summary

本阶段不引入新的 runtime package；应在现有的 protocol-neutral `services/gateway.py` 中加入一个独立的 `BudgetPolicy`，并扩展 Phase 6 的 `SessionStore` 为原子、耐重启的预算事实来源。[VERIFIED: codebase `pyproject.toml`, `services/gateway.py`, `ledger/base.py`, `ledger/sqlite.py`] 预算必须按 **每个 provider dispatch** 预留，而不是仅在最终 executor response 记一次：流式 executor 在 stream 创建前预留，advisor 在其 tool-use 完整、但 `advisor_adapter.complete()` 之前预留，任何 gateway-managed retry 也取得独立 call ID 与 reservation。[VERIFIED: codebase `services/gateway.py`, `services/streaming.py`]

“硬”在这里应明确为“不会在 durable、原子判定已无可分配预算后再调度新的 provider 调用”；它不是 provider 已在生成时的逐 token 物理限流。[CITED: https://platform.claude.com/docs/en/api/messages-streaming] Anthropic usage 会在 `message_delta` 中以 cumulative count 出现，且 provider usage 可能缺失；因此不可承诺精确的流中 token cutoff。[CITED: https://platform.claude.com/docs/en/api/messages-streaming] [VERIFIED: codebase `usage/aggregation.py`]

**Primary recommendation:** 新建 `usage/budget.py`（policy/controller/data contracts），将 `SessionStore` 扩展为 transaction-backed budget reservation/settlement port；在 shared gateway 的 executor/advisor dispatch 前调用它，并为已经开始的 Anthropic stream 渲染唯一、最终的 `event: error` `budget_exceeded` frame，后面绝不追加 `message_delta` 或 `message_stop`。

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Budget config validation/default-off | API / Backend | CLI | `Settings`/Pydantic owns typed input；`validate-config` only performs offline semantic validation. [VERIFIED: codebase `config/settings.py`, `config/validate.py`, `cli.py`] |
| Atomic session reservation/settlement | Database / Storage | API / Backend | SQLite transaction owns concurrent durable state; policy requests the atomic operation and never holds it across provider I/O. [VERIFIED: codebase `ledger/sqlite.py`] |
| Dispatch admission and runtime cutoff | API / Backend | Database / Storage | Gateway/orchestration knows when an executor, advisor, or retry will be called; store supplies the authoritative budget decision. [VERIFIED: codebase `services/gateway.py`, `services/streaming.py`] |
| Pre-stream HTTP 429 rendering | Frontend Server (SSR) / API ingress | API / Backend | `ingress/messages.py` can still raise `GatewayError` before constructing `EventSourceResponse`; its renderer owns Anthropic wire shape. [VERIFIED: codebase `ingress/messages.py`, `ingress/errors.py`] |
| Started-stream terminal error frame | Frontend Server (SSR) / API ingress | API / Backend | Once the HTTP status is 200, only the SSE renderer can communicate terminal failure; shared workflow emits a neutral terminal failure event. [CITED: https://platform.claude.com/docs/en/api/errors] [VERIFIED: codebase `ingress/messages.py`] |
| Audit records and redaction | Database / Storage | API / Backend | The durable store must retain safe status, IDs, reservations and settlement values, while existing safe-record filtering remains the redaction boundary. [VERIFIED: codebase `ledger/base.py`, `ledger/sqlite.py`] |

## Standard Stack

### Core

| Library / component | Version | Purpose | Why Standard |
|---------------------|---------|---------|--------------|
| Python stdlib dataclasses / protocols | Python 3.14.6 available | Frozen budget contracts and async `SessionStore` methods. | The project already uses frozen slots dataclasses and a `runtime_checkable` async protocol; no framework addition is required. [VERIFIED: codebase `services/gateway.py`, `ledger/base.py`; local environment probe] |
| `aiosqlite` | `0.22.1` locked | Durable reservation/finalization transaction in the default SQLite ledger. | It is already installed/locked and backs Phase 6 `SQLiteSessionStore`; reuse it rather than adding an ORM. [VERIFIED: codebase `pyproject.toml`, `ledger/sqlite.py`] |
| FastAPI + `fastapi.sse.EventSourceResponse` | existing locked dependency | Pre-stream JSON 429 vs started-stream Anthropic SSE error boundary. | Existing ingress already returns `EventSourceResponse` from an async generator. [VERIFIED: codebase `ingress/messages.py`, `pyproject.toml`] |

### Supporting

| Library / component | Version | Purpose | When to Use |
|---------------------|---------|---------|-------------|
| Pydantic / Pydantic Settings | existing locked dependency | Validate `BudgetConfig` on config load. | Use for bounded/non-negative session budget fields and cross-field validation. [VERIFIED: codebase `config/settings.py`, `pyproject.toml`] |
| pytest + existing fake adapter fixtures | existing dev dependency | Deterministic lifecycle, retry, missing usage and stream terminal tests. | Use for all budget contract tests; tests must remain network-free. [VERIFIED: codebase `pyproject.toml`, `tests/conftest.py`] |
| structlog wrapper | existing locked dependency | Structured request/call/reservation/settlement/cutoff audit logs without payloads. | Emit IDs, status, token amounts and redacted reason only. [VERIFIED: codebase `observability/logging.py`, `services/gateway.py`] |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Explicit SQLite schema migration v2 | SQLAlchemy/Alembic | Rejected: requirements explicitly exclude ORM/Alembic and the existing store owns versioned DDL. [CITED: `.planning/REQUIREMENTS.md`] [VERIFIED: codebase `ledger/sqlite.py`] |
| Store-owned atomic reservation | Process-local `asyncio.Lock` / `UsageAggregator` totals | Rejected: it cannot give restart recovery or make SQLite state authoritative; `UsageAggregator` currently records facts only. [VERIFIED: codebase `usage/aggregation.py`, `ledger/memory.py`, `ledger/sqlite.py`] |
| New tokenizer/cost SDK estimate | max_tokens reservation in configured token units | Rejected for this phase: no configured tokenizer or authoritative per-model price catalog exists; adding one creates false precision and violates the no-new-dependency scope. [VERIFIED: codebase `pyproject.toml`, `config/settings.py`] |

**Installation:** No installation. This phase uses the already locked `aiosqlite==0.22.1`. [VERIFIED: codebase `pyproject.toml`]

## Architecture Patterns

### System Architecture Diagram

```text
Anthropic POST /v1/messages
          |
          | validate + resolve session identity
          v
shared gateway: BudgetPolicy.reserve(executor call)
          |                         |
          | accepted                +-- rejected before stream --> GatewayError(429, budget_exceeded)
          v                                                        |
 executor adapter dispatch                                           v
          |                                                    existing JSON error renderer
          v
 stream events ---> BudgetController.observe(usage) -----> normal Anthropic SSE renderer
          |                    |
          |                    +-- exhaustion known --> close upstream iterator
          |                                               persist terminal audit + settle/release
          |                                               emit neutral terminal-budget event
          |                                                         |
 advisor tool_use completed ----> BudgetPolicy.reserve(advisor call)  v
          |                    |                              `event: error` (final wire frame)
          |                    +-- rejected --> same terminal path
          v
 advisor non-stream dispatch
          |
          v
 per-call final / delayed usage --> BudgetPolicy.settle_once(request_id, call_id)
                                      |
                                      v
                              SessionStore atomic transaction
                              (SQLite default; memory test backend)
```

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── usage/
│   ├── aggregation.py       # factual provider usage only; do not make it a policy
│   └── budget.py            # BudgetPolicy, BudgetController, reservation/settlement contracts
├── ledger/
│   ├── base.py              # extend SessionStore with atomic budget methods
│   ├── memory.py            # deterministic test-compatible budget state
│   └── sqlite.py            # schema v2 + short reserve/settle transactions
├── services/
│   ├── gateway.py           # executor preflight + completion settlement integration
│   └── streaming.py         # advisor/retry preflight + observation/cutoff integration
├── ingress/
│   ├── errors.py            # stable BUDGET_EXCEEDED error taxonomy
│   └── messages.py          # pre-stream 429 and Anthropic terminal error rendering
└── config/
    ├── settings.py          # BudgetConfig defaults and field validation
    └── validate.py          # semantic diagnostics for enabled enforcement

tests/
├── test_budget_policy.py
├── test_budget_gateway.py
├── test_budget_store_memory.py
├── test_budget_store_sqlite.py
└── fixtures/streaming/stream-budget-exceeded-mid-stream.json
```

### Pattern 1: Policy facts and authority are separated

**What:** `UsageAggregator` continues to retain provider-reported facts, including `None` for unavailable usage. `BudgetPolicy` owns admission, reservation, reconciliation and cutoff decisions using a store snapshot. [VERIFIED: codebase `usage/aggregation.py`, `services/streaming.py`]

**When to use:** Every provider call, regardless of executor/advisor role or stream/non-stream form.

**Example:**

```python
# Source: repository conventions in services/gateway.py and usage/aggregation.py
reservation = await budget_policy.reserve(
    session_id=request.session_id,
    request_id=request.request_id,
    call_id="executor:0",
    estimated_output_tokens=request.max_tokens,
)
if not reservation.accepted:
    raise GatewayError(
        error_type=BUDGET_EXCEEDED,
        message="Session budget has been exhausted.",
        status_code=429,
        request_id=request.request_id,
    )

try:
    response = await adapter.complete(adapter_request)
except Exception:
    await budget_policy.settle_once(
        session_id=request.session_id,
        request_id=request.request_id,
        call_id="executor:0",
        observed_usage=None,
        outcome="failed_usage_unknown",
    )
    raise
else:
    aggregator.record("executor", provider, model, response.usage)
    await budget_policy.settle_once(
        session_id=request.session_id,
        request_id=request.request_id,
        call_id="executor:0",
        observed_usage=response.usage,
        outcome="completed",
    )
```

The exact contract field names are planner discretion, but the uniqueness scope must be `(gateway_session_id, request_id, call_id)`: one request can have executor, advisor and retry calls, while repeated cleanup of one call must be harmless. [ASSUMED]

### Pattern 2: One reservation per provider dispatch, not one per HTTP request

**What:** Use deterministic call IDs such as `executor:0`, `advisor:0`, `executor:retry:1`; each is reserved before its provider invocation and settled once. Retries are a new chargeable dispatch, not reuse of a prior reservation. [ASSUMED]

**When to use:** In `complete()` before `adapter.complete()`, in `stream()` before `executor_adapter.stream()`, and in `orchestrate_stream()` immediately before `advisor_adapter.complete()`; future retry code must use the same callback/policy, not bypass it. [VERIFIED: codebase `services/gateway.py`, `services/streaming.py`]

**Why:** Existing stream orchestration waits for an advisor tool-use block to close before calling the advisor, and it separately records executor/advisor usage; that is the exact late-dispatch seam requiring a second gate. [VERIFIED: codebase `services/streaming.py`]

### Pattern 3: Two terminal paths, selected before vs after SSE begins

**What:** A failed preflight occurs before `EventSourceResponse` is created, so it raises the existing `GatewayError` and is rendered as HTTP 429 JSON. A failed runtime gate becomes one protocol-neutral terminal-budget event, rendered by Anthropic ingress as an SSE error event. [VERIFIED: codebase `ingress/messages.py`, `ingress/errors.py`]

**Anthropic wire contract:**

```sse
# Source: https://platform.claude.com/docs/en/build-with-claude/streaming
# The gateway-owned machine type is deliberately not an upstream rate-limit type.
event: error
data: {"type":"error","error":{"type":"budget_exceeded","message":"Session budget has been exhausted."},"request_id":"req_..."}
```

Anthropic documents `event: error` with top-level `type: "error"` and nested `error.type`/`error.message` for an error after the HTTP 200 stream begins. [CITED: https://platform.claude.com/docs/en/build-with-claude/streaming] Its documented **successful** flow ends with `message_delta` then `message_stop`; its error example contains only the error frame and does not prescribe a following `message_stop`. [CITED: https://platform.claude.com/docs/en/build-with-claude/streaming] Therefore this gateway must make `event:error` the final emitted frame and must not append success-only `message_delta` / `message_stop`. This is both requirement-conformant and avoids falsely completing partial tool input. [CITED: `.planning/phases/07-hard-budget-enforcement/07-CONTEXT.md`] [ASSUMED]

### Pattern 4: Short durable transactions and idempotent state transitions

**What:** Implement store-level `reserve_budget` and `settle_budget` operations. `reserve_budget` atomically reads committed consumption plus live reservations, accepts/rejects the request, and inserts an active reservation. `settle_budget` atomically detects an already terminal `(session, request, call)` record, otherwise records observed/unknown usage and transitions the reservation exactly once. [ASSUMED]

**When to use:** SQLite default and memory test backend both implement identical observable semantics. [ASSUMED]

**Implementation constraint:** Start/commit the transaction entirely inside the store method. Do not retain it over `adapter.complete()`, async stream iteration, `yield`, cancellation cleanup or log I/O. Existing SQLite code already uses short explicit `BEGIN`/`commit`/`rollback` transactions, providing the style to extend. [VERIFIED: codebase `ledger/sqlite.py`]

### Anti-Patterns to Avoid

- **Make `UsageAggregator` the budget authority:** It intentionally preserves unknown usage and currently calculates no cost; its role is evidence, not admission control. [VERIFIED: codebase `usage/aggregation.py`]
- **Throw `HTTPException` / `GatewayError` inside the yielded stream:** Headers/status are already 200 once `EventSourceResponse` starts, so emit the neutral terminal failure and let ingress render SSE. [CITED: https://platform.claude.com/docs/en/api/errors] [VERIFIED: codebase `ingress/messages.py`]
- **Emit `message_stop` after a budget terminal error:** Existing fixtures make it the successful final event, and requirements prohibit disguising budget failure as success. [VERIFIED: codebase `tests/fixtures/streaming/stream-text-minimal.json`, `tests/test_streaming_contract.py`] [CITED: `.planning/REQUIREMENTS.md`]
- **Reserve only executor cost at request entry:** Advisor dispatch occurs later from `orchestrate_stream()` and would evade the same-session budget. [VERIFIED: codebase `services/streaming.py`]
- **Treat missing usage as zero:** Preserve/reserve the conservative amount or mark the settlement `usage_unknown`; do not restore all budget as though the provider call were free. [VERIFIED: codebase `usage/aggregation.py`] [ASSUMED]
- **Hold a SQLite transaction across provider I/O:** This serializes unrelated reservations and risks `database is locked`; use independent short atomic operations. [VERIFIED: codebase `ledger/sqlite.py`] [CITED: https://aiosqlite.omnilib.dev/]

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Async SQLite I/O | Blocking `sqlite3` calls inside request/stream coroutine | Existing `aiosqlite`-backed `SQLiteSessionStore` | Phase 6 already owns connection lifecycle, migrations and short transactions. [VERIFIED: codebase `app.py`, `ledger/sqlite.py`] |
| SSE HTTP framing | Bespoke bytes framing/status switching | Existing `fastapi.sse.EventSourceResponse` and `ServerSentEvent` renderer | Existing ingress has tested render shape; add only an `error` event branch. [VERIFIED: codebase `ingress/messages.py`] |
| Error envelope | Ad hoc `{error: ...}` dict in budget branch | `GatewayError` / `ErrorResponse` taxonomy | It provides sanitized HTTP JSON errors and request correlation. [VERIFIED: codebase `ingress/errors.py`] |
| Model token estimation | A new hidden tokenizer or price table | Request `max_tokens` as conservative output allowance | The input cost/token count cannot be accurately derived with current configured assets; declaring exact cost would be false precision. [VERIFIED: codebase `config/settings.py`, `pyproject.toml`] [ASSUMED] |
| Cross-process budget state | In-memory counter or per-process lock | `SessionStore` SQLite schema + atomic transaction | Durable ledger already defaults to SQLite and survives reopen tests. [VERIFIED: codebase `app.py`, `ledger/sqlite.py`, `tests/test_session_store_sqlite.py`] |

**Key insight:** The nontrivial implementation is not arithmetic. It is making every dispatch and every cleanup path perform a durable, idempotent state transition while retaining separate factual usage records. [ASSUMED]

## Common Pitfalls

### Pitfall 1: Preflight occurs too late

**What goes wrong:** `stream()` returns an iterator and ingress constructs `EventSourceResponse` before the reservation is attempted; an exhaustion then cannot be reported as HTTP 429. [VERIFIED: codebase `services/gateway.py`, `ingress/messages.py`]

**How to avoid:** Perform executor reservation inside `stream()` before returning `gateway_events()` and before ingress constructs the response. Keep advisor reservation late, directly before advisor dispatch, because advisor work is discovered only after tool-use accumulation. [VERIFIED: codebase `services/gateway.py`, `services/streaming.py`]

**Warning signs:** A test sees `200 text/event-stream` for an already exhausted session, or the fake executor increments `call_count` on an expected preflight reject. [ASSUMED]

### Pitfall 2: Existing successful-stream machinery leaks after cutoff

**What goes wrong:** `orchestrate_stream()` currently finalizes only when it observes `message_stop`; existing successful fixtures require that to be the final event. A cutoff added merely by breaking the loop can fail to record a terminal audit outcome, while emitting `message_stop` would lie to the client. [VERIFIED: codebase `services/streaming.py`, `tests/test_streaming_contract.py`]

**How to avoid:** Add a distinct terminal outcome path which closes the upstream iterator, settles/releases applicable reservation exactly once, records `budget_exceeded_mid_stream`, and causes a terminal gateway event that the ingress maps to `event:error`. Test error is final and normal `message_delta`/`message_stop` are absent. [CITED: https://platform.claude.com/docs/en/build-with-claude/streaming] [ASSUMED]

### Pitfall 3: Reservation keys are too broad

**What goes wrong:** Using `request_id` alone as the unique settlement key suppresses the advisor settlement after the executor settlement, because both calls share one request. [VERIFIED: codebase `services/gateway.py`, `services/streaming.py`] 

**How to avoid:** Group records by request ID but use a deterministic per-call key for uniqueness; retries increment their attempt identity. The phase context's request-ID idempotency rule must be interpreted at this parent-request-plus-call granularity. [CITED: `.planning/phases/07-hard-budget-enforcement/07-CONTEXT.md`] [ASSUMED]

### Pitfall 4: Usage delayed/missing causes free calls or double charging

**What goes wrong:** The current aggregator records each usage-bearing stream event; documented Anthropic `message_delta.usage` is cumulative, so blindly adding every observed usage event multiplies one call's usage. [VERIFIED: codebase `services/streaming.py`] [CITED: https://platform.claude.com/docs/en/build-with-claude/streaming]

**How to avoid:** Track usage per `(request_id, call_id)` as a replacement/monotonic reconciliation, then settle once. If final usage is absent, retain a conservative reservation or write a visible unknown-usage disposition; never turn `None` into zero. [ASSUMED]

### Pitfall 5: Default-disabled behavior accidentally changes v1

**What goes wrong:** Constructing budget records or applying reservation checks even when disabled changes stored usage, provider call order, or existing golden SSE output. [VERIFIED: codebase `usage/aggregation.py`, `tests/test_phase0_fixture_baseline.py`]

**How to avoid:** `BudgetConfig.enforcement_enabled=False` is the sole default; `BudgetPolicy` must be a no-op pass-through in that mode, preserving current call sequence, normal stream events and `BudgetMetadata.enforcement_enabled=False`. [CITED: `.planning/phases/07-hard-budget-enforcement/07-CONTEXT.md`] [VERIFIED: codebase `usage/aggregation.py`]

## Code Examples

Verified wire pattern from Anthropic documentation:

```python
# Source: https://platform.claude.com/docs/en/build-with-claude/streaming
# At any point after SSE started, an Anthropic-compatible terminal budget failure:
yield _render_sse(
    ServerSentEvent(
        event="error",
        data={
            "type": "error",
            "error": {
                "type": "budget_exceeded",
                "message": "Session budget has been exhausted.",
            },
            "request_id": request_id,
        },
    )
)
return
```

Repository-grounded pre-stream pattern:

```python
# Source: src/llm_gateway_advisor/ingress/messages.py and ingress/errors.py
# This is called before _create_streaming_response / EventSourceResponse.
raise GatewayError(
    error_type="budget_exceeded",
    message="Session budget has been exhausted.",
    status_code=429,
    request_id=request_id,
)
```

The gateway’s envelope deliberately uses gateway-owned `budget_exceeded`, not Anthropic’s upstream `rate_limit_error`: the official API assigns 429 to `rate_limit_error`, while BUDG-02 locks a stable gateway machine code. [CITED: https://platform.claude.com/docs/en/api/errors] [CITED: `.planning/REQUIREMENTS.md`]

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `BudgetMetadata` only carries `enforcement_enabled=False`; ledger stores finalized turns only. | Introduce a policy/controller and durable active reservation plus settlement state. | Phase 7. | Admission and reconciliation become enforceable rather than reporting-only. [VERIFIED: codebase `usage/aggregation.py`, `ledger/base.py`, `ledger/sqlite.py`] |
| Stream finishes only after `message_stop`. | A gateway terminal budget event is an error path and is final on the wire. | Phase 7. | Need an explicit non-success finalization branch. [VERIFIED: codebase `services/streaming.py`] [CITED: https://platform.claude.com/docs/en/build-with-claude/streaming] |

**Deprecated/outdated:** Treating `BudgetMetadata` as a future enforcement hook without policy/store integration is insufficient for BUDG-01 through BUDG-04. [VERIFIED: codebase `usage/aggregation.py`] [CITED: `.planning/REQUIREMENTS.md`]

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | A budget limit should be expressed in configured token units and use `max_tokens` as the pre-dispatch conservative output reservation. | Standard Stack; Patterns | A different operator-facing unit (currency/request count) requires revised config/schema and tests. |
| A2 | A uniqueness key of `(session_id, request_id, call_id)` is required, with deterministic call IDs such as executor/advisor/attempt. | Patterns; Pitfall 3 | An overly broad request-only uniqueness key suppresses legitimate sub-call settlement. |
| A3 | Missing final usage retains a conservative reservation or records unknown usage instead of charging zero. | Patterns; Pitfall 4 | The operator-visible balance policy and recovery semantics require agreement. |
| A4 | An `event:error` frame must be final with no following `message_stop`; Anthropic docs show the error frame but do not explicitly state the non-following rule. | Patterns; Code Examples | A client-specific requirement could demand additional semantics; fixture evidence must lock the behavior. |

## Open Questions

1. **What exact operator-visible budget unit/name should `BudgetConfig` expose?**
   - What we know: current usage is token-oriented (`input_tokens`, `output_tokens`, `total_tokens`), no price catalog exists, and requirements prohibit fake precision. [VERIFIED: codebase `usage/aggregation.py`, `config/settings.py`]
   - What's unclear: whether BUDG intends total-token, output-token, or a monetary limit.
   - Recommendation: plan and implement `max_session_tokens` as a documented token allowance, reserve `max_tokens` output allowance per dispatch, and expose reserved/observed/settled values. Do not claim a currency cap. [ASSUMED]

2. **How should an unresolved reservation be treated on crash/restart?**
   - What we know: SQLite ledger is durable and reopens existing sessions, but it has no reservation table yet. [VERIFIED: codebase `ledger/sqlite.py`, `tests/test_session_store_sqlite.py`]
   - What's unclear: whether a restarted process should retain unresolved reservation indefinitely, expire it, or reconcile it manually.
   - Recommendation: retain it conservatively as `indeterminate` and include it in unavailable budget until an explicit deterministic recovery policy is implemented; record it for inspection. [ASSUMED]

3. **What does the client do after a partial Anthropic tool-use block followed by `event:error`?**
   - What we know: Anthropic documents `event:error` for post-200 failure and warns that interrupted tool-use cannot be partially recovered. [CITED: https://platform.claude.com/docs/en/build-with-claude/streaming]
   - What's unclear: Claude Code’s exact retry behavior for this gateway-owned error type.
   - Recommendation: fixture-test wire legality, no false `message_stop`, upstream closure and audit state in Phase 7; preserve live-client acceptance for Phase 11 rather than inventing client behavior. [ASSUMED]

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|-------------|-----------|---------|----------|
| Python | Gateway/runtime/tests | ✓ | 3.14.6 | — |
| uv | Test runner | ✓ | 0.11.31 | `python -m pytest` if project environment is activated |
| SQLite | Durable budget transactions | ✓ | 3.51.0 | Memory backend only for unit tests; no durable-enforcement fallback |
| `aiosqlite` | Async SQLite session store | ✓ | locked `0.22.1` in project metadata | No new dependency required |

**Missing dependencies with no fallback:** None.  
**Missing dependencies with fallback:** None.

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest (custom `pytest.mark.asyncio` runner in `tests/conftest.py`) [VERIFIED: codebase `tests/conftest.py`, `pyproject.toml`] |
| Config file | `pyproject.toml` [VERIFIED: codebase `pyproject.toml`] |
| Quick run command | `uv run pytest -q tests/test_budget_policy.py tests/test_budget_gateway.py` |
| Full suite command | `uv run pytest -q` |

`uv run pytest --collect-only -q` currently collects **204 tests**, while the immutable v1 fixture baseline is maintained as a semantic contract in `tests/test_phase0_fixture_baseline.py`; do not describe the current full suite as exactly 168 tests. [VERIFIED: local collection on 2026-07-23; codebase `tests/test_phase0_fixture_baseline.py`] The required invariant is that the v1 golden baseline and every pre-existing test remain unchanged and green. [CITED: `.planning/REQUIREMENTS.md`] [VERIFIED: codebase `tests/test_phase0_fixture_baseline.py`]

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| BUDG-01 | Default disabled means identical legacy dispatch/SSE; invalid enabled config fails validation. | unit + CLI/integration | `uv run pytest -q tests/test_budget_policy.py tests/test_config_settings.py tests/test_config_dry_run.py` | ❌ Wave 0 (`test_budget_policy.py`) |
| BUDG-02 | Exhausted pre-stream non-stream and stream requests get HTTP 429 gateway envelope / no provider call. | ingress integration | `uv run pytest -q tests/test_budget_gateway.py` | ❌ Wave 0 |
| BUDG-03 | Atomic concurrent reserve, executor+advisor totals, retry, duplicate settle, delayed and missing usage. | unit + store/integration | `uv run pytest -q tests/test_budget_store_memory.py tests/test_budget_store_sqlite.py tests/test_budget_gateway.py` | ❌ Wave 0 |
| BUDG-04 | Started stream emits exactly terminal `event:error`, no later successful stop, closes fake upstream and records `budget_exceeded_mid_stream`. | streaming golden/integration | `uv run pytest -q tests/test_budget_gateway.py tests/test_streaming_contract.py` | ❌ Wave 0 |

### Required fake-adapter matrix

| Scenario | Expected invariant |
|----------|--------------------|
| Executor preflight exhausted | HTTP 429 `budget_exceeded`; `FakeProviderAdapter.call_count == 0`. [ASSUMED] |
| Advisor preflight exhausted after executor tool-use | Executor may have emitted prior events; advisor adapter never called; exactly one terminal error frame; no `message_stop`. [ASSUMED] |
| Retry after known failed call | New unique call/attempt reservation; retry cap observed; no duplicate settlement. [ASSUMED] |
| Delayed/cumulative stream usage | Later observed usage reconciles same call rather than being summed repeatedly. [CITED: https://platform.claude.com/docs/en/build-with-claude/streaming] [ASSUMED] |
| Missing usage | Final record says unknown/conservative; available budget is not fully restored as zero usage. [ASSUMED] |
| Duplicate finalizer/cancellation | One durable settlement/audit terminal record for the same `(session, request, call)`. [ASSUMED] |
| Concurrent same-session reserve | At most one reservation accepted when combined reservations exceed configured allowance. [ASSUMED] |
| `enforcement_enabled=False` | Existing 204-test suite, including the frozen v1 baseline, stays green with unchanged successful fixture streams. [VERIFIED: local collection; codebase `tests/test_phase0_fixture_baseline.py`] |

### Sampling Rate

- **Per task commit:** `uv run pytest -q tests/test_budget_policy.py tests/test_budget_gateway.py`
- **Per wave merge:** `uv run pytest -q`
- **Phase gate:** Full suite green, plus a direct raw-SSE assertion that the final frame is `event: error` and there is no later `message_stop`.

### Wave 0 Gaps

- [ ] `tests/test_budget_policy.py` — BUDG-01/03 estimator, disabled behavior, call-key/idempotency and usage reconciliation.
- [ ] `tests/test_budget_store_memory.py` — BUDG-03 atomic-semantic parity for the test backend.
- [ ] `tests/test_budget_store_sqlite.py` additions — BUDG-03 concurrent reserve, reopen with active reservation, duplicate settlement, rollback.
- [ ] `tests/test_budget_gateway.py` — BUDG-02/03 executor + advisor integration and fake-adapter retry/missing/delayed-usage matrix.
- [ ] `tests/fixtures/streaming/stream-budget-exceeded-mid-stream.json` plus raw SSE assertions — BUDG-04 terminal ordering contract.
- [ ] `tests/test_config_settings.py` and `tests/test_config_dry_run.py` additions — BUDG-01 config defaults and semantic diagnostics.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|------------------|
| V2 Authentication | No new authentication mechanism | Preserve existing gateway-token behavior and header allowlist. [VERIFIED: codebase `ingress/messages.py`, `config/settings.py`] |
| V3 Session Management | Yes | Continue deriving identity from validated body metadata, never a client-controlled session header; budget store keys by gateway session ID. [VERIFIED: codebase `ledger/session.py`, `ingress/messages.py`] |
| V4 Access Control | Yes | Session budget lookup/reservation must be server-owned and atomic; do not expose arbitrary session selection through request headers. [VERIFIED: codebase `ledger/base.py`, `ledger/session.py`] |
| V5 Input Validation | Yes | Pydantic non-negative/bounded `BudgetConfig`; CLI dry-run diagnostics. [VERIFIED: codebase `config/settings.py`, `config/validate.py`] |
| V6 Cryptography | No | No cryptographic mechanism is introduced. |
| V7 Error Handling and Logging | Yes | Sanitized `GatewayError`, request IDs, structured/redacted lifecycle logs; do not log prompts, raw provider responses, or secrets in budget records. [VERIFIED: codebase `ingress/errors.py`, `ledger/base.py`, `observability/logging.py`] |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Concurrent same-session requests exceed remaining allowance | Tampering / Denial of Service | Store-level atomic check-plus-reserve transaction; never calculate remaining budget from a process-local snapshot. [ASSUMED] |
| Request-ID replay or double finalization releases/charges twice | Tampering | Unique `(session, request, call)` settlement record and idempotent transition. [ASSUMED] |
| Forged header selects another session’s budget | Elevation of Privilege / Information Disclosure | Preserve body-derived identity and ignore inbound headers in `context_for_request`. [VERIFIED: codebase `ledger/memory.py`, `ledger/sqlite.py`] |
| Raw tool/prompt/provider detail enters budget audit/logs | Information Disclosure | Reuse `safe_record_value`, `safe_provider_metadata`, and structured redaction; store IDs/status/counts only. [VERIFIED: codebase `ledger/base.py`, `ledger/sqlite.py`] |
| Mid-stream failure is represented as success | Repudiation / Integrity | Final `event:error`, structured `budget_exceeded_mid_stream` record, and no `message_stop`. [CITED: https://platform.claude.com/docs/en/build-with-claude/streaming] [ASSUMED] |

## Sources

### Primary (HIGH confidence)

- [Anthropic Streaming Messages](https://platform.claude.com/docs/en/build-with-claude/streaming) — normal event lifecycle, cumulative `message_delta` usage, and post-200 `event:error` shape.
- [Anthropic API errors](https://platform.claude.com/docs/en/api/errors) — HTTP error JSON envelope, request IDs, 429 upstream semantic, and distinction for errors after an SSE 200 response.
- [aiosqlite documentation](https://aiosqlite.omnilib.dev/) — async SQLite access model; used only alongside current repository implementation.
- Repository reads on 2026-07-23: `src/llm_gateway_advisor/services/gateway.py`, `services/streaming.py`, `ingress/messages.py`, `ingress/errors.py`, `usage/aggregation.py`, `ledger/base.py`, `ledger/memory.py`, `ledger/sqlite.py`, `config/settings.py`, `config/validate.py`, `app.py`, `cli.py`, `pyproject.toml`, and named tests/fixtures.

### Secondary (MEDIUM confidence)

- `.planning/research/SUMMARY.md` and `.planning/research/PITFALLS.md` — prior architecture constraints cross-checked against Phase 5/6 source.

### Tertiary (LOW confidence)

- None; implementation-policy choices that need locking are explicitly listed in the Assumptions Log.

## Metadata

**Confidence breakdown:**
- Standard stack: **HIGH** — phase reuses installed, locked components and direct code seams.
- Architecture: **HIGH** — executor/advisor dispatch and ledger lifecycle were traced in current source.
- Protocol/error contract: **HIGH** for `event:error` shape; **MEDIUM** for the “no following `message_stop`” policy because the official error example does not explicitly specify subsequent events.
- Estimation/recovery policy: **MEDIUM** — conservative `max_tokens` reservation and unresolved-reservation recovery require implementation-level operator semantics.

**Research date:** 2026-07-23  
**Valid until:** 2026-08-22 (stable local architecture; recheck Anthropic streaming docs before client-facing protocol changes).
