---
phase: 03-multi-turn-ledger-provider-adapters
verified: 2026-07-22T10:30:00Z
status: passed
score: 7/7 must-haves verified
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  previous_score: 5/7
  gaps_closed:
    - "Configured Anthropic and gated OpenAI-compatible provider adapter paths are actually usable through the request path."
    - "Streaming advisor history remains semantically self-consistent when advisor tool input is malformed."
  gaps_remaining: []
  regressions: []
---

# Phase 03: Multi-turn Ledger + Provider Adapters Verification Report

**Phase Goal:** Build multi-turn ledger plus provider adapters for canonical transcript, process-local ledger, usage aggregation, LangGraph state wiring, and Anthropic + gated secondary adapter support.
**Verified:** 2026-07-22T10:30:00Z
**Status:** passed
**Re-verification:** Yes — after gap closure (fix commits `afe5a53` sync capabilities + `8e20b47` malformed-JSON error result; Phase 04 follow-ups `c2558cb` / `55d7f3d` / `e17316a` merged on main)

## Goal Achievement

### Observable Truths

| #   | Truth                                                                                                                                                            | Status   | Evidence                                                                                                                                                                                                                                                                                                                                                                          |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Canonical transcript exists as a first-class runtime model that preserves roles, ordered blocks, IDs, tool_use_id, stop_reason, usage, and provider metadata.    | VERIFIED | `src/llm_gateway_advisor/transcript/models.py`, `transcript/conversion.py`, and `tests/test_transcript_model.py`; focused pytest passed.                                                                                                                                                                                                                                          |
| 2   | Invalid advisor history is rejected before provider calls for orphan, duplicate, and misordered tool correlations.                                               | VERIFIED | `src/llm_gateway_advisor/transcript/validation.py`, `services/messages.py`, and `tests/test_transcript_validation.py`; focused pytest passed.                                                                                                                                                                                                                                     |
| 3   | Session ledger behavior is explicitly process-local, keyed only from request-body metadata/user identity, with stateless fallback and no session-header routing. | VERIFIED | `src/llm_gateway_advisor/ledger/session.py`, `config/settings.py`, `ingress/messages.py`, and `tests/test_session_ledger.py`; focused pytest passed.                                                                                                                                                                                                                              |
| 4   | Executor and advisor usage/cost metadata can be aggregated without fabricating missing values.                                                                   | VERIFIED | `src/llm_gateway_advisor/usage/aggregation.py`, `services/messages.py`, `services/streaming.py`, and `tests/test_usage_aggregation.py`; focused pytest passed.                                                                                                                                                                                                                    |
| 5   | LangGraph-oriented runtime state, graph contract, and checkpointer wiring exist in the codebase.                                                                 | VERIFIED | `orchestration/state.py`, `graph.py`, `nodes.py`, `checkpointing.py`, `app.py`, and `tests/test_orchestration_graph.py`; app-factory spot-check showed `app.state.adapter_registry` (factories `['anthropic','openai_compatible']`), `app.state.ledger` (`SessionLedger`), and `app.state.checkpointer` all present.                                                              |
| 6   | Configured Anthropic and gated OpenAI-compatible provider adapter paths are actually usable through the request path.                                            | VERIFIED | `services/messages.py` now wraps capability lookup in `_adapter_capabilities` (uses `inspect.isawaitable`) so synchronous real-adapter `capabilities()` no longer raise `TypeError`; integration tests `test_handle_messages_create_uses_real_anthropic_adapter_behind_registry_gate` and `test_handle_messages_create_uses_gated_real_openai_compatible_adapter` pass; inline repro of the prior `TypeError` now resolves both adapters cleanly. |
| 7   | Streaming multi-turn advisor history remains semantically self-consistent, including malformed advisor tool input handling.                                      | VERIFIED | `services/streaming.py` `except json.JSONDecodeError` branch now sets `error` and falls through to `_tool_result_events(...)` so a terminal `is_error=True` `tool_result` is injected for every emitted `tool_use`; test `test_streaming_malformed_advisor_json_injects_terminal_error_tool_result` passes; inline stream repro confirms `tool_use_id`-matched error result and `message_stop` last. |

**Score:** 7/7 truths verified

### Required Artifacts

| Artifact                                                   | Expected                                   | Status   | Details                                                                                              |
| ---------------------------------------------------------- | ------------------------------------------ | -------- | ---------------------------------------------------------------------------------------------------- |
| `src/llm_gateway_advisor/transcript/__init__.py`           | Stable transcript exports                  | VERIFIED | Exports transcript models, conversion, and validation helpers.                                       |
| `src/llm_gateway_advisor/transcript/models.py`             | Canonical transcript dataclasses           | VERIFIED | Frozen slotted dataclasses for transcript, message, block, usage, correlation IDs (59 lines).        |
| `src/llm_gateway_advisor/transcript/conversion.py`         | Message/transcript conversion              | VERIFIED | Builds canonical transcript and adapter requests while preserving alias/provider model separation.   |
| `src/llm_gateway_advisor/transcript/validation.py`         | Advisor-history validator                  | VERIFIED | Rejects duplicate/orphan/misordered tool relations (100 lines).                                      |
| `src/llm_gateway_advisor/ledger/session.py`                | Process-local ledger                       | VERIFIED | Resolve-or-create, stateless fallback, safe finalized storage (192 lines).                           |
| `src/llm_gateway_advisor/usage/aggregation.py`             | Usage aggregation and budget metadata hook | VERIFIED | Aggregates executor/advisor usage and preserves unavailable metadata (139 lines).                    |
| `src/llm_gateway_advisor/orchestration/state.py`           | Gateway runtime state                      | VERIFIED | Contains canonical transcript, validation errors, usage entries, runtime context.                    |
| `src/llm_gateway_advisor/orchestration/graph.py`           | Graph contract                             | VERIFIED | Minimal inspectable graph contract exists (29 lines).                                                |
| `src/llm_gateway_advisor/orchestration/nodes.py`           | Validation/usage nodes                     | VERIFIED | Validation routing and usage aggregation helpers exist.                                              |
| `src/llm_gateway_advisor/orchestration/checkpointing.py`   | LangGraph in-memory checkpointer bridge    | VERIFIED | Creates `InMemorySaver` when LangGraph is installed.                                                |
| `src/llm_gateway_advisor/adapters/registry.py`             | Config + registry adapter gate             | VERIFIED | Fail-closed build path and capability gate exist (117 lines).                                        |
| `src/llm_gateway_advisor/adapters/anthropic.py`            | Anthropic adapter                          | VERIFIED | Complete/stream/usage/error normalization implemented; synchronous `capabilities()` now handled by request path; direct contract tests pass (188 lines). |
| `src/llm_gateway_advisor/adapters/openai_compatible.py`    | Gated secondary adapter                    | VERIFIED | LiteLLM-backed adapter implemented; synchronous `capabilities()` now handled by request path; direct contract tests pass (185 lines). |
| `src/llm_gateway_advisor/services/messages.py`             | Non-streaming wiring                       | VERIFIED | Transcript validation + ledger wiring intact; `_adapter_capabilities` makes the capability gate accept sync real-adapter capabilities. |
| `src/llm_gateway_advisor/services/streaming.py`            | Streaming wiring                           | VERIFIED | Usage/ledger wiring intact; malformed advisor JSON now injects a terminal error `tool_result`.       |
| `src/llm_gateway_advisor/ingress/messages.py`              | Request-path wiring                        | VERIFIED | Ledger identity extraction, app-state wiring, and streaming branch integration exist (370 lines).   |
| `config/gateway.example.yaml`                              | Example config for adapter gates           | VERIFIED | Anthropic enabled path and disabled-by-default `openai_compatible` gate documented.                  |
| `tests/test_transcript_model.py`                           | Transcript preservation tests              | VERIFIED | Present and passing.                                                                                 |
| `tests/test_transcript_validation.py`                      | Advisor history invariant tests            | VERIFIED | Present and passing.                                                                                 |
| `tests/test_session_ledger.py`                             | Ledger boundary tests                      | VERIFIED | Present and passing.                                                                                 |
| `tests/test_usage_aggregation.py`                          | Usage aggregation tests                    | VERIFIED | Present and passing.                                                                                 |
| `tests/test_adapter_registry.py`                           | Registry gate tests                        | VERIFIED | Present and passing.                                                                                 |
| `tests/test_orchestration_graph.py`                        | Orchestration contract tests               | VERIFIED | Present and passing.                                                                                 |
| `tests/test_anthropic_adapter_contract.py`                 | Anthropic adapter contract tests           | VERIFIED | Present and passing.                                                                                 |
| `tests/test_litellm_openai_compatible_adapter_contract.py` | Secondary adapter contract tests           | VERIFIED | Present and passing.                                                                                 |
| `tests/test_messages_contract.py`                          | Non-streaming integration tests (gap 1)    | VERIFIED | New `test_handle_messages_create_uses_real_anthropic_adapter_behind_registry_gate` and `test_handle_messages_create_uses_gated_real_openai_compatible_adapter` exercise real adapters through the registry gate. |
| `tests/test_streaming_contract.py`                         | Streaming contract tests (gap 2)           | VERIFIED | New `test_streaming_malformed_advisor_json_injects_terminal_error_tool_result` covers the malformed-JSON error-result injection. |

### Key Link Verification

| From                       | To                               | Via                                             | Status   | Details                                                                                                                       |
| -------------------------- | -------------------------------- | ----------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `transcript/conversion.py` | adapter boundary                 | `AdapterMessageRequest` construction            | VERIFIED | `transcript_to_adapter_request()` constructs `AdapterMessageRequest` with alias and provider model separation.                |
| `services/messages.py`     | `transcript/validation.py`       | `validate_advisor_history` before provider call | VERIFIED | Validation happens before adapter lookup/complete.                                                                            |
| `ingress/messages.py`      | `ledger/session.py`              | metadata identity to `context_for_request()`    | VERIFIED | Request metadata and user fields derive gateway-owned ledger context.                                                         |
| `app.py`                   | `ledger/session.py`              | `app.state.ledger` injection                    | VERIFIED | App factory injects `SessionLedger`.                                                                                          |
| `app.py`                   | `orchestration/checkpointing.py` | `app.state.checkpointer` injection              | VERIFIED | App factory injects LangGraph in-memory saver.                                                                                |
| `app.py`                   | `adapters/registry.py`           | `app.state.adapter_registry` construction       | VERIFIED | App factory builds registry from settings; default app registers both `anthropic` and `openai_compatible` factories/adapters. |
| `services/messages.py`     | real provider adapters           | capability gate before `complete()`             | VERIFIED | Non-streaming path resolves real adapters via `_adapter_capabilities` (sync/awaitable compatible) without `TypeError`.        |
| `services/streaming.py`    | advisor transcript correctness   | tool_use → tool_result completion               | VERIFIED | Malformed advisor JSON branch now injects a terminal `is_error=True` `tool_result` for the emitted `tool_use`.                |

### Data-Flow Trace (Level 4)

| Artifact                        | Data Variable                              | Source                                                           | Produces Real Data                              | Status  |
| ------------------------------- | ------------------------------------------ | ---------------------------------------------------------------- | ----------------------------------------------- | ------- |
| `services/messages.py`          | canonical transcript + usage summary       | request body → transcript conversion + adapter response usage    | Yes                                             | FLOWING |
| `services/streaming.py`         | usage aggregator + finalized ledger append | stream events and advisor response usage                         | Yes; malformed JSON now yields terminal result  | FLOWING |
| `ingress/messages.py`           | `ledger_context.gateway_session_id`        | request metadata/user fields via `metadata_identity_from_body()` | Yes                                             | FLOWING |
| `adapters/anthropic.py`         | normalized message/stream/usage/error data | Anthropic SDK payloads                                           | Yes; request-path non-stream integration usable | FLOWING |
| `adapters/openai_compatible.py` | normalized message/stream/usage/error data | LiteLLM payloads                                                 | Yes; request-path non-stream integration usable | FLOWING |

### Behavioral Spot-Checks

| Behavior                                                         | Command                                                                                                                                                                                                                                                                                                                                                                                | Result                                                                                                                                                                                                                                                                                              | Status |
| ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| Gap 1 inline repro: real-adapter capability path no longer raises | `uv run python` exercising `_adapter_for_non_streaming` with `AnthropicAdapter` and `OpenAICompatibleAdapter` behind an `AdapterRegistry` | `anthropic capabilities() type: AdapterCapabilities awaitable: False`; resolved `AnthropicAdapter`; resolved `OpenAICompatibleAdapter`; `NO_TYPEERROR: gap1 resolved`                                                                                                                               | PASS   |
| Gap 2 inline repro: malformed JSON injects terminal error result | `uv run python` feeding a truncated-JSON advisor stream through `orchestrate_stream` | `tool_result` start/stop with `is_error: True`, `tool_use_id: toolu_m`; advisor `complete()` not called; last event `message_stop`; `GAP2_OK`                                                                                                                                                       | PASS   |
| Gap 1 focused contract tests                                     | `uv run pytest tests/test_messages_contract.py::test_handle_messages_create_uses_real_anthropic_adapter_behind_registry_gate tests/test_messages_contract.py::test_handle_messages_create_uses_gated_real_openai_compatible_adapter` | `2 passed`                                                                                                                                                                                                                                                                                         | PASS   |
| Gap 2 focused contract test                                      | `uv run pytest tests/test_streaming_contract.py::test_streaming_malformed_advisor_json_injects_terminal_error_tool_result` | `1 passed`                                                                                                                                                                                                                                                                                         | PASS   |
| Phase 03 focused contracts pass                                  | `uv run pytest tests/test_transcript_model.py tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py tests/test_adapter_registry.py tests/test_orchestration_graph.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_advisor_orchestration.py -q` | `72 passed`                                                                                                                                                                                                                                                                                        | PASS   |
| Full project test suite remains green on merged main             | `uv run pytest -q`                                                                                                                                                                                                                                                                                                                                                                    | `136 passed` (up from 94 at initial verification; Phase 04 tests added)                                                                                                                                                                                                                             | PASS   |
| App factory injects phase state                                  | `uv run python` building `create_app()` and inspecting `app.state` | `AdapterRegistry` with factories `['anthropic','openai_compatible']`, `SessionLedger`, `checkpointer present: True`                                                                                                                                                                                | PASS   |

### Probe Execution

| Probe                  | Command                                            | Result                         | Status  |
| ---------------------- | -------------------------------------------------- | ------------------------------ | ------- |
| Phase 03 probe scripts | probe discovery under `scripts/*/tests/probe-*.sh` | None referenced for this phase | SKIPPED |

### Requirements Coverage

| Requirement | Source Plan(s)                    | Description                               | Status    | Evidence                                                                                                                                        |
| ----------- | --------------------------------- | ----------------------------------------- | --------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| R10         | 03-01, 03-02, 03-04               | canonical transcript model                | SATISFIED | Transcript package exists; transcript tests pass; non-streaming service builds/validates transcript.                                            |
| R11         | 03-01, 03-02, 03-04               | multi-turn advisor history correctness    | SATISFIED | Validation exists and non-streaming path uses it; streaming malformed advisor JSON now injects a terminal error `tool_result`.                  |
| R12         | 03-01, 03-03, 03-04, 03-06        | session ledger strategy                   | SATISFIED | `SessionLedger`, request metadata identity extraction, stateless fallback, and tests all present.                                              |
| R14         | 03-00, 03-05, 03-06               | adapter capability set                    | SATISFIED | Registry and both adapters exist; direct adapter tests pass; request-path non-stream capability gating accepts synchronous real-adapter caps.   |
| R15         | 03-00, 03-05, 03-06, 03-07        | Anthropic + gated secondary adapter path  | SATISFIED | Both adapters and config gates exist and are now usable end-to-end through the non-streaming service path (integration tests green).            |
| R19         | 03-01, 03-03, 03-04, 03-05        | usage limit / budget control minimum loop | SATISFIED | `BudgetMetadata` foundation exists, usage summaries aggregate, and tests pass; hard enforcement remains intentionally out of scope.             |
| R20         | 03-01, 03-03, 03-04, 03-05, 03-06 | usage/cost aggregation                    | SATISFIED | Executor/advisor aggregation primitives and service wiring exist; tests pass; missing costs remain unavailable rather than fabricated.          |

### Anti-Patterns Found

| File                                            | Line    | Pattern                                                              | Severity | Impact / Status                                                                                                            |
| ----------------------------------------------- | ------- | -------------------------------------------------------------------- | -------- | -------------------------------------------------------------------------------------------------------------------------- |
| `src/llm_gateway_advisor/services/messages.py`  | 61-65   | (was) Direct `await adapter.capabilities()` in service layer         | RESOLVED | Replaced by `_adapter_capabilities` helper using `inspect.isawaitable`; real sync adapters now usable (commit `afe5a53`). |
| `src/llm_gateway_advisor/services/streaming.py` | 243-251 | (was) Malformed advisor JSON branch dropped invocation without result | RESOLVED | Branch now sets `error` and emits terminal error `tool_result` via `_tool_result_events` (commit `8e20b47`).              |
| `tests/test_streaming_contract.py`              | 120-139 | Second test body (stream-timeout) nested inside `test_streaming_malformed_advisor_json_injects_terminal_error_tool_result` rather than split into its own test | Info     | Test-hygiene only; both behaviors pass. Does not affect Phase 03 goal achievement.                                          |

### Re-verification Evidence

Gap 1 — sync/awaitable capability compatibility:

- Fix: `services/messages.py:61-65` adds `_adapter_capabilities` that calls `adapter.capabilities()` and awaits only when `inspect.isawaitable(capabilities)` is true; `_adapter_for_non_streaming` (line 79) routes through it. Commit `afe5a53 feat(03-05): accept sync adapter capabilities in request path`.
- Real adapters confirmed synchronous: `AnthropicAdapter.capabilities() -> AdapterCapabilities` (`adapters/anthropic.py:42`) and `OpenAICompatibleAdapter.capabilities()` (`adapters/openai_compatible.py:42`); inline repro prints `awaitable: False`.
- Integration tests landed: `tests/test_messages_contract.py::test_handle_messages_create_uses_real_anthropic_adapter_behind_registry_gate` and `::test_handle_messages_create_uses_gated_real_openai_compatible_adapter` exercise `handle_messages_create` with real adapters behind a `RecordingRegistry` gate.

Gap 2 — malformed advisor JSON terminal result:

- Fix: `services/streaming.py:243-247` catches `json.JSONDecodeError`, records it as `error`, and the subsequent ADVISOR_INJECTING block (lines 248-251) emits `_tool_result_events(invocation, response, error)` with `is_error=True`. Commit `8e20b47 feat(03-08): emit error result for malformed advisor JSON`.
- Streaming contract test landed: `tests/test_streaming_contract.py::test_streaming_malformed_advisor_json_injects_terminal_error_tool_result` asserts advisor is not called, a `tool_result` start/stop is emitted with matching `tool_use_id` and `is_error is True`, and the final event is `message_stop`.

Test runs (merged main, 2026-07-22):

- `uv run pytest tests/test_messages_contract.py::test_handle_messages_create_uses_real_anthropic_adapter_behind_registry_gate tests/test_messages_contract.py::test_handle_messages_create_uses_gated_real_openai_compatible_adapter tests/test_streaming_contract.py::test_streaming_malformed_advisor_json_injects_terminal_error_tool_result -v` → `3 passed`.
- Phase 03 focused set (11 files) → `72 passed`.
- `uv run pytest -q` → `136 passed`.

### Human Verification Required

None. Both blockers were wiring/semantic defects observable through automated contract tests and inline repros; no visual, real-time, or external-service checks are required for this phase.

### Gaps Summary

Both previously-recorded blockers are closed and verified at the behavior and test level:

1. The non-streaming request path now resolves real Phase 03 adapters through a sync/awaitable-compatible capability gate, so Anthropic and the gated OpenAI-compatible adapter are usable end-to-end through the service path. New integration tests pin the behavior.
2. The streaming malformed-advisor-JSON branch now injects a terminal `is_error=True` `tool_result`, so every emitted `tool_use` has a matching terminal result. New streaming contract test pins the behavior.

Full suite (136 passed) and Phase 03 focused suite (72 passed) are green; the five previously-verified truths show no regression from subsequent Phase 04 work. Phase 03 goal is achieved.

---

_Verified: 2026-07-22T10:30:00Z_
_Verifier: Claude (gsd-verifier)_
