# Phase 5: Shared Gateway Seam - Research

**Researched:** 2026-07-23  
**Domain:** Protocol-neutral gateway seam extraction / behavior-preserving Anthropic ingress refactor  
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

All implementation choices are at Claude's discretion — pure infrastructure phase（协议中立 seam 重构，无新用户可见行为）。遵循 ROADMAP Phase 5 success criteria、`.planning/research/ARCHITECTURE.md` 的 seam 抽取建议（`services/gateway.py` extract，wire → canonical → shared workflow → wire）与既有代码约定。

关键约束（来自 research，非可选）：
- 内部工作流不得暴露 Anthropic wire event 命名或 response shape。
- 重构为行为等价重构：任何 golden fixture 不得修改。
- seam 契约需为 Phase 9（OpenAI ingress）预留第二个 translator/renderer 的接入位，但本 phase 不实现 OpenAI 协议。

### Claude's Discretion

All implementation choices are at Claude's discretion — pure infrastructure phase（协议中立 seam 重构，无新用户可见行为）。遵循 ROADMAP Phase 5 success criteria、`.planning/research/ARCHITECTURE.md` 的 seam 抽取建议（`services/gateway.py` extract，wire → canonical → shared workflow → wire）与既有代码约定。

关键约束（来自 research，非可选）：
- 内部工作流不得暴露 Anthropic wire event 命名或 response shape。
- 重构为行为等价重构：任何 golden fixture 不得修改。
- seam 契约需为 Phase 9（OpenAI ingress）预留第二个 translator/renderer 的接入位，但本 phase 不实现 OpenAI 协议。

### Deferred Ideas (OUT OF SCOPE)

None — infrastructure phase.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| SEAM-01 | Gateway 内部存在 protocol-neutral 的请求/响应/流事件契约；Anthropic ingress 是首个 translator，业务流程不感知 ingress 协议。 | Gateway contract、依赖切断表、边界数据流和 incremental extraction order。 |
| SEAM-02 | 既有 v1.0 golden test suite 原样通过，并成为后续 phase 的不可变 baseline gate。 | 当前 baseline 失效根因、fixture-freeze strategy、每层测试命令与新增 seam contract tests。 |
</phase_requirements>

## Summary

[VERIFIED: repository source] 当前唯一的 HTTP ingress 是 `ingress/messages.py`，但其并非单纯 translator：它既解析/认证/派生 session identity，也在 `_create_streaming_response()` 中解析 route、选择 registry capability、构建 `AdapterMessageRequest`、注入 Anthropic-shaped advisor tool，并把 `AdapterStreamEvent` 直接序列化为 Anthropic SSE。与此同时，`services/messages.py` 通过类型检查和函数内导入直接依赖 `MessagesRequest`、`MessagesResponse`、`TextBlock` 与 `TokenUsage`；这是 SEAM-01 最明确的反向依赖。来源：`src/llm_gateway_advisor/ingress/messages.py:203-365`、`src/llm_gateway_advisor/services/messages.py:26-231`。

[VERIFIED: repository source] 最小且安全的 Phase 5 改造是新增纯内部 `services/gateway.py`：它接受 frozen/slotted 的 `GatewayRequest`，返回 `GatewayResponse` 或迭代 `GatewayStreamEvent`，并独占 route resolution、canonical transcript validation、registry gates、adapter request construction、usage aggregation、ledger finalization 和 advisor orchestration wiring。Anthropic ingress 保留 protocol-local schema、auth、unsupported-field policy、metadata identity extraction、HTTP/SSE renderer；它只负责 `MessagesRequest → GatewayRequest` 与 canonical result/event → 既有 wire payload。来源：`src/llm_gateway_advisor/adapters/base.py:9-125`、`src/llm_gateway_advisor/transcript/models.py:9-58`、`src/llm_gateway_advisor/services/streaming.py:160-275`。

[VERIFIED: repository source] 当前 `uv run pytest -q` 在 collection 时失败，原因是 `tests/test_phase0_fixture_baseline.py` 仍读取已不存在的 `.planning/phases/phase-0/fixtures/`，而 fixture 实际归档在 `.planning/milestones/v1.0-phases/phase-0/fixtures/`。在修复该测试的只读 baseline locator 前，无法诚实地把“168 tests passed”作为本 phase 已验证事实。归档的 golden YAML 与运行时 JSON 都必须保持内容不变；可修改的是测试中定位归档目录的路径。来源：本次 `uv run pytest -q` 输出；`tests/test_phase0_fixture_baseline.py:52-62`；`.planning/milestones/v1.0-phases/phase-0/fixtures/`。

**Primary recommendation:** 先修复归档后的 baseline fixture locator 并记录可执行 test-count，再以 `GatewayRequest/Response/StreamEvent` 为唯一服务输入输出抽取 `services/gateway.py`，最后将 `ingress/messages.py` 降为保持既有 wire byte-shape 的 translator/renderer；每一个小步骤运行完整离线 suite，绝不修改 fixture 内容。

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Anthropic request parsing、auth、unsupported-field rejection | API / Backend ingress boundary | — | [VERIFIED: repository source] 这些行为只依赖 HTTP headers/raw body 和 Anthropic `MessagesRequest` schema，应留在 `ingress/messages.py`。 |
| Wire request → canonical workflow request | API / Backend ingress boundary | transcript | [VERIFIED: repository source] ingress 应创建 `GatewayRequest`；canonical transcript 建构复用 `transcript/conversion.py`。 |
| Route resolution、capability gate、provider request construction | API / Backend shared gateway service | adapters/config | [VERIFIED: repository source] 这三项目前分散在 non-stream service 与 streaming ingress，且不需要 Anthropic response types。 |
| Executor/advisor orchestration、usage and ledger finalization | API / Backend shared gateway service | orchestration/usage/ledger | [VERIFIED: repository source] `orchestrate_stream()` 已消费 normalized adapter events，ledger/usage 接受 summary，不需要 HTTP wire shape。 |
| Gateway result/event → Anthropic JSON/SSE | API / Backend ingress boundary | — | [VERIFIED: repository source] `MessagesResponse`、`TokenUsage` 与 `event: content_block_*` 是客户端协议，必须留在 renderer。 |
| Provider-specific SDK/API normalization | adapters | shared gateway service | [VERIFIED: repository source] `ProviderAdapter` 已是 provider-neutral protocol，shared workflow 应只消费其 normalized response/events。 |

## Project Constraints (from CLAUDE.md)

[VERIFIED: repository source] 仓库根目录不存在 `CLAUDE.md`，所以没有额外的 project-local directives。全局指令要求 retrieval-led research、面对真正歧义时明确假设与权衡；本研究已以实际源码和测试为依据。来源：本次对 `/Users/seven/data/coding/projects/seven/llm-gateway-advisor/CLAUDE.md` 的读取结果。

[VERIFIED: repository source] `.claude/skills/` 不存在，因此没有可应用的项目 skill rules。来源：本次目录探测。

## Standard Stack

### Core

| Library / component | Version | Purpose | Why Standard |
|---------------------|---------|---------|--------------|
| Python `dataclasses` (`frozen=True, slots=True`) | stdlib | `GatewayRequest` / `GatewayResponse` / `GatewayStreamEvent` immutable internal contracts | [VERIFIED: repository source] 仓库现有 adapter 与 canonical transcript contracts 已采用该模式，新增 seam 无需外部依赖。来源：`adapters/base.py:9-85`、`transcript/models.py:9-58`。 |
| Existing FastAPI + `fastapi.sse` | installed project dependency | 保持 `/v1/messages` route、`EventSourceResponse` 与 `ServerSentEvent` 的外部行为 | [VERIFIED: repository source] 当前 ingress 已使用这套 route/SSE stack；Phase 5 不改变 HTTP framework。来源：`ingress/messages.py:8-12,203-365`、`pyproject.toml:10-22`。 |
| Existing canonical transcript + adapter contracts | repository modules | internal request semantic form 与 provider-normalized result/event form | [VERIFIED: repository source] 它们已经保存 role、ordered blocks、tool correlation、usage 与 request IDs，是 seam 的适当语义载体。来源：`transcript/models.py:17-58`、`adapters/base.py:20-85`。 |

### Supporting

| Component | Purpose | When to Use |
|-----------|---------|-------------|
| `services/gateway.py` (new, internal) | protocol-neutral execution façade | [VERIFIED: repository source] 所有 ingress translator 完成 schema/auth work 后调用它；本 phase 只有 Messages translator。 |
| `services/streaming.py` (modify) | canonical advisor workflow | [VERIFIED: repository source] 继续处理 normalized event flow；将其 public-facing signature 从 Anthropic boundary details 收敛为 gateway-owned request context/callbacks。来源：`services/streaming.py:160-275`。 |
| `ingress/messages.py` (modify) | Anthropic translator/renderer | [VERIFIED: repository source] 保留 Pydantic wire schema、auth、header allowlist、error handling 与 existing JSON/SSE serialization。来源：`ingress/messages.py:34-190,203-365`。 |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Internal dataclass seam | Add a new Pydantic internal model layer | [ASSUMED] Pydantic can validate internal contracts, but the existing normalized boundaries use frozen slotted dataclasses. Reusing that idiom avoids gratuitous conversion/validation and a dependency-surface expansion. |
| Shared gateway façade | Let Phase 9 manufacture `MessagesRequest` and call `handle_messages_create()` | [VERIFIED: repository source] 这会延续 `services/messages.py` 对 ingress schema/renderer 的 import，且无法让 OpenAI 的 distinct streaming/error/tool semantics 留在自己的 renderer；违反 SEAM-01。来源：`services/messages.py:26-29,93-231`。 |
| One canonical stream iterator | Separate OpenAI/Anthropic orchestration loops | [VERIFIED: repository source] `orchestrate_stream()` 已以 `AdapterStreamEvent` 工作；复制它会使 advisor hold/result insertion、block-index remap、usage/ledger finalization 漂移。来源：`services/streaming.py:60-275`。 |

**Installation:** none — [VERIFIED: repository source] Phase 5 is code-only and `REQUIREMENTS.md` explicitly excludes new dependencies other than later `aiosqlite`. 来源：`.planning/REQUIREMENTS.md:72-84`。

## Architecture Patterns

### System Architecture Diagram

```text
Anthropic client
  POST /v1/messages
       |
       v
+-------------------------------------------------------------+
| ingress/messages.py                                         |
| validate MessagesRequest; auth; safe headers; session ID    |
| translate_to_gateway_request()                              |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
| services/gateway.py                                         |
| resolve route -> canonical transcript -> validate -> gates  |
| -> AdapterMessageRequest -> complete / orchestrate stream  |
| -> UsageAggregator -> SessionLedger finalization            |
+---------+------------------------+--------------------------+
          |                        |
          | non-stream             | normalized stream iterator
          v                        v
 GatewayResponse             GatewayStreamEvent
          |                        |
          +-----------+------------+
                      v
+-------------------------------------------------------------+
| ingress/messages.py renderer                                |
| GatewayResponse -> MessagesResponse                         |
| GatewayStreamEvent -> existing Anthropic SSE payload/frame  |
+-------------------------------------------------------------+
                      |
                      v
          unchanged Anthropic JSON / SSE contract

Future Phase 9 only: OpenAI translator/renderer connects at the same
GatewayRequest / GatewayResponse / GatewayStreamEvent boundary.
```

[VERIFIED: repository source] `GatewayRequest` must contain all service-owned inputs now read from `MessagesRequest`: request ID, client alias, canonical transcript, system content, max tokens, stream flag, temperature, stop sequences, forwarded header map, resolved ledger session ID (optional), and adapter/tool metadata needed to build executor/advisor requests. Do **not** place `protocol`, `MessagesRequest`, raw body, `Request`, `Headers`, `MessagesResponse`, `TextBlock`, `TokenUsage`, `ServerSentEvent`, or `event: content_block_*` in the contract. The protocol selector does not belong in Phase 5 workflow because only one renderer exists; future renderers select themselves at the route boundary. Sources: `ingress/messages.py:203-365`; `services/messages.py:93-231`; `adapters/base.py:31-58`.

[VERIFIED: repository source] `GatewayResponse` needs normalized assistant message ID, role, ordered `AdapterContentBlock`s, stop reason/sequence, and `AdapterUsage`; it must not be an Anthropic `MessagesResponse`. `GatewayStreamEvent` should carry the existing normalized event fields (`kind`, message ID, block index/type, delta, tool correlation, stop reason, usage, raw reference) or wrap `AdapterStreamEvent` without changing semantic data. The renderer alone assigns Anthropic event names/payload keys. Sources: `adapters/base.py:20-85`; `ingress/messages.py:146-166`.

### Exact Coupling Inventory

| Current location | Anthropic-shaped coupling | Required extraction / boundary after Phase 5 |
|------------------|---------------------------|----------------------------------------------|
| `services/messages.py:26-29,93-105,109,194-231` | imports and accepts `MessagesRequest`; instantiates `MessagesResponse`, `TextBlock`, `TokenUsage` | [VERIFIED: repository source] Replace `handle_messages_create()` with a gateway execution function accepting `GatewayRequest` and returning `GatewayResponse`; renderer in ingress instantiates wire Pydantic models. |
| `ingress/messages.py:243-265` | route branches by `body.stream`, calls distinct Anthropic service paths | [VERIFIED: repository source] Translate once, then dispatch gateway non-stream/stream methods; ingress selects response renderer only. |
| `ingress/messages.py:285-363` | streaming route resolution, capability gates, `AdapterMessageRequest` construction, advisor tool definition, advisor request builder, `orchestrate_stream`, ledger parameters | [VERIFIED: repository source] Move all workflow construction to gateway service. Keep only translation, invocation, and SSE iteration/render. |
| `ingress/messages.py:115-130` | `_advisor_tool_definition()` resides with Anthropic wire schema | [VERIFIED: repository source] Move the existing behavioral tool descriptor to shared service/orchestration-owned code without changing its content; Phase 10 can later extract schema policy. |
| `ingress/messages.py:146-166,363` | `AdapterStreamEvent` converted directly into Anthropic `{type,index,delta,...}` event payload | [VERIFIED: repository source] Keep this renderer ingress-local, but accept `GatewayStreamEvent`; preserve payload key inclusion/order and SSE event name behavior. |
| `ingress/messages.py:192-201` | ledger identity derivation takes raw HTTP request/body | [VERIFIED: repository source] Keep derivation in ingress because body metadata names are protocol-local input; pass only resolved safe session ID/context to gateway. |
| `services/streaming.py:127-140,202-275` | uses normalized `content_block_*` event vocabulary and finalizes ledger directly | [VERIFIED: repository source] Keep event semantics initially but expose them as canonical gateway event kinds, not wire framing. Move finalization ownership to gateway or inject a protocol-neutral finalization callback; do not emit SSE or import ingress. |

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── ingress/
│   └── messages.py       # Anthropic schemas, validation/auth, translator, renderer
├── services/
│   ├── gateway.py        # NEW: Gateway* contracts + shared non-stream/stream lifecycle
│   ├── messages.py       # retire or keep only private compatibility re-export during one commit
│   └── streaming.py      # canonical advisor event orchestration; no ingress imports
├── transcript/           # canonical transcript conversion and validation
├── usage/                # factual aggregation only
├── ledger/               # existing memory ledger (persistence is Phase 6)
└── adapters/             # normalized provider boundary
```

### Pattern 1: Translate at the edge, execute once, render at the edge

**What:** [VERIFIED: repository source] The ingress owns raw body validation, gateway authentication, safe header extraction, metadata-derived identity, and wire error/result serialization. The shared gateway owns all data that must be identical when a second ingress arrives: route resolution, canonical transcript construction/validation, capability gates, adapter calls, advisor loop, usage aggregation, and ledger writes. Sources: `ingress/messages.py:203-365`; `services/messages.py:110-230`; `services/streaming.py:160-275`.

**When to use:** Every non-streaming and streaming Messages request.

**Implementation shape:**

```python
# Source: repository boundary pattern in adapters/base.py and transcript/models.py
@dataclass(frozen=True, slots=True)
class GatewayRequest:
    request_id: str
    client_model_alias: str
    transcript: CanonicalTranscript
    system: object | None
    max_tokens: int
    stream: bool
    temperature: float | None
    stop_sequences: tuple[str, ...] | None
    forwarded_headers: Mapping[str, str]
    session_id: str | None

@dataclass(frozen=True, slots=True)
class GatewayResponse:
    message_id: str
    role: str
    content_blocks: Sequence[AdapterContentBlock]
    stop_reason: str | None
    stop_sequence: str | None
    usage: AdapterUsage

@dataclass(frozen=True, slots=True)
class GatewayStreamEvent:
    kind: str
    message_id: str | None = None
    block_index: int | None = None
    block_type: str | None = None
    delta: Mapping[str, Any] | None = None
    tool_use_id: str | None = None
    stop_reason: str | None = None
    usage: AdapterUsage | None = None
```

[ASSUMED] The exact field names may be tuned by the implementer, but all fields needed by existing shared behavior must be retained and no ingress wire model/event envelope may enter the contract. This is an API-design inference from current call sites, not an externally specified API.

### Pattern 2: Preserve a single normalized streaming lifecycle

**What:** [VERIFIED: repository source] Shared code must turn executor events plus possible advisor subcall result events into one `GatewayStreamEvent` iterator. It must preserve current requirements: filter internal markers, detect advisor `tool_use`, accumulate `input_json_delta`, hold executor while calling advisor non-streaming, inject correlated `tool_result`, remap later block indexes, record executor/advisor usage, and finalize only after `message_stop`. Sources: `services/streaming.py:60-275`; `tests/test_streaming_contract.py:186-288`; `tests/test_advisor_orchestration.py:107-212`.

**When to use:** Gateway stream execution only; renderers may neither inspect nor invent advisor state.

### Pattern 3: Keep error classification shared but wire rendering local

**What:** [VERIFIED: repository source] The gateway may continue raising existing `GatewayError` / normalized `AdapterError`-derived errors before a stream starts, because it carries sanitized type/status/provider context rather than a wire response. Anthropic ingress/error handler renders the current `ErrorResponse`. A future OpenAI ingress must render the same classification separately. Sources: `ingress/errors.py:15-147`; `services/messages.py:81-90,164-171`.

**When to use:** Pre-stream failures throughout gateway execution. [VERIFIED: repository source] Phase 5 has no new post-first-frame failure policy; preserve the current generator behavior exactly, and defer per-protocol terminal error contract design to Phase 7/9. Sources: `.planning/ROADMAP.md:74-107`; `services/streaming.py:101-111`.

### Safe Incremental Refactor Order

1. **Repair and freeze the executable baseline harness.** [VERIFIED: repository source] Change only `tests/test_phase0_fixture_baseline.py`'s archived fixture root from the removed `phases/phase-0` location to `.planning/milestones/v1.0-phases/phase-0/fixtures`; do not edit YAML or runtime JSON fixtures. Run the suite and record the actual collected/pass count. Sources: test failure output; `tests/test_phase0_fixture_baseline.py:52-62`; archived directory discovery.
2. **Add pure gateway contracts and seam tests first.** [VERIFIED: repository source] Introduce `GatewayRequest`, `GatewayResponse`, and `GatewayStreamEvent` as frozen/slotted internal dataclasses, with type-level tests proving no `ingress.messages` import and no wire-model annotation. Do not switch endpoint behavior yet. Sources: existing contract convention in `adapters/base.py:9-85` and `transcript/models.py:9-58`.
3. **Extract non-streaming execution.** [VERIFIED: repository source] Move route resolution, transcript validation, adapter gate/call, usage aggregation and ledger append from `services/messages.py` to gateway; return normalized `GatewayResponse`. Add an Anthropic renderer in ingress that makes the exact current `MessagesResponse`. Sources: `services/messages.py:110-231`; `ingress/messages.py:255-265`.
4. **Run the baseline before touching streaming.** [VERIFIED: repository source] The existing non-stream fixture, error and transcript tests verify this boundary; no fixture rewrite should accompany the extraction. Sources: `tests/test_messages_contract.py:13-132`; `tests/test_phase0_fixture_baseline.py:128-273`.
5. **Extract streaming setup and lifecycle.** [VERIFIED: repository source] Move route/capability checks, executor/advisor request builders and advisor descriptor from `_create_streaming_response()` to gateway. Make `orchestrate_stream()` return/convert to protocol-neutral gateway events and ensure ingress only loops/renderers. Sources: `ingress/messages.py:285-365`; `services/streaming.py:160-275`.
6. **Add seam-level equivalence tests, then run full baseline again.** [VERIFIED: repository source] Compare gateway non-stream normalized fields and rendered Anthropic response; compare gateway stream normalized event sequence with rendered SSE semantic payloads for text, advisor hold/resume, advisor failure, malformed JSON and timeout cases. Existing golden outputs remain the oracle. Sources: `tests/test_streaming_contract.py:186-288`; `tests/test_advisor_orchestration.py:107-212`.
7. **Remove the last service-to-ingress dependency.** [VERIFIED: repository source] Verify no file below `services/`, `transcript/`, `orchestration/`, `usage/`, `ledger/` imports `llm_gateway_advisor.ingress.messages`; only `app.py`, ingress and tests may name Anthropic wire models. Sources: current import scan found the only production violation in `services/messages.py`.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Canonical transcript / tool correlation | A second generic dict-based transcript model | [VERIFIED: repository source] Existing `CanonicalTranscript`, `CanonicalMessage`, `CanonicalContentBlock` and validation helpers | They already preserve ordered blocks, IDs, tool-use correlation and sanitized provider metadata. Sources: `transcript/models.py:9-58`, `transcript/conversion.py:73-198`, `tests/test_transcript_model.py:21-140`. |
| Provider response/stream abstraction | A separate “gateway provider event” that duplicates every adapter detail | [VERIFIED: repository source] Existing `AdapterMessageResponse`, `AdapterStreamEvent`, `AdapterUsage`, wrapped only as gateway result/event boundary types if needed | The adapter contract is already provider-neutral; duplicating normalization risks divergence. Sources: `adapters/base.py:9-125`. |
| Advisor state machine | A second orchestration loop in ingress or future OpenAI route | [VERIFIED: repository source] `orchestrate_stream()` | It carries subtle tool JSON accumulation, tool-result correlation and index remapping tested by fixtures. Sources: `services/streaming.py:60-275`; `tests/test_advisor_orchestration.py:118-212`. |
| SSE framing | A new generic event formatter | [VERIFIED: repository source] Existing `_render_sse()` and protocol-local `_stream_event_payload()` for Anthropic | Phase 5 must preserve exactly this client-visible behavior; a future renderer gets its own OpenAI framing. Sources: `ingress/messages.py:133-166`. |
| Session identity / safe ledger record | Header-derived session routing or raw payload persistence | [VERIFIED: repository source] Existing `metadata_identity_from_body()`, `SessionLedger`, and safe summaries | v1 intentionally rejects header-based session routing and discards raw headers/payloads. Sources: `ledger/session.py:23-170`; `tests/test_session_ledger.py:23-106`. |

**Key insight:** [VERIFIED: repository source] This phase is an ownership move, not a semantic data-model replacement. Reuse canonical transcript and adapter normalization; introduce the narrow contract only where an ingress hands control to shared workflow and receives it back. Sources: `transcript/models.py:9-58`; `adapters/base.py:31-85`.

## Common Pitfalls

### Pitfall 1: Only moving the non-streaming function

**What goes wrong:** [VERIFIED: repository source] `services/messages.py` stops importing `MessagesResponse`, but `_create_streaming_response()` remains a full business workflow in ingress, so a second ingress still cannot share advisor/usage/ledger behavior. Sources: `ingress/messages.py:285-365`.

**How to avoid:** Move both non-stream and stream construction into one gateway façade in the same phase; tests should call that façade directly for both modes.

**Warning signs:** `ingress/messages.py` still imports `AdapterMessageRequest`, `registry_from_adapters`, `orchestrate_stream`, or `AdvisorToolBlock` after the refactor. [VERIFIED: repository source] These imports currently prove it owns shared workflow. Sources: `ingress/messages.py:13-30`.

### Pitfall 2: Replacing semantic events with opaque raw payloads

**What goes wrong:** [VERIFIED: repository source] Returning pre-rendered Anthropic payloads from shared code makes `content_block_*`, `index`, and `type` wire concepts permanent workflow API. Sources: `ingress/messages.py:146-166`; `services/streaming.py:127-140`.

**How to avoid:** Preserve normalized fields (block kind/index/delta/tool ID/usage) in `GatewayStreamEvent`; renderer decides protocol field names and framing.

**Warning signs:** `GatewayStreamEvent` contains `ServerSentEvent`, raw SSE string, `MessagesResponse`, `TokenUsage`, or an Anthropic `type` payload dict.

### Pitfall 3: Accidentally changing advisor stream ordering

**What goes wrong:** [VERIFIED: repository source] Moving the request builder/tool definition can change when `tool_result` is injected or fail to increment later block indices, breaking the visible event sequence while text-only tests still pass. Sources: `services/streaming.py:60-73,227-254`; `tests/test_streaming_contract.py:218-274`.

**How to avoid:** Keep the existing iterator/state machine intact during mechanical extraction; verify text, hold/resume, advisor failure and malformed advisor JSON fixtures separately.

**Warning signs:** injected `tool_result` no longer follows the matching `tool_use` stop, resumed text has duplicate index, or internal `advisor_hold` marker appears at SSE boundary.

### Pitfall 4: Treating baseline relocation as permission to update goldens

**What goes wrong:** [VERIFIED: repository source] The authoritative YAML baseline was archived as part of v1 milestone archival, while the current test has a stale path; changing fixture values would hide a refactor regression. Sources: `tests/test_phase0_fixture_baseline.py:1-39,52-62`; archived fixture location found in this session.

**How to avoid:** Move only the locator to the archived immutable source and add an explicit fixture-content non-modification review to every Phase 5 plan.

**Warning signs:** changes under `tests/fixtures/**` or `.planning/milestones/v1.0-phases/phase-0/fixtures/**` appear in a seam-only commit.

### Pitfall 5: Making Phase 5 implement future OpenAI semantics

**What goes wrong:** [VERIFIED: repository source] OpenAI tool fragments, terminal SSE frames and error envelopes are explicitly Phase 8/9 work, not requirements of the seam extraction. Sources: `.planning/ROADMAP.md:86-107`; `.planning/REQUIREMENTS.md:14-20,36-40`.

**How to avoid:** Create only a protocol-neutral attachment point and tests with a synthetic internal caller; do not add `/v1/chat/completions`, OpenAI SDK, or OpenAI wire schemas.

## Code Examples

### Anthropic translator / renderer shape

```python
# Source: derived from current ingress/messages.py and adapter/base.py
async def create_message(...) -> MessagesResponse | EventSourceResponse:
    body = validate_anthropic_body(raw_body, request_id)
    gateway_request = translate_messages_request(
        body=body,
        request_id=request_id,
        session_id=ledger_context.gateway_session_id,
        forwarded_headers=forwarded_headers_from_allowlist(...),
    )

    if gateway_request.stream:
        events = gateway.stream(gateway_request)
        return EventSourceResponse(
            _render_anthropic_events(events)
        )

    result = await gateway.complete(gateway_request)
    return render_messages_response(result, model=body.model)
```

[ASSUMED] Function names are illustrative; the required property is unidirectional dependency: translator/renderer may import gateway contracts, but gateway/services may not import ingress schema/render types.

### Renderer preserves the current event payload semantics

```python
# Source: current ingress/messages.py:146-166

def render_anthropic_stream_event(event: GatewayStreamEvent) -> str:
    payload = {"type": event.kind}
    if event.message_id is not None:
        payload["message_id"] = event.message_id
    if event.block_index is not None:
        payload["index"] = event.block_index
    # Preserve the remaining current optional fields exactly.
    return _render_sse(ServerSentEvent(event=event.kind, data=payload))
```

[ASSUMED] The example abbreviates remaining fields solely to show ownership. The implementation must retain all existing optional field inclusion rules from `_stream_event_payload()`; golden fixtures are the exact oracle.

## State of the Art

| Old Approach | Current Phase 5 Approach | When Changed | Impact |
|--------------|--------------------------|--------------|--------|
| `MessagesRequest` flows directly into `handle_messages_create()` and service creates `MessagesResponse` | `GatewayRequest` enters shared workflow and ingress renders `MessagesResponse` | Phase 5 | [VERIFIED: repository source] Removes service dependency on Anthropic Pydantic models and enables another translator. |
| Streaming ingress constructs adapter requests and calls `orchestrate_stream()` itself | gateway service owns stream construction; ingress maps events to SSE | Phase 5 | [VERIFIED: repository source] One advisor/usage/ledger workflow serves future ingress protocols. |
| Baseline test points to pre-archive v1 phase path | Baseline test reads v1 immutable archive path | Phase 5 prerequisite | [VERIFIED: repository source] Restores executable regression gate without modifying fixtures. |

**Deprecated/outdated:** [VERIFIED: repository source] The `services/messages.py` import dependency on `ingress.messages` is the specific outdated boundary to remove; do not retain it as a compatibility import once gateway extraction is complete. Sources: `services/messages.py:26-29,109`.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Reusing frozen/slotted dataclasses for `Gateway*` contracts is preferable to Pydantic models. | Standard Stack / Pattern 1 | Low; implementation can use another internal representation only if it maintains no ingress dependency and all contracts/tests pass. |
| A2 | Exact public function/type field names can differ from illustrative examples. | Code Examples | Medium; planner must lock the dependency direction and carried semantics, not arbitrary names. |

## Open Questions

1. **What does “168-test baseline” mean after baseline locator repair?**
   - What we know: [VERIFIED: repository source] Roadmap/requirements call it 168 tests, but the current suite cannot collect because of a stale archived-fixture path. Sources: `.planning/ROADMAP.md:9-14`; test output.
   - What's unclear: Actual collected/pass count after fixing only the path has not been measured.
   - Recommendation: Make the first implementation plan run `uv run pytest -q` after locator-only repair and record its count. If count differs from 168, preserve test behavior and resolve the documentation/count discrepancy explicitly; do not weaken the exit gate.

2. **Where should `GatewayStreamEvent` live relative to `AdapterStreamEvent`?**
   - What we know: [VERIFIED: repository source] Adapter events are already provider-normalized and workflow consumes them; ingress currently renders them directly. Sources: `adapters/base.py:73-85`; `services/streaming.py:160-275`; `ingress/messages.py:146-166`.
   - What's unclear: Whether a thin type alias/wrapper is clearer than a separate frozen dataclass.
   - Recommendation: Use a distinct named `GatewayStreamEvent` at the public service seam, either structurally identical or converted one-for-one. This enforces ownership without broadening event semantics; choose the least-churn form proven by contract tests.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|-------------|-----------|---------|----------|
| Python | source/tests | ✓ | 3.14.6 | — |
| `uv` | locked test command | ✓ | 0.11.31 | — |
| Project virtual environment/test dependencies | `uv run pytest -q` | ✓, but baseline collection fails | pytest is invoked via `uv` | Repair archived fixture locator |
| External network/provider credentials | Phase 5 tests | Not required | — | Existing fixture-backed fake adapter |

**Missing dependencies with no fallback:** none.

**Execution blocker:** [VERIFIED: repository source] The test suite's current collection failure is a repository baseline-path defect, not a missing runtime dependency. Sources: `uv run pytest -q` output in this research session.

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | `pytest` through `uv run pytest` [VERIFIED: repository source] |
| Config file | `pyproject.toml:27-32` [VERIFIED: repository source] |
| Quick run command | `uv run pytest -q tests/test_gateway_seam.py tests/test_messages_contract.py tests/test_streaming_contract.py` [ASSUMED: new seam test file] |
| Full suite command | `uv run pytest -q` [VERIFIED: repository source] |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SEAM-01 | Services/workflow accept/return `Gateway*` contracts without importing Anthropic ingress models | unit / architecture contract | `uv run pytest -q tests/test_gateway_seam.py` | ❌ Wave 0 |
| SEAM-01 | Anthropic non-stream translator renders normalized gateway result with existing response shape | integration / fixture | `uv run pytest -q tests/test_messages_contract.py tests/test_ingress_path.py` | ✅ existing; add seam-specific assertion |
| SEAM-01 | Anthropic stream renderer preserves text, advisor hold/result/resume, usage and hidden internal-marker behavior | integration / fixture | `uv run pytest -q tests/test_streaming_contract.py tests/test_advisor_orchestration.py` | ✅ existing; add gateway-event direct tests |
| SEAM-02 | Archived v1 fixture baseline and runtime fixture semantics remain immutable | regression | `uv run pytest -q tests/test_phase0_fixture_baseline.py` | ✅ but locator currently broken |
| SEAM-02 | All v1 behavior remains green after every extraction step | full regression | `uv run pytest -q` | ✅ but blocked until Wave 0 locator repair |

### Sampling Rate

- **Per task commit:** `uv run pytest -q tests/test_gateway_seam.py tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_advisor_orchestration.py`
- **Per wave merge:** `uv run pytest -q`
- **Phase gate:** full suite green after the archived baseline locator repair, with no changes under either golden fixture directory.

### Wave 0 Gaps

- [ ] Repair `tests/test_phase0_fixture_baseline.py` fixture root to its v1 archive location; assert only location changes and fixture contents do not.
- [ ] `tests/test_gateway_seam.py` — contract field/immutability tests, dependency scan preventing core layers from importing `ingress.messages`, non-stream gateway result test, and normalized stream event pass-through/injection test.
- [ ] Add an architectural import-boundary test that permits `ingress → services` but rejects `services|transcript|orchestration|usage|ledger → ingress`.
- [ ] After Wave 0 repair, record actual `pytest` collection/pass count; golden suite is not currently verifiable.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | [VERIFIED: repository source] Keep gateway token validation at ingress and do not move raw `Authorization` into gateway contracts. Sources: `ingress/messages.py:169-180`. |
| V3 Session Management | yes | [VERIFIED: repository source] Retain metadata/body-derived identity and reject header-based routing. Sources: `ledger/session.py:87-103,148-170`; `tests/test_session_ledger.py:34-44`. |
| V4 Access Control | yes | [VERIFIED: repository source] Keep config-owned route/provider resolution and registry dual gate inside shared workflow. Sources: `config/settings.py:82-97`; `adapters/registry.py:42-68`. |
| V5 Input Validation | yes | [VERIFIED: repository source] Keep Anthropic Pydantic schema validation/unsupported-field rejection ingress-local; validate canonical advisor history before adapter dispatch. Sources: `ingress/messages.py:218-239`; `services/messages.py:123-134`. |
| V6 Cryptography | no new crypto | [VERIFIED: repository source] Phase 5 introduces no cryptographic operation or dependency. |

### Known Threat Patterns for This Refactor

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Raw authorization/header leakage into durable/shared state | Information Disclosure | [VERIFIED: repository source] Pass only allowlisted forwarded headers to adapters; gateway contracts must not capture raw request/headers; ledger safe records discard raw values. Sources: `ingress/messages.py:182-189`; `ledger/session.py:23-41`. |
| OpenAI future path bypasses provider gate by calling adapter directly | Elevation of Privilege / SSRF | [VERIFIED: repository source] Centralize `Settings.resolve_route()` and `AdapterRegistry.require_capability()` in shared gateway; ingress never accepts upstream endpoint/credentials. Sources: `config/settings.py:82-97`; `adapters/registry.py:42-68`. |
| Refactor enables client-controlled session identity from headers | Spoofing | [VERIFIED: repository source] Preserve `metadata_identity_from_body()` and `SessionLedger.context_for_request()` behavior; do not expose `gateway_session_id` as ingress input. Sources: `ledger/session.py:87-103,148-170`. |
| Internal marker/event leakage to clients | Information Disclosure / Integrity | [VERIFIED: repository source] Keep `_is_internal_marker()` in shared stream lifecycle and test rendered stream excludes markers. Sources: `services/streaming.py:97-99`; `tests/test_streaming_contract.py:268-274`. |

## Sources

### Primary (HIGH confidence)

- [Repository source: `src/llm_gateway_advisor/ingress/messages.py`](../../../src/llm_gateway_advisor/ingress/messages.py) — existing route, schemas, auth, SSE renderer and streaming coupling.
- [Repository source: `src/llm_gateway_advisor/services/messages.py`](../../../src/llm_gateway_advisor/services/messages.py) — direct ingress model dependency and non-stream lifecycle.
- [Repository source: `src/llm_gateway_advisor/services/streaming.py`](../../../src/llm_gateway_advisor/services/streaming.py) — advisor stream state machine, event ordering, usage and ledger finalization.
- [Repository source: `src/llm_gateway_advisor/adapters/base.py`](../../../src/llm_gateway_advisor/adapters/base.py) — existing normalized adapter contracts.
- [Repository source: `src/llm_gateway_advisor/transcript/models.py`](../../../src/llm_gateway_advisor/transcript/models.py) and [`conversion.py`](../../../src/llm_gateway_advisor/transcript/conversion.py) — canonical transcript model/conversion.
- [Repository source: `tests/test_phase0_fixture_baseline.py`](../../../tests/test_phase0_fixture_baseline.py) plus current `uv run pytest -q` output — baseline locator defect.
- [Project architecture research](../../research/ARCHITECTURE.md) — approved seam direction and Phase 9 boundary.
- [Project pitfalls research](../../research/PITFALLS.md) — baseline preservation and protocol-pollution risks.

### Secondary (MEDIUM confidence)

- None.

### Tertiary (LOW confidence)

- None.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new package decision; recommendation follows existing repository contracts.
- Architecture: HIGH — all currently coupled call sites, data fields and exact inbound imports were read directly.
- Pitfalls: HIGH — derived from existing state machine, fixture tests, archived baseline location and a reproducible test collection failure.

**Research date:** 2026-07-23  
**Valid until:** 2026-08-22, unless implementation changes the identified boundary first.
