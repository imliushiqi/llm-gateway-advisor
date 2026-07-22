# Phase 2: Streaming + Advisor Orchestration MVP - Pattern Map

**Mapped:** 2026-06-02
**Files analyzed:** 10
**Analogs found:** 9 / 10

## File Classification

| New/Modified File                                           | Role         | Data Flow        | Closest Analog                                     | Match Quality |
| ----------------------------------------------------------- | ------------ | ---------------- | -------------------------------------------------- | ------------- |
| `src/llm_gateway_advisor/services/streaming.py`             | service      | streaming        | `src/llm_gateway_advisor/services/messages.py`     | exact         |
| `src/llm_gateway_advisor/ingress/messages.py` (modify)      | controller   | request-response | `src/llm_gateway_advisor/ingress/messages.py`      | self          |
| `src/llm_gateway_advisor/adapters/fake.py` (modify)         | adapter      | streaming        | `src/llm_gateway_advisor/adapters/fake.py`         | self          |
| `src/llm_gateway_advisor/config/settings.py` (modify)       | config       | config           | `src/llm_gateway_advisor/config/settings.py`       | self          |
| `src/llm_gateway_advisor/observability/logging.py` (modify) | utility      | logging          | `src/llm_gateway_advisor/observability/logging.py` | self          |
| `src/llm_gateway_advisor/adapters/base.py` (modify)         | model        | streaming        | `src/llm_gateway_advisor/adapters/base.py`         | self          |
| `tests/test_streaming_contract.py`                          | test         | streaming        | `tests/test_messages_contract.py`                  | exact         |
| `tests/test_advisor_orchestration.py`                       | test         | streaming        | `tests/test_messages_contract.py`                  | role-match    |
| `tests/test_streaming_service.py`                           | test         | streaming        | `tests/test_fake_provider.py`                      | role-match    |
| `tests/fixtures/streaming/`                                 | test fixture | file-I/O         | `tests/fixtures/messages/success.basic.json`       | role-match    |

## Pattern Assignments

### `src/llm_gateway_advisor/services/streaming.py` (service, streaming)

**Analog:** `src/llm_gateway_advisor/services/messages.py`

This is the primary new file for Phase 2. It contains the advisor orchestration state machine as an async generator wrapper around the executor adapter stream.

**Imports pattern** (from `services/messages.py` lines 1-19):

```python
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest, ProviderAdapter
from llm_gateway_advisor.config.settings import Settings
from llm_gateway_advisor.ingress.errors import (
    GatewayError,
    PROVIDER_CONTRACT_ERROR,
    PROVIDER_UNAVAILABLE,
    ROUTE_NOT_FOUND,
)
from llm_gateway_advisor.observability.logging import get_logger, log_event
```

**Route resolution pattern** (from `services/messages.py` lines 47-65) -- reuse for executor/advisor adapter lookup:

```python
try:
    route = settings.routes[body.model]
except KeyError as exc:
    raise GatewayError(
        error_type=ROUTE_NOT_FOUND,
        message="Unknown model alias.",
        status_code=400,
        request_id=request_id,
    ) from exc

try:
    adapter = adapters[route.executor.provider]
except KeyError as exc:
    raise GatewayError(
        error_type=PROVIDER_UNAVAILABLE,
        message="Configured provider is unavailable.",
        status_code=503,
        request_id=request_id,
        provider_name=route.executor.provider,
    ) from exc
```

**Adapter request construction pattern** (from `services/messages.py` lines 67-77) -- reuse for building executor and advisor requests:

```python
adapter_request = AdapterMessageRequest(
    request_id=request_id,
    client_model_alias=body.model,
    provider_model=route.executor.model,
    messages=[_message_param_to_mapping(message) for message in body.messages],
    system=_system_to_provider_value(body.system),
    max_tokens=body.max_tokens,
    stream=False,
    temperature=body.temperature,
    stop_sequences=body.stop_sequences,
)
```

**Provider call + error wrapping pattern** (from `services/messages.py` lines 87-94):

```python
try:
    adapter_response = await adapter.complete(adapter_request)
except AdapterError as exc:
    raise GatewayError.from_adapter_error(
        exc,
        request_id=request_id,
        provider_name=route.executor.provider,
    ) from exc
```

**Observability pattern** (from `services/messages.py` lines 79-86, 97-108) -- reuse for streaming/advisor event logging:

```python
logger = get_logger()
log_event(
    logger,
    "provider.call.start",
    request_id=request_id,
    route_alias=body.model,
    provider=route.executor.provider,
)
```

---

### `src/llm_gateway_advisor/ingress/messages.py` (modify, controller, request-response)

**Analog:** self (existing file, being modified to add `stream=true` branch)

**Current stream rejection** (lines 58-64) -- replace with conditional branch:

```python
@field_validator("stream")
@classmethod
def reject_streaming(cls, value: bool) -> bool:
    if value:
        raise ValueError("stream=true is not supported in Phase 1.")
    return value
```

**Current stream guard in route handler** (lines 110-117) -- replace with SSE branch:

```python
if raw_body.get("stream") is True:
    raise GatewayError(
        error_type=UNSUPPORTED_FEATURE,
        message="stream=true is not supported in Phase 1.",
        status_code=400,
        request_id=request_id,
    )
```

**Route handler pattern** (lines 95-143) -- keep existing structure, add `EventSourceResponse` branch:

```python
@router.post("/v1/messages", response_model=MessagesResponse)
async def create_message(
    raw_body: dict[str, Any],
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> MessagesResponse:
```

The key change: when `stream=true`, return `EventSourceResponse` instead of `MessagesResponse`. This requires changing the return type annotation to a union type. The existing auth, validation, and error patterns remain identical.

**Auth pattern** (lines 82-92) -- unchanged, reuse as-is:

```python
def _require_gateway_auth(settings: Any, authorization: str | None, request_id: str) -> None:
    if settings.gateway_token is None:
        return
    expected = f"Bearer {settings.gateway_token}"
    if authorization != expected:
        raise GatewayError(
            error_type=AUTHENTICATION_ERROR,
            message="Authentication failed.",
            status_code=401,
            request_id=request_id,
        )
```

---

### `src/llm_gateway_advisor/adapters/fake.py` (modify, adapter, streaming)

**Analog:** self (existing file, extending `stream()` method)

**Current stream stub** (lines 61-63) -- replace with fixture replay:

```python
def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
    del request
    raise NotImplementedError("fake provider streaming is not implemented in Phase 1")
```

**Fixture loading pattern** (lines 103-111) -- reuse for streaming fixtures:

```python
def _load_fixture(self) -> Mapping[str, Any]:
    matches: list[Path] = []
    for path in sorted(self.fixture_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("fixture_id") == self.fixture_id:
            matches.append(path)
    if len(matches) != 1:
        raise self.normalize_error(ValueError(f"fixture_id not found or ambiguous: {self.fixture_id}"))
    return json.loads(matches[0].read_text(encoding="utf-8"))
```

**Capabilities pattern** (lines 36-44) -- update `supports_streaming_messages` to `True`:

```python
async def capabilities(self) -> AdapterCapabilities:
    return AdapterCapabilities(
        supports_non_streaming_messages=True,
        supports_streaming_messages=False,
        supports_tool_use_blocks=False,
        supports_usage_metadata=True,
        supports_error_normalization=True,
        provider_family="fake",
    )
```

---

### `src/llm_gateway_advisor/adapters/base.py` (modify, model, streaming)

**Analog:** self (existing file, may need minor extensions to `AdapterStreamEvent`)

**Existing streaming seam** (lines 73-85) -- already defined, may need additional fields:

```python
@dataclass(frozen=True, slots=True)
class AdapterStreamEvent:
    """Normalized streaming seam for later Phase 2 orchestration."""

    event_type: str
    message_id: str | None = None
    block_index: int | None = None
    block_type: str | None = None
    delta: Mapping[str, Any] | None = None
    tool_use_id: str | None = None
    stop_reason: str | None = None
    usage: AdapterUsage | None = None
    raw_event_ref: str | None = None
```

**ProviderAdapter protocol** (lines 109-126) -- `stream()` already declared:

```python
@runtime_checkable
class ProviderAdapter(Protocol):
    async def capabilities(self) -> AdapterCapabilities:
        ...

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        ...

    def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
        ...

    def extract_usage(self, raw: object) -> AdapterUsage:
        ...

    def normalize_error(self, error: Exception | object) -> AdapterError:
        ...
```

---

### `src/llm_gateway_advisor/config/settings.py` (modify, config, config)

**Analog:** self (existing file, may need advisor tool config additions)

**Route config pattern** (lines 32-38) -- already has executor/advisor split:

```python
class RouteConfig(BaseModel):
    """Executor/advisor provider-model pair for a client-visible alias."""

    executor: ProviderEndpoint
    advisor: ProviderEndpoint
```

Phase 2 may extend `RouteConfig` or add a new model for advisor tool configuration (tool name, whether native or fallback mode). The existing `ProviderEndpoint` and `RouteConfig` patterns should be followed exactly.

---

### `src/llm_gateway_advisor/observability/logging.py` (modify, utility, logging)

**Analog:** self (existing file, adding advisor event constants)

**Event constant pattern** (lines 10-14):

```python
EVENT_REQUEST_START = "request.start"
EVENT_REQUEST_END = "request.end"
EVENT_PROVIDER_CALL_START = "provider.call.start"
EVENT_PROVIDER_CALL_END = "provider.call.end"
EVENT_ERROR = "error"
```

Add new constants for advisor orchestration events following the same naming pattern:

- `EVENT_ADVISOR_HOLD = "advisor.hold"`
- `EVENT_ADVISOR_RESULT = "advisor.result"`
- `EVENT_ADVISOR_RESUME = "advisor.resume"`

**log_event pattern** (lines 74-79) -- reuse as-is for all advisor events:

```python
def log_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    """Emit one JSON-serializable structured event with redacted fields."""
    safe_fields = {key: redact_value(value) for key, value in fields.items()}
    safe_fields["event"] = event
    logger.info(json.dumps(safe_fields, sort_keys=True, default=str))
```

---

### `tests/test_streaming_contract.py` (test, streaming)

**Analog:** `tests/test_messages_contract.py`

**Test structure pattern** (lines 1-28):

```python
from __future__ import annotations

from fastapi.testclient import TestClient


def test_post_messages_non_streaming_success_matches_fixture(
    client: TestClient,
    success_fixture: dict,
) -> None:
    response = client.post(success_fixture["input"]["path"], json=success_fixture["input"]["body"])

    assert response.status_code == success_fixture["expected_output"]["status"]
    body = response.json()
    assert body["id"]
    assert body["type"] == "message"
```

For streaming tests, use `TestClient.stream()` or similar async SSE consumption. Follow the same fixture-driven assertion pattern: load fixture, make request, assert event order and content against expected_stream entries.

---

### `tests/test_advisor_orchestration.py` (test, streaming)

**Analog:** `tests/test_messages_contract.py` for structure, `tests/test_fake_provider.py` for adapter testing pattern

**Async test pattern** (from `tests/test_fake_provider.py` lines 9-44):

```python
@pytest.mark.asyncio
async def test_fake_provider_adapter_implements_provider_adapter_complete_path(
    message_fixture_dir,
) -> None:
    adapter = FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")

    assert isinstance(adapter, ProviderAdapter)
    response = await adapter.complete(
        AdapterMessageRequest(
            request_id="req_fixture",
            client_model_alias="glm51-with-gpt55-advisor",
            provider_model="fake-executor-model",
            messages=[...],
            max_tokens=128,
            stream=False,
        )
    )
```

---

### `tests/test_streaming_service.py` (test, streaming)

**Analog:** `tests/test_fake_provider.py`

Unit tests for the advisor state machine. Follow the `@pytest.mark.asyncio` async test pattern. Test the state machine in isolation by passing a fake executor stream (list of `AdapterStreamEvent` objects) and asserting yielded output events.

---

### `tests/fixtures/streaming/` (test fixture, file-I/O)

**Analog:** `tests/fixtures/messages/success.basic.json`

**JSON fixture format** (existing convention):

```json
{
  "fixture_id": "non_stream_text_minimal",
  "scenario": "Minimal non-streaming ...",
  "stream": false,
  "covered_requirements": ["R1", "R2"],
  "input": {
    "method": "POST",
    "path": "/v1/messages",
    "body": { ... }
  },
  "provider_behavior": {
    "adapter": "fake",
    "response": { ... }
  },
  "expected_output": {
    "status": 200,
    "body": { ... }
  }
}
```

For streaming fixtures, extend with `expected_stream` array following Phase 0 YAML fixture structure (from `.planning/phases/phase-0/fixtures/stream-text-minimal.yaml`):

```json
{
  "fixture_id": "stream_text_minimal",
  "stream": true,
  "input": { "method": "POST", "path": "/v1/messages", "body": { ... } },
  "provider_behavior": {
    "adapter": "fake",
    "stream_events": [
      { "seq": 1, "event": "message_start", "data": { ... } },
      { "seq": 2, "event": "content_block_start", "data": { ... } }
    ]
  },
  "expected_stream": [ ... ],
  "ordering_assertions": [ ... ]
}
```

Note: Phase 0 fixtures use YAML but existing test fixtures use JSON. Phase 2 streaming fixtures should use JSON to match the existing convention (and `FakeProviderAdapter._load_fixture` only searches `*.json`).

---

## Shared Patterns

### Authentication

**Source:** `src/llm_gateway_advisor/ingress/messages.py` lines 82-92
**Apply to:** Streaming `POST /v1/messages` route (same route, same auth)

```python
def _require_gateway_auth(settings: Any, authorization: str | None, request_id: str) -> None:
    if settings.gateway_token is None:
        return
    expected = f"Bearer {settings.gateway_token}"
    if authorization != expected:
        raise GatewayError(
            error_type=AUTHENTICATION_ERROR,
            message="Authentication failed.",
            status_code=401,
            request_id=request_id,
        )
```

### Error Handling

**Source:** `src/llm_gateway_advisor/ingress/errors.py` lines 48-97
**Apply to:** All service and controller files (streaming and non-streaming)

```python
class GatewayError(Exception):
    """Client-safe gateway exception."""

    def __init__(
        self,
        error_type: str,
        message: str,
        status_code: int = 400,
        request_id: str | None = None,
        provider_name: str | None = None,
        ...
    ) -> None:

    @classmethod
    def from_adapter_error(cls, error: AdapterError, *, request_id=None, provider_name=None) -> "GatewayError":
        ...
```

### Route Resolution + Adapter Lookup

**Source:** `src/llm_gateway_advisor/services/messages.py` lines 47-65
**Apply to:** Streaming service (resolve executor and advisor adapters from route config)

```python
route = settings.routes[body.model]
executor_adapter = adapters[route.executor.provider]
advisor_adapter = adapters[route.advisor.provider]
```

### Observability (Structured Logging)

**Source:** `src/llm_gateway_advisor/observability/logging.py` lines 74-79
**Apply to:** All advisor orchestration events (hold, subcall, inject, resume)

```python
log_event(logger, "advisor.hold", request_id=request_id, tool_use_id=block.tool_use_id)
log_event(logger, "advisor.result", request_id=request_id, tool_use_id=block.tool_use_id)
```

### Validation (Pydantic + GatewayError)

**Source:** `src/llm_gateway_advisor/ingress/messages.py` lines 125-133
**Apply to:** Streaming request validation (same pattern, but allow `stream=true`)

```python
try:
    body = MessagesRequest.model_validate(raw_body)
except ValidationError as exc:
    raise GatewayError(
        error_type="invalid_request_error",
        message="Request did not match the expected schema.",
        status_code=400,
        request_id=request_id,
    ) from exc
```

### Test Fixture Loading (conftest.py)

**Source:** `tests/conftest.py` lines 14-79
**Apply to:** New streaming fixture fixtures and streaming test clients

```python
FIXTURE_DIR = Path(__file__).parent / "fixtures" / "messages"

@pytest.fixture
def fake_adapter(message_fixture_dir: Path) -> FakeProviderAdapter:
    return FakeProviderAdapter(fixture_dir=message_fixture_dir, fixture_id="non_stream_text_minimal")

@pytest.fixture
def client(settings: Settings, fake_adapter: FakeProviderAdapter) -> TestClient:
    app = create_app(settings=settings, adapters={"fake": fake_adapter})
    return TestClient(app)
```

### Dependency Injection (app.state)

**Source:** `src/llm_gateway_advisor/app.py` lines 15-26
**Apply to:** Route handler accesses `request.app.state.settings` and `request.app.state.adapters` -- unchanged for streaming

```python
settings = request.app.state.settings
adapters = request.app.state.adapters
```

## No Analog Found

Files with no close match in the codebase (planner should use RESEARCH.md patterns instead):

| File                                            | Role    | Data Flow                         | Reason                                                                          |
| ----------------------------------------------- | ------- | --------------------------------- | ------------------------------------------------------------------------------- |
| `src/llm_gateway_advisor/services/streaming.py` | service | streaming (advisor state machine) | No async generator state machine exists yet; use RESEARCH.md Pattern 2 skeleton |

Note: The file has an exact role-match analog in `services/messages.py` (same layer, same routing/adapter pattern), but the core state machine logic is new. Planner should copy the service-layer scaffolding (imports, route resolution, adapter lookup, error wrapping, logging) from `services/messages.py` and implement the async generator state machine per RESEARCH.md Pattern 2.

## Metadata

**Analog search scope:** `src/llm_gateway_advisor/`, `tests/`
**Files scanned:** 18
**Pattern extraction date:** 2026-06-02
