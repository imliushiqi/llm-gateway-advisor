---
phase: 07-hard-budget-enforcement
verified: 2026-07-23T05:45:00Z
status: passed
score: 5/5 must-haves verified
overrides_applied: 0
---

# Phase 7: Hard Budget Enforcement — Verification Report

**Phase Goal:** Operator 可为 session 启用硬性预算，gateway 在请求开始前可靠拒绝超额调用，并以协议合法方式结束已开始且确认耗尽预算的流。
**Verified:** 2026-07-23T05:45:00Z
**Status:** passed
**Re-verification:** No — initial verification (no prior VERIFICATION.md)

## Goal Achievement

### Observable Truths (ROADMAP Success Criteria)

| #  | Truth (Success Criterion)                                                                                                                              | Status     | Evidence                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| -- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1  | Operator 可配置并用 `validate-config` 验证 session 级预算；enforcement 默认关闭时保留 v1 行为。(BUDG-01)                                                | ✓ VERIFIED | `config/settings.py:69` `BudgetConfig.enforcement_enabled=False`, `max_session_tokens` bounded `gt=0, le=1e9`, `model_validator` raises when enabled without allowance. `config/validate.py:50` `_validate_budget` + redacted diagnostics. `config/gateway.example.yaml:57` documents disabled default + `max_tokens` reservation unit. `services/gateway.py:192` `_budget_reservation` returns `None` when disabled → no reserve/settle. `test_budget_gateway.py:141` `test_disabled_enforcement_preserves_executor_dispatch` confirms dispatch unchanged. |
| 2  | 预算在 stream 开始前耗尽时返回协议正确的 HTTP 429 + 稳定 `budget_exceeded` machine code（Anthropic ingress；OpenAI shape 属 Phase 9）。(BUDG-02)        | ✓ VERIFIED | `services/gateway.py:214` `_reserve_budget` raises `GatewayError(error_type=BUDGET_EXCEEDED, status_code=429)` before adapter invocation. Called at `gateway.py:399` (pre-`complete`) and `gateway.py:301` (pre stream-iterator creation) → raises before any provider I/O. `ingress/errors.py:24` `BUDGET_EXCEEDED="budget_exceeded"` stable constant; `_json_error` renders 429. `test_budget_gateway.py:83,95` assert `(429, BUDGET_EXCEEDED)` with `complete_calls==0` / `stream_calls==0`. OpenAI rendering deferred per `07-CONTEXT.md` scope note — NOT a gap.     |
| 3  | executor、advisor 子调用和 retry 共享一次 session 预算；reservation + 幂等 settlement 不双计不漏计，含 usage 延迟/缺失。(BUDG-03)                          | ✓ VERIFIED | Composite key `(gateway_session_id, request_id, call_id)` in `ledger/sqlite.py:419` (PRIMARY KEY) and `ledger/memory.py:216` `_budget_key`. `executor:0` reserved in `gateway.py:301,399`; `advisor:0` reserved in `streaming.py:267` before `advisor_adapter.complete()`. Atomic `BEGIN IMMEDIATE` + `_budget_lock` (`sqlite.py:233,288`) sums settled `charged_tokens` + active `reserved_tokens`. Idempotent settle (`sqlite.py:300` terminal-immutable). Missing usage keeps reservation (`sqlite.py:308`). Matrix: `test_budget_store_memory.py`, `test_session_store_sqlite.py:40,64`. |
| 4  | 流中确认预算耗尽后停止调度新 provider 调用，以协议合法 terminal error frame 结束并结构化记录事件，不伪装成功。(BUDG-04)                                  | ✓ VERIFIED | `services/streaming.py:211` observed `usage.total_tokens > budget_max_tokens` → `aclose()` upstream, `settle_budget`, `append_finalized({outcome:"budget_exceeded_mid_stream"})`, yield `budget_exceeded`, return. Advisor admission failure (`streaming.py:277`) also yields `budget_exceeded` without calling advisor. `ingress/messages.py:125` renders `{type:error, error:{type:budget_exceeded}, request_id}` as `event: error` then returns (`messages.py:338`) — no `message_delta`/`message_stop`. `test_streaming_contract.py:59` + fixture forbid success frames.   |
| 5  | v1.0 的 168-test golden baseline 原样通过。                                                                                                             | ✓ VERIFIED | `uv run pytest -q` → **222 passed**. `git diff --name-only 9c12373..014d2f7 -- tests/fixtures` returns only `stream-budget-exceeded-mid-stream.json` with git status `A` (added). No existing golden fixture modified.                                                                                                                                                                                                                                                                                                                                                     |

**Score:** 5/5 truths verified

### Required Artifacts

| Artifact                                                                                | Status     | Details                                                                                                                                                                                                                                                                                                  |
| -------------------------------------------------------------------------------------- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/llm_gateway_advisor/config/settings.py`                                           | ✓ VERIFIED | `BudgetConfig` (lines 69-79) substantive: default-off, bounded allowance, cross-field validator. Wired into `Settings.budget` (line 92).                                                                                                                                                               |
| `src/llm_gateway_advisor/config/validate.py`                                           | ✓ VERIFIED | `_validate_budget` + budget diagnostics (lines 40-54). Called from `validate_settings`.                                                                                                                                                                                                                  |
| `src/llm_gateway_advisor/usage/budget.py`                                              | ⚠ WIRED*  | Contracts `BudgetCallIdentity`, `BudgetReservation`, `BudgetSettlement`, `BudgetSettlementResult` are consumed by gateway/streaming/ledger. `BudgetPolicy` + `BudgetController` are unit-tested but **not wired into production dispatch** (see Anti-Patterns).                                         |
| `src/llm_gateway_advisor/ledger/base.py`                                               | ✓ VERIFIED | `SessionStore` protocol extended with `reserve_budget` / `settle_budget` (lines 107-113).                                                                                                                                                                                                                |
| `src/llm_gateway_advisor/ledger/sqlite.py`                                             | ✓ VERIFIED | Schema v2 `budget_calls` table, atomic reserve/settle, v1→v2 migration, future-schema rejection. Wired via gateway `_reserve_budget`/`_settle_budget`.                                                                                                                                                  |
| `src/llm_gateway_advisor/ledger/memory.py`                                             | ✓ VERIFIED | `reserve_budget`/`settle_budget` semantic parity (lines 149-192).                                                                                                                                                                                                                                        |
| `src/llm_gateway_advisor/services/gateway.py`                                          | ✓ VERIFIED | Executor preflight reservation + post-call settlement for `complete()` and `stream()`; raises 429 pre-call.                                                                                                                                                                                              |
| `src/llm_gateway_advisor/services/streaming.py`                                        | ✓ VERIFIED | Advisor preflight admission, runtime usage cutoff, upstream closure, `budget_exceeded_mid_stream` persistence, neutral terminal event.                                                                                                                                                                    |
| `src/llm_gateway_advisor/ingress/messages.py`                                          | ✓ VERIFIED | Maps neutral `budget_exceeded` event to final Anthropic `event: error` frame; stops generator after it.                                                                                                                                                                                                  |
| `src/llm_gateway_advisor/ingress/errors.py`                                            | ✓ VERIFIED | Stable `BUDGET_EXCEEDED` taxonomy constant; 429 status flows through `GatewayError` envelope.                                                                                                                                                                                                            |
| `tests/test_budget_policy.py`                                                          | ✓ VERIFIED | 5 tests: disabled no-op, distinct identities, reserve+idempotent settle, cumulative reconciliation, conservative missing usage.                                                                                                                                                                          |
| `tests/test_budget_store_memory.py`                                                    | ✓ VERIFIED | 4 tests: concurrent atomic admission, distinct call IDs, idempotent+reconcile, conservative missing usage.                                                                                                                                                                                               |
| `tests/test_budget_gateway.py`                                                         | ✓ VERIFIED | 4 tests: preflight 429 (complete+stream), mid-stream terminal + upstream close + no advisor, disabled compat.                                                                                                                                                                                            |
| `tests/fixtures/streaming/stream-budget-exceeded-mid-stream.json`                      | ✓ VERIFIED | Versioned terminal ordering contract with `forbidden_after_error: [message_delta, message_stop]`.                                                                                                                                                                                                       |

### Key Link Verification

| From                                        | To                                       | Via                                                                | Status     | Details                                                                                                                                                    |
| ------------------------------------------- | ---------------------------------------- | ------------------------------------------------------------------ | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `services/gateway.py`                       | `usage/budget.py` + `ledger/base.py`     | pre-dispatch `reserve_budget` + post-call `settle_budget`          | ✓ WIRED    | `gateway.py:213,230` call `ledger.reserve_budget`/`settle_budget` with `executor:0` identity; raises 429 when not admitted.                                |
| `services/streaming.py`                     | `usage/budget.py` + `ledger`             | advisor admission + runtime cutoff                                 | ✓ WIRED    | `streaming.py:273` reserves `advisor:0`; `streaming.py:216` settles on cutoff; both share the session ledger.                                              |
| `ingress/messages.py`                       | `GatewayStreamEvent`                     | neutral terminal event → `event: error`                            | ✓ WIRED    | `messages.py:125` maps `budget_exceeded` kind; `messages.py:336-339` emits `event: error` and returns (single final frame).                                |
| `config/settings.py`                        | `config/validate.py`                     | `settings.budget` semantic validation                              | ✓ WIRED    | `validate.py:33` calls `_validate_budget(settings, errors)`.                                                                                               |
| `ledger/sqlite.py`                          | `schema_version`                         | v1→v2 migration transaction                                        | ✓ WIRED    | `sqlite.py:407` `_apply_v2_schema`; `sqlite.py:374` advances only v1→v2; `sqlite.py:364` rejects future schemas.                                            |

### Data-Flow Trace (Level 4)

| Artifact             | Data Variable          | Source                                       | Produces Real Data | Status      |
| -------------------- | ---------------------- | -------------------------------------------- | ------------------ | ----------- |
| `gateway.py` reserve | `unavailable` tokens   | SQLite `budget_calls` SUM query (`sqlite.py:252`) | Yes (real ledger rows) | ✓ FLOWING   |
| `streaming.py` cutoff| `event.usage.total_tokens` | executor stream events (fake adapter)    | Yes (fake-adapter usage) | ✓ FLOWING   |
| `messages.py` render | `request_id`           | `GatewayStreamEvent.delta.request_id`        | Yes                | ✓ FLOWING   |

### Behavioral Spot-Checks

| Behavior                                                                 | Command                                                      | Result        | Status |
| ------------------------------------------------------------------------ | ------------------------------------------------------------ | ------------- | ------ |
| Full immutable regression suite green                                    | `uv run pytest -q`                                           | 222 passed    | ✓ PASS |
| Only additive fixture change in phase 07                                 | `git diff --name-only 9c12373..014d2f7 -- tests/fixtures`    | 1 file (`A`)  | ✓ PASS |
| `BUDGET_EXCEEDED` stable constant exported                               | `grep "BUDGET_EXCEEDED =" src/.../ingress/errors.py`         | `budget_exceeded` | ✓ PASS |
| Disabled enforcement yields no reservation                               | `test_disabled_enforcement_preserves_executor_dispatch`      | passed        | ✓ PASS |

### Requirements Coverage

| Requirement | Source Plans  | Description                                                                   | Status      | Evidence                                                                                                   |
| ----------- | ------------- | ----------------------------------------------------------------------------- | ----------- | ---------------------------------------------------------------------------------------------------------- |
| BUDG-01     | 07-01         | Configurable session budget, default-off, `validate-config` validation        | ✓ SATISFIED | SC1 above.                                                                                                 |
| BUDG-02     | 07-03         | Pre-stream exhaustion → HTTP 429 + stable `budget_exceeded` (Anthropic)       | ✓ SATISFIED | SC2 above; OpenAI shape deferred to Phase 9 per scope note (OAI-05).                                       |
| BUDG-03     | 07-01,07-02,07-03 | Preflight reservation + idempotent settlement, shared budget, no double/miss | ✓ SATISFIED | SC3 above.                                                                                                 |
| BUDG-04     | 07-03         | Mid-stream exhaustion → stop dispatch + legal terminal error frame + event    | ✓ SATISFIED | SC4 above.                                                                                                 |

No orphaned requirements: all four BUDG IDs map to Phase 7 in REQUIREMENTS.md and are claimed by plans.

### Anti-Patterns Found

| File                                              | Line  | Pattern                                                                 | Severity | Impact                                                                                                                                                                                                              |
| ------------------------------------------------- | ----- | ----------------------------------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/llm_gateway_advisor/usage/budget.py`         | 46,108| `BudgetPolicy` / `BudgetController` defined + unit-tested but unused in production dispatch | ⚠️ Warning | Orphaned code. The gateway/streaming path enforces via `SessionStore.reserve_budget`/`settle_budget` directly (replicating the policy logic in the store). Behavior is fully delivered; these two classes are dead in the runtime path. Non-blocking — suggest wiring the policy above the store or removing the unused classes. |
| `tests/.../budget` (retry)                        | —     | No production retry-dispatch loop; retry covered only as a store-level call-identity scenario (`executor:retry:1`) | ℹ️ Info   | Provider retry is not a Phase 7 deliverable; the accounting mechanism (distinct composite IDs + store idempotency) supports it and is tested. Not a gap.                                                            |

No `TBD`/`FIXME`/`XXX`/`TODO`/`HACK`/`PLACEHOLDER`/placeholder-text markers found in any of the 9 modified source files (scan clean).

### Human Verification Required

None. `07-VALIDATION.md` declares the entire phase auto-verifiable, and the fake-adapter matrix plus versioned fixture lock every BUDG behavior. Real-provider usage timing is out of scope (the phase is fixture-first and protocol-neutral); the protocol contract is what the fixture asserts.

### Gaps Summary

No gaps. All five ROADMAP success criteria are verified against the codebase with passing tests (222 green) and an unmodified v1.0 golden baseline. The single warning — `BudgetPolicy`/`BudgetController` being defined and unit-tested but bypassed by the production dispatch path — does not affect goal achievement, because the equivalent reservation/settlement/enforcement logic is implemented and exercised through the durable `SessionStore`. It is a code-cleanliness item, not a behavioral deficit.

---

_Verified: 2026-07-23T05:45:00Z_
_Verifier: Claude (gsd-verifier)_
