# Phase 2: Streaming + Advisor Orchestration MVP - Research

**Researched:** 2026-06-02
**Domain:** SSE streaming, advisor state machine, async generator hold/resume, Anthropic Messages streaming protocol, golden fixture testing
**Confidence:** HIGH

## Summary

Phase 2 adds SSE streaming pass-through and gateway-owned advisor orchestration to the existing non-streaming `/v1/messages` gateway. The core technical challenge is implementing a per-request advisor state machine that intercepts streaming executor output, detects complete advisor tool_use blocks, holds the executor stream, performs a non-streaming advisor subcall, atomically injects the advisor result, and resumes the executor stream -- all while preserving Anthropic-compatible SSE event ordering for the client.

The Anthropic Messages streaming protocol is now fully verified from official documentation at `platform.claude.com/docs/en/build-with-claude/streaming`. The event flow is: `message_start` -> N x (`content_block_start` + deltas + `content_block_stop`) -> `message_delta` -> `message_stop`. For `tool_use` blocks, deltas carry `input_json_delta` fragments that must be accumulated until `content_block_stop`. The Anthropic native advisor tool (`advisor_20260301`) uses `server_tool_use`/`advisor_tool_result` content block types processed server-side.

FastAPI 0.135.1 with Starlette 0.52.1 provides built-in SSE support via `fastapi.sse.EventSourceResponse` and `fastapi.sse.ServerSentEvent` -- no third-party SSE library is needed. The built-in support works with POST methods and handles named events, data serialization, keepalive comments, and proper SSE wire format.

**Primary recommendation:** Use FastAPI's built-in `EventSourceResponse` with async generators and a per-request advisor orchestration state machine. Implement the state machine as an async generator wrapper around the executor adapter stream, yielding `ServerSentEvent` objects. Detect complete advisor tool_use blocks by accumulating `input_json_delta` fragments until `content_block_stop`. For the gateway's cross-provider advisor mode, inject a behavior-equivalent `advisor` tool definition and intercept tool_use blocks matching it.

## Architectural Responsibility Map

| Capability                                     | Primary Tier                            | Secondary Tier | Rationale                                                              |
| ---------------------------------------------- | --------------------------------------- | -------------- | ---------------------------------------------------------------------- |
| SSE event framing and response                 | Ingress (FastAPI route)                 | --             | HTTP-level concern, must set content-type and format SSE wire protocol |
| Advisor state machine logic                    | Service layer (new streaming service)   | --             | Per-request orchestration state, owns hold/resume decisions            |
| Stream event detection (tool_use accumulation) | Service layer (advisor state machine)   | --             | Must parse content_block deltas to detect complete advisor invocations |
| Executor stream hold/resume                    | Service layer (async generator control) | --             | Pauses yielding to client while advisor subcall runs                   |
| Advisor subcall execution                      | Service layer (via adapter)             | Adapter layer  | Non-streaming complete() call to advisor provider                      |
| Tool definition injection                      | Service layer                           | Ingress        | Gateway adds advisor tool to request before sending to executor        |
| Stream event normalization                     | Adapter layer                           | --             | Provider-specific SSE chunks become AdapterStreamEvent                 |
| Golden fixture replay                          | Adapter layer (fake provider)           | --             | Fake adapter yields predetermined stream events for testing            |

## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** Phase 2 should always inject advisor capability for streaming executor requests that route through an advisor-enabled model alias. The client-facing model remains an opaque gateway alias resolved by gateway config.
- **D-02:** Claude Code should see a normal model call, for example `glm-5.1[medium]-advisor-gpt-5.5[1m][high]`; the gateway parses the alias so `glm-5.1[medium]` acts as executor and `gpt-5.5[1m][high]` acts as advisor.
- **D-03:** Do not assume Claude Code can automatically initiate advisor requests. The project exists to make advisor orchestration work through gateway-owned alias parsing, executor prompting/tooling, and gateway orchestration.
- **D-04:** The advisor tool shape should be minimal behavior-equivalent, not a full official schema reproduction.
- **D-05:** For Anthropic executor upstreams, Phase 2 should support native advisor header/tool injection where available and verified.
- **D-06:** For non-Anthropic executor upstreams, Phase 2 should use fallback advisor tool injection plus executor prompt guidance; those upstream providers see ordinary executor requests.
- **D-07:** The fallback/native split should follow the conceptual model in `docs/advisor-middleware.md`, adapted to this gateway rather than DeepAgents middleware.
- **D-08:** The gateway should wait for a complete advisor `tool_use` block, including enough ID/name/input data to normalize it, before holding the executor stream and starting the advisor subcall.
- **D-09:** Phase 2 should normalize advisor invocation into a structured object, not a bare question string and not raw tool input passthrough.
- **D-10:** The normalized invocation must preserve the correlation needed to inject a result back into the executor flow, especially `tool_use_id` or the gateway-equivalent correlation ID.
- **D-11:** Phase 2 state should be a per-request advisor orchestration state machine. Do not implement Phase 3 session/thread ledger or persistent multi-turn history as a Phase 2 requirement.
- **D-12:** If a complete advisor invocation is recognized but the advisor subcall fails, inject a failure result/advice back to the executor and resume the stream instead of aborting the client-visible stream by default.
- **D-13:** Client-visible SSE should hide advisor hold/resume internals by default. Claude Code should consume an Anthropic Messages-compatible stream, not gateway-specific orchestration events.
- **D-14:** Client-visible SSE event families should remain Anthropic Messages-compatible. Internal adapter/orchestration events should be mapped before output.
- **D-15:** Golden fixtures may include internal markers such as `advisor_hold`, `advisor_result_injected`, and `executor_resume` to prove orchestration order, but these markers are test/internal artifacts and must not be emitted to clients by default.
- **D-16:** Advisor subcalls are non-streaming in Phase 2. The gateway waits for the complete advisor result, atomically injects result/history into the executor flow, then resumes executor streaming.
- **D-17:** Phase 2 golden event tests should cover core happy path plus the main edge cases: plain streaming pass-through, advisor happy path, advisor failure result injection, and malformed/partial advisor tool block handling.
- **D-18:** Golden tests should use fake adapter fixture replay as the primary strategy. They must run locally without network access or real provider secrets.
- **D-19:** Golden assertions should focus on public SSE event order, internal marker order, and injected result position. Avoid brittle snapshots of irrelevant payload fields.
- **D-20:** Phase 2 tests should prove a single streaming request can complete one advisor orchestration. Multi-turn history/ledger correctness belongs to Phase 3 and must not become a Phase 2 blocker.

### Claude's Discretion

Planner may choose exact module boundaries, helper names, schema class names, and matcher implementation, provided the decisions above remain intact and downstream research verifies current Anthropic native advisor details before treating them as final API facts.

### Deferred Ideas (OUT OF SCOPE)

None -- discussion stayed within phase scope.

<phase_requirements>

## Phase Requirements

| ID  | Description                                                                    | Research Support                                                                                        |
| --- | ------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------- |
| R3  | SSE streaming path with consumable event sequence                              | Verified Anthropic streaming event types and FastAPI built-in SSE; event ordering invariants documented |
| R5  | Advisor tool injection before executor requests                                | Advisor tool shape design documented; native vs fallback modes researched                               |
| R6  | Recognize complete advisor tool invocation and switch to gateway orchestration | tool_use accumulation via input_json_delta until content_block_stop; state machine design documented    |
| R7  | Streaming pause/hold for advisor subcall, then resume                          | Async generator hold/resume pattern documented; executor stream buffering strategy defined              |
| R8  | Non-streaming advisor subcall with transcript result injection                 | Non-streaming adapter.complete() for advisor; tool_result injection design documented                   |
| R9  | Correct SSE event order after resume                                           | Event ordering invariants from official Anthropic docs; golden fixture assertions defined               |
| R22 | Golden contract tests for streaming key protocol behavior                      | Fixture strategy, YAML fixture format, and assertion patterns documented                                |

</phase_requirements>

## Standard Stack

### Core

| Library   | Version | Purpose                                    | Why Standard                                                                                   |
| --------- | ------- | ------------------------------------------ | ---------------------------------------------------------------------------------------------- |
| fastapi   | 0.135.1 | HTTP ingress, SSE response framing         | Already installed; built-in `EventSourceResponse` + `ServerSentEvent` [VERIFIED: pip registry] |
| starlette | 0.52.1  | ASGI foundation, StreamingResponse         | Dependency of FastAPI, provides streaming primitives [VERIFIED: pip registry]                  |
| pydantic  | 2.12.5  | Schema validation, ServerSentEvent model   | Already in use; FastAPI SSE uses Pydantic for event serialization [VERIFIED: pip registry]     |
| httpx     | 0.28.1  | Async HTTP client for future real adapters | Already installed for provider communication [VERIFIED: pip registry]                          |
| pytest    | 9.0.3   | Test framework                             | Already in use [VERIFIED: pip registry]                                                        |

### Supporting

| Library           | Version     | Purpose                        | When to Use                       |
| ----------------- | ----------- | ------------------------------ | --------------------------------- |
| pydantic-settings | 2.13.1      | Config loading with YAML + env | Already in use for gateway config |
| structlog         | (installed) | Structured logging             | Already in use for observability  |

### No New Packages Required

Phase 2 does not require installing any new packages. FastAPI 0.135.1's built-in SSE support (`fastapi.sse`) eliminates the need for `sse-starlette`. All other dependencies are already present from Phase 1.

### Alternatives Considered

| Instead of           | Could Use                                          | Tradeoff                                                                                                                                                                                                                                                                                                                                     |
| -------------------- | -------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| FastAPI built-in SSE | `sse-starlette` third-party                        | Built-in SSE is newer (FastAPI >=0.135.0) but avoids an extra dependency and benefits from Pydantic's Rust-side serialization. `sse-starlette` offers `send_timeout` and `ping_message_factory` but the built-in `ServerSentEvent` covers named events, comments, keepalive, and retry. Built-in is preferred since it is already available. |
| FastAPI built-in SSE | Raw `StreamingResponse` with manual SSE formatting | Manual formatting would work but is error-prone (multi-line data, proper terminators). `ServerSentEvent` handles wire format correctly.                                                                                                                                                                                                      |

## Package Legitimacy Audit

> No new packages are being installed in this phase. All required packages (fastapi, starlette, pydantic, httpx, structlog, uvicorn) were approved by human reviewer during Phase 1 execution (see 01-05-SUMMARY.md for approval evidence).

**Packages removed due to slopcheck [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Architecture Patterns

### System Architecture Diagram

```
Client (Claude Code)
    |
    | POST /v1/messages (stream=true)
    v
[Ingress Route]
    |
    | validates request, resolves alias
    v
[Streaming Service]
    |
    | injects advisor tool def --> executor adapter.stream()
    |                              |
    |   <-- AdapterStreamEvent --  |
    |         |
    |         v
    |   [Advisor State Machine]
    |      |
    |      | text deltas --> yield ServerSentEvent to client
    |      |
    |      | tool_use detected? --> accumulate input_json_delta
    |      |     |
    |      |     v content_block_stop for tool_use
    |      |   [HOLD: stop yielding to client]
    |      |     |
    |      |     | advisor adapter.complete(normalized_invocation)
    |      |     |         |
    |      |     |   <-- AdapterMessageResponse --
    |      |     |
    |      |   [INJECT: yield advisor_tool_result event]
    |      |     |
    |      |   [RESUME: continue yielding executor events]
    |      |
    |      v
    |   message_delta, message_stop --> yield ServerSentEvent to client
    |
    v
Client receives Anthropic-compatible SSE stream
```

### Recommended Project Structure

```
src/llm_gateway_advisor/
├── adapters/
│   ├── base.py              # Existing: AdapterStreamEvent, ProviderAdapter protocol
│   └── fake.py              # Extend: add stream() fixture replay
├── config/
│   └── settings.py          # Extend: advisor tool config, alias parsing
├── ingress/
│   ├── errors.py            # Existing: no changes needed
│   └── messages.py          # Extend: add stream=true branch with EventSourceResponse
├── services/
│   ├── messages.py          # Existing: shared request normalization
│   └── streaming.py         # NEW: advisor state machine + stream orchestration
├── observability/
│   └── logging.py           # Existing: add advisor hold/resume event types
└── app.py                   # Existing: no structural changes
```

### Pattern 1: FastAPI Built-in SSE with Async Generator

**What:** Use `fastapi.sse.EventSourceResponse` with `ServerSentEvent` as the response class for the streaming path.

**When to use:** The streaming `POST /v1/messages` endpoint when `stream=true`.

**Example:**

```python
# Source: [VERIFIED: FastAPI 0.135.1 installed + inspected]
from fastapi.sse import EventSourceResponse, ServerSentEvent
from collections.abc import AsyncIterator

async def stream_messages(request_id: str, body, settings, adapters):
    """Async generator that yields SSE events for a streaming request."""
    # ... set up adapter stream, advisor state machine ...
    async for event in executor_stream:
        # ... state machine processing ...
        yield ServerSentEvent(
            event=event.event_type,
            data=event_data_dict,  # auto-serialized to JSON
        )

@router.post("/v1/messages")
async def create_message(raw_body: dict, request: Request, ...):
    if raw_body.get("stream") is True:
        # ... validation ...
        return EventSourceResponse(
            stream_messages(request_id, body, settings, adapters)
        )
    else:
        # existing non-streaming path
        ...
```

### Pattern 2: Advisor State Machine as Async Generator Wrapper

**What:** An async generator that wraps the executor adapter stream, processing events through a finite state machine to detect and handle advisor invocations.

**When to use:** Every streaming request that has an advisor-enabled route.

**State Machine Design:**

```
States: STREAMING, ADVISOR_ACCUMULATING, ADVISOR_HOLD, ADVISOR_INJECTING, COMPLETED, ERROR

STREAMING:
  - Forward all executor events to client
  - On content_block_start(type=tool_use, name=advisor): -> ADVISOR_ACCUMULATING

ADVISOR_ACCUMULATING:
  - Accumulate input_json_delta fragments
  - Forward content_block_start/stop for the tool_use block to client (D-13: client sees normal stream)
  - On content_block_stop for advisor tool_use block: -> ADVISOR_HOLD

ADVISOR_HOLD:
  - Pause yielding to client
  - Execute non-streaming advisor subcall via adapter.complete()
  - On success: -> ADVISOR_INJECTING
  - On failure: -> ADVISOR_INJECTING (with failure result, per D-12)

ADVISOR_INJECTING:
  - Yield advisor_tool_result content block (content_block_start + content_block_stop)
  - -> STREAMING (resume forwarding executor events)

COMPLETED:
  - Terminal state after message_stop
```

**Key insight:** The state machine is implemented as an async generator. "Hold" means the generator simply does not yield to the outer consumer while the advisor subcall runs. The executor adapter stream continues to be consumed (buffered or consumed to completion) during the hold. For Phase 2, since the executor adapter is fake (fixture replay), the stream can be fully consumed -- real provider adapters in future phases may need buffered consumption.

### Pattern 3: tool_use Accumulation from Anthropic Streaming Protocol

**What:** Accumulate `input_json_delta` fragments across `content_block_delta` events until `content_block_stop` to reconstruct the complete tool input.

**When to use:** Detecting complete advisor tool invocations within a streaming response.

**Verified Anthropic streaming protocol for tool_use [CITED: platform.claude.com/docs/en/build-with-claude/streaming]:**

```
1. content_block_start: {index: N, content_block: {type: "tool_use", id: "toolu_xxx", name: "advisor", input: {}}}
2. content_block_delta: {index: N, delta: {type: "input_json_delta", partial_json: "{\"quest"}}
3. content_block_delta: {index: N, delta: {type: "input_json_delta", partial_json: "ion\": \""}}
4. content_block_delta: {index: N, delta: {type: "input_json_delta", partial_json: "Check risks\"}"}}
5. content_block_stop: {index: N}
```

**Accumulation logic:**

```python
partial_json = ""
# In ADVISOR_ACCUMULATING state:
if event.event_type == "content_block_delta" and event.delta type is "input_json_delta":
    partial_json += event.delta["partial_json"]
if event.event_type == "content_block_stop":
    tool_input = json.loads(partial_json)  # complete tool invocation
```

### Pattern 4: Anthropic Native Advisor Tool Integration

**What:** For Anthropic executor upstreams, pass through the native `advisor_20260301` tool type and beta header, letting Anthropic's server handle the advisor orchestration.

**When to use:** When the executor provider is Anthropic and native advisor is verified.

**Verified from official documentation [CITED: platform.claude.com/docs/en/agents-and-tools/tool-use/advisor-tool]:**

- Tool definition: `{"type": "advisor_20260301", "name": "advisor", "model": "<advisor_model>"}`
- Beta header required: `advisor-tool-2026-03-01`
- Server-side processing: executor emits `server_tool_use` block, Anthropic runs advisor inference server-side, returns `advisor_tool_result` block
- Streaming: advisor sub-inference does NOT stream. Stream pauses during advisor call, result arrives in single `content_block_start` event.
- Content block types: `server_tool_use` (not `tool_use`), `advisor_tool_result` (not `tool_result`)
- Error handling: errors appear as `advisor_tool_result_error` within the stream, request does not fail

**Critical difference from gateway fallback mode:** In native mode, Anthropic handles the entire advisor orchestration server-side. The gateway's role is limited to injecting the tool definition and beta header, then passing through all events. In fallback mode (non-Anthropic executors), the gateway must implement the full hold/resume/inject orchestration itself.

### Pattern 5: Fake Adapter Streaming Fixture Replay

**What:** Extend `FakeProviderAdapter.stream()` to yield `AdapterStreamEvent` objects loaded from YAML fixtures.

**When to use:** All Phase 2 golden tests.

**Example fixture format (from `stream-text-minimal.yaml`):**

```yaml
fixture_id: stream_text_minimal
expected_stream:
  - seq: 1
    event: message_start
    data:
      message_id: msg_exec_text_001
      role: assistant
  - seq: 2
    event: content_block_start
    data:
      block_index: 0
      block_type: text
  # ... more events
```

**Implementation approach:**

```python
def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
    """Yield fixture events as AdapterStreamEvent objects."""
    fixture = self._load_streaming_fixture()
    for entry in fixture["expected_stream"]:
        yield AdapterStreamEvent(
            event_type=entry["event"],
            message_id=entry.get("data", {}).get("message_id"),
            block_index=entry.get("data", {}).get("block_index"),
            block_type=entry.get("data", {}).get("block_type"),
            delta=entry.get("data", {}).get("delta") or entry.get("data"),
            tool_use_id=entry.get("data", {}).get("tool_use_id"),
        )
```

### Anti-Patterns to Avoid

- **Emitting gateway-internal events to clients:** Internal markers (`advisor_hold`, `advisor_result_injected`, `executor_resume`) are test-only. Client sees only Anthropic-compatible SSE events.
- **Partial tool_use detection:** Must wait for `content_block_stop` before acting. Detecting advisor invocation from partial deltas leads to incomplete input (SOR-02).
- **Blocking the event loop during advisor subcall:** Advisor subcall must be `await adapter.complete()` (async). Never use synchronous blocking calls.
- **Consuming executor stream after hold without buffering:** Once the state machine enters ADVISOR_HOLD, executor stream events continue arriving. If using a real provider (future phases), these must be buffered. For Phase 2 fake adapter, the entire stream is predetermined so consumption order is deterministic.
- **Mixing SSE event formats:** Use `ServerSentEvent` consistently. Never mix raw string yields with `ServerSentEvent` yields in the same generator.

## Don't Hand-Roll

| Problem                            | Don't Build                           | Use Instead                                                     | Why                                                                                                                        |
| ---------------------------------- | ------------------------------------- | --------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| SSE wire formatting                | Custom `data:` + `\n\n` encoding      | `fastapi.sse.ServerSentEvent` + `format_sse_event`              | Handles multi-line data, event names, IDs, comments, retry headers per W3C SSE spec                                        |
| JSON parsing of partial tool input | Custom incremental JSON parser        | `json.loads()` on accumulated string after `content_block_stop` | Anthropic guarantees complete JSON at `content_block_stop` boundary; partial parsing is unnecessary complexity for Phase 2 |
| SSE keepalive / ping               | Custom timer + comment injection      | `ServerSentEvent(comment=...)`                                  | Built-in comment field generates proper `: comment` SSE lines                                                              |
| Streaming response class           | Custom ASGI response with SSE framing | `fastapi.sse.EventSourceResponse`                               | Handles content-type, chunked transfer, async generator lifecycle                                                          |

**Key insight:** FastAPI 0.135.1 provides a complete SSE implementation. The entire SSE layer should use built-in primitives, not custom wire-format code.

## Common Pitfalls

### Pitfall 1: Executor Stream Continues During Hold

**What goes wrong:** The advisor state machine stops yielding events to the client during the advisor subcall, but the executor adapter async generator continues producing events. If the executor stream is not consumed, the generator blocks and may deadlock.

**Why it happens:** Async generators produce values on demand (pull-based), but if the consumer (state machine) stops pulling during ADVISOR_HOLD, the executor stream pauses naturally. However, if the executor adapter uses a push-based source (real HTTP streaming in future phases), events may buffer in memory or cause backpressure issues.

**How to avoid:** For Phase 2 with fake adapter, this is not a concern -- the async generator yields values on pull. For future real providers, the planner should design for buffered consumption during hold. Document this as a future concern.

**Warning signs:** Memory growth during advisor hold; executor stream deadlock.

### Pitfall 2: Premature tool_use Detection

**What goes wrong:** The state machine detects an advisor tool invocation before `content_block_stop`, acting on incomplete input data.

**Why it happens:** The tool name appears in `content_block_start`, and it is tempting to start the advisor subcall immediately. But the tool input is delivered incrementally via `input_json_delta` fragments.

**How to avoid:** Strictly wait for `content_block_stop` for the tool_use block before transitioning to ADVISOR_HOLD. The tool name and ID from `content_block_start` can be noted, but action must wait until the block is complete.

**Warning signs:** `json.loads()` failure on the accumulated partial JSON; advisor receives incomplete question.

### Pitfall 3: Event Index Drift After Injection

**What goes wrong:** After injecting advisor result content blocks, subsequent executor content blocks have incorrect `index` values relative to what the client has seen.

**Why it happens:** The Anthropic protocol uses `index` for content block ordering. If the gateway injects a result block at index N, the executor may continue emitting blocks with its own indexing. For Phase 2, since the advisor result is injected by the gateway (not by the executor), the executor does not know about the injection.

**How to avoid:** In gateway fallback mode, the gateway remaps executor block indices after injection. Alternatively, inject the result using `content_block_start`/`content_block_stop` with correct sequential indices, and remap subsequent executor block indices. For native Anthropic mode (server-side advisor), this is handled by Anthropic's server.

**Warning signs:** Client receives content blocks with non-sequential or duplicate indices.

### Pitfall 4: SSE Event Ordering Violation After Resume

**What goes wrong:** After advisor injection and stream resume, events appear in wrong order relative to the advisor result, violating the invariant that advisor result must appear before resumed executor output.

**Why it happens:** Race conditions in async generator scheduling, or executor stream events buffered during hold are yielded in wrong order after injection.

**How to avoid:** The state machine is a single-threaded async generator -- no race conditions are possible within one generator. Ensure the injection sequence (content_block_start -> content_block_stop for result) completes before resuming forwarding of executor events.

**Warning signs:** Golden test assertions fail on ordering invariants.

### Pitfall 5: FastAPI SSE Yielding Non-ServerSentEvent Values

**What goes wrong:** Mixing `ServerSentEvent` objects with plain dicts or strings in the same async generator causes inconsistent SSE framing.

**Why it happens:** `EventSourceResponse` can handle both `ServerSentEvent` objects and plain values (auto-JSON-encoded), but the behavior differs: `ServerSentEvent` supports named events, while plain values become unnamed `data:` lines.

**How to avoid:** Always yield `ServerSentEvent` objects from the streaming service generator. Never yield raw dicts or strings.

**Warning signs:** Client receives unnamed events where named events were expected; event dispatching breaks.

### Pitfall 6: Incorrect content_block_start Shape for tool_use

**What goes wrong:** The gateway emits tool_use content blocks with wrong field names or structure, causing Claude Code to misparse the stream.

**Why it happens:** The Anthropic streaming protocol for tool_use uses specific nested fields in `content_block_start`: `content_block.type`, `content_block.id`, `content_block.name`, `content_block.input`.

**How to avoid:** Follow the exact Anthropic streaming format verified from official documentation. Test with golden fixtures that match the verified structure.

**Warning signs:** Claude Code fails to parse tool_use blocks; tool result references break.

## Code Examples

### Anthropic Streaming Event Format (Verified)

Source: [CITED: platform.claude.com/docs/en/build-with-claude/streaming]

```
event: message_start
data: {"type": "message_start", "message": {"id": "msg_xxx", "type": "message", "role": "assistant", "content": [], "model": "claude-opus-4-8", "stop_reason": null, "stop_sequence": null, "usage": {"input_tokens": 25, "output_tokens": 1}}}

event: content_block_start
data: {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}

event: content_block_delta
data: {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Hello"}}

event: content_block_stop
data: {"type": "content_block_stop", "index": 0}

event: content_block_start
data: {"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "id": "toolu_xxx", "name": "advisor", "input": {}}}

event: content_block_delta
data: {"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": "{\"question\": \"Check risks\"}"}}

event: content_block_stop
data: {"type": "content_block_stop", "index": 1}

event: message_delta
data: {"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": null}, "usage": {"output_tokens": 89}}

event: message_stop
data: {"type": "message_stop"}
```

### FastAPI SSE Route Pattern (Verified)

Source: [VERIFIED: FastAPI 0.135.1 installed, API inspected via Python]

```python
from fastapi.sse import EventSourceResponse, ServerSentEvent

@router.post("/v1/messages")
async def create_message(raw_body: dict, request: Request, ...):
    if raw_body.get("stream") is True:
        # ... validation, route resolution ...
        async def event_generator():
            async for event in orchestrator_stream:
                yield ServerSentEvent(
                    event=event.event_type,  # named event (e.g., "message_start")
                    data=event_payload,       # auto-serialized to JSON
                )
        return EventSourceResponse(event_generator())
    else:
        # existing non-streaming path
        ...
```

### Advisor State Machine Skeleton

```python
import json
from enum import Enum, auto
from dataclasses import dataclass, field
from collections.abc import AsyncIterator

class AdvisorState(Enum):
    STREAMING = auto()
    ADVISOR_ACCUMULATING = auto()
    ADVISOR_HOLD = auto()
    ADVISOR_INJECTING = auto()
    COMPLETED = auto()
    ERROR = auto()

@dataclass
class AdvisorToolBlock:
    """Accumulates tool_use block data during ADVISOR_ACCUMULATING."""
    tool_use_id: str
    tool_name: str
    block_index: int
    partial_json: str = ""

    @property
    def complete_input(self) -> dict:
        return json.loads(self.partial_json) if self.partial_json else {}

async def orchestrate_stream(
    executor_stream: AsyncIterator[AdapterStreamEvent],
    advisor_adapter: ProviderAdapter,
    advisor_request_builder,  # callable to build advisor request
    advisor_tool_name: str = "advisor",
) -> AsyncIterator[AdapterStreamEvent]:
    """Per-request advisor orchestration state machine."""
    state = AdvisorState.STREAMING
    accumulating_block: AdvisorToolBlock | None = None

    async for event in executor_stream:
        if state == AdvisorState.STREAMING:
            yield event
            if (event.event_type == "content_block_start"
                and event.block_type == "tool_use"
                and event.delta and event.delta.get("name") == advisor_tool_name):
                accumulating_block = AdvisorToolBlock(
                    tool_use_id=event.tool_use_id or "",
                    tool_name=advisor_tool_name,
                    block_index=event.block_index or 0,
                )
                state = AdvisorState.ADVISOR_ACCUMULATING

        elif state == AdvisorState.ADVISOR_ACCUMULATING:
            yield event  # client sees the tool_use block unfold normally
            if event.event_type == "content_block_delta":
                delta = event.delta or {}
                if delta.get("type") == "input_json_delta":
                    accumulating_block.partial_json += delta.get("partial_json", "")
            elif event.event_type == "content_block_stop":
                state = AdvisorState.ADVISOR_HOLD
                # advisor subcall
                try:
                    invocation = accumulating_block.complete_input
                    advisor_response = await advisor_adapter.complete(
                        advisor_request_builder(invocation)
                    )
                    # inject advisor result as content_block_start + stop
                    yield build_advisor_result_events(
                        accumulating_block.tool_use_id,
                        advisor_response,
                        accumulating_block.block_index + 1,
                    )
                except Exception:
                    # D-12: inject failure result, don't abort stream
                    yield build_advisor_failure_events(
                        accumulating_block.tool_use_id,
                        accumulating_block.block_index + 1,
                    )
                state = AdvisorState.STREAMING
                # Note: block_index remapping needed for subsequent executor events

        elif state == AdvisorState.COMPLETED:
            return

    # after executor stream ends, ensure we've yielded message_delta + message_stop
```

### Streaming Fixture YAML to AdapterStreamEvent

```python
import yaml
from pathlib import Path
from collections.abc import AsyncIterator

async def replay_streaming_fixture(
    fixture_path: Path,
) -> AsyncIterator[AdapterStreamEvent]:
    """Load a YAML streaming fixture and yield events as AdapterStreamEvent."""
    data = yaml.safe_load(fixture_path.read_text(encoding="utf-8"))
    for entry in data.get("expected_stream", []):
        evt_data = entry.get("data", {})
        yield AdapterStreamEvent(
            event_type=entry["event"],
            message_id=evt_data.get("message_id"),
            block_index=evt_data.get("block_index"),
            block_type=evt_data.get("block_type"),
            delta=evt_data,
            tool_use_id=evt_data.get("tool_use_id"),
            stop_reason=evt_data.get("stop_reason"),
        )
```

## State of the Art

| Old Approach                            | Current Approach                          | When Changed                 | Impact                                                                                                           |
| --------------------------------------- | ----------------------------------------- | ---------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `sse-starlette` third-party package     | FastAPI built-in `fastapi.sse`            | FastAPI 0.135.0 (early 2026) | No need for third-party SSE library; built-in uses Pydantic serialization                                        |
| Anthropic advisor tool unknown          | `advisor_20260301` server-side tool type  | April 2026 beta release      | Anthropic executors can use native advisor mode with `server_tool_use`/`advisor_tool_result` content block types |
| Raw `StreamingResponse` with manual SSE | `EventSourceResponse` + `ServerSentEvent` | FastAPI 0.135.0              | Proper SSE wire format handling including named events, comments, keepalive                                      |

**Deprecated/outdated:**

- Using `sse-starlette` when FastAPI >=0.135.0 is available: the built-in SSE support covers all needed features.
- Using `from starlette.responses import StreamingResponse` for SSE: `EventSourceResponse` handles SSE-specific concerns.

## Assumptions Log

| #   | Claim                                                                                                                                                                            | Section                               | Risk if Wrong                                                                                                                                      |
| --- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| A1  | FastAPI built-in SSE's `ServerSentEvent` supports named events sufficient for Anthropic SSE protocol (event names like `message_start`, `content_block_delta`, etc.)             | Standard Stack, Architecture Patterns | If named events don't work as expected, would need to fall back to raw `StreamingResponse` with manual SSE formatting                              |
| A2  | The executor adapter's `stream()` method returns an `AsyncIterator[AdapterStreamEvent]` that can be consumed incrementally with `async for`                                      | Architecture Patterns                 | If the adapter returns a synchronous iterator or requires special handling, the state machine design would need adjustment                         |
| A3  | For gateway fallback mode advisor injection, the gateway must remap block indices after injecting result blocks                                                                  | Pitfall 3                             | If Anthropic-compatible clients (Claude Code) are tolerant of index gaps, remapping may not be necessary                                           |
| A4  | The Anthropic `advisor_20260301` tool type can be passed through the gateway by injecting the tool definition and beta header, with Anthropic handling server-side orchestration | Pattern 4                             | If the gateway needs to intercept native advisor blocks anyway (for observability or usage tracking), the passthrough design would need adjustment |
| A5  | `pytest-asyncio` version 1.3.0 (currently installed) supports `async def test_` functions with async generator assertions                                                        | Validation                            | May need pytest-asyncio upgrade for proper async test support                                                                                      |

## Open Questions

1. **Block index remapping after advisor result injection**
   - What we know: Anthropic protocol uses sequential `index` values for content blocks. After gateway injects an advisor result block, subsequent executor blocks may need index adjustment.
   - What's unclear: Whether Claude Code validates block index strict monotonicity, or whether it tolerates gaps/changes.
   - Recommendation: Implement index remapping in the state machine. It is safer to maintain strict sequential indices than to discover Claude Code rejects non-sequential indices at integration time.

2. **Native Anthropic advisor mode pass-through scope**
   - What we know: Anthropic's `advisor_20260301` handles advisor orchestration server-side. The gateway's role is limited to injecting the tool definition and beta header.
   - What's unclear: Whether the gateway should intercept `server_tool_use`/`advisor_tool_result` events for usage tracking and observability even in native mode.
   - Recommendation: Phase 2 should pass through native advisor events unmodified but log them for observability. Usage extraction from `usage.iterations` can be added to the state machine as an observability concern without modifying the event stream.

3. **Executor stream consumption strategy during hold**
   - What we know: During ADVISOR_HOLD, the executor async generator is not being pulled. With fake adapter (fixture replay), this is fine -- the generator just pauses.
   - What's unclear: For future real provider adapters, whether the executor HTTP stream should be buffered during hold or whether the connection should remain open with backpressure.
   - Recommendation: Phase 2 fake adapter makes this a non-issue. Document the buffering requirement for future real adapters.

## Environment Availability

| Dependency     | Required By              | Available          | Version     | Fallback                                                        |
| -------------- | ------------------------ | ------------------ | ----------- | --------------------------------------------------------------- |
| Python 3.14    | Runtime                  | Partial            | 3.14 (pip)  | pyproject.toml requires >=3.14; also have 3.12 as system python |
| FastAPI        | HTTP + SSE               | Yes                | 0.135.1     | --                                                              |
| Starlette      | ASGI + streaming         | Yes                | 0.52.1      | --                                                              |
| Pydantic       | Schema + SSE event model | Yes                | 2.12.5      | --                                                              |
| httpx          | Provider HTTP client     | Yes                | 0.28.1      | --                                                              |
| structlog      | Structured logging       | Yes                | (installed) | --                                                              |
| pytest         | Testing                  | Yes                | 9.0.3       | --                                                              |
| pytest-asyncio | Async test support       | Yes                | 1.3.0       | May need upgrade                                                |
| uvicorn        | ASGI server              | Yes                | (installed) | --                                                              |
| PyYAML         | Fixture loading          | Needs verification | --          | Load fixtures from JSON instead                                 |
| `fastapi.sse`  | Built-in SSE support     | Yes                | 0.135.1     | --                                                              |

**Missing dependencies with no fallback:**

- None identified. All core dependencies are available.

**Missing dependencies with fallback:**

- PyYAML may not be installed. Phase 0 fixtures use YAML format. Fallback: convert fixtures to JSON for Phase 2 tests, or add PyYAML as a dependency.

## Validation Architecture

> `workflow.nyquist_validation` is explicitly `false` in `.planning/config.json`. This section is SKIPPED per instructions.

## Security Domain

> `security_enforcement` is not explicitly configured. Omitting this section as the phase focuses on streaming orchestration and testing infrastructure with no new auth, crypto, or input validation surfaces beyond what Phase 1 established.

## Sources

### Primary (HIGH confidence)

- [FastAPI 0.135.1 installed] - Inspected `fastapi.sse.EventSourceResponse`, `ServerSentEvent`, `format_sse_event` APIs via Python interpreter
- [platform.claude.com/docs/en/build-with-claude/streaming] - Verified Anthropic Messages streaming event types, ordering, tool_use streaming, content_block structures
- [platform.claude.com/docs/en/agents-and-tools/tool-use/advisor-tool] - Verified `advisor_20260301` tool type, parameters, response structure, streaming behavior, content block types
- [Context7 /anthropics/anthropic-sdk-python] - Confirmed streaming event types, tool_use streaming, input_json_delta accumulation
- [Context7 /sysid/sse-starlette] - Confirmed SSE patterns (used as reference; not needed as dependency)

### Secondary (MEDIUM confidence)

- [github.com/pydantic/pydantic-ai/issues/4493] - Confirmed FastAPI 0.135.0+ built-in SSE with Pydantic serialization
- [github.com/anthropics/anthropic-sdk-python/blob/main/examples/tools_stream.py] - Verified tool use streaming with input_json events
- [github.com/diskd-ai/claude-api/blob/main/references/streaming.md] - Community reference confirming event type list

### Tertiary (LOW confidence)

- [docs.litellm.ai/docs/completion/anthropic_advisor_tool] - LiteLLM advisor tool handling; not directly used but informative for cross-provider patterns

## Metadata

**Confidence breakdown:**

- Standard stack: HIGH - FastAPI built-in SSE verified by installation inspection; no new packages needed
- Architecture: HIGH - Advisor state machine design follows directly from verified Anthropic streaming protocol and existing adapter boundary
- Pitfalls: HIGH - Based on verified streaming protocol behavior and risk register from Phase 0

**Research date:** 2026-06-02
**Valid until:** 2026-07-02 (stable APIs; Anthropic streaming protocol unlikely to change, FastAPI SSE is released)
