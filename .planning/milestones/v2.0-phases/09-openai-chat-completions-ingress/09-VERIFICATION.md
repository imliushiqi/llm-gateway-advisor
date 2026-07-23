---
phase: 09-openai-chat-completions-ingress
verified: 2026-07-23T07:35:00Z
status: passed
score: 5/5 must-haves verified
overrides_applied: 0
---

# Phase 9: OpenAI Chat Completions Ingress Verification Report

**Phase Goal:** OpenAI-protocol Agent 可经 `POST /v1/chat/completions` 使用与 Anthropic ingress 相同的 canonical transcript 和 advisor orchestration，而不引入第二套业务流程。
**Verified:** 2026-07-23T07:35:00Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

Roadmap success criteria merged with PLAN must-haves (OAI-01..05). Truths verified by reading the implementation and running the fixture-locked tests, not by trusting SUMMARY claims.

| # | Truth | Status | Evidence |
| - | ----- | ------ | -------- |
| 1 | OAI-01 — Non-stream `POST /v1/chat/completions` returns protocol-correct `chat.completion` with `choices`, supported `finish_reason`, and zero-defaulted OpenAI usage. | ✓ VERIFIED | Route registered at literal `/v1/chat/completions` (`src/llm_gateway_advisor/app.py:56-61`). Renderer `_render_chat_completion_response` emits `object:"chat.completion"`, single choice index 0, mapped finish reason, and `_usage` zero-defaults missing tokens (`src/llm_gateway_advisor/ingress/chat_completions.py:256-283, 246-253`). Fixture `tests/fixtures/chat_completions/success.text-non-stream.json` locks exact body; test `test_post_chat_completions_non_stream_success_matches_openai_fixture` (tests/test_chat_completions_contract.py:49-72) asserts `body["choices"]==expected["choices"]` and `body["usage"]==expected["usage"]`. |
| 2 | OAI-02 — `stream=true` produces OpenAI `chat.completion.chunk` frames: assistant role/content deltas, terminal empty-delta choice, literal unquoted `[DONE]`; with `include_usage`, exactly one empty-choices usage chunk between terminal choice and `[DONE]`. | ✓ VERIFIED | `_OpenAIStreamRenderer` emits only `chat.completion.chunk` objects (`chat_completions.py:286-416`); generator yields `f"data: {json}\n\n"` per chunk and the literal `data: [DONE]\n\n` sentinel without JSON serialization (`:438-446`). Test `test_chat_completions_streams_text_terminal_and_literal_done` (tests/test_chat_completions_streaming.py:107-116) asserts `raw.endswith("data: [DONE]\n\n")` and `"event:" not in raw`. Test `test_chat_completions_streams_usage_only_chunk_before_done` (:155-166) asserts `frames[-2]["choices"]==[]` and all earlier frames have `usage:null`. Fixtures `stream.text-and-terminal.json` and `stream.include-usage.json` lock exact frame order. |
| 3 | OAI-03 — `tool_calls` (including fragmented streaming arguments and single-chunk multi-call) and `role:"tool"` round-trip losslessly through the canonical transcript. | ✓ VERIFIED | `build_transcript_from_openai_messages` preserves assistant `tool_calls` id/name/raw-argument-string into ordered `tool_use` CanonicalContentBlocks and maps `role:"tool"` to user-role `tool_result` blocks by `tool_use_id`, then runs `validate_advisor_history` (`src/llm_gateway_advisor/transcript/conversion.py:151-214`). Test `test_openai_tool_history_round_trips_through_canonical_adapter_messages` (tests/test_chat_completions_transcript.py:22-73) asserts exact block data including raw fragmented `"input":"{\"path\":\"README"`; parametrized test (:76-81) rejects orphan/duplicate correlation. Multi-tool streaming: `test_chat_completions_streams_multi_tool_fragments_with_dense_indices` (tests/test_chat_completions_streaming.py:119-152) drives `block_index=4` and `7` tool blocks and asserts the fixture's first frame carries two indexed `tool_calls` in one chunk with fragmented arguments preserved. Non-stream tool-only: `test_post_chat_completions_tool_only_preserves_null_content_and_order` asserts `content:null` plus ordered tool_calls (`success.tool-non-stream.json`). |
| 4 | OAI-04 — Advisor orchestration (injection, interception, hold, non-stream subcall, result injection, resume) runs through the shared core without a second workflow and without leaking internal markers. | ✓ VERIFIED | Ingress calls shared `stream()` (`chat_completions.py:429-435`) and shared `complete()` (:494-500); no `create_message` or direct `orchestrate_stream` import (grep confirms zero hits in `chat_completions.py`). Shared gateway injects reserved advisor tool and merges client tools in declaration order (`src/llm_gateway_advisor/services/gateway.py:166-178`); client advisor-name collision rejected pre-dispatch (`test_stream_rejects_client_advisor_tool_before_adapter_dispatch`, tests/test_gateway_seam.py:444-461 asserts `stream_calls==0`). End-to-end advisor hold/resume test `test_chat_completions_streams_shared_advisor_hold_and_resume_without_markers` (tests/test_chat_completions_streaming.py:169-194) drives the executor→advisor subcall→resume path, asserts `advisor.complete_calls==1`, and asserts `{"advisor_hold","advisor_result_injected","executor_resume","content_block_delta","tool_use"}.isdisjoint(raw)`. Renderer additionally suppresses advisor tool-start events at the wire layer (`chat_completions.py:355-357`). |
| 5 | OAI-05 — Errors render as OpenAI shape (pre-stream JSON error object; mid-stream SSE terminal error frame), with 429 `budget_exceeded` and no Anthropic/internal leakage; no `[DONE]`/usage/success finish_reason on mid-stream cutoff. | ✓ VERIFIED | `_openai_error` maps sanitized `GatewayError` to `{error:{message,type,param,code}}` with 429 for `BUDGET_EXCEEDED`, 401 for `AUTHENTICATION_ERROR`, 400 otherwise (`chat_completions.py:152-175`). Pre-flight test `test_chat_completions_budget_preflight_matches_openai_fixture_without_dispatch` (tests/test_chat_completions_errors.py:146-155) asserts exact body equals `error.budget-preflight.json` and `complete_calls==0`. `_assert_openai_error` (:109-117) enforces the four-key error object and `"Anthropic" not in message` across validation/auth/unsupported-field cases (:120-143). Mid-stream: renderer's `BUDGET_EXCEEDED` branch emits one `finish_reason:"error"` chunk with the sanitized error object (`chat_completions.py:325-338`) and the generator returns immediately without usage/DONE (`:442-443`). Test `test_chat_completions_stream_budget_cutoff_emits_one_terminal_error_without_success_sentinel` (tests/test_chat_completions_errors.py:158-184) asserts `body.count('"type":"budget_exceeded"')==1`, `"data: [DONE]" not in body`, no `choices:[]`, no successful `finish_reason`, and `"Anthropic" not in body`, `"GatewayError" not in body`; reuses Phase 7 budget cutoff evidence (`stream_calls==1`, `closed is True`, `complete_calls==0`). |

**Score:** 5/5 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `src/llm_gateway_advisor/ingress/chat_completions.py` | Strict OpenAI request translator, non-stream renderer, stateful SSE renderer, OpenAI error renderer | ✓ VERIFIED | 503 lines; strict Pydantic wire models with `extra="forbid"` (:33-149); non-stream renderer (:256-283); stateful stream renderer with dense tool indices (:307-416); local OpenAI error renderer (:152-175); reuses `_require_gateway_auth`, `_ledger_context`, `forwarded_headers_from_allowlist` (:23-27, 461, 474, 479) |
| `src/llm_gateway_advisor/app.py` | Registers literal `POST /v1/chat/completions` route | ✓ VERIFIED | `app.add_api_route("/v1/chat/completions", create_chat_completion, methods=["POST"], ...)` (`:56-61`) |
| `src/llm_gateway_advisor/transcript/conversion.py` | Protocol-neutral OpenAI tool-history conversion into canonical tool_use / tool_result blocks | ✓ VERIFIED | New `build_transcript_from_openai_messages` (:151-214) preserves id/name/raw argument strings and runs `validate_advisor_history`; existing `build_transcript_from_messages` unchanged |
| `src/llm_gateway_advisor/services/gateway.py` | Additive neutral client-tool policy merged with the reserved advisor tool before dispatch | ✓ VERIFIED | `GatewayRequest.client_tool_definitions`/`tool_choice` fields (:54-55); `_executor_tool_metadata` rejects reserved `advisor` collisions and merges client tools with exactly one gateway advisor tool in declaration order (:157-178); shared `stream()` calls it before route resolution (:269-277) and dispatches `metadata=tool_metadata` (:343); shared `complete()` now accepts non-advisor tool-only responses (:467-483) while still rejecting advisor-only/malformed output |
| `tests/fixtures/chat_completions/*.json` | 9 additive offline goldens covering non-stream text/tool, request round-trip, stream text/multi-tool/usage/advisor, preflight 429, mid-stream budget terminal | ✓ VERIFIED | All 9 fixtures present and additive (git diff `ed74ccc..HEAD -- tests/fixtures/` shows only `chat_completions/` additions, 253 insertions, zero modifications elsewhere) |
| `tests/test_chat_completions_*.py` | 4 test modules covering contract / errors / streaming / transcript | ✓ VERIFIED | 586 lines across 4 modules; 14 OpenAI-specific tests pass plus full suite of 264 |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | --- | --- | ------ | ------- |
| `app.py` | `chat_completions.create_chat_completion` | FastAPI route registration | ✓ WIRED | `app.py:13` imports handler; `:56-61` registers literal `/v1/chat/completions` POST route |
| `chat_completions.create_chat_completion` | `services.gateway.complete` | Translated `GatewayRequest` to non-stream | ✓ WIRED | `chat_completions.py:494` calls `await complete(gateway_request, ...)` and `:501` renders the `GatewayResponse` |
| `chat_completions._create_chat_completions_stream` | `services.gateway.stream` | Translated `GatewayRequest` to stream | ✓ WIRED | `chat_completions.py:429` calls `await stream(gateway_request, ...)` and feeds `GatewayStreamEvent` to renderer |
| `chat_completions` renderer | shared `GatewayStreamEvent` (never raw adapter events) | Event consumption boundary | ✓ WIRED | `chat_completions.py:439` consumes `gateway_events` iterator of `GatewayStreamEvent`; no direct adapter import or call |
| `transcript.conversion.build_transcript_from_openai_messages` | `transcript.validation.validate_advisor_history` | Canonical tool_use_id correlation | ✓ WIRED | `conversion.py:213` calls `validate_advisor_history(transcript)` before returning |
| `services.gateway._executor_tool_metadata` | adapter `AdapterMessageRequest.metadata["tools"]` | Merged client + advisor tool policy | ✓ WIRED | `gateway.py:343` sets `metadata=tool_metadata`; `test_stream_merges_neutral_client_tools_with_the_reserved_advisor_tool` (tests/test_gateway_seam.py:415-441) asserts `metadata["tools"]` order is `[read_file, search_code, advisor]` |
| `services.streaming.orchestrate_stream` | OpenAI budget terminal chunk | `budget_exceeded` GatewayStreamEvent | ✓ WIRED | `streaming.py:222-226` yields `AdapterStreamEvent(event_type="budget_exceeded", ...)`; gateway forwards as `GatewayStreamEvent(kind="budget_exceeded")`; renderer branch at `chat_completions.py:325-338` emits one error frame; test asserts `body.count('"type":"budget_exceeded"')==1` |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | ------------- | ------ | ------------------ | ------ |
| `chat_completions._render_chat_completion_response` | `GatewayResponse.content_blocks` | shared `complete()` dispatching to a provider adapter | Yes — `test_post_chat_completions_non_stream_success_matches_openai_fixture` and `test_post_chat_completions_tool_only_preserves_null_content_and_order` drive real `ChatCompletionAdapter.complete` returns; fixture asserts match exact wire shape | ✓ FLOWING |
| `_OpenAIStreamRenderer.render` | `GatewayStreamEvent` sequence | shared `stream()` consuming a provider async iterator | Yes — streaming tests drive real `StreamingChatAdapter.stream` / `BudgetStreamingAdapter.stream` sequences; fixtures assert exact frame sequence including fragmented arguments and usage | ✓ FLOWING |
| `build_transcript_from_openai_messages` | OpenAI `messages` list | fixture `request.tool-round-trip.json` (offline) | Yes — transcript test asserts exact canonical block `data` dictionaries preserving raw argument strings | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| Full regression suite (must include v1 frozen baseline + all OpenAI additions) | `uv run python -m pytest -q` | `264 passed, 1 warning in 1.11s` (single pre-existing `httpx`/`starlette.testclient` deprecation warning) | ✓ PASS |
| OpenAI-focused suites (contract + errors + streaming + transcript) | `uv run python -m pytest -q tests/test_chat_completions_contract.py tests/test_chat_completions_errors.py tests/test_chat_completions_streaming.py tests/test_chat_completions_transcript.py` | `14 passed, 1 warning` | ✓ PASS |
| v1+ regression suites (gateway seam, streaming contract, messages contract, budget gateway, advisor orchestration) | `uv run python -m pytest -q tests/test_streaming_contract.py tests/test_messages_contract.py tests/test_budget_gateway.py tests/test_gateway_seam.py tests/test_advisor_orchestration.py` | `54 passed, 1 warning` | ✓ PASS |

### Probe Execution

Step 7c: SKIPPED (no `scripts/*/tests/probe-*.sh` probes declared for this phase; VALIDATION.md confirms "全部 fixture-first 自动验证" with no manual/probe verification required).

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| ----------- | ----------- | ----------- | ------ | -------- |
| OAI-01 | 09-02 | Non-streaming choices/finish_reason/usage | ✓ SATISFIED | Truth 1 above; `success.text-non-stream.json` fixture + contract test |
| OAI-02 | 09-03, 09-04 | SSE delta/terminal/[DONE]/include_usage ordering | ✓ SATISFIED | Truth 2 above; 4 stream fixtures + streaming tests |
| OAI-03 | 09-01, 09-02, 09-03 | tool_calls fragment/multi-call + role:tool round-trip | ✓ SATISFIED | Truth 3 above; transcript + multi-tool fixtures and tests |
| OAI-04 | 09-01, 09-03 | shared advisor orchestration without business-flow fork | ✓ SATISFIED | Truth 4 above; advisor-hold-resume fixture + gateway seam merge test |
| OAI-05 | 09-02, 09-04 | OpenAI error shape, 429 budget preflight, mid-stream terminal error, no leakage | ✓ SATISFIED | Truth 5 above; preflight and budget-terminal fixtures + error tests |

REQUIREMENTS.md traceability lists OAI-01/02/05 as Pending and OAI-03/04 as Complete (lines 17-21, 106-110). Codebase evidence supports marking **all five** as Complete; the REQUIREMENTS.md checkboxes were not yet updated by the orchestrator (out of scope for verification — those are state-doc updates bundled by the orchestrator).

No orphaned requirements: REQUIREMENTS.md Phase 9 mapping (lines 106-110) lists exactly OAI-01..05, and every one is claimed by at least one plan (`requirements:` frontmatter across 09-01..04) and verified above.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| `src/llm_gateway_advisor/services/gateway.py` | (renderer indirect via `_finish_reason`) | `_finish_reason(event.stop_reason, "")` in the stream `message_stop` path (`chat_completions.py:414`) passes an empty `request_id`; if a provider emits an unmapped stop_reason mid-stream, the resulting `GatewayError` would propagate inside the SSE generator after status 200 is committed. | ℹ️ Info | Latent robustness concern for an out-of-scope provider-contract edge case. Not exercised by any fixture and not a Phase 9 must-have (the locked budget/known-stop-reason cases all pass). No gap; surfaced for awareness only. |

No `TBD`/`FIXME`/`XXX`/`TODO`/`HACK`/`PLACEHOLDER` markers in `chat_completions.py`, `conversion.py`, or modified sections of `gateway.py`. No stub returns (`return None`/`return []`/`return {}`) that flow to user-visible wire output. No hardcoded empty data on rendered dynamic fields.

### Human Verification Required

None. The Phase 9 VALIDATION.md explicitly declares "全部 fixture-first 自动验证" with an empty Manual-Only Verifications table, and every observable truth is verifiable offline through fixtures and the FastAPI TestClient. Visual/real-time/external-service checks are not applicable to this protocol-translation phase.

### Gaps Summary

No gaps. All five OAI truths (OAI-01..05) are verified at Levels 1-4 (exists, substantive, wired, data flows). All seven new key links are wired. The 264-test full suite passes including the v1 frozen baseline (SEAM-02 invariant). The git diff confirms all fixture additions are strictly additive under `tests/fixtures/chat_completions/` (253 insertions, zero modifications to any pre-existing fixture), and source modifications are confined to `app.py` (+7), `chat_completions.py` (new, +503), `gateway.py` (+49/-2 additive tool-policy), and `conversion.py` (+67 additive translator). The OpenAI ingress is a wire-only layer: it imports zero Anthropic-specific ingress code, calls only shared `complete()`/`stream()`, and routes its errors through a local renderer that leaves the global Anthropic error handlers untouched.

**Test result:** `uv run python -m pytest -q` → `264 passed, 1 warning` (the single warning is a pre-existing `httpx`/`starlette.testclient` deprecation unrelated to Phase 9).

---

_Verified: 2026-07-23T07:35:00Z_
_Verifier: Claude (gsd-verifier)_
