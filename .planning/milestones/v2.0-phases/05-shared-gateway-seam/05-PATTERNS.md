# Phase 5: Shared Gateway Seam - Pattern Map

**Mapped:** 2026-07-23
**Files analyzed:** 7
**Analogs found:** 7 / 7

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `src/llm_gateway_advisor/services/gateway.py` | service / internal contract model | request-response, streaming | `adapters/base.py` and `services/messages.py` | composite exact |
| `src/llm_gateway_advisor/services/messages.py` | service (retire or remove) | request-response | `services/gateway.py` (new target); current `services/messages.py` | migration target |
| `src/llm_gateway_advisor/services/streaming.py` | service | streaming, event-driven | `services/streaming.py` | exact |
| `src/llm_gateway_advisor/ingress/messages.py` | route / translator / renderer | request-response, streaming | `ingress/messages.py` | exact |
| `tests/test_gateway_seam.py` | architecture and service contract test | request-response, streaming | `tests/test_adapter_boundary.py`, `tests/test_advisor_orchestration.py` | composite role-match |
| `tests/test_messages_contract.py` | integration test | request-response | `tests/test_messages_contract.py` | exact |
| `tests/test_phase0_fixture_baseline.py` | regression test | file-I/O, batch | `tests/test_phase0_fixture_baseline.py` | exact |

## Pattern Assignments

### `src/llm_gateway_advisor/services/gateway.py` (service / internal contract model, request-response and streaming)

**Analogs:** `src/llm_gateway_advisor/adapters/base.py`, `src/llm_gateway_advisor/services/messages.py`, `src/llm_gateway_advisor/services/streaming.py`

**Imports and immutable-contract pattern** — `src/llm_gateway_advisor/adapters/base.py:4-6,9-16,20-28,48-58,73-85`:
```python
from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

@dataclass(frozen=True, slots=True)
class AdapterUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    raw_provider_usage: Mapping[str, Any] | None = None
    cost_metadata: Mapping[str, Any] | None = None
```

Copy this frozen/slotted dataclass convention for `GatewayRequest`, `GatewayResponse`, and `GatewayStreamEvent`. Reuse existing `CanonicalTranscript`, `AdapterContentBlock`, `AdapterUsage`, and normalized adapter types rather than duplicating their semantics. `Gateway*` annotations must not reference `ingress.messages`, Pydantic wire models, FastAPI types, or SSE types.

**Canonical transcript to adapter request pattern** — `src/llm_gateway_advisor/transcript/conversion.py:172-198`:
```python
def transcript_to_adapter_request(
    transcript: CanonicalTranscript,
    *,
    client_model_alias: str,
    provider_model: str,
    system: str | Sequence[Mapping[str, Any]] | None,
    max_tokens: int | None,
    stream: bool,
    temperature: float | None,
    stop_sequences: Sequence[str] | None,
    forwarded_headers: Mapping[str, str] | None = None,
) -> AdapterMessageRequest:
    request_id = transcript.correlation_ids["request_id"].value
    return AdapterMessageRequest(
        request_id=request_id,
        client_model_alias=client_model_alias,
        provider_model=provider_model,
        messages=[_canonical_message_to_mapping(message) for message in transcript.messages],
        system=system,
        max_tokens=max_tokens,
        stream=stream,
        temperature=temperature,
        stop_sequences=stop_sequences,
        forwarded_headers=dict(forwarded_headers or {}),
    )
```

Gateway receives an already-built canonical transcript and calls this conversion only after route resolution. The translator, not gateway, converts `MessagesRequest` blocks into generic mappings/transcript inputs.

**Non-stream execution, validation, error, usage and ledger pattern** — `src/llm_gateway_advisor/services/messages.py:110-192`:
```python
try:
    route = settings.resolve_route(body.model)
except KeyError as exc:
    raise GatewayError(
        error_type=ROUTE_NOT_FOUND,
        message="Unknown model alias.",
        status_code=400,
        request_id=request_id,
    ) from exc

try:
    validate_advisor_history(canonical_transcript)
except TranscriptValidationError as exc:
    raise GatewayError(
        error_type=INVALID_TRANSCRIPT_ERROR,
        message=exc.reason,
        status_code=400,
        request_id=request_id,
    ) from exc

adapter = await _adapter_for_non_streaming(...)
try:
    adapter_response = await adapter.complete(adapter_request)
except AdapterError as exc:
    raise GatewayError.from_adapter_error(
        exc, request_id=request_id, provider_name=route.executor.provider
    ) from exc

aggregator = UsageAggregator()
aggregator.record(role="executor", provider=route.executor.provider,
                  model=route.executor.model, usage=adapter_response.usage)
if ledger is not None and session_id is not None:
    ledger.append_finalized(session_id, transcript_summary, _safe_mapping(aggregator.summary()), ...)
```

Move this lifecycle into gateway, replacing `body.*` with protocol-neutral `GatewayRequest` fields and returning a normalized `GatewayResponse` instead of wire `MessagesResponse`/`TextBlock`/`TokenUsage`.

**Streaming construction and orchestration pattern** — `src/llm_gateway_advisor/ingress/messages.py:320-362`:
```python
executor_request = AdapterMessageRequest(
    request_id=request_id,
    client_model_alias=body.model,
    provider_model=route.executor.model,
    messages=[_message_param_to_mapping(message) for message in body.messages],
    system=_system_to_provider_value(body.system),
    max_tokens=body.max_tokens,
    stream=True,
    temperature=body.temperature,
    stop_sequences=body.stop_sequences,
    forwarded_headers=forwarded_headers,
    metadata={"tools": [_advisor_tool_definition()]},
)

async for event in orchestrate_stream(
    executor_adapter.stream(executor_request), advisor_adapter, advisor_request_builder,
    stream_timeout_seconds=settings.ingress.stream_timeout_seconds,
    executor_provider=route.executor.provider, executor_model=route.executor.model,
    advisor_provider=route.advisor.provider, advisor_model=route.advisor.model,
    ledger=ledger, session_id=session_id, request_message_count=request_message_count,
    request_id=request_id,
):
    yield event
```

Lift route resolution, registry capability gates, tool descriptor, both adapter request builders, and `orchestrate_stream()` invocation into the gateway. Convert or wrap each normalized event as `GatewayStreamEvent` before yielding. Do not yield SSE strings from gateway.

---

### `src/llm_gateway_advisor/services/messages.py` (service retirement, request-response)

**Analog:** current `src/llm_gateway_advisor/services/messages.py`

**Boundary violation to eliminate** — `src/llm_gateway_advisor/services/messages.py:26-28,93-109`:
```python
if TYPE_CHECKING:
    from llm_gateway_advisor.ingress.messages import MessagesRequest, MessagesResponse, TextBlock, TokenUsage

async def handle_messages_create(
    request_id: str,
    body: "MessagesRequest",
    ...,
) -> "MessagesResponse":
    del runtime_context
    from llm_gateway_advisor.ingress.messages import MessagesResponse, TextBlock, TokenUsage
```

Retire this module after moving its behavior to `services/gateway.py`, or reduce it only temporarily during an incremental commit. The finished shared workflow must contain no import of `llm_gateway_advisor.ingress.messages`; planner should update callers and tests to gateway APIs rather than preserve this ingress-shaped compatibility boundary.

**Provider-contract validation to preserve** — `src/llm_gateway_advisor/services/messages.py:208-220`:
```python
content = [
    TextBlock(type="text", text=block.text or "")
    for block in adapter_response.content_blocks
    if block.type == "text"
]
if not content:
    raise GatewayError(
        error_type=PROVIDER_CONTRACT_ERROR,
        message="Provider response did not match the expected contract.",
        status_code=502,
        request_id=request_id,
        provider_name=route.executor.provider,
    )
```

Preserve the validation at gateway level, but return normalized content blocks; Anthropic-only text filtering and Pydantic construction moves into the ingress renderer.

---

### `src/llm_gateway_advisor/services/streaming.py` (service, streaming/event-driven)

**Analog:** current `src/llm_gateway_advisor/services/streaming.py`

**Imports and normalized iterator signature** — `src/llm_gateway_advisor/services/streaming.py:11-25,160-178`:
```python
from llm_gateway_advisor.adapters.base import (
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterStreamEvent,
    ProviderAdapter,
)
from llm_gateway_advisor.ledger.session import SessionLedger
from llm_gateway_advisor.usage.aggregation import UsageAggregator

async def orchestrate_stream(
    executor_stream: AsyncIterator[AdapterStreamEvent],
    advisor_adapter: ProviderAdapter,
    advisor_request_builder: Callable[[AdvisorToolBlock], AdapterMessageRequest],
    advisor_tool_name: str = "advisor",
    *,
    stream_timeout_seconds: float | None = None,
    usage_aggregator: UsageAggregator | None = None,
    ...
) -> AsyncIterator[AdapterStreamEvent]:
```

Keep this function ingress-independent and retain its normalized `AdapterStreamEvent` lifecycle. Gateway owns its public `GatewayStreamEvent` return boundary and may adapt events one-for-one outside this state machine.

**Ordering / advisor injection behavior to retain byte-for-byte semantically** — `src/llm_gateway_advisor/services/streaming.py:191-255`:
```python
original_event = await _next_stream_event(iterator, stream_timeout_seconds)
if original_event is None:
    break
if _is_internal_marker(original_event):
    continue
event = _remap_event(original_event, injected_block_count)
...
yield event
if event.event_type == "content_block_start" and event.block_type == "tool_use" ...:
    invocation = AdvisorToolBlock(...)
    state = AdvisorState.ADVISOR_ACCUMULATING
...
if invocation is not None and event.event_type == "content_block_stop" ...:
    response = await advisor_adapter.complete(advisor_request)
    for result_event in _tool_result_events(invocation, response, error):
        yield result_event
    injected_block_count += 1
```

Preserve marker filtering, partial JSON accumulation, hold/result/resume ordering, error-result injection, and block-index remapping. Do not move renderer behavior here and do not replace semantic events with raw payloads.

**Finalization pattern** — `src/llm_gateway_advisor/services/streaming.py:257-273`:
```python
if finalized:
    summary = aggregator.summary()
    transcript_summary = _final_transcript_summary(request_message_count, final_event)
    if finalized_transcript_callback is not None:
        finalized_transcript_callback(transcript_summary)
    if ledger is not None and session_id is not None:
        ledger.append_finalized(session_id, transcript_summary, _safe_mapping(summary), ...)
```

Gateway must remain the lifecycle owner. Either retain the existing protocol-neutral ledger parameters or supply a protocol-neutral callback; never pass `Request`, raw body, headers, or an ingress model into streaming.

---

### `src/llm_gateway_advisor/ingress/messages.py` (route / translator / renderer, request-response and streaming)

**Analog:** current `src/llm_gateway_advisor/ingress/messages.py`

**Ingress validation, authentication, identity and observability pattern** — `src/llm_gateway_advisor/ingress/messages.py:203-271`:
```python
request_id = request.headers.get("x-request-id") or str(uuid4())
request.state.request_id = request_id
...
_require_gateway_auth(settings, authorization, request_id)
unsupported_fields = ("tools", "tool_choice", "thinking", "service_tier", "output_config")
if any(field in raw_body for field in unsupported_fields):
    raise GatewayError(...)
try:
    validation_body = dict(raw_body)
    validation_body.pop("metadata", None)
    validation_body.pop("user_id", None)
    validation_body.pop("user", None)
    body = MessagesRequest.model_validate(validation_body)
except ValidationError as exc:
    raise GatewayError(...) from exc
ledger_context = _ledger_context(raw_body, request)
log_event(logger, "request.start", request_id=request_id, route_alias=body.model)
```

Retain this at the Anthropic boundary. Translate validated `MessagesRequest` into `GatewayRequest`, including the safe `ledger_context.gateway_session_id` and allowlisted forwarded headers. Do not move raw `Authorization`, `Request`, raw body, wire metadata labels, or Pydantic model instances into gateway.

**Safe header allowlist pattern** — `src/llm_gateway_advisor/ingress/messages.py:182-189`:
```python
def forwarded_headers_from_allowlist(headers: Headers, allowlist: list[str]) -> dict[str, str]:
    return {
        name: headers[name]
        for name in {header.lower() for header in allowlist}
        if name in headers
    }
```

Keep header extraction in ingress and pass only this allowlisted map to `GatewayRequest`.

**Non-stream wire renderer pattern** — `src/llm_gateway_advisor/ingress/messages.py:100-112` together with `services/messages.py:222-231`:
```python
class MessagesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    type: Literal["message"] = "message"
    role: Literal["assistant"] = "assistant"
    model: str = Field(min_length=1)
    content: list[TextBlock] = Field(min_length=1)
    stop_reason: str | None = None
    stop_sequence: str | None = None
    usage: TokenUsage
```

Add a renderer that converts `GatewayResponse` to this exact wire model, preserving model alias, only supported text blocks, default-zero client token fields, and the existing provider-contract error if no renderable text exists.

**SSE rendering pattern** — `src/llm_gateway_advisor/ingress/messages.py:133-166,363-365`:
```python
def _render_sse(event: ServerSentEvent) -> str:
    ...
    lines.append(f"data: {json.dumps(data, separators=(',', ':'), default=str)}")
    return "\n".join(lines) + "\n\n"

def _stream_event_payload(event: AdapterStreamEvent) -> dict[str, Any]:
    payload: dict[str, Any] = {"type": event.event_type}
    if event.message_id is not None:
        payload["message_id"] = event.message_id
    if event.block_index is not None:
        payload["index"] = event.block_index
    ...

return EventSourceResponse(sse_event_generator())
```

Keep this renderer protocol-local, changing only the input type to `GatewayStreamEvent` (and field name as appropriate). Preserve insertion order, optional-key rules, event name, compact JSON separators, and `EventSourceResponse` behavior exactly. The ingress iterates gateway events and must not create adapter requests, resolve routes, gate adapters, or call `orchestrate_stream` after extraction.

---

### `tests/test_gateway_seam.py` (architecture/service contract test, request-response and streaming)

**Analogs:** `tests/test_adapter_boundary.py`, `tests/test_advisor_orchestration.py`

**Contract field and dependency-boundary test style** — `tests/test_adapter_boundary.py:17-28,49-56`:
```python
def test_adapter_message_request_preserves_alias_and_provider_model_boundary():
    hints = get_type_hints(AdapterMessageRequest)
    for field in ["request_id", "client_model_alias", "provider_model", "messages", "max_tokens", "stream"]:
        assert field in hints

def test_adapter_boundary_has_no_concrete_provider_imports():
    text = Path("src/llm_gateway_advisor/adapters/base.py").read_text()
    imports = [line for line in text.splitlines() if line.startswith("import ") or line.startswith("from ")]
    assert not any(any(pkg in line.lower() for pkg in ["anthropic", "openai", "litellm"]) for line in imports)
```

Mirror this for `GatewayRequest`, `GatewayResponse`, and `GatewayStreamEvent`: assert required semantic fields, frozen/slotted dataclass behavior, and prohibit `llm_gateway_advisor.ingress.messages` imports from core directories (`services`, `transcript`, `orchestration`, `usage`, `ledger`). Permit `ingress -> services`.

**Async semantic-stream test style** — `tests/test_advisor_orchestration.py:48-64,107-115`:
```python
async def _executor_stream(events: list[AdapterStreamEvent]) -> AsyncIterator[AdapterStreamEvent]:
    for event in events:
        yield event

async def _collect(...) -> list[AdapterStreamEvent]:
    return [event async for event in orchestrate_stream(...)]

@pytest.mark.asyncio
async def test_orchestrate_stream_text_passthrough_forwards_all_events() -> None:
    ...
    assert output == events
```

Use fixture-backed fake adapters or local async iterators to test gateway non-stream output normalization and gateway stream event sequence before the Anthropic renderer. Cover text pass-through plus advisor injection/marker suppression without asserting Anthropic `type` payloads at this level.

---

### `tests/test_messages_contract.py` (integration test, request-response)

**Analog:** current `tests/test_messages_contract.py`

**Fixture-driven HTTP regression style** — `tests/test_messages_contract.py:13-34`:
```python
def test_post_messages_non_streaming_success_matches_fixture(client: TestClient, success_fixture: dict) -> None:
    response = client.post(success_fixture["input"]["path"], json=success_fixture["input"]["body"])
    assert response.status_code == success_fixture["expected_output"]["status"]
    body = response.json()
    assert body["type"] == "message"
    assert body["role"] == "assistant"
    assert body["content"] == success_fixture["expected_output"]["body"]["content"]
```

Keep the existing endpoint regression test unmodified where possible. Update direct service tests to instantiate a protocol-neutral `GatewayRequest` and call gateway; add only renderer-equivalence assertions necessary to prove `GatewayResponse` becomes the same Anthropic response shape. Do not rewrite fixture content.

---

### `tests/test_phase0_fixture_baseline.py` (regression test, file-I/O/batch)

**Analog:** current `tests/test_phase0_fixture_baseline.py`

**Immutable baseline locator change** — `tests/test_phase0_fixture_baseline.py:51-62`:
```python
REPO_ROOT = Path(__file__).resolve().parents[1]
YAML_DIR = REPO_ROOT / ".planning" / "phases" / "phase-0" / "fixtures"
JSON_FIXTURES = REPO_ROOT / "tests" / "fixtures"

FIXTURE_MAP: dict[str, tuple[str, str]] = {
    "non-stream-basic.yaml": ("messages", "success.basic.json"),
    ...
}
```

Change only `YAML_DIR` to `REPO_ROOT / ".planning" / "milestones" / "v1.0-phases" / "phase-0" / "fixtures"`. Do not alter fixture mapping, sanitizer, YAML/JSON comparison logic, or any YAML/JSON fixture content.

**Semantic comparison pattern to preserve** — `tests/test_phase0_fixture_baseline.py:180-197,261-272`:
```python
assert [event["event"] for event in json_stream] == [event["event"] for event in yaml_stream]
assert len(json_stream) == len(yaml_stream)
for index, (yaml_event, json_event) in enumerate(zip(yaml_stream, json_stream)):
    assert json_event["data"] == yaml_event["data"]
```

The archived fixture baseline remains an immutable exit gate for all extracted behavior.

## Shared Patterns

### Error classification is shared; wire error response is ingress-local
**Sources:** `src/llm_gateway_advisor/ingress/errors.py:56-120`; `src/llm_gateway_advisor/services/messages.py:164-171`
**Apply to:** `services/gateway.py`, `services/streaming.py`, `ingress/messages.py`

```python
except AdapterError as exc:
    raise GatewayError.from_adapter_error(
        exc,
        request_id=request_id,
        provider_name=route.executor.provider,
    ) from exc
```

`GatewayError` is a sanitized transport-neutral classification used by shared workflow. Only ingress’s registered FastAPI handlers serialize it as Anthropic `ErrorResponse` (`ingress/errors.py:133-171`). Preserve exception chaining and request/provider context.

### Registry capability gates stay in shared gateway
**Sources:** `src/llm_gateway_advisor/adapters/registry.py:56-68`; `src/llm_gateway_advisor/services/messages.py:67-90`; `src/llm_gateway_advisor/ingress/messages.py:306-318`
**Apply to:** both gateway complete and stream paths

```python
adapter = await registry.require_capability(
    provider_name, settings, "supports_non_streaming_messages"
)
capabilities = await _adapter_capabilities(adapter)
if capabilities.supports_usage_metadata is not True or capabilities.supports_error_normalization is not True:
    raise AdapterRegistryError("Required adapter capability is not supported.", status_code=400)
```

Map `AdapterRegistryError` to the same `GatewayError` type/status/provider behavior in one gateway helper. Streaming additionally checks executor streaming support, advisor non-stream support, and advisor tool-use support.

### Canonical data contracts are frozen/slotted
**Sources:** `src/llm_gateway_advisor/adapters/base.py:9-85`; `src/llm_gateway_advisor/transcript/models.py:9-58`
**Apply to:** all new `Gateway*` types

```python
@dataclass(frozen=True, slots=True)
class CanonicalTranscript:
    messages: Sequence[CanonicalMessage]
    usage: CanonicalUsage = field(default_factory=CanonicalUsage)
    provider_metadata: Mapping[str, Any] = field(default_factory=dict)
    correlation_ids: Mapping[str, CorrelationId] = field(default_factory=dict)
```

Use `Mapping`/`Sequence`, immutable dataclasses, and default factories. Reuse `CanonicalTranscript` directly in gateway input.

### Structured lifecycle logging
**Sources:** `src/llm_gateway_advisor/services/messages.py:156-206`; `src/llm_gateway_advisor/ingress/messages.py:240-270`
**Apply to:** ingress request boundary and gateway provider lifecycle

Ingress logs `request.start`, `request.end`, and caught `error`; gateway logs `provider.call.start` and `provider.call.end`. Move provider-call logging with execution ownership, while retaining ingress request-boundary logging and request ID propagation.

### No raw request/header persistence
**Sources:** `src/llm_gateway_advisor/ingress/messages.py:182-200`; `src/llm_gateway_advisor/services/messages.py:182-192`
**Apply to:** translator and gateway ledger calls

Ingress derives session identity from body metadata and passes only a resolved `session_id`. It passes only allowlisted forwarded headers to gateway/adapter. Gateway ledger calls retain safe transcript/usage summaries and provider role metadata; no raw headers or raw payload enter durable state.

## No Analog Found

None. The phase is an extraction/refactor: all new behavior has direct, mature analogs in the existing adapter contracts, non-streaming service, ingress stream setup, and orchestration tests.

## Metadata

**Analog search scope:** `src/llm_gateway_advisor/{adapters,ingress,services,transcript,ledger,usage}/`; `tests/`

**Files scanned:** 14

**Pattern extraction date:** 2026-07-23
