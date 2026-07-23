# Phase 8: Provider Presets & Tool Normalization - Research

**Researched:** 2026-07-23  
**Domain:** OpenAI-compatible upstream-provider routing, LiteLLM stream normalization, and versioned offline capability contracts  
**Confidence:** MEDIUM — repository behavior and LiteLLM 1.87.0 chunk types were inspected locally; provider capability declarations are deliberately constrained to documented, model-sensitive facts and must be kept fixture-locked.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

### Adapter 修复（研究结论，非可选）
- `OpenAICompatibleAdapter` 必须 `from_config()` 消费 validated `base_url`/`api_key_env`；当前实现丢弃配置且只 emit 文本 + `message_stop`，无法驱动 advisor 拦截——这是本 phase 的核心缺口。
- OpenAI tool-call 流事件归一化为 canonical `AdapterStreamEvent` 语义（tool_use block 语义、分片 arguments 聚合、finish_reason → stop_reason 映射、usage 提取）。

### Presets
- preset 为静态版本化配置（非运行时探测）：endpoint、auth env var、model 映射、capability 声明（streaming / tool-call / usage 形态）。
- config + registry 双门 fail-closed 保持 v1 决策；preset 能力缺失 → capability gate 拒绝，不静默降级为纯文本。

### 测试
- 每 preset 一套 fake-provider capability matrix fixture（stream / non-stream / tool-call / usage / error）；registry fail-closed 负向测试。

### Claude's Discretion
preset 文件格式与存放位置（建议 config 模块内版本化 dict 或 YAML）、capability 声明字段命名，遵循既有 settings/registry 模式自定。

### Deferred Ideas (OUT OF SCOPE)
- OpenAI ingress 与其 golden fixtures（Phase 9）。
- provider-specific reasoning content 透传优化（v2.1+）。
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| PROV-01 | `OpenAICompatibleAdapter` consumes validated settings and normalizes OpenAI tool-call streams. | Exact source gaps, LiteLLM 1.87.0 chunk schema, canonical event sequence, and config forwarding pattern below. |
| PROV-02 | Versioned DeepSeek / OpenRouter / GLM presets expose endpoint, auth environment, model mapping, and capabilities. | Static `PresetV1` proposal and current provider capability matrix below. |
| PROV-03 | Each preset has a fake-provider capability matrix; unavailable capabilities fail closed at registry gate. | Fixture layout, negative test matrix, and gateway/registry gate integration points below. |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

No repository-local `CLAUDE.md` exists. The applicable project constraints are therefore the checked-in phase context and planning configuration:

- Keep the phase network-independent: all acceptance uses checked-in fake-provider replay fixtures. [VERIFIED: `08-CONTEXT.md`]
- Preserve fixture-first, frozen-dataclass, and fail-closed patterns. [VERIFIED: `08-CONTEXT.md`]
- Do not implement OpenAI ingress or provider-specific reasoning-content passthrough in this phase. [VERIFIED: `08-CONTEXT.md`]
- Nyquist validation is enabled; include automated validation architecture. [VERIFIED: `.planning/config.json`]
- The existing test suite is an immutable regression gate. Its current collected count is 222 and full run passes `222 passed`; the historic Phase-5 168-test baseline must remain unchanged as the protected v1 subset. [VERIFIED: local `uv run pytest -q`, `.planning/REQUIREMENTS.md`]

## Summary

Phase 8 should modify one adapter family rather than introduce new provider SDKs. `OpenAICompatibleAdapter.from_config()` currently executes `del config`, and `_request_kwargs()` reads only generic `LITELLM_OPENAI_COMPATIBLE_API_KEY` / `OPENAI_COMPATIBLE_API_KEY`; it never sends a configured `base_url`. Its non-stream path only turns `message.content` into text blocks and drops `message.tool_calls`; its stream path selects only `choices[0]`, emits a text `content_block_delta` when `delta.content` is a string, then emits `message_stop` when `finish_reason` appears. It drops `delta.tool_calls`, tool-call indexes/IDs/names/argument fragments, multi-choice chunks, and all configured endpoint/auth information. [VERIFIED: `src/llm_gateway_advisor/adapters/openai_compatible.py:36-140`]

The necessary boundary contract already exists. `AdapterStreamEvent` can represent a canonical Anthropic-like tool sequence: `content_block_start` with `block_type="tool_use"`, stable `block_index` and `tool_use_id`; one or more `content_block_delta` events whose delta has `type: "input_json_delta"` and `partial_json`; then `content_block_stop`; eventually `message_stop`. `orchestrate_stream()` detects exactly this sequence, accumulates `partial_json`, parses it only after block stop, and intercepts the reserved `advisor` tool. [VERIFIED: `src/llm_gateway_advisor/adapters/base.py:73-85`; `src/llm_gateway_advisor/services/streaming.py:40-54, 231-305`]

Provider presets must be static, versioned declarations that create this one adapter with server-owned base URL and secret environment variable. They must not probe a live endpoint or accept client-provided routes, headers, models, or credentials. Provider docs show meaningful drift: DeepSeek documents a final streaming usage chunk and `tool_calls` finish reason; OpenRouter documents streamed `delta.tool_calls`, final-chunk usage, comments/keep-alives, and a mid-stream `finish_reason: "error"`; the inspected GLM OpenAI-compatible guide states its endpoint and warns there remain OpenAI differences, but does not document streamed tool-call or usage behavior. Mark GLM tool streaming and streaming usage unavailable in v1 presets until fixtures and current official evidence prove otherwise. [CITED: https://api-docs.deepseek.com/api/create-chat-completion] [CITED: https://openrouter.ai/docs/guides/features/tool-calling] [CITED: https://openrouter.ai/docs/api-reference/streaming] [CITED: https://docs.bigmodel.cn/cn/guide/develop/openai/introduction]

**Primary recommendation:** Add a typed, immutable `PresetV1` catalog in `config/`, validate a provider’s selected preset and optional model aliases into its provider config, make `OpenAICompatibleAdapter` store only validated config, and normalize each incoming OpenAI-compatible chunk into explicit canonical block lifecycle events before it reaches orchestration.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Validate preset name, endpoint, secret environment variable, model aliases | API / Backend | — | These are operator-owned, server-side routing controls; clients must not influence upstream destination or credentials. [VERIFIED: `settings.py`, `validate.py`] |
| Construct LiteLLM request with selected endpoint and credential | API / Backend | External provider | The adapter is the sole provider SDK boundary and must consume the validated provider configuration. [VERIFIED: `registry.py:90-108`; `openai_compatible.py:36-113`] |
| Normalize OpenAI text/tool/usage chunks | API / Backend | — | Provider-specific wire chunks must become `AdapterStreamEvent` before gateway orchestration. [VERIFIED: `base.py:73-85`; `streaming.py:231-305`] |
| Intercept `advisor` tool invocation | API / Backend | — | `orchestrate_stream()` owns the canonical advisor hold/result/resume state machine. [VERIFIED: `streaming.py:161-305`] |
| Declare and reject unavailable capabilities | API / Backend | — | Config validation and registry dispatch must both enforce the static contract before dispatch. [VERIFIED: `validate.py:23-46`; `registry.py:42-68`] |
| Replay provider-specific behavior in tests | Test fixtures | API / Backend | Fake adapters provide network-free capability evidence and preserve reproducibility. [VERIFIED: `adapters/fake.py:20-136`] |

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `litellm` | `1.87.0` installed / `>=1.87.0` project constraint | Existing async OpenAI-compatible completion boundary. | Already locked into the project and exposes the OpenAI-like streamed `choices[].delta.tool_calls[]` / `usage` shape to normalize; do not add a provider SDK. [VERIFIED: local `importlib.metadata`; local LiteLLM 1.87.0 source] |
| Pydantic / Pydantic Settings | existing project dependency | Typed preset/config parsing and semantic validation. | Existing settings pattern; static presets should be parsed before registry construction, never dynamically detected. [VERIFIED: `settings.py:1-145`] |
| pytest plus checked-in JSON fixtures | existing dev dependency | Offline provider matrix and fail-closed regression tests. | Existing fake-provider replay pattern is deterministic and network-free. [VERIFIED: `adapters/fake.py:20-136`; `tests/test_fake_provider.py`] |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| Python stdlib `os` | Python `>=3.14` project constraint | Resolve the preset-selected `api_key_env` only when making a provider request. | Keep raw secret out of `Settings`, diagnostics, fixtures, and logging. [VERIFIED: `anthropic.py:29-39`; `pyproject.toml`] |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Static typed catalog in `config/presets.py` | YAML preset file | A YAML format adds parsing/versioning/file-discovery surface without enabling an operator need in this phase. Use a frozen in-package catalog, then validate a config’s `preset` reference. [ASSUMED] |
| One `openai_compatible` adapter | DeepSeek / OpenRouter / GLM SDK adapters | Adds SDKs and divergent response paths; contradicts the existing LiteLLM adapter boundary. [VERIFIED: `.planning/REQUIREMENTS.md:76-83`; `registry.py:96-108`] |

**Installation:** No package installation is required. Reuse the installed, locked LiteLLM path. [VERIFIED: `pyproject.toml`; local LiteLLM 1.87.0]

## Package Legitimacy Audit

No new external package is recommended or installed by this phase.

| Package | Registry | Age | Downloads | Source Repo | slopcheck | Disposition |
|---------|----------|-----|-----------|-------------|-----------|-------------|
| `litellm` | PyPI | existing dependency | not required for this phase | https://github.com/BerriAI/litellm | OK (tool reported the verdict before its post-check installer failed because global `pip` is absent) | Reuse only; no install task |

**Packages removed due to slopcheck [SLOP] verdict:** none  
**Packages flagged as suspicious [SUS]:** none

The `slopcheck` package scan returned `OK` for `litellm`; its attempt to run a global `pip install` subsequently failed because no global `pip` executable exists. This does not affect the existing project virtual environment or the no-install plan. [VERIFIED: local `slopcheck install litellm` output]

## Provider Capability Matrix

`tool_streaming` and `streaming_usage` are preset declarations, not optimistic guesses. A value of `false` means the registry must reject a route that requires that capability before making an upstream request. `reasoning` is recorded only for observability/version documentation in this phase and is not passed through. [VERIFIED: `08-CONTEXT.md`; `.planning/REQUIREMENTS.md:36-40`]

| Preset ID / schema | Base URL | Auth env | Model mapping policy | Text stream | Tool-call stream | Usage form | Reasoning | Evidence / phase declaration |
|---|---|---|---|---|---|---|---|---|
| `deepseek@v1` | `https://api.deepseek.com` | `DEEPSEEK_API_KEY` | Explicit config alias → `deepseek-chat` / `deepseek-reasoner`; do not infer model capability | true | true, fixture must cover `finish_reason: tool_calls` and fragment aggregation | final stream chunk contains `usage`; normalize OpenAI `prompt_tokens`, `completion_tokens`, `total_tokens` | provider field exists but is out of scope to pass through | Base URL and final streaming usage/finish reasons documented. [CITED: https://api-docs.deepseek.com/quick_start/pricing] [CITED: https://api-docs.deepseek.com/api/create-chat-completion] |
| `openrouter@v1` | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | Explicit config alias → exact configured model string; no implicit routing policy, fallback, or client model override | true; skip SSE keep-alive comments | true; parse `choices[0].delta.tool_calls`, execute only at `finish_reason == "tool_calls"` | final stream chunk `usage`; non-stream usage always returned | do not pass through provider-specific reasoning | Docs require a capability-aware model choice; OpenRouter can fallback across upstream providers. [CITED: https://openrouter.ai/docs/guides/features/tool-calling] [CITED: https://openrouter.ai/docs/api-reference/streaming] [CITED: https://openrouter.ai/docs/api-reference/overview] |
| `glm@v1` | `https://open.bigmodel.cn/api/paas/v4/` | `ZAI_API_KEY` | Explicit config alias → GLM model selected by operator | true | **false until current model-specific streaming tool fixture and official evidence are added** | **false until documented/fixture-proven** | do not pass through | The OpenAI-compatible guide gives the endpoint and warns there are still OpenAI differences; it did not document streamed tool calls or usage. This fail-closed declaration is intentional. [CITED: https://docs.bigmodel.cn/cn/guide/develop/openai/introduction] |

**Important provider qualification:** the static preset describes the tested gateway contract, not every model sold by a provider. OpenRouter itself may route/fallback across upstream providers after errors or rate limits, so its fixture proves the gateway’s parsing/gating behavior rather than an immutable upstream provider identity. [CITED: https://openrouter.ai/docs/api-reference/overview]

## Architecture Patterns

### System Architecture Diagram

```text
operator YAML
    |
    v
Settings + semantic validation ---- reject unknown preset / invalid override / invalid route
    |
    v
PresetV1 catalog (id + schema_version + endpoint + env + aliases + capabilities)
    |
    v
AdapterRegistry.build(provider) ---- enabled + allowlisted factory gate
    |
    v
OpenAICompatibleAdapter(validated base_url, api_key_env, capability declaration)
    |
    +--> LiteLLM acompletion(model, api_base, api_key, stream, tools)
    |            |
    |            v
    |      OpenAI-compatible chunks
    |      text | delta.tool_calls[index] | finish_reason | usage
    |            |
    v            v
canonical AdapterStreamEvent block lifecycle
    |
    v
registry require_capability + orchestrate_stream
    |                                  |
    |                                  +--> advisor tool hold / JSON fragment accumulation / subcall / resume
    v
Anthropic ingress renderer (existing; OpenAI ingress is Phase 9)
```

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── adapters/
│   ├── openai_compatible.py  # Config-owned LiteLLM request and OpenAI chunk normalization
│   └── registry.py           # Enabled/factory/capability fail-closed gates
├── config/
│   ├── presets.py            # Frozen PresetV1 catalog, schema version and lookup
│   ├── settings.py           # Typed provider configuration including preset reference
│   └── validate.py           # Pure offline preset/alias/capability semantic checks
└── services/
    └── gateway.py            # Require executor/advisor capabilities before dispatch

tests/
├── fixtures/providers/
│   ├── deepseek-v1.json
│   ├── openrouter-v1.json
│   └── glm-v1.json
├── test_litellm_openai_compatible_adapter_contract.py
├── test_provider_presets.py
└── test_adapter_registry.py
```

### Pattern 1: Store validated adapter configuration, then pass it on every call

**What:** `from_config()` creates an adapter with a typed internal immutable config containing `base_url`, `api_key_env`, the preset’s capability declaration, and no raw secret. `_request_kwargs()` reads the selected environment variable at call time and sends `api_base` / `base_url` in LiteLLM’s documented-compatible keyword used by the existing client contract.

**When to use:** Every registry-created OpenAI-compatible provider. Test-injected adapters may still be constructed directly with a stub client and explicit immutable configuration.

**Example:**

```python
# Source: repository pattern + LiteLLM 1.87.0 local stream model inspection
@dataclass(frozen=True, slots=True)
class OpenAICompatibleConfig:
    base_url: str
    api_key_env: str
    capabilities: AdapterCapabilities

@classmethod
def from_config(cls, config: Mapping[str, Any]) -> "OpenAICompatibleAdapter":
    return cls(config=OpenAICompatibleConfig.from_validated_mapping(config))

def _request_kwargs(self, request: AdapterMessageRequest, *, stream: bool) -> dict[str, Any]:
    kwargs = {"model": request.provider_model, "messages": list(request.messages), "stream": stream,
              "api_base": self._config.base_url}
    api_key = os.getenv(self._config.api_key_env)
    if api_key:
        kwargs["api_key"] = api_key
    if request.metadata.get("tools"):
        kwargs["tools"] = request.metadata["tools"]
    return kwargs
```

Do not silently fall back to `OPENAI_COMPATIBLE_API_KEY`: a configured preset is invalid when its declared `api_key_env` is absent for a live dispatch. This phase should choose a client-safe normalized provider-unavailable/configuration error, while `validate-config` remains network-free and only validates the environment variable name—not that a secret exists. [ASSUMED]

### Pattern 2: Normalize each tool-call index into canonical block lifecycle events

**What:** Keep per-stream state keyed by `(choice_index, tool_call.index)`. On a tool call’s first fragment, emit `content_block_start` with its actual `id`, function `name`, and a deterministic gateway `block_index`; every nonempty `function.arguments` fragment becomes `content_block_delta` with `{"type": "input_json_delta", "partial_json": fragment}`. Do not parse JSON in the adapter. At `finish_reason == "tool_calls"`, emit `content_block_stop` for every open tool block, then one `message_stop` with `stop_reason="tool_use"`.

**When to use:** Any chunk that has `delta.tool_calls`. It supports one chunk containing multiple calls and arbitrary argument fragmentation.

**Why this exact shape:** The LiteLLM 1.87.0 local `Delta` model exposes `tool_calls`; each `ChatCompletionDeltaToolCall` has `index`, optional `id`, optional `type`, and a `function` whose `name` may be absent in later fragments and whose `arguments` is a string. `orchestrate_stream()` already accumulates the specific canonical `input_json_delta` shape. [VERIFIED: local LiteLLM 1.87.0 `types/utils.py` (`Delta`, `ChatCompletionDeltaToolCall`) ; `streaming.py:77-95, 231-305`]

**Example:**

```python
# Source: canonical service contract in services/streaming.py
# First fragment for tool_calls[0]
AdapterStreamEvent(
    event_type="content_block_start",
    block_index=0,
    block_type="tool_use",
    tool_use_id="call_advisor_1",
    delta={"name": "advisor", "type": "tool_use"},
)
# Every function.arguments fragment, without JSON parsing
AdapterStreamEvent(
    event_type="content_block_delta",
    block_index=0,
    block_type="tool_use",
    tool_use_id="call_advisor_1",
    delta={"type": "input_json_delta", "partial_json": "{\"question\":\"..."},
)
# At `finish_reason: tool_calls`
AdapterStreamEvent(event_type="content_block_stop", block_index=0, block_type="tool_use", tool_use_id="call_advisor_1")
AdapterStreamEvent(event_type="message_stop", stop_reason="tool_use")
```

### Pattern 3: A capability gate must use the selected preset declaration, not the adapter-family default

**What:** `AdapterCapabilities` should be supplied per adapter instance from the selected preset. Replace the current sentinel `supports_tool_use_blocks="openai_compatible"` with an actual `bool`; `require_capability()` already treats only `is True` as supported. Add granular static capabilities if needed—e.g. `supports_streaming_tool_use` and `supports_streaming_usage`—and call the relevant gate before dispatch.

**When to use:** Gate every feature whose event contract is required, especially the executor’s advisor-tool stream. Do not permit an adapter to emit text when a tool-capable route has been requested.

**Example:**

```python
# Source: registry behavior in adapters/registry.py:56-82
executor = await registry.require_capability(provider, settings, "supports_streaming_messages")
if request_requires_advisor_tool_stream:
    executor = await registry.require_capability(provider, settings, "supports_streaming_tool_use")
```

Adding fields to the frozen `AdapterCapabilities` needs defaults or simultaneous updates to every fixture/test adapter. The planner should choose one explicit approach and include the whole repository in the wave. [VERIFIED: `base.py:62-71`; `registry.py:56-82`; `adapters/fake.py:35-43`]

### Anti-Patterns to Avoid

- **Use `del config` / generic process-wide credential fallback:** bypasses the config-owned endpoint/secret boundary and makes DeepSeek/OpenRouter/GLM presets nonfunctional. [VERIFIED: `openai_compatible.py:36-39, 98-113`]
- **Treat a tool delta as text or emit only `message_stop`:** advisor interception only begins at `content_block_start` for `tool_use`, then depends on input JSON deltas and block stop. [VERIFIED: `streaming.py:231-305`]
- **Join arguments and parse them in the adapter:** destroys fragment-level behavior and changes malformed-JSON handling owned by orchestration. Preserve fragments; parse after block stop in `AdvisorToolBlock.complete_input`. [VERIFIED: `streaming.py:40-54, 251-305`]
- **Use only `choices[0]` without retaining `choice.index` and `tool_call.index`:** cannot correctly model a chunk with multiple calls and makes ordering nondeterministic. [VERIFIED: `openai_compatible.py:129-140`; local LiteLLM 1.87.0 chunk schema]
- **Advertise GLM tool streaming because it has an OpenAI-compatible endpoint:** current official guide does not establish this behavior. Declare it unavailable and reject dependent routes until fixture/documentation evidence changes. [CITED: https://docs.bigmodel.cn/cn/guide/develop/openai/introduction]
- **Live probe at validation time:** `validate-config` must not construct adapters or use the network. [VERIFIED: `validate.py:23-46`; `tests/test_config_dry_run.py:206-220`]

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Upstream transport, SSE connection management, auth HTTP handling | Per-provider HTTP/SSE clients | Existing LiteLLM `acompletion` adapter boundary | The project already uses LiteLLM; separate SDKs would multiply provider protocol behavior. [VERIFIED: `openai_compatible.py:22-27`; `pyproject.toml`] |
| Provider capability discovery | Runtime endpoint/model probing | Static versioned preset declarations plus offline fixtures | Live checks are nondeterministic, credential/network dependent, and violate the phase’s network-free acceptance rule. [VERIFIED: `08-CONTEXT.md`; `tests/test_config_dry_run.py:206-220`] |
| JSON-fragment parsing and advisor control flow | New tool-loop implementation in adapter | Existing `orchestrate_stream()` canonical tool lifecycle | It already owns hold/resume, malformed JSON result injection, accounting, and terminal transcript handling. [VERIFIED: `streaming.py:161-325`] |
| Custom secret storage | Persisted tokens or raw provider config dumps | Environment-variable reference plus existing redaction | Avoids secrets in config validation output, fixtures, logs, or ledger. [VERIFIED: `anthropic.py:29-39`; `validate.py:121-136`] |

**Key insight:** the adapter should translate wire shape, not own advisor semantics. Its only state is stream-local correlation needed to turn provider fragments into canonical lifecycle events.

## Common Pitfalls

### Pitfall 1: Config validation accepts a provider but the adapter ignores it

**What goes wrong:** A YAML provider specifies `base_url` and `api_key_env`, but LiteLLM receives neither and uses a generic credential/default endpoint.

**Why it happens:** `from_config()` explicitly discards config and `_request_kwargs()` reads generic environment variables. [VERIFIED: `openai_compatible.py:36-39, 98-113`]

**How to avoid:** Make config typing/semantic validation prove that each provider references an existing preset and allows only a documented base URL/model mapping override policy. Store the validated values on the adapter and assert stub-client kwargs include `api_base` and the selected secret value.

**Warning signs:** A DeepSeek, OpenRouter, and GLM adapter produce identical outbound kwargs; test assertions see `LITELLM_OPENAI_COMPATIBLE_API_KEY`; a provider config has no observable effect.

### Pitfall 2: Tool fragments do not form the canonical advisor stream

**What goes wrong:** The stream emits only text and `message_stop`, or emits a whole parsed object once. Advisor interception never occurs or handles malformed JSON differently than the v1 contract.

**Why it happens:** Current implementation only maps `delta.content`, and normal OpenAI-compatible chunks carry tool information under `choices[].delta.tool_calls[]`. [VERIFIED: `openai_compatible.py:129-140`; local LiteLLM 1.87.0 source]

**How to avoid:** Fixture a first fragment (id/name/index), argument-only later fragments, a single chunk with two calls, and `finish_reason: tool_calls`. Assert the exact start/delta/stop/message-stop sequence and that `orchestrate_stream()` produces the advisor hold/result/resume behavior.

**Warning signs:** `supports_tool_use_blocks` remains a string; `tool_calls` does not appear in adapter tests; JSON is parsed before `content_block_stop`.

### Pitfall 3: Usage-only final chunks are interpreted as text or an empty stop

**What goes wrong:** The final `choices: []` usage chunk is discarded, so ledger/budget reconciliation misses tokens; conversely it can generate a bogus text block.

**Why it happens:** Current code happens to extract usage but cannot distinguish a usage-only terminal chunk from a content/finish chunk in a comprehensive lifecycle contract. [VERIFIED: `openai_compatible.py:129-140`]

**How to avoid:** Emit a usage-bearing canonical event that does not fabricate content, and ensure a `message_stop` derives only from an actual `finish_reason`. Test final usage either on the finish chunk (DeepSeek style) or an empty-choice final chunk (OpenAI-compatible shape). OpenRouter documents final streaming usage. [CITED: https://api-docs.deepseek.com/api/create-chat-completion] [CITED: https://openrouter.ai/docs/api-reference/streaming]

**Warning signs:** Usage tests only cover non-streaming responses; a stream’s total tokens are zero when usage comes after text.

### Pitfall 4: Capability metadata defaults to adapter-family optimism

**What goes wrong:** Every preset claims tools/usage merely because it uses `openai_compatible`; GLM silently runs as text when its actual behavior is unknown.

**Why it happens:** The present capability value is a family string, not a preset contract. Registry checks use identity comparison to `True`, which implicitly rejects it but offers no per-preset declaration. [VERIFIED: `openai_compatible.py:41-49`; `registry.py:56-68`]

**How to avoid:** Construct boolean capabilities from `PresetV1`; reject dependent route dispatch before `acompletion`; fixture and test every declared true/false value.

**Warning signs:** A false declaration still reaches fake client call count 1; missing support is replaced by a text-only response; validator does not report a route/preset incompatibility.

### Pitfall 5: OpenRouter’s SSE keep-alives and mid-stream error are parsed as regular chunks

**What goes wrong:** A parser tries to JSON-decode comment keep-alives, or reports a 200-started stream as successful after an OpenRouter error frame.

**Why it happens:** OpenRouter explicitly sends keep-alive comments and represents post-start errors in an SSE stream with `finish_reason: error`. [CITED: https://openrouter.ai/docs/api-reference/streaming]

**How to avoid:** The LiteLLM-level fixture should present the normalized error behavior expected at the adapter boundary; do not add a custom HTTP parser in this phase. Include an OpenRouter error replay and assert normalized `AdapterError` / failure—not text fallback. [ASSUMED]

## Code Examples

Verified patterns from repository source:

### Preserve stream usage without inventing text

```python
# Source: AdapterUsage contract in adapters/base.py and current extraction in openai_compatible.py
usage = self.extract_usage(data.get("usage"))
if not choices:
    return AdapterStreamEvent(
        event_type="usage",
        message_id=data.get("id") if isinstance(data.get("id"), str) else None,
        usage=usage,
    )
```

The exact event name must be reconciled with existing stream consumers before implementation; this is an architectural pattern, not a locked wire name. Existing orchestration records usage on any event, so it can support a dedicated usage event. [VERIFIED: `streaming.py:207-209`]

### Fail closed before streaming an advisor-dependent executor

```python
# Source: services/gateway.py:253-274 and adapters/registry.py:56-68
executor_adapter = await registry.require_capability(
    route.executor.provider, settings, "supports_streaming_messages"
)
if request_uses_advisor_tool:
    await registry.require_capability(
        route.executor.provider, settings, "supports_streaming_tool_use"
    )
```

Do not use a capability check only for the advisor subcall: the executor is the provider that must emit the reserved advisor tool-use block. Current `gateway.stream()` checks the advisor for `supports_tool_use_blocks`, although the stream is from the executor; Phase 8 should correct the gate placement/semantic name as part of the fail-closed integration. [VERIFIED: `services/gateway.py:253-299`]

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| “OpenAI compatible” as one generic adapter declaration | Versioned preset-specific endpoint/auth/model/capability contract | This phase | Prevents endpoint/credential bypass and makes model/provider behavior testable. [VERIFIED: `08-CONTEXT.md`] |
| Text-only mapping from `choices[0].delta.content` | OpenAI tool-call chunks mapped by choice/tool indexes into canonical lifecycle events | This phase | Enables advisor interception with fragmented arguments and multiple calls. [VERIFIED: `openai_compatible.py:129-140`; local LiteLLM 1.87.0 source] |
| Implicit trust that a provider’s endpoint is OpenAI equivalent | Explicit capability denial where docs/fixtures do not establish a feature | This phase | GLM tool streaming/stream usage stay rejected rather than silently degrading. [CITED: https://docs.bigmodel.cn/cn/guide/develop/openai/introduction] |

**Deprecated/outdated:**
- `supports_tool_use_blocks="openai_compatible"`: It is neither an accurate boolean capability nor enough for a provider-specific capability gate. Replace with preset-derived booleans. [VERIFIED: `openai_compatible.py:41-49`; `registry.py:56-68`]
- Generic `OPENAI_COMPATIBLE_API_KEY` fallback for configured presets: it prevents a preset from owning its declared authentication route. [VERIFIED: `openai_compatible.py:104-106`]

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | An in-package frozen Python `PresetV1` catalog is preferable to YAML for this phase. | Standard Stack / Architecture | Planner may choose YAML if operator-managed preset editing is required; it would add parser/versioning tests. |
| A2 | Missing declared `api_key_env` at dispatch should be a client-safe configuration/provider-unavailable error, while dry-run validation only validates its name. | Pattern 1 | Error taxonomy may need alignment with existing ingress behavior. |
| A3 | LiteLLM should normalize OpenRouter comment/error frames before they reach this adapter, with fixtures representing the adapter-facing contract. | Pitfall 5 | If raw frames reach the adapter, a narrow parser/normalizer boundary must be added and tested. |
| A4 | A dedicated canonical `usage` event is the clearest representation for an empty-choice final usage chunk. | Code Examples | Existing renderer/consumer may require a different non-content event shape; tests must define it. |

## Open Questions

1. **What exact LiteLLM keyword shall carry a validated custom endpoint in the locked 1.87.0 path: `api_base` only, or both `api_base`/provider-specific configuration?**
   - What we know: Existing adapter does not pass any endpoint, and the project uses LiteLLM 1.87.0. [VERIFIED: `openai_compatible.py:98-113`; local LiteLLM 1.87.0]
   - What is unclear: LiteLLM documentation was unavailable through Context7 CLI in this environment; local type inspection does not prove transport keyword semantics.
   - Recommendation: Add a stub-client contract test that locks the chosen keyword (`api_base`) and independently perform a no-network LiteLLM request-construction spike before implementation; do not contact providers.

2. **How should the phase represent usage-only OpenAI chunks in the canonical stream?**
   - What we know: Orchestration observes usage on every event; the current event contract has no enumerated event type. [VERIFIED: `base.py:73-85`; `streaming.py:207-209`]
   - What is unclear: Existing Anthropic renderer behavior for an internal non-content `usage` event was not established by the phase sources.
   - Recommendation: Select and freeze one event name in Wave 0, then add a renderer no-leak regression test. Avoid fake `content_block_delta` text.

3. **Should `glm@v1` be enabled by default?**
   - What we know: Its endpoint is documented, but current source inspection did not establish streaming tool or usage behavior. [CITED: https://docs.bigmodel.cn/cn/guide/develop/openai/introduction]
   - What is unclear: A particular GLM model/version may support those fields.
   - Recommendation: Ship the static preset disabled or with capability flags false; explicitly enable text/non-stream only after its versioned fake fixture represents a documented supported contract. This honors fail-closed behavior.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|-------------|-----------|---------|----------|
| Python | Adapter/config/test execution | ✓ | 3.14.6 | — |
| `uv` | Reproducible tests and locked environment | ✓ | 0.11.31 | — |
| LiteLLM | Existing OpenAI-compatible adapter | ✓ in project `.venv` | 1.87.0 | No fallback; reuse existing adapter boundary |
| Provider credentials/network | Runtime live dispatch only | intentionally not needed for phase acceptance | — | Checked-in fake-provider fixtures |
| Context7 CLI | Documentation lookup | ✗ | — | Official provider docs fetched directly |

**Missing dependencies with no fallback:** none for planned offline work.  
**Missing dependencies with fallback:** Context7 CLI; official documentation sources and local LiteLLM 1.87.0 source were used instead.

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest (installed in project virtual environment) |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` |
| Quick run command | `uv run pytest -q tests/test_litellm_openai_compatible_adapter_contract.py tests/test_provider_presets.py tests/test_adapter_registry.py tests/test_config_dry_run.py` |
| Full suite command | `uv run pytest -q` |
| Current baseline | 222 passed in 0.32s; preserve the 168-test v1 golden subset unchanged. [VERIFIED: local test run] |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| PROV-01 | Validated `base_url` / `api_key_env` reach LiteLLM, generic env is ignored, non-stream tool calls map to blocks if supported | unit | `uv run pytest -q tests/test_litellm_openai_compatible_adapter_contract.py` | ✅ extend |
| PROV-01 | Text, first tool fragment, continued arguments, two calls in one chunk, `tool_calls` finish, usage-on-finish and usage-only chunk produce canonical lifecycle | unit + orchestration integration | `uv run pytest -q tests/test_litellm_openai_compatible_adapter_contract.py tests/test_advisor_orchestration.py` | ✅ extend |
| PROV-02 | Preset identifier/schema version/endpoint/env/model aliases validate without adapter construction or network | unit | `uv run pytest -q tests/test_provider_presets.py tests/test_config_dry_run.py` | ❌ Wave 0 |
| PROV-03 | DeepSeek/OpenRouter/GLM capability fixture matrix replays text/non-stream/tool/usage/error and asserts only declared capabilities | fixture integration | `uv run pytest -q tests/test_provider_presets.py` | ❌ Wave 0 |
| PROV-03 | Disabled preset, unknown preset, unsupported capability, and capability false each reject before fake client receives a call | unit + gateway integration | `uv run pytest -q tests/test_adapter_registry.py tests/test_gateway_seam.py` | ✅ extend / ❌ preset cases |
| PROV-01..03 | Existing v1 behavior is untouched | full regression | `uv run pytest -q` | ✅ |

### Required Fixture Matrix

For **each** `deepseek@v1`, `openrouter@v1`, and `glm@v1`, use a versioned JSON fixture whose metadata contains `preset_id`, `preset_schema_version`, declared capabilities, raw/provider-shaped chunks, and expected canonical events. Tests must reject a fixture whose declared capabilities and expected events disagree. [ASSUMED]

| Case | DeepSeek | OpenRouter | GLM | Required assertion |
|------|----------|------------|-----|--------------------|
| Non-stream text + usage | required | required | required | `AdapterMessageResponse` has text/stop/usage exactly as declared |
| Text stream | required | required, including keep-alive/error behavior at appropriate boundary | required if preset declares stream | canonical text lifecycle; no raw/provider marker leaks |
| One fragmented `advisor` tool call | required | required | negative: capability false | start → each partial JSON delta → stop → `message_stop(tool_use)` |
| Two calls in a single chunk | required | required | negative: capability false | distinct block index/id/name/fragment buffers |
| Final usage | required | required | negative until evidence | usage preserved without text fabrication |
| Upstream error | required | required, including post-start error semantics | required | normalized safe error; never text fallback |
| Capability mismatch | required | required | required | registry refuses before `acompletion`; fake call count remains zero |

### Sampling Rate

- **Per task commit:** quick run command above.
- **Per wave merge:** `uv run pytest -q`.
- **Phase gate:** Full suite green, frozen v1 baseline files unchanged, no network calls, and all declared preset capabilities demonstrated by fixtures before `/gsd:verify-work`.

### Wave 0 Gaps

- [ ] `tests/test_provider_presets.py` — covers PROV-02 / PROV-03 catalog lookup, validator, config/registry negative cases, and matrix consistency.
- [ ] `tests/fixtures/providers/deepseek-v1.json` — covers declared true stream/tool/usage behavior.
- [ ] `tests/fixtures/providers/openrouter-v1.json` — covers tool fragment, usage and error contract.
- [ ] `tests/fixtures/providers/glm-v1.json` — covers supported non-stream/text and explicit false capability denial.
- [ ] Extend `tests/test_litellm_openai_compatible_adapter_contract.py` — outbound config forwarding and raw LiteLLM chunk normalization.
- [ ] Extend `tests/test_adapter_registry.py` / `tests/test_gateway_seam.py` — gate placement, capability-false pre-dispatch, and fake call count zero.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | Provider API credentials are referenced by operator-configured environment variable; clients cannot select credentials. [VERIFIED: `anthropic.py:29-39`] |
| V3 Session Management | no material change | Reuse existing gateway session routing; preset selection is unrelated to client session identity. [VERIFIED: phase scope] |
| V4 Access Control | yes | Provider selection remains config-owned route alias + enabled registry/factory gates. [VERIFIED: `settings.py:103-118`; `registry.py:42-54`] |
| V5 Input Validation | yes | Pydantic model parsing plus pure semantic validation of presets, URL, aliases, and capability requirements. [VERIFIED: `settings.py`; `validate.py`] |
| V6 Cryptography | no new cryptography | Do not implement token storage/encryption; use provider TLS endpoint and environment references. [ASSUMED] |

### Known Threat Patterns for OpenAI-compatible provider routing

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Client-supplied endpoint/model/header override | Tampering / Information Disclosure | Resolve endpoint, model, headers, and secret solely from validated static preset/config; do not forward arbitrary endpoint or auth. [VERIFIED: phase decision; `validate.py:70-118`] |
| Secret disclosure in diagnostics/logs | Information Disclosure | Store only env var name, redact values, reject URL query secrets, and do not persist raw request kwargs. [VERIFIED: `validate.py:79-80, 121-136`; `openai_compatible.py:19`] |
| Capability downgrade to text | Tampering | Boolean per-preset capabilities and registry checks before dispatch; fixture test fake call count remains zero. [VERIFIED: `registry.py:56-82`; `08-CONTEXT.md`] |
| Tool argument corruption / injection from fragment ordering | Tampering | Keep chunks indexed and ordered; do not parse until canonical tool block is closed; use existing malformed-JSON error path. [VERIFIED: `streaming.py:40-54, 251-305`] |

## Sources

### Primary (HIGH confidence)

- [Repository: `openai_compatible.py`](../../../../src/llm_gateway_advisor/adapters/openai_compatible.py) — current dropped config and text-only stream mapping.
- [Repository: `base.py`](../../../../src/llm_gateway_advisor/adapters/base.py) — canonical adapter contracts.
- [Repository: `streaming.py`](../../../../src/llm_gateway_advisor/services/streaming.py) — advisor interception requirements and fragment consumption.
- [Repository: `registry.py`](../../../../src/llm_gateway_advisor/adapters/registry.py) and [gateway.py](../../../../src/llm_gateway_advisor/services/gateway.py) — construction/capability gates and current gate placement.
- [LiteLLM 1.87.0 local source](https://github.com/BerriAI/litellm) — inspected installed `Delta`, `StreamingChoices`, and `ChatCompletionDeltaToolCall` shapes.
- [DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion) — SSE, final usage, finish reasons including `tool_calls`.
- [DeepSeek API base URLs](https://api-docs.deepseek.com/quick_start/pricing) — OpenAI-format base URL.
- [OpenRouter tool calling](https://openrouter.ai/docs/guides/features/tool-calling) — OpenAI-compatible base URL, streamed `delta.tool_calls`, tool/stop finish reasons.
- [OpenRouter streaming](https://openrouter.ai/docs/api-reference/streaming) — keep-alive comments, final usage, and mid-stream error behavior.
- [OpenRouter API overview](https://openrouter.ai/docs/api-reference/overview) — Bearer authentication, fallback/routing caveat, non-stream/stream usage claims.
- [GLM OpenAI-compatible introduction](https://docs.bigmodel.cn/cn/guide/develop/openai/introduction) — endpoint and documented compatibility qualification.

### Secondary (MEDIUM confidence)

- Project test run on 2026-07-23: `uv run pytest -q` reported `222 passed, 1 warning in 0.32s`.
- `slopcheck` local output for `litellm`: package scored `OK`; tool’s post-check install attempt failed only because global `pip` was absent.

### Tertiary (LOW confidence)

None; assumptions are explicitly recorded in the Assumptions Log.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new package and LiteLLM 1.87.0 is installed/inspected locally.
- Current adapter gaps and canonical architecture: HIGH — direct repository reads.
- Provider base URLs and OpenRouter/DeepSeek stream facts: HIGH — official provider docs.
- GLM tool-stream/usage support: HIGH confidence that documentation was insufficient; the correct implementation decision is fail closed, not a claim that the feature is impossible.
- Exact LiteLLM custom endpoint keyword and canonical usage-only event name: MEDIUM — require Wave 0 contract spike.

**Research date:** 2026-07-23  
**Valid until:** 2026-08-06 for provider capability declarations; re-check current official docs before enabling a currently false capability.
