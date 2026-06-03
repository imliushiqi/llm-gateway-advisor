---
phase: 03-multi-turn-ledger-provider-adapters
verified: 2026-06-03T02:43:59Z
status: gaps_found
score: 5/7 must-haves verified
overrides_applied: 0
gaps:
  - truth: "Configured Anthropic and gated OpenAI-compatible provider adapter paths are actually usable through the request path."
    status: failed
    reason: "The non-streaming service path still assumes adapter.capabilities() is awaitable. Real Phase 03 adapters implement capabilities() synchronously, so request-path capability gating raises TypeError before any real provider call."
    artifacts:
      - path: "src/llm_gateway_advisor/services/messages.py"
        issue: "_adapter_for_non_streaming awaits adapter.capabilities() directly."
      - path: "src/llm_gateway_advisor/adapters/anthropic.py"
        issue: "AnthropicAdapter.capabilities() is synchronous, so the non-streaming request path cannot use it."
      - path: "src/llm_gateway_advisor/adapters/openai_compatible.py"
        issue: "OpenAICompatibleAdapter.capabilities() is synchronous, so the non-streaming request path cannot use it."
    missing:
      - "Make the non-streaming request path accept synchronous and awaitable capabilities, as AdapterRegistry.require_capability already does."
      - "Add an integration test that exercises handle_messages_create with a real Phase 03 adapter instance behind the registry gate."
  - truth: "Streaming advisor history remains semantically self-consistent when advisor tool input is malformed."
    status: failed
    reason: "Malformed advisor tool JSON is logged and skipped, and the stream resumes without emitting a matching tool_result block. That leaves an emitted tool_use unresolved, violating the transcript/history correctness goal."
    artifacts:
      - path: "src/llm_gateway_advisor/services/streaming.py"
        issue: "JSONDecodeError branch drops the invocation and resumes streaming without tool_result injection."
    missing:
      - "Emit an error tool_result for malformed advisor tool input so every emitted tool_use has a terminal result."
      - "Add a streaming contract test covering malformed advisor tool JSON."
---

# Phase 03: Multi-turn Ledger + Provider Adapters Verification Report

**Phase Goal:** Build multi-turn ledger plus provider adapters for canonical transcript, process-local ledger, usage aggregation, LangGraph state wiring, and Anthropic + gated secondary adapter support.
**Verified:** 2026-06-03T02:43:59Z
**Status:** gaps_found
**Re-verification:** No — initial verification on current merged main

## Goal Achievement

### Observable Truths

| #   | Truth                                                                                                                                                            | Status   | Evidence                                                                                                                                                                                                                                                                                                                                                                   |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Canonical transcript exists as a first-class runtime model that preserves roles, ordered blocks, IDs, tool_use_id, stop_reason, usage, and provider metadata.    | VERIFIED | `src/llm_gateway_advisor/transcript/models.py`, `src/llm_gateway_advisor/transcript/conversion.py`, and `tests/test_transcript_model.py`; focused pytest passed.                                                                                                                                                                                                           |
| 2   | Invalid advisor history is rejected before provider calls for orphan, duplicate, and misordered tool correlations.                                               | VERIFIED | `src/llm_gateway_advisor/transcript/validation.py`, `src/llm_gateway_advisor/services/messages.py`, and `tests/test_transcript_validation.py`; focused pytest passed.                                                                                                                                                                                                      |
| 3   | Session ledger behavior is explicitly process-local, keyed only from request-body metadata/user identity, with stateless fallback and no session-header routing. | VERIFIED | `src/llm_gateway_advisor/ledger/session.py`, `src/llm_gateway_advisor/config/settings.py`, `src/llm_gateway_advisor/ingress/messages.py`, and `tests/test_session_ledger.py`; focused pytest passed.                                                                                                                                                                       |
| 4   | Executor and advisor usage/cost metadata can be aggregated without fabricating missing values.                                                                   | VERIFIED | `src/llm_gateway_advisor/usage/aggregation.py`, `src/llm_gateway_advisor/services/messages.py`, `src/llm_gateway_advisor/services/streaming.py`, and `tests/test_usage_aggregation.py`; focused pytest passed.                                                                                                                                                             |
| 5   | LangGraph-oriented runtime state, graph contract, and checkpointer wiring exist in the codebase.                                                                 | VERIFIED | `src/llm_gateway_advisor/orchestration/state.py`, `graph.py`, `nodes.py`, `checkpointing.py`, `src/llm_gateway_advisor/app.py`, and `tests/test_orchestration_graph.py`; app factory spot-check showed `app.state.checkpointer` and `app.state.ledger` present.                                                                                                            |
| 6   | Configured Anthropic and gated OpenAI-compatible provider adapter paths are actually usable through the request path.                                            | FAILED   | Real adapters exist and their direct contract tests pass, but `src/llm_gateway_advisor/services/messages.py` still does `capabilities = await adapter.capabilities()`. `AnthropicAdapter.capabilities()` and `OpenAICompatibleAdapter.capabilities()` are synchronous; reproduced with `uv run python` and got `TypeError: 'AdapterCapabilities' object can't be awaited`. |
| 7   | Streaming multi-turn advisor history remains semantically self-consistent, including malformed advisor tool input handling.                                      | FAILED   | In `src/llm_gateway_advisor/services/streaming.py`, the `except json.JSONDecodeError:` branch logs, clears invocation, and resumes streaming without any `tool_result` injection. That leaves a `tool_use` unresolved.                                                                                                                                                     |

**Score:** 5/7 truths verified

### Required Artifacts

| Artifact                                                   | Expected                                   | Status   | Details                                                                                                                            |
| ---------------------------------------------------------- | ------------------------------------------ | -------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `src/llm_gateway_advisor/transcript/__init__.py`           | Stable transcript exports                  | VERIFIED | Exports transcript models, conversion, and validation helpers.                                                                     |
| `src/llm_gateway_advisor/transcript/models.py`             | Canonical transcript dataclasses           | VERIFIED | Frozen slotted dataclasses for transcript, message, block, usage, correlation IDs.                                                 |
| `src/llm_gateway_advisor/transcript/conversion.py`         | Message/transcript conversion              | VERIFIED | Builds canonical transcript and adapter requests while preserving alias/provider model separation.                                 |
| `src/llm_gateway_advisor/transcript/validation.py`         | Advisor-history validator                  | VERIFIED | Rejects duplicate/orphan/misordered tool relations.                                                                                |
| `src/llm_gateway_advisor/ledger/session.py`                | Process-local ledger                       | VERIFIED | Resolve-or-create, stateless fallback, safe finalized storage.                                                                     |
| `src/llm_gateway_advisor/usage/aggregation.py`             | Usage aggregation and budget metadata hook | VERIFIED | Aggregates executor/advisor usage and preserves unavailable metadata.                                                              |
| `src/llm_gateway_advisor/orchestration/state.py`           | Gateway runtime state                      | VERIFIED | Contains canonical transcript, validation errors, usage entries, runtime context.                                                  |
| `src/llm_gateway_advisor/orchestration/graph.py`           | Graph contract                             | VERIFIED | Minimal inspectable graph contract exists.                                                                                         |
| `src/llm_gateway_advisor/orchestration/nodes.py`           | Validation/usage nodes                     | VERIFIED | Validation routing and usage aggregation helpers exist.                                                                            |
| `src/llm_gateway_advisor/orchestration/checkpointing.py`   | LangGraph in-memory checkpointer bridge    | VERIFIED | Creates `InMemorySaver` when LangGraph is installed.                                                                               |
| `src/llm_gateway_advisor/adapters/registry.py`             | Config + registry adapter gate             | VERIFIED | Fail-closed build path and capability gate exist.                                                                                  |
| `src/llm_gateway_advisor/adapters/anthropic.py`            | Anthropic adapter                          | VERIFIED | Complete/stream/usage/error normalization implemented and direct contract tests pass.                                              |
| `src/llm_gateway_advisor/adapters/openai_compatible.py`    | Gated secondary adapter                    | VERIFIED | LiteLLM-backed adapter implemented and direct contract tests pass.                                                                 |
| `src/llm_gateway_advisor/services/messages.py`             | Non-streaming wiring                       | WARNING  | Canonical transcript validation and ledger wiring exist, but real adapter capability check is broken for synchronous capabilities. |
| `src/llm_gateway_advisor/services/streaming.py`            | Streaming wiring                           | WARNING  | Usage/ledger wiring exists, but malformed advisor JSON leaves unresolved tool_use history.                                         |
| `src/llm_gateway_advisor/ingress/messages.py`              | Request-path wiring                        | VERIFIED | Ledger identity extraction, app-state wiring, and streaming branch integration exist.                                              |
| `config/gateway.example.yaml`                              | Example config for adapter gates           | VERIFIED | Anthropic enabled path and disabled-by-default `openai_compatible` gate documented.                                                |
| `tests/test_transcript_model.py`                           | Transcript preservation tests              | VERIFIED | Present and passing.                                                                                                               |
| `tests/test_transcript_validation.py`                      | Advisor history invariant tests            | VERIFIED | Present and passing.                                                                                                               |
| `tests/test_session_ledger.py`                             | Ledger boundary tests                      | VERIFIED | Present and passing.                                                                                                               |
| `tests/test_usage_aggregation.py`                          | Usage aggregation tests                    | VERIFIED | Present and passing.                                                                                                               |
| `tests/test_adapter_registry.py`                           | Registry gate tests                        | VERIFIED | Present and passing.                                                                                                               |
| `tests/test_orchestration_graph.py`                        | Orchestration contract tests               | VERIFIED | Present and passing.                                                                                                               |
| `tests/test_anthropic_adapter_contract.py`                 | Anthropic adapter contract tests           | VERIFIED | Present and passing.                                                                                                               |
| `tests/test_litellm_openai_compatible_adapter_contract.py` | Secondary adapter contract tests           | VERIFIED | Present and passing.                                                                                                               |

### Key Link Verification

| From                       | To                               | Via                                             | Status   | Details                                                                                                            |
| -------------------------- | -------------------------------- | ----------------------------------------------- | -------- | ------------------------------------------------------------------------------------------------------------------ |
| `transcript/conversion.py` | adapter boundary                 | `AdapterMessageRequest` construction            | VERIFIED | `transcript_to_adapter_request()` constructs `AdapterMessageRequest` with alias and provider model separation.     |
| `services/messages.py`     | `transcript/validation.py`       | `validate_advisor_history` before provider call | VERIFIED | Validation happens before adapter lookup/complete.                                                                 |
| `ingress/messages.py`      | `ledger/session.py`              | metadata identity to `context_for_request()`    | VERIFIED | Request metadata and user fields derive gateway-owned ledger context.                                              |
| `app.py`                   | `ledger/session.py`              | `app.state.ledger` injection                    | VERIFIED | App factory injects `SessionLedger`.                                                                               |
| `app.py`                   | `orchestration/checkpointing.py` | `app.state.checkpointer` injection              | VERIFIED | App factory injects LangGraph in-memory saver.                                                                     |
| `app.py`                   | `adapters/registry.py`           | `app.state.adapter_registry` construction       | VERIFIED | App factory builds registry from settings or injected adapters.                                                    |
| `services/messages.py`     | real provider adapters           | capability gate before `complete()`             | FAILED   | Non-streaming path still awaits synchronous `capabilities()` from real Phase 03 adapters, causing runtime failure. |
| `services/streaming.py`    | advisor transcript correctness   | tool_use → tool_result completion               | FAILED   | Malformed advisor JSON path resumes without injected `tool_result`.                                                |

### Data-Flow Trace (Level 4)

| Artifact                        | Data Variable                              | Source                                                           | Produces Real Data                                                                                      | Status  |
| ------------------------------- | ------------------------------------------ | ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ------- |
| `services/messages.py`          | canonical transcript + usage summary       | request body → transcript conversion + adapter response usage    | Yes                                                                                                     | FLOWING |
| `services/streaming.py`         | usage aggregator + finalized ledger append | stream events and advisor response usage                         | Yes, but malformed advisor JSON branch breaks semantic completion                                       | WARNING |
| `ingress/messages.py`           | `ledger_context.gateway_session_id`        | request metadata/user fields via `metadata_identity_from_body()` | Yes                                                                                                     | FLOWING |
| `adapters/anthropic.py`         | normalized message/stream/usage/error data | Anthropic SDK payloads                                           | Yes in adapter implementation; request-path non-stream integration blocked by sync-capability await bug | WARNING |
| `adapters/openai_compatible.py` | normalized message/stream/usage/error data | LiteLLM payloads                                                 | Yes in adapter implementation; request-path non-stream integration blocked by sync-capability await bug | WARNING |

### Behavioral Spot-Checks

| Behavior                                                         | Command                                                                                                                                                                                                                                                                                                                                                                                | Result                                                                           | Status |
| ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- | ------ |
| Phase 03 focused contracts pass                                  | `cd /home/seven/data/coding/projects/seven/llm-gateway-advisor && uv run pytest tests/test_transcript_model.py tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py tests/test_adapter_registry.py tests/test_orchestration_graph.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py -q` | `45 passed in 0.14s`                                                             | PASS   |
| Full project test suite remains green on merged main             | `cd /home/seven/data/coding/projects/seven/llm-gateway-advisor && uv run pytest -q`                                                                                                                                                                                                                                                                                                    | `94 passed in 0.39s`                                                             | PASS   |
| Phase 03 fixtures parse                                          | `cd /home/seven/data/coding/projects/seven/llm-gateway-advisor && python -m json.tool ...`                                                                                                                                                                                                                                                                                             | `OK`                                                                             | PASS   |
| App factory injects phase state                                  | `cd /home/seven/data/coding/projects/seven/llm-gateway-advisor && uv run python - <<'PY' ... create_app() ... PY`                                                                                                                                                                                                                                                                      | `AdapterRegistry`, `['anthropic', 'openai_compatible']`, `True`, `SessionLedger` | PASS   |
| Non-streaming request path accepts real adapter capability shape | `cd /home/seven/data/coding/projects/seven/llm-gateway-advisor && uv run python - <<'PY' ... await _adapter_for_non_streaming(...) ... PY`                                                                                                                                                                                                                                             | `TypeError: 'AdapterCapabilities' object can't be awaited`                       | FAIL   |

### Probe Execution

| Probe                  | Command                                            | Result                         | Status  |
| ---------------------- | -------------------------------------------------- | ------------------------------ | ------- |
| Phase 03 probe scripts | probe discovery under `scripts/*/tests/probe-*.sh` | None referenced for this phase | SKIPPED |

### Requirements Coverage

| Requirement | Source Plan(s)                    | Description                               | Status    | Evidence                                                                                                                                                                  |
| ----------- | --------------------------------- | ----------------------------------------- | --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| R10         | 03-01, 03-02, 03-04               | canonical transcript model                | SATISFIED | Transcript package exists; transcript tests pass; non-streaming service builds/validates transcript.                                                                      |
| R11         | 03-01, 03-02, 03-04               | multi-turn advisor history correctness    | BLOCKED   | Validation exists and non-streaming path uses it, but malformed advisor JSON in streaming resumes without `tool_result`, leaving history semantically inconsistent.       |
| R12         | 03-01, 03-03, 03-04, 03-06        | session ledger strategy                   | SATISFIED | `SessionLedger`, request metadata identity extraction, stateless fallback, and tests all present.                                                                         |
| R14         | 03-00, 03-05, 03-06               | adapter capability set                    | BLOCKED   | Registry and both adapters exist; direct adapter tests pass; request-path non-stream capability gating fails for real adapters because sync `capabilities()` are awaited. |
| R15         | 03-00, 03-05, 03-06, 03-07        | Anthropic + gated secondary adapter path  | BLOCKED   | Both adapters and config gates exist, but actual non-stream request-path use of the real adapters is broken by the capability await bug.                                  |
| R19         | 03-01, 03-03, 03-04, 03-05        | usage limit / budget control minimum loop | SATISFIED | `BudgetMetadata` foundation exists, usage summaries aggregate, and tests pass; hard enforcement remains intentionally out of scope.                                       |
| R20         | 03-01, 03-03, 03-04, 03-05, 03-06 | usage/cost aggregation                    | SATISFIED | Executor/advisor aggregation primitives and service wiring exist; tests pass; missing costs remain unavailable rather than fabricated.                                    |

### Anti-Patterns Found

| File                                            | Line    | Pattern                                                              | Severity | Impact                                                                                                          |
| ----------------------------------------------- | ------- | -------------------------------------------------------------------- | -------- | --------------------------------------------------------------------------------------------------------------- |
| `src/llm_gateway_advisor/services/messages.py`  | 70-72   | Direct `await adapter.capabilities()` in service layer               | BLOCKER  | Real Phase 03 adapters implement synchronous `capabilities()`, so non-streaming request-path integration fails. |
| `src/llm_gateway_advisor/services/streaming.py` | 241-245 | Malformed advisor JSON branch drops invocation without `tool_result` | BLOCKER  | Breaks transcript correctness for emitted tool_use/tool_result history in streaming mode.                       |

### Gaps Summary

Phase 03 landed most of the intended artifacts on main: transcript package, ledger, usage aggregation, LangGraph-oriented state, adapter registry, Anthropic adapter, OpenAI-compatible adapter, tests, and example config are all present and the focused test suite passes. However, the phase goal is not fully achieved in the current merged codebase.

The first blocker is wiring, not existence: the non-streaming request path still cannot use the real Phase 03 adapters because it awaits synchronous `capabilities()` methods. That means Anthropic and the gated secondary adapter are present but not actually usable end-to-end through the service path.

The second blocker is semantic correctness in streaming: malformed advisor tool JSON causes the gateway to resume the executor stream without emitting a matching error `tool_result`. That violates the multi-turn transcript/history correctness goal that this phase was supposed to establish.

Until those two gaps are fixed and re-verified, Phase 03 should not be treated as fully achieved.

---

_Verified: 2026-06-03T02:43:59Z_
_Verifier: Claude (gsd-verifier)_
