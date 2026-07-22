---
phase: 03
slug: multi-turn-ledger-provider-adapters
status: ready
nyquist_compliant: true
wave_0_complete: false
created: 2026-06-02
updated: 2026-06-02
---

# Phase 03 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property                   | Value                                                                                                                                                                                                                                                                                                                 |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Framework**              | pytest 9.x via uv                                                                                                                                                                                                                                                                                                     |
| **Config file**            | `pyproject.toml`                                                                                                                                                                                                                                                                                                      |
| **Quick run command**      | `uv run pytest tests/test_streaming_contract.py tests/test_advisor_orchestration.py tests/test_fake_provider.py -q`                                                                                                                                                                                                   |
| **Phase targeted command** | `uv run pytest tests/test_transcript_model.py tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py tests/test_adapter_registry.py tests/test_orchestration_graph.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py -q` |
| **Full suite command**     | `uv run pytest -q`                                                                                                                                                                                                                                                                                                    |
| **Estimated runtime**      | Targeted feedback commands must stay under 60 seconds; full suite measured during execution                                                                                                                                                                                                                           |

---

## Sampling Rate

- **After every task commit:** Run the task-local `<verify><automated>` command from the active plan.
- **After each plan:** Run that plan's `<verification>` command.
- **After every plan wave:** Run `uv run pytest -q`.
- **Before `/gsd:verify-work`:** Full suite must be green with `uv run pytest -q`.
- **Max feedback latency:** 60 seconds for task-local feedback commands.

---

## Plan and Wave Map

| Plan ID | Wave | Role                                                                                                       | Requirements        | Primary Automated Command                                                                                                                                                                                                  | Status            |
| ------- | ---- | ---------------------------------------------------------------------------------------------------------- | ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------- |
| 03-00   | 1    | Package/docs checkpoint plus approved LangGraph install                                                    | R14/R15             | `uv run python -c "import langgraph, langchain, langchain_core"`                                                                                                                                                           | pending execution |
| 03-01   | 2    | RED tests for transcript, ledger, and usage                                                                | R10/R11/R12/R19/R20 | `uv run pytest tests/test_transcript_model.py tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py -q`                                                                         | pending execution |
| 03-06   | 2    | RED tests for adapter registry, LangGraph orchestration, and real adapter contracts                        | R12/R14/R15/R20     | `uv run pytest tests/test_adapter_registry.py tests/test_orchestration_graph.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py -q`                                      | pending execution |
| 03-02   | 3    | Canonical transcript and LangGraph state contracts                                                         | R10/R11             | `uv run pytest tests/test_transcript_model.py tests/test_transcript_validation.py tests/test_orchestration_graph.py -q`                                                                                                    | pending execution |
| 03-03   | 3    | Process-local ledger and usage aggregation primitives                                                      | R12/R19/R20         | `uv run pytest tests/test_session_ledger.py tests/test_usage_aggregation.py tests/test_config_settings.py -q`                                                                                                              | pending execution |
| 03-04   | 4    | Request-path wiring for transcript, ledger, usage, registry, and capability gates                          | R10/R11/R12/R19/R20 | `uv run pytest tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py tests/test_streaming_contract.py tests/test_advisor_orchestration.py tests/test_orchestration_graph.py -q` | pending execution |
| 03-05   | 5    | Registry/config primitives, provider dependencies, Anthropic adapter, and LiteLLM-backed adapter contracts | R14/R15/R19/R20     | `uv run pytest tests/test_adapter_registry.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py tests/test_fake_provider.py -q`                                            | pending execution |
| 03-07   | 6    | Example gateway configuration for Anthropic and disabled-by-default LiteLLM-backed OpenAI-compatible gates | R14/R15             | `uv run pytest tests/test_config_settings.py tests/test_adapter_registry.py -q`                                                                                                                                            | pending execution |

---

## Per-Task Verification Map

| Task ID  | Plan  | Wave | Requirement         | Threat Ref                       | Secure Behavior                                                                                                                    | Test Type            | Automated Command                                                                                                                                                                     | Test Contract Location                                                                               | Status            |
| -------- | ----- | ---- | ------------------- | -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- | -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ----------------- |
| 03-00-T1 | 03-00 | 1    | R14/R15             | T-03-00-01/T-03-00-02/T-03-SC    | Package legitimacy and provider wire shapes are approved before installs or implementation                                         | checkpoint plus grep | See 03-00-PLAN.md Task 1 `<verify>` grep command                                                                                                                                      | 03-00-PLAN.md                                                                                        | pending execution |
| 03-00-T2 | 03-00 | 1    | R14/R15             | T-03-00-01/T-03-SC               | Approved LangGraph dependencies exist before LangGraph-dependent tests/implementation                                              | import smoke         | `uv run python -c "import langgraph, langchain, langchain_core"`                                                                                                                      | pyproject.toml, uv.lock                                                                              | pending execution |
| 03-01-T1 | 03-01 | 2    | R10/R11             | T-03-01-01/T-03-01-02            | Canonical transcript and invalid advisor history RED tests exist before implementation                                             | RED pytest           | `uv run pytest tests/test_transcript_model.py tests/test_transcript_validation.py -q`                                                                                                 | tests/test_transcript_model.py, tests/test_transcript_validation.py                                  | pending execution |
| 03-01-T2 | 03-01 | 2    | R12/R19/R20         | T-03-01-03/T-03-01-04            | Ledger identity and usage/cost RED tests exist before implementation                                                               | RED pytest           | `uv run pytest tests/test_session_ledger.py tests/test_usage_aggregation.py -q`                                                                                                       | tests/test_session_ledger.py, tests/test_usage_aggregation.py                                        | pending execution |
| 03-06-T1 | 03-06 | 2    | R12/R14/R15/R20     | T-03-06-01/T-03-06-02/T-03-SC    | Registry, LangGraph state, and adapter contract RED tests exist before implementation                                              | RED pytest           | `uv run pytest tests/test_adapter_registry.py tests/test_orchestration_graph.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py -q` | tests/test_adapter_registry.py, tests/test_orchestration_graph.py, adapter contract tests            | pending execution |
| 03-02-T1 | 03-02 | 3    | R10                 | T-03-02-01                       | Canonical transcript preserves field semantics without durable storage                                                             | unit                 | `uv run pytest tests/test_transcript_model.py -q`                                                                                                                                     | src/llm_gateway_advisor/transcript/\*                                                                | pending execution |
| 03-02-T2 | 03-02 | 3    | R11                 | T-03-02-02                       | Invalid transcript maps to client-safe error before provider calls                                                                 | unit                 | `uv run pytest tests/test_transcript_validation.py -q`                                                                                                                                | src/llm_gateway_advisor/transcript/validation.py                                                     | pending execution |
| 03-02-T3 | 03-02 | 3    | R10/R11             | T-03-02-03                       | LangGraph state contracts keep gateway session data separate from model transcript data                                            | unit                 | `uv run pytest tests/test_orchestration_graph.py -q`                                                                                                                                  | src/llm_gateway_advisor/orchestration/state.py                                                       | pending execution |
| 03-03-T1 | 03-03 | 3    | R19/R20             | T-03-03-01                       | Usage aggregation preserves missing/unavailable sources without fabricated costs                                                   | unit                 | `uv run pytest tests/test_usage_aggregation.py -q`                                                                                                                                    | src/llm_gateway_advisor/usage/aggregation.py                                                         | pending execution |
| 03-03-T2 | 03-03 | 3    | R12                 | T-03-03-02/T-03-03-03            | Body metadata identity resolve-or-creates gateway-owned session IDs; absent metadata stays stateless                               | unit                 | `uv run pytest tests/test_session_ledger.py tests/test_config_settings.py -q`                                                                                                         | src/llm_gateway_advisor/ledger/session.py                                                            | pending execution |
| 03-04-T1 | 03-04 | 4    | R10/R11/R12/R19/R20 | T-03-04-01/T-03-04-03/T-03-04-04 | Non-streaming request path validates transcript, resolves ledger, aggregates usage, and gates adapter registry/capabilities        | integration          | `uv run pytest tests/test_transcript_validation.py tests/test_session_ledger.py tests/test_usage_aggregation.py -q`                                                                   | src/llm_gateway_advisor/services/messages.py, src/llm_gateway_advisor/ingress/messages.py            | pending execution |
| 03-04-T2 | 03-04 | 4    | R10/R11/R12/R19/R20 | T-03-04-02/T-03-04-03/T-03-04-04 | Streaming/advisor path aggregates finalized usage and updates ledger only after final stream events with registry/capability gates | integration          | `uv run pytest tests/test_orchestration_graph.py tests/test_streaming_contract.py tests/test_advisor_orchestration.py tests/test_usage_aggregation.py -q`                             | src/llm_gateway_advisor/services/streaming.py, src/llm_gateway_advisor/ingress/messages.py           | pending execution |
| 03-05-T1 | 03-05 | 5    | R14/R15             | T-03-05-01/T-03-05-02            | Registry/config gates control constructible provider adapters; request-path wiring remains owned by 03-04                          | unit                 | `uv run pytest tests/test_adapter_registry.py -q`                                                                                                                                     | src/llm_gateway_advisor/adapters/registry.py, settings/app files                                     | pending execution |
| 03-05-T2 | 03-05 | 5    | R14/R15/R20         | T-03-05-03/T-03-05-04/T-03-SC    | Anthropic and LiteLLM-backed adapters normalize complete/stream/capabilities/usage/errors without fallback                         | contract             | `uv run pytest tests/test_adapter_registry.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py tests/test_fake_provider.py -q`       | src/llm_gateway_advisor/adapters/anthropic.py, src/llm_gateway_advisor/adapters/openai_compatible.py | pending execution |
| 03-07-T1 | 03-07 | 6    | R14/R15             | T-03-07-01/T-03-07-02            | Example config preserves separate adapter gates and disabled-by-default secondary exposure                                         | config regression    | `uv run pytest tests/test_config_settings.py tests/test_adapter_registry.py -q`                                                                                                       | config/gateway.example.yaml                                                                          | pending execution |

---

## Wave 0 Requirements

Wave 0 test coverage is represented by early RED-test plans `03-01` and `03-06`, both in execution wave 2 because `03-00` must approve/install LangGraph before LangGraph-dependent tests import planned contracts.

- [x] Plan 03-01 defines failing tests for canonical transcript and multi-turn history semantics.
- [x] Plan 03-01 defines failing tests for explicit metadata-derived session ledger isolation and no-key stateless fallback.
- [x] Plan 03-01 defines failing tests for usage/cost aggregation across executor/advisor calls.
- [x] Plan 03-06 defines failing tests for adapter feature-flag gating, capability rejection, provider usage extraction, and error normalization.
- [x] Plan 03-00 verifies current official Anthropic/LiteLLM streaming and message wire shapes before real provider adapter implementation.
- [ ] Wave 0 execution complete. This remains false until Plans 03-01 and 03-06 have run and recorded RED results after Plan 03-00.

---

## Manual-Only Verifications

| Behavior                                                     | Requirement | Why Manual                                                                                             | Test Instructions                                                                                                                                                                                        |
| ------------------------------------------------------------ | ----------- | ------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Package legitimacy and official provider wire-shape approval | R14/R15     | RESEARCH marks package legitimacy as requiring blocking human approval before package-manager installs | Execute 03-00 Task 1. Confirm `langgraph`, `langchain`, `langchain-core`, `anthropic`, and `litellm` packages plus Anthropic/LiteLLM official docs URLs/versions before any `uv add` for those packages. |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify commands or a blocking checkpoint with automated evidence.
- [x] Sampling continuity: no 3 consecutive tasks without automated verify.
- [x] Wave 0 coverage is mapped to actual plans 03-01 and 03-06.
- [x] Actual plan IDs 03-00 through 03-07 are mapped with waves and commands.
- [x] No watch-mode flags.
- [x] Feedback latency target is under 60 seconds for task-local commands.
- [x] `nyquist_compliant: true` set in frontmatter.
- [ ] `wave_0_complete: true` set in frontmatter after Plans 03-01 and 03-06 execute successfully as RED-test plans.

**Approval:** strategy complete; execution pending
