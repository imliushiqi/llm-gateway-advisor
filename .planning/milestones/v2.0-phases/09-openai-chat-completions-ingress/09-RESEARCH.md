# Phase 9: OpenAI Chat Completions Ingress - Research

**Researched:** 2026-07-23  
**Domain:** OpenAI Chat Completions wire-protocol translation over the existing protocol-neutral gateway  
**Confidence:** HIGH for the OpenAI SDK/API wire shapes and repository seams; MEDIUM for the interoperable post-SSE-start error extension.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

### 架构（研究结论，非可选）
- OpenAI ingress 是 Phase 5 seam 上的第二个 wire translator/renderer（`ingress/chat_completions.py`）：request 翻译为 `GatewayRequest`，`GatewayResponse`/`GatewayStreamEvent` 渲染为 OpenAI wire 形态。绝不 fork services/orchestration。
- 内部工作流不得 emit `choices`/`delta` 或 Anthropic event 名——渲染职责全部在 ingress renderer。
- golden fixtures 钉死 OpenAI 流事件序列（含 multi-tool-call、分片 arguments、`content: null`、usage-only final chunk、terminal ordering、`[DONE]`）。ROADMAP research flag：规划前由 researcher 用 context7/官方文档钉死 `finish_reason` 枚举与 chunk 语义。
- auth：OpenAI 风格 `Authorization: Bearer` 进入现有 auth/header allowlist 边界。

### 预算与错误（继承 Phase 7 契约）
- pre-stream 429 + `budget_exceeded` 与 mid-stream terminal error frame 的 OpenAI shape 由本 phase renderer 映射并以 fixture 锁定（关闭 BUDG-02 的 OpenAI 分支验证）。

### Claude's Discretion
Pydantic wire model 命名、fixture 文件组织、renderer 内部结构，遵循 ingress/messages.py 的既有模式自定。

### Deferred Ideas (OUT OF SCOPE)

- OpenAI Responses API ingress（OTH-01，v3+）。
- Codex（CDX-01，需 Responses-wire spike）。
- advisor schema mode（Phase 10）。
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|---|---|---|
| OAI-01 | `POST /v1/chat/completions` non-streaming response has correct choices / finish_reason / usage. | Non-stream response contract, finish-reason mapping, and fixture requirements below. |
| OAI-02 | `stream=true` produces correct delta SSE chunks, terminal ordering, `[DONE]`, and `include_usage` empty-choice final chunk. | Chunk schema, renderer state machine, and exact golden sequence below. |
| OAI-03 | Tool calls and `role: tool` round-trip losslessly through canonical transcript. | OpenAI ↔ canonical ↔ gateway mapping table and multi-tool fragment fixtures below. |
| OAI-04 | Advisor orchestration operates through this ingress without a business-flow fork. | Shared-core architecture, reserved advisor-tool handling, and orchestration flow below. |
| OAI-05 | Errors render as OpenAI JSON/error-SSE shapes without internal or Anthropic leakage. | Pre-stream and post-start error-rendering contract below. |
</phase_requirements>

## Summary

Implement a dedicated `ingress/chat_completions.py` translator/renderer and register `POST /v1/chat/completions`; do **not** call `create_message`, reuse `MessagesRequest`, or emit Anthropic SSE names. The established seam already exposes `GatewayRequest`, `GatewayResponse`, and `GatewayStreamEvent`, so protocol-specific parsing and rendering belong entirely at the ingress boundary. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:39-80`; VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:187-340`]

The OpenAI wire contract is specific: a non-stream response is a `chat.completion` with `choices[].message`, `choices[].finish_reason`, and usage; a normal stream consists of `chat.completion.chunk` objects whose `choices[].delta` carries the assistant role, content fragments, and indexed tool-call fragments. When `stream_options.include_usage` is true, an **additional** empty-`choices` usage chunk occurs immediately before `data: [DONE]`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion.py; CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py; CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_stream_options_param.py]

The current neutral request seam has no field for client `tools` or `tool_choice`, while `stream()` creates executor metadata containing only the injected advisor tool. Plan an additive, protocol-neutral tool-policy extension to the seam and merge it with the gateway-owned advisor tool at dispatch. Reject a client tool named `advisor`; silently overwriting it loses a client call and makes advisor interception ambiguous. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:39-52,283-306`; ASSUMED]

**Primary recommendation:** Build one strict OpenAI translator and one stateful OpenAI renderer over the shared gateway; first add a neutral tool-definition/tool-choice field to the seam, then lock all externally visible behavior using offline golden fixtures.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|---|---|---|---|
| Validate OpenAI request and authenticate Bearer token | API / Backend | — | FastAPI ingress owns HTTP validation and applies the existing gateway-token boundary. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:153-171,235-314`] |
| Translate messages/tools into canonical transcript and `GatewayRequest` | API / Backend | Database / Storage | The translator preserves wire correlation IDs before the shared workflow and ledger use them. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:187-205`; VERIFIED: codebase `src/llm_gateway_advisor/transcript/models.py:9-59`] |
| Route, execute provider calls, advisor hold/resume, usage, and budget | API / Backend | Database / Storage | The gateway service already owns provider selection, orchestration invocation, reservations, and settlement. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:232-354,357-478`] |
| Render JSON completion, SSE chunks, usage final chunk, and errors | API / Backend | — | `choices`, `delta`, `[DONE]`, and the OpenAI error envelope are wire concerns and must not enter the neutral workflow. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion.py; CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py] |

## Standard Stack

### Core

| Library / component | Version | Purpose | Why standard |
|---|---:|---|---|
| FastAPI + `fastapi.sse.EventSourceResponse` | existing locked stack | Route and SSE response boundary | Existing Anthropic ingress already uses it; reuse the server transport, not its event renderer. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:8-14,317-340`] |
| Pydantic | existing locked stack | Strict OpenAI wire request/response models | Existing ingress uses `BaseModel`, `extra="forbid"`, discriminated models, and `ValidationError` translation. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:8-12,28-108,264-271`] |
| Shared gateway seam | in-repo | Canonical request/result/stream workflow | It prevents a duplicated OpenAI orchestration, budget, and ledger path. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:39-80,232-478`] |
| OpenAI Chat Completions schema | current official contract | Target wire behavior | Official SDK types define completion/chunk object names, nullable deltas, tool-call shape, and finish reasons. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion.py; CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py] |

### Supporting

| Component | Purpose | When to use |
|---|---|---|
| `CanonicalTranscript` / `CanonicalContentBlock` | Preserve ordered text, tool-use, and tool-result semantics without OpenAI response objects in core logic. [VERIFIED: codebase `src/llm_gateway_advisor/transcript/models.py:28-59`] | Every OpenAI request translation and adapter request construction. |
| Existing error `GatewayError` | Preserve sanitized error information until the OpenAI ingress maps it to `{error:{message,type,param,code}}`. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/errors.py:15-121`] | Pre-stream errors and source data for terminal stream frames. |
| Existing fake-provider and JSON-fixture test pattern | Offline deterministic contract verification. [VERIFIED: codebase `tests/fixtures/streaming/`; VERIFIED: codebase `tests/test_streaming_contract.py:36-44`] | All new ingress behavior. |

### Alternatives Considered

| Instead of | Could use | Tradeoff |
|---|---|---|
| Dedicated OpenAI translator/renderer | Reuse `MessagesRequest` then rewrite final JSON | Rejected: the existing Messages request restricts roles to user/assistant and has Anthropic event rendering, so it cannot faithfully retain `role: tool`, `tool_call_id`, or OpenAI delta indexing. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:63-70,110-150`] |
| In-repo Pydantic models | Install/use OpenAI SDK at runtime | Rejected by repository scope: the requirements explicitly exclude a new OpenAI SDK dependency; SDK source is a schema reference, not a gateway runtime dependency. [VERIFIED: codebase `.planning/REQUIREMENTS.md:81-83`] |
| Gateway-neutral tool-policy extension | Store OpenAI `tools` only inside ingress | Rejected: provider dispatch occurs in shared `stream()` and currently replaces metadata with its advisor tool. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:283-306`] |

**Installation:** No package installation. [VERIFIED: codebase `.planning/REQUIREMENTS.md:81-83`]

## Architecture Patterns

### System Architecture Diagram

```text
OpenAI-compatible client
  POST /v1/chat/completions
       |
       v
chat_completions.py
  - Bearer auth / body validation
  - OpenAI messages + tools -> canonical transcript + GatewayRequest
       |
       v
shared services.gateway
  route -> adapter request -> executor stream
       |                     |
       |                     +-> advisor tool intercepted/held
       |                             |
       |                         non-stream advisor call
       |                             |
       |                         canonical tool_result
       |                             v
       |                         executor resume
       v
GatewayResponse / GatewayStreamEvent
       |
       v
chat_completions.py renderer
  JSON `chat.completion` OR SSE `chat.completion.chunk`
  -> optional empty-choice usage chunk -> `[DONE]`
```

The renderer must receive only `GatewayResponse`/`GatewayStreamEvent`, never raw provider events; the current Anthropic renderer demonstrates this boundary. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:209-232,317-340`; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:170-181`]

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── ingress/
│   ├── chat_completions.py   # OpenAI request models, translator, JSON/SSE/error renderer
│   ├── errors.py             # shared sanitized internal errors; add ingress-specific render helper if useful
│   └── messages.py           # existing Anthropic translator/renderer; no behavior regression
├── services/
│   └── gateway.py            # additive neutral client-tool policy and existing shared execution
└── transcript/
    └── conversion.py         # canonical OpenAI message/tool conversion helper only if it remains protocol-neutral

tests/
├── fixtures/chat_completions/ # non-stream and request/tool round-trip goldens
└── fixtures/streaming/        # OpenAI-specific SSE sequence goldens
```

[ASSUMED]

### Pattern 1: Strict request translator with an explicit supported subset

**What:** Define dedicated OpenAI Pydantic request models. Accept the needed roles (`system`, `user`, `assistant`, `tool`), preserve `tool_call_id`, support assistant `content: null` when `tool_calls` exists, and map all accepted fields into neutral types. Reject unsupported or ambiguous fields as a pre-stream OpenAI-shaped 400 rather than dropping them. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_assistant_message_param.py; CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_tool_message_param.py; ASSUMED]

**When to use:** On every `/v1/chat/completions` request before calling `complete()` or `stream()`.

**Contract to lock:**

| OpenAI request field | Required ingress behavior |
|---|---|
| `messages[].role` | Support `system`, `user`, `assistant`, and `tool`; do not coerce `tool` into `user`. The target SDK defines a `tool` message with required `tool_call_id`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_tool_message_param.py] |
| assistant `content` | Permit `null` when assistant `tool_calls` is present; `content` is not required in that case. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_assistant_message_param.py] |
| `tools` | Support `type: "function"`, function name/description/JSON-schema parameters as the Phase 9 subset. Preserve declaration order. The official type currently supports function tools. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_function_tool_param.py] |
| `tool_choice` | Carry `none`, `auto`, `required`, or named function selection through a neutral policy field to dispatch; do not silently ignore it. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py; ASSUMED] |
| `stream` / `stream_options.include_usage` | Set `GatewayRequest.stream`; retain renderer-only `include_usage` state outside the neutral business flow. `stream_options` is applicable only with streaming. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_stream_options_param.py] |
| `max_completion_tokens` | Prefer it when supplied; map its positive integer value to the shared `max_tokens` cap. It bounds completion generation including reasoning tokens. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py; ASSUMED] |
| `max_tokens` | Support as the deprecated compatibility alias when `max_completion_tokens` is absent; reject conflicting dual values deterministically. The official SDK calls `max_tokens` deprecated in favor of `max_completion_tokens`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py; ASSUMED] |
| `temperature` | Validate/range-check 0–2 and pass it to `GatewayRequest.temperature`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py] |
| `stop` | Accept one string or a list of up to four strings and map to `stop_sequences`; existing seam already has that neutral field. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:45-51`] |

### Pattern 2: Stateful OpenAI SSE renderer

**What:** Create per-request immutable envelope metadata once (`id`, `created`, client alias `model`) and render each neutral event to `data: {JSON}\n\n`; it maintains block-index → OpenAI tool-call-index and emits only wire chunks plus the terminal sentinel. All regular chunks have `object: "chat.completion.chunk"`, a stable ID, stable creation time, and a `choices` array. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py]

**When to use:** Only after `stream()` returns successfully; all failures before response creation remain regular JSON HTTP errors.

**Exact success sequence:**

1. The first content-bearing choice has `delta: {"role":"assistant", "content": ...}` or `delta: {"role":"assistant", "content": null, "tool_calls":[...]}`. `role`, `content`, and `tool_calls` are optional delta fields. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py]
2. Text emits one or more `delta.content` fragments; no artificial final concatenated message chunk. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py]
3. Every tool fragment has a stable OpenAI `index`; its initial fragment includes `id`, `type:"function"`, and `function.name`, and subsequent fragments may only include `function.arguments`. The SDK declares `id`, `type`, name, and arguments as optional on deltas, while `index` is required. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py]
4. Emit one terminal choice with `delta: {}` and `finish_reason` (`stop`, `length`, `tool_calls`, or `content_filter` as applicable); `function_call` exists only as a deprecated compatibility enum and should not be generated by this gateway. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py; ASSUMED]
5. If and only if `include_usage` is true, emit one additional chunk with `choices: []` and full usage. All preceding chunks carry `usage: null`; this extra chunk is before `data: [DONE]`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_stream_options_param.py]
6. Emit literal `data: [DONE]` with no JSON quoting, then close. [ASSUMED: the official SDK types describe the chunk preceding the `[DONE]` message, but do not model the sentinel itself in the inspected type source.]

### Pattern 3: Additive neutral tool policy; merge gateway-owned advisor tool

**What:** Extend `GatewayRequest` / adapter-request metadata with protocol-neutral client tool definitions and tool selection. At shared dispatch, merge client tools and the injected advisor tool under a reserved-name rule; retain the same `orchestrate_stream()` call and hold/resume behavior. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:136-151,283-347`; ASSUMED]

**When to use:** Any OpenAI request containing `tools` or `tool_choice`, including an assistant history turn that precedes `role: tool` results.

**Anti-patterns to avoid:**
- **`chat_completions.py` invokes `create_message`:** it inherits an incompatible role schema and Anthropic renderer. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:63-70,235-340`]
- **Render `GatewayStreamEvent.kind` as SSE `event:`:** OpenAI Chat Completions uses JSON chunk data and `[DONE]`, not Anthropic event names. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py; ASSUMED]
- **Treat tool-call arguments as parsed JSON while streaming:** arguments are string fragments and may not be valid JSON until complete. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py]
- **Silently discard unsupported request fields:** return a pre-stream OpenAI envelope naming the relevant `param`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/shared/error_object.py; ASSUMED]

## OpenAI Wire Contract and Mapping

### Non-streaming response

Return a response shaped as:

```json
{
  "id": "chatcmpl_...",
  "object": "chat.completion",
  "created": 0,
  "model": "client-model-alias",
  "choices": [{
    "index": 0,
    "message": {
      "role": "assistant",
      "content": "text or null",
      "tool_calls": [{
        "id": "call_...",
        "type": "function",
        "function": {"name": "name", "arguments": "{...}"}
      }]
    },
    "finish_reason": "stop"
  }],
  "usage": {
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "total_tokens": 0
  }
}
```

`object` is `chat.completion`; each choice has `index`, `message`, and a finish reason. Assistant message `content` and `tool_calls` are nullable/optional, respectively. Completion usage is optional in the SDK schema, but this gateway should emit zero-defaulted usage because OAI-01 requires it and the shared response has `AdapterUsage`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion.py; CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_message.py; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:55-65`; ASSUMED]

Use this renderer mapping:

| Gateway response | OpenAI non-stream response |
|---|---|
| `message_id` | `id`; preserve provider ID if it is a valid non-empty string, otherwise generate a `chatcmpl_` gateway ID. [ASSUMED] |
| request model alias | `model`; do not leak upstream executor model. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:209-231`; ASSUMED] |
| `role` | `choices[0].message.role`, constrained to `assistant`; treat a non-assistant provider response as contract failure. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_message.py; ASSUMED] |
| text `content_blocks` | concatenate/render ordered assistant text as `message.content`; emit `null` rather than `""` for a tool-call-only response. [ASSUMED] |
| tool-use `content_blocks` | `message.tool_calls[]` preserving ID, name, order, and serialized JSON `arguments`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_message.py; ASSUMED] |
| `stop_reason` | canonical mapping: natural/end turn → `stop`; max token limit → `length`; tool call terminal → `tool_calls`; filtering → `content_filter`; unknown value → sanitized 502 rather than invented enum. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion.py; ASSUMED] |
| `usage.input_tokens/output_tokens/total_tokens` | `prompt_tokens` / `completion_tokens` / `total_tokens`; derive total from the pair only if total is absent. [VERIFIED: codebase `src/llm_gateway_advisor/adapters/base.py` (AdapterUsage); ASSUMED] |

### Streaming response

A chunk has `object: "chat.completion.chunk"`; its `id` and `created` are constant for the request. `choices[].delta` carries partial content, the optional assistant role, and optional tool calls. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py]

| Neutral event / event state | OpenAI chunk choice |
|---|---|
| first assistant text/tool event | `{index:0, delta:{role:"assistant", content:"..."}}`; if tool-first, content may be `null`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py] |
| text delta | `{index:0, delta:{content:"fragment"}, finish_reason:null}`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py] |
| first tool call at canonical block `N` | `delta.tool_calls:[{index:<dense tool index>, id, type:"function", function:{name,arguments:<first fragment>}}]`. `index` must be independent of canonical block index when text/tool blocks interleave. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py; ASSUMED] |
| subsequent argument fragment | same dense `index`; `delta.tool_calls:[{index:<same>, function:{arguments:"fragment"}}]`; do not repeat or generate a new ID. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py] |
| one gateway event contains multiple calls | One choice `delta.tool_calls` contains multiple independently indexed entries; no collapsing. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py; ASSUMED] |
| normal terminal `message_stop` | `{index:0, delta:{}, finish_reason:<mapped enum>}`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py] |
| final usage observation, `include_usage=true` | separate chunk `{choices:[], usage:{prompt_tokens,completion_tokens,total_tokens}}`, then `[DONE]`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_stream_options_param.py] |

### Canonical transcript round-trip table

| OpenAI wire input / output | Canonical transcript | Gateway / adapter seam | Round-trip requirement |
|---|---|---|---|
| `system` message | system instruction value or canonical system message according to a deliberate translator rule | `GatewayRequest.system` and/or `transcript` | Preserve order/semantics; do not degrade to a user message. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:45-51`; ASSUMED] |
| user text | `CanonicalMessage(role="user", content=[text block])` | `transcript_to_adapter_request()` | Text remains ordered and unmodified. [VERIFIED: codebase `src/llm_gateway_advisor/transcript/models.py:39-59`; VERIFIED: codebase `src/llm_gateway_advisor/transcript/conversion.py:172-198`] |
| assistant text | `CanonicalMessage(role="assistant", content=[text block])` | shared transcript | Text remains assistant-role content. [VERIFIED: codebase `src/llm_gateway_advisor/transcript/models.py:39-59`] |
| assistant `tool_calls[i]` (`id`, function name, argument string) | ordered `CanonicalContentBlock(type="tool_use", id=<call id>, tool_use_id=<call id>, data={name,input/raw arguments})` | adapter message representation | IDs, ordering, name, and exact raw arguments must survive. Parse only at the orchestration boundary that needs validated input. [VERIFIED: codebase `src/llm_gateway_advisor/transcript/models.py:28-37`; ASSUMED] |
| `role:"tool"`, `tool_call_id`, content | `CanonicalMessage(role="user" or canonical tool role per shared model)`, ordered `tool_result` block carrying `tool_use_id=<tool_call_id>` | adapter message representation | `tool_call_id` must return as the original tool-use ID; orphan/duplicate IDs must use existing transcript validation failure behavior. [VERIFIED: codebase `src/llm_gateway_advisor/transcript/validation.py`; ASSUMED] |
| provider output tool use | `GatewayResponse.content_blocks` / stream `GatewayStreamEvent` | ingress renderer | Render to OpenAI `tool_calls`, never Anthropic `tool_use`. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:55-80`; ASSUMED] |
| advisor tool call | same canonical tool-use/result correlation sequence | existing `orchestrate_stream()` plus non-stream advisor call | The OpenAI renderer sees a regular function tool call/result flow only; it never emits `advisor_hold` markers. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:329-347`; VERIFIED: codebase `tests/test_streaming_contract.py:295-301`] |

**Planner warning:** Existing generic `build_transcript_from_messages()` only recognizes a string or a sequence of mappings with `type` and therefore cannot itself preserve OpenAI assistant `tool_calls` or a `role: tool` `tool_call_id`; Phase 9 needs explicit translation, not a raw call with OpenAI message dictionaries. [VERIFIED: codebase `src/llm_gateway_advisor/transcript/conversion.py:72-98,123-146`]

## Error Contract

### Pre-stream errors

Before any SSE bytes are sent, respond with the selected HTTP status and:

```json
{
  "error": {
    "message": "Session token budget exceeded.",
    "type": "budget_exceeded",
    "param": null,
    "code": "budget_exceeded"
  }
}
```

The official `ErrorObject` fields are `message`, `type`, optional `param`, and optional `code`. Preserve the Phase 7 status `429` and machine code `budget_exceeded`; map sanitized internal types to OpenAI `type`/`code` without exposing `GatewayError`, Anthropic event names, provider diagnostics, or request headers. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/shared/error_object.py; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:201-220`; VERIFIED: codebase `src/llm_gateway_advisor/ingress/errors.py:57-121`]

Recommended mappings are: validation/unsupported request → 400 `invalid_request_error`; failed Bearer token → 401 `authentication_error`; route/capability mismatch → 400 `invalid_request_error`; upstream unavailable → sanitized 502/503 `api_error`; budget → 429 `budget_exceeded`. The exact `type` taxonomy beyond the required error object fields is a gateway compatibility decision, so lock it in fixtures rather than claim it is an OpenAI-hosted API status taxonomy. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/shared/error_object.py; VERIFIED: codebase `src/llm_gateway_advisor/ingress/errors.py:15-23`; ASSUMED]

### Error after SSE begins

Once the response is 200 and chunks have been sent, an HTTP 4xx/5xx JSON response is impossible. OpenRouter documents the compatible operational pattern: pre-token failures use conventional JSON HTTP errors; after streaming begins it sends an SSE error object and terminates with a choice whose `finish_reason` is `error`. [CITED: https://openrouter.ai/docs/api-reference/streaming]

For Phase 7 `budget_exceeded` mid-stream, render one terminal **gateway extension** frame such as:

```json
{
  "id": "chatcmpl_...",
  "object": "chat.completion.chunk",
  "created": 0,
  "model": "client-model-alias",
  "choices": [{"index": 0, "delta": {}, "finish_reason": "error"}],
  "error": {
    "message": "Session token budget exceeded.",
    "type": "budget_exceeded",
    "param": null,
    "code": "budget_exceeded"
  }
}
```

Then close without a normal `finish_reason: "stop"`, a usage-only success chunk, or `[DONE]`. `error` is not one of the official OpenAI Chat Completions finish-reason literals, so this is intentionally an OpenRouter-compatible extension required by the phase’s post-start terminal-error decision; fixture it as an interoperability contract and document it, rather than presenting it as an official OpenAI success-stream shape. [CITED: https://openrouter.ai/docs/api-reference/streaming; CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py; VERIFIED: codebase `tests/test_budget_gateway.py:105-137`; VERIFIED: codebase `tests/test_streaming_contract.py:58-80`]

## Don't Hand-Roll

| Problem | Do not build | Use instead | Why |
|---|---|---|---|
| Second orchestration pipeline | OpenAI-specific advisor/budget/ledger service | existing `complete()` / `stream()` shared workflow | It already owns route resolution, provider capabilities, advisor flow, ledger, and budget settlement. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:232-478`] |
| SSE transport | Custom ASGI byte writer | existing `EventSourceResponse`, with a separate OpenAI payload renderer | The project already has a tested FastAPI SSE boundary. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:317-340`] |
| Client tool streaming accumulator in core | OpenAI `choices` / `delta` objects in `services/` | renderer-local block/tool-index state over neutral events | It retains protocol isolation demanded by the phase boundary. [VERIFIED: codebase `.planning/phases/09-openai-chat-completions-ingress/09-CONTEXT.md:23-27`] |
| Runtime OpenAI SDK integration | SDK client as a gateway dependency | in-repo Pydantic wire models and official SDK source as reference | Requirements exclude a new OpenAI SDK dependency. [VERIFIED: codebase `.planning/REQUIREMENTS.md:81-83`] |

**Key insight:** The difficult part is correlation and terminal ordering, not JSON serialization. Tool-call IDs, dense per-message tool indexes, fragment ordering, pre-stream status, and post-start terminal semantics need fixture contracts.

## Common Pitfalls

### Pitfall 1: Treating OpenAI ingress as an Anthropic wrapper

**What goes wrong:** A text-only demonstration passes while tool history, error envelopes, `content:null`, usage, and SSE event semantics are wrong. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:63-70,110-150`; VERIFIED: codebase `.planning/research/PITFALLS.md:8-26`]

**How to avoid:** Use a dedicated translator/renderer and assert no serialized OpenAI payload contains `content_block_delta`, `tool_use`, `advisor_hold`, or other internal markers. [VERIFIED: codebase `tests/test_streaming_contract.py:295-301`; ASSUMED]

### Pitfall 2: Losing `tool_call_id` or merging simultaneous calls

**What goes wrong:** The next `role:"tool"` turn cannot be joined to the original call, or call 0/call 1 argument fragments are joined into invalid JSON. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py]

**How to avoid:** Maintain an ordered mapping from canonical block/tool-use ID to dense OpenAI tool-call `index`; test a single delta containing two tool calls and interleaved fragments. [ASSUMED]

### Pitfall 3: Emitting `[DONE]` on budget failure

**What goes wrong:** A client reads a truncated completion as successful and may act on partial tool arguments. [VERIFIED: codebase `.planning/research/PITFALLS.md:30-48`]

**How to avoid:** Preflight failures are JSON 429. After stream start, emit exactly one fixture-locked error terminal frame, close the upstream, and do not emit a success terminal chunk, usage final chunk, or `[DONE]`. [CITED: https://openrouter.ai/docs/api-reference/streaming; VERIFIED: codebase `tests/test_budget_gateway.py:105-137`; ASSUMED]

### Pitfall 4: Ignoring `tools` / `tool_choice` because the seam lacks fields

**What goes wrong:** Input validates but dispatch erases client tools when it injects advisor metadata. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:283-306`]

**How to avoid:** Make the additive neutral tool-policy seam change an explicit first implementation task, including reserved advisor-name conflict validation. [ASSUMED]

### Pitfall 5: Putting `[DONE]` through JSON SSE serialization

**What goes wrong:** The client receives `data: "[DONE]"`, which is JSON text rather than the literal sentinel it expects. [ASSUMED]

**How to avoid:** Keep a small raw-SSE helper for the literal final line and golden-test the exact byte/frame sequence. The existing `_render_sse()` always JSON serializes payload data, so it cannot directly render the sentinel unchanged. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:110-120`]

## Code Examples

### OpenAI streaming tool-call fragments

```json
{"id":"chatcmpl_1","object":"chat.completion.chunk","created":0,"model":"gateway-model","choices":[{"index":0,"delta":{"role":"assistant","content":null,"tool_calls":[{"index":0,"id":"call_a","type":"function","function":{"name":"read_file","arguments":"{\"path\":\""}},{"index":1,"id":"call_b","type":"function","function":{"name":"search","arguments":"{\"q\":\""}}]},"finish_reason":null}],"usage":null}
{"id":"chatcmpl_1","object":"chat.completion.chunk","created":0,"model":"gateway-model","choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"function":{"arguments":"README.md\"}"}},{"index":1,"function":{"arguments":"gateway\"}"}}]},"finish_reason":null}],"usage":null}
{"id":"chatcmpl_1","object":"chat.completion.chunk","created":0,"model":"gateway-model","choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}],"usage":null}
```

This follows the official chunk model: each tool delta requires an `index`, while the ID/type/function name/arguments may be omitted from later fragments. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py]

### Usage final chunk and sentinel

```text
data: {"id":"chatcmpl_1","object":"chat.completion.chunk","created":0,"model":"gateway-model","choices":[],"usage":{"prompt_tokens":12,"completion_tokens":8,"total_tokens":20}}

data: [DONE]

```

The empty `choices` usage chunk immediately before the literal sentinel is required when `stream_options.include_usage` is true. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_stream_options_param.py]

## State of the Art

| Older approach | Current approach | Impact |
|---|---|---|
| `max_tokens` as the generation cap | `max_completion_tokens` is the current parameter; `max_tokens` is deprecated compatibility input. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py] | Translator should prefer the newer value while retaining a deterministic legacy path. |
| Deprecated `function_call` fields | `tools` / `tool_calls` function tool representation. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_message.py] | Emit only modern `tool_calls`; accept deprecated function-call behavior only if deliberately added later. |
| JSON error response after stream start | In-band terminal SSE error with the already-committed 200 status. [CITED: https://openrouter.ai/docs/api-reference/streaming] | Budget renderer must distinguish pre-stream from mid-stream failures. |

**Deprecated/outdated:** Do not render `finish_reason: "function_call"`; the official type retains it solely as deprecated compatibility. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion.py]

## Assumptions Log

| # | Claim | Section | Risk if wrong |
|---|---|---|---|
| A1 | A neutral `tool_definitions` / `tool_choice` extension is the appropriate shape for shared dispatch. | Summary / Patterns | A planner may need to adjust the specific internal field design, but must still preserve client tools. |
| A2 | Map `max_completion_tokens` to existing shared `max_tokens`, reject conflicting caps, and use client alias as response `model`. | Request / non-stream mapping | Compatibility behavior requires fixture confirmation. |
| A3 | Use an OpenRouter-style top-level `error` + `finish_reason:"error"` terminal chunk and omit `[DONE]` for post-start budget failure. | Error Contract | This is interoperable extension behavior, not an official OpenAI finish-reason value. |
| A4 | Build a renderer-local dense tool-call-index mapping distinct from canonical block index. | Streaming mapping | Existing normalized event detail may require a small seam addition. |
| A5 | Literal `[DONE]` needs a raw helper rather than the JSON serializing existing SSE helper. | Pitfalls | Exact FastAPI SSE serialization should be asserted by byte-level test. |

## Open Questions

1. **How is a non-advisor client tool result represented to upstream adapters after canonical conversion?**
   - What we know: canonical blocks have `type`, `id`, `tool_use_id`, and arbitrary data; the generic current converter only understands typed content lists. [VERIFIED: codebase `src/llm_gateway_advisor/transcript/models.py:28-37`; VERIFIED: codebase `src/llm_gateway_advisor/transcript/conversion.py:72-98`]
   - What's unclear: the exact normalized block data convention expected by every adapter for ordinary OpenAI client tools.
   - Recommendation: inspect the Phase 8 adapter tool normalization contract before implementation; write a unit-level translator/converter round-trip fixture before endpoint work. [ASSUMED]

2. **Which internal stream event carries enough information to distinguish a normal client tool call from the reserved advisor call?**
   - What we know: the existing orchestrator consumes injected `advisor` tool blocks and hides internal hold markers. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:315-347`; VERIFIED: codebase `tests/test_streaming_contract.py:295-301`]
   - What's unclear: whether current generic events surface the ordinary tool call’s name/input fragments needed for exact OpenAI rendering.
   - Recommendation: inventory actual `AdapterStreamEvent` fixtures and add a minimal neutral metadata field only if the existing `delta` cannot encode it. [ASSUMED]

3. **Does the target OpenCode client accept the no-`[DONE]` error terminal contract?**
   - What we know: streaming HTTP status cannot change after it begins, and the locked phase requires a terminal error frame. [CITED: https://openrouter.ai/docs/api-reference/streaming; VERIFIED: codebase `.planning/phases/09-openai-chat-completions-ingress/09-CONTEXT.md:29-30`]
   - What's unclear: client-specific reconnect/display behavior.
   - Recommendation: retain the fixture-locked OpenRouter-style extension now, then add the Phase 11 OpenCode offline smoke acceptance. [ASSUMED]

## Environment Availability

| Dependency | Required by | Available | Version | Fallback |
|---|---|---:|---|---|
| Python | gateway/test execution | ✓ | 3.14 environment via `uv run` | — [VERIFIED: local environment] |
| `uv` | project test command | ✓ | 0.11.31 | — [VERIFIED: local environment] |
| pytest | golden suite | ✓ | 9.0.3 | — [VERIFIED: local environment] |
| OpenAI Python SDK source | contract reference only, not runtime | ✓ | 2.40.0 | Official GitHub source URLs cited above [VERIFIED: local environment] |
| Context7 CLI/MCP | preferred documentation lookup | ✗ | — | Official OpenAI SDK source/API reference and OpenRouter documentation used. [VERIFIED: local environment] |

**Missing dependencies with no fallback:** None. [VERIFIED: local environment]

**Missing dependencies with fallback:** Context7 is unavailable; official source documentation is the fallback. [VERIFIED: local environment]

## Validation Architecture

### Test Framework

| Property | Value |
|---|---|
| Framework | pytest 9.0.3 [VERIFIED: local environment] |
| Config file | no dedicated config detected; existing tests run through `uv run pytest` [VERIFIED: codebase `tests/`; VERIFIED: local environment] |
| Quick run command | `uv run pytest -q tests/test_chat_completions_contract.py tests/test_chat_completions_streaming.py` [ASSUMED: Wave 0 paths] |
| Full suite command | `uv run pytest -q` [VERIFIED: local environment] |
| Existing suite collection | 247 tests collected before Phase 9. [VERIFIED: local environment] |

### Phase Requirements → Test Map

| Req ID | Behavior | Test type | Automated command | File exists? |
|---|---|---|---|---|
| OAI-01 | Correct non-stream JSON, choices, message content/null, tool calls, finish mapping, usage | endpoint + renderer golden | `uv run pytest -q tests/test_chat_completions_contract.py` | ❌ Wave 0 |
| OAI-02 | Role/content deltas, fragmented/multiple tool calls, terminal chunk, optional usage chunk, literal `[DONE]` | exact SSE frame golden | `uv run pytest -q tests/test_chat_completions_streaming.py` | ❌ Wave 0 |
| OAI-03 | assistant tool call / `role: tool` correlation and reversible canonical transcript mapping | translator + converter unit | `uv run pytest -q tests/test_chat_completions_transcript.py` | ❌ Wave 0 |
| OAI-04 | OpenAI ingress triggers advisor injection, interception, non-stream subcall, tool result, resume through shared core | endpoint integration fixture | `uv run pytest -q tests/test_chat_completions_streaming.py -k advisor` | ❌ Wave 0 |
| OAI-05 | JSON error envelope, 429 budget preflight, one terminal SSE budget error and no success terminal | endpoint + raw SSE golden | `uv run pytest -q tests/test_chat_completions_errors.py` | ❌ Wave 0 |
| SEAM-02 invariant | Frozen prior regression baseline remains unchanged | full regression | `uv run pytest -q` | ✅ existing suite; baseline had 168 tests at seam freeze, current suite collects 247. [VERIFIED: codebase `.planning/REQUIREMENTS.md:9-12`; VERIFIED: local environment] |

### Golden fixtures to author

1. `success.text-non-stream.json`: `chat.completion`, one `choices[0]`, `stop`, usage names and numerical invariants. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion.py]
2. `success.tool-non-stream.json`: assistant `content:null`, two output `tool_calls`, order and ID/name/raw argument preservation. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_message.py]
3. `request.tool-round-trip.json`: prior assistant two calls plus two `role:"tool"` responses using the matching `tool_call_id`s; includes rejected orphan/duplicate cases. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_tool_message_param.py]
4. `stream.text-and-terminal.json`: initial assistant role, content fragments, one empty-delta terminal chunk, then exact literal `[DONE]`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py; ASSUMED for literal sentinel verification]
5. `stream.multi-tool-fragments.json`: a `content:null` first chunk, two calls in a single chunk, separately interleaved argument fragments, exact dense indices, then `tool_calls` terminal and `[DONE]`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py]
6. `stream.include-usage.json`: normal terminal chunk, then **one** empty-choice full-usage chunk, then `[DONE]`; assert prior chunks use `usage:null`. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_stream_options_param.py]
7. `error.budget-preflight.json`: HTTP 429 body exactly `{error:{message,type,param,code}}`, provider dispatch count zero. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/shared/error_object.py; VERIFIED: codebase `tests/test_budget_gateway.py:82-102`]
8. `stream.budget-terminal.json`: some valid chunks then one in-band error terminal frame, upstream closes, and **no** normal terminal / usage chunk / `[DONE]`. [CITED: https://openrouter.ai/docs/api-reference/streaming; VERIFIED: codebase `tests/test_budget_gateway.py:105-137`]
9. `stream.advisor-hold-resume.json`: outbound OpenAI chunks contain no internal markers, preserve the advisor tool correlation, and resume text after injected result. [VERIFIED: codebase `tests/test_streaming_contract.py:245-301`; ASSUMED]

### Sampling Rate

- **Per task commit:** targeted new OpenAI test module(s) plus `uv run pytest -q tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_budget_gateway.py`. [VERIFIED: codebase test files]
- **Per wave merge:** `uv run pytest -q`. [VERIFIED: local environment]
- **Phase gate:** full suite green; frozen 168-test baseline behavior remains intact and newly added OpenAI goldens pass offline. [VERIFIED: codebase `.planning/REQUIREMENTS.md:9-12`; ASSUMED]

### Wave 0 Gaps

- [ ] `tests/test_chat_completions_contract.py` — OAI-01 response/rendering and OAI-05 pre-stream errors.
- [ ] `tests/test_chat_completions_streaming.py` — OAI-02, OAI-04, raw frame ordering, `[DONE]`, and terminal error behavior.
- [ ] `tests/test_chat_completions_transcript.py` — OAI-03 tool history round-trip / invalid ID correlation.
- [ ] `tests/test_chat_completions_errors.py` — if error tests are not kept in contract tests; avoid duplicated fixture parsing helpers. [ASSUMED]
- [ ] `tests/fixtures/chat_completions/` — non-stream/request/error goldens.
- [ ] OpenAI frame parser helper that preserves literal `data: [DONE]`; existing helper only JSON-decodes named events. [VERIFIED: codebase `tests/test_streaming_contract.py:20-33`]

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard control |
|---|---|---|
| V2 Authentication | yes | Reuse existing exact `Authorization: Bearer <gateway_token>` comparison; no client-to-provider credential forwarding outside allowlist. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:153-171`] |
| V3 Session Management | yes | Derive identity only from validated body metadata through the existing ledger context, not a client-selected session header. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:176-185`] |
| V4 Access Control | yes | Preserve configured route/model and adapter-registry capability gates; never accept client provider endpoint overrides. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:242-281,367-393`] |
| V5 Input Validation | yes | Pydantic strict models, minimum bounds, explicit unsupported-field errors, tool-name collision validation. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:28-108,249-271`; ASSUMED] |
| V6 Cryptography | no new cryptographic behavior | Do not introduce custom crypto; existing transport/deployment responsibility unchanged. [ASSUMED] |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard mitigation |
|---|---|---|
| OpenAI payload includes unrecognized routing/provider controls | Tampering / Elevation | `extra="forbid"` or explicit unsupported-field response; fields must never alter configured provider endpoints, keys, or allowlists. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:63-84,249-271`; ASSUMED] |
| Client supplies a tool named `advisor` | Tampering | Reject collision pre-stream; gateway-owned advisor tool remains reserved. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:136-151,283-306`; ASSUMED] |
| Error reflects raw provider/tool argument data | Information disclosure | Render only sanitized `GatewayError` message/type/code; do not emit provider raw errors, headers, transcript, or internal events. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/errors.py:50-121`; ASSUMED] |
| Partial tool JSON treated as executable | Tampering | Preserve fragments as strings; only validate/parse after full accumulation in the controlled orchestration boundary. [CITED: https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py; ASSUMED] |

## Sources

### Primary (HIGH confidence)

- [OpenAI Python SDK — `ChatCompletion`](https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion.py) — non-stream completion object and `finish_reason` enum.
- [OpenAI Python SDK — `ChatCompletionChunk`](https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_chunk.py) — chunk object, nullable delta fields, indexed fragmented tool calls, per-chunk ID/time, usage behavior.
- [OpenAI Python SDK — stream options](https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_stream_options_param.py) — `include_usage` empty-choice final usage chunk before `[DONE]`.
- [OpenAI Python SDK — completion parameters](https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py) — tools/tool choice, token-cap parameter status, temperature, stop, stream options.
- [OpenAI Python SDK — assistant messages](https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_assistant_message_param.py) — nullable assistant content with tool calls.
- [OpenAI Python SDK — tool messages](https://github.com/openai/openai-python/blob/main/src/openai/types/chat/chat_completion_tool_message_param.py) — `role:"tool"` and required `tool_call_id`.
- [OpenAI Python SDK — error object](https://github.com/openai/openai-python/blob/main/src/openai/types/shared/error_object.py) — `message`, `type`, optional `param`, optional `code`.
- [OpenRouter streaming reference](https://openrouter.ai/docs/api-reference/streaming) — conventional pre-stream HTTP error versus in-band post-start SSE error semantics.
- Repository source reads on 2026-07-23: `src/llm_gateway_advisor/ingress/messages.py`, `services/gateway.py`, `ingress/errors.py`, transcript models/conversion, `usage/budget.py`, and existing streaming/budget tests.

### Secondary (MEDIUM confidence)

- [OpenAI Chat Completions API reference](https://developers.openai.com/api/docs/api-reference/chat/create) — API-reference cross-check; automated fetch succeeded for response/chunk facts but API navigation/search access was limited in this environment.

### Tertiary (LOW confidence)

- None. All remaining implementation recommendations are explicitly tagged `[ASSUMED]` where source types/repository code do not determine the decision.

## Metadata

**Confidence breakdown:**
- Standard stack: **HIGH** — no new dependency; existing FastAPI/Pydantic ingress conventions and shared seam were inspected directly.
- Architecture: **HIGH** — locked context and current gateway/ingress code establish the required translator boundary; the missing tool-policy seam field is directly observable.
- Wire contract: **HIGH** — current official OpenAI SDK 2.40.0 source was inspected locally and cross-referenced to its official GitHub source.
- Mid-stream errors: **MEDIUM** — OpenRouter documents the compatible error frame pattern, but OpenAI’s own chunk enum does not include `error`; gateway behavior must be fixture-defined.
- Pitfalls: **HIGH** — grounded in concrete missing seam fields, existing renderer behavior, and protocol types.

**Research date:** 2026-07-23  
**Valid until:** 2026-08-22 for core contract; recheck the OpenAI API reference before release if wire compatibility scope expands.
