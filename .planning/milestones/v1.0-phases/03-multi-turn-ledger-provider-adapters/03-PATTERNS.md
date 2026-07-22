# Phase 3: multi-turn-ledger-provider-adapters - Pattern Map

**Mapped:** 2026-06-02
**Files analyzed:** 18
**Analogs found:** 18 / 18

## File Classification

| New/Modified File                                       | Role       | Data Flow                    | Closest Analog                                  | Match Quality      |
| ------------------------------------------------------- | ---------- | ---------------------------- | ----------------------------------------------- | ------------------ |
| `src/llm_gateway_advisor/transcript/models.py`          | model      | transform                    | `src/llm_gateway_advisor/adapters/base.py`      | role-match         |
| `src/llm_gateway_advisor/transcript/validation.py`      | utility    | transform                    | `src/llm_gateway_advisor/services/streaming.py` | data-flow-match    |
| `src/llm_gateway_advisor/transcript/conversion.py`      | utility    | transform                    | `src/llm_gateway_advisor/services/messages.py`  | data-flow-match    |
| `src/llm_gateway_advisor/ledger/session.py`             | service    | CRUD                         | `src/llm_gateway_advisor/app.py`                | integration-match  |
| `src/llm_gateway_advisor/usage/aggregation.py`          | service    | transform                    | `src/llm_gateway_advisor/adapters/base.py`      | data-flow-match    |
| `src/llm_gateway_advisor/adapters/registry.py`          | service    | request-response             | `src/llm_gateway_advisor/config/settings.py`    | role-match         |
| `src/llm_gateway_advisor/adapters/anthropic.py`         | service    | streaming                    | `src/llm_gateway_advisor/adapters/fake.py`      | role-match         |
| `src/llm_gateway_advisor/adapters/openai_compatible.py` | service    | streaming                    | `src/llm_gateway_advisor/adapters/fake.py`      | role-match         |
| `src/llm_gateway_advisor/config/settings.py`            | config     | request-response             | `src/llm_gateway_advisor/config/settings.py`    | exact-modification |
| `src/llm_gateway_advisor/app.py`                        | provider   | request-response             | `src/llm_gateway_advisor/app.py`                | exact-modification |
| `src/llm_gateway_advisor/ingress/messages.py`           | controller | request-response + streaming | `src/llm_gateway_advisor/ingress/messages.py`   | exact-modification |
| `src/llm_gateway_advisor/services/messages.py`          | service    | request-response             | `src/llm_gateway_advisor/services/messages.py`  | exact-modification |
| `src/llm_gateway_advisor/services/streaming.py`         | service    | streaming + event-driven     | `src/llm_gateway_advisor/services/streaming.py` | exact-modification |
| `tests/test_transcript_model.py`                        | test       | transform                    | `tests/test_adapter_boundary.py`                | role-match         |
| `tests/test_transcript_validation.py`                   | test       | transform                    | `tests/test_advisor_orchestration.py`           | role-match         |
| `tests/test_session_ledger.py`                          | test       | CRUD                         | `tests/test_config_settings.py`                 | role-match         |
| `tests/test_usage_aggregation.py`                       | test       | transform                    | `tests/test_advisor_orchestration.py`           | role-match         |
| `tests/test_adapter_registry.py`                        | test       | request-response             | `tests/test_config_settings.py`                 | role-match         |

## Pattern Assignments

### `src/llm_gateway_advisor/transcript/models.py` (model, transform)

**Analog:** `src/llm_gateway_advisor/adapters/base.py`

**Imports pattern** (lines 2-6):

```python
from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable
```

**Core model pattern** (lines 9-18):

```python
@dataclass(frozen=True, slots=True)
class AdapterUsage:
    """Normalized token and cost metadata from provider responses."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    raw_provider_usage: Mapping[str, Any] | None = None
    cost_metadata: Mapping[str, Any] | None = None
```

**Content block preservation pattern** (lines 20-28):

```python
@dataclass(frozen=True, slots=True)
class AdapterContentBlock:
    """Ordered provider-agnostic content block."""

    type: str
    text: str | None = None
    id: str | None = None
    tool_use_id: str | None = None
    data: Mapping[str, Any] = field(default_factory=dict)
```

**Apply:** canonical transcript models should use frozen slotted dataclasses unless ingress/client schemas require Pydantic. Preserve `id`, `tool_use_id`, block `type`, ordered `data`, `stop_reason`, and usage fields as first-class attributes rather than reconstructing them in services.

---

### `src/llm_gateway_advisor/transcript/validation.py` (utility, transform)

**Analog:** `src/llm_gateway_advisor/services/streaming.py`

**Imports pattern** (lines 2-9):

```python
from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any
```

**State-machine pattern** (lines 26-34):

```python
class AdvisorState(Enum):
    """Advisor stream orchestration states."""

    STREAMING = auto()
    ADVISOR_ACCUMULATING = auto()
    ADVISOR_HOLD = auto()
    ADVISOR_INJECTING = auto()
    COMPLETED = auto()
    ERROR = auto()
```

**Tool correlation pattern** (lines 37-51):

```python
@dataclass(slots=True)
class AdvisorToolBlock:
    """Accumulated advisor tool invocation."""

    tool_use_id: str
    tool_name: str
    block_index: int
    partial_json: str = ""

    @property
    def complete_input(self) -> Any:
        """Return the complete JSON input for the advisor invocation."""

        return json.loads(self.partial_json)
```

**Validation signal pattern** (lines 169-184):

```python
if (
    event.event_type == "content_block_start"
    and event.block_type == "tool_use"
    and event.delta is not None
    and (
        event.delta.get("name") == advisor_tool_name
        or event.delta.get("tool_name") == advisor_tool_name
    )
    and event.tool_use_id is not None
    and event.block_index is not None
):
    invocation = AdvisorToolBlock(
        tool_use_id=event.tool_use_id,
        tool_name=advisor_tool_name,
        block_index=event.block_index,
    )
    state = AdvisorState.ADVISOR_ACCUMULATING
```

**Apply:** transcript validator should be deterministic and stateful: index assistant `tool_use` IDs, reject duplicate IDs, consume matching user `tool_result` IDs once, and return/raise a gateway-safe validation error before any provider call. For Phase 3 invalid multi-turn history, do not copy the current streaming fallback behavior of silently continuing after malformed advisor input; map to `GatewayError` instead.

---

### `src/llm_gateway_advisor/transcript/conversion.py` (utility, transform)

**Analog:** `src/llm_gateway_advisor/services/messages.py`

**Imports pattern** (lines 2-15):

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

**Request mapping pattern** (lines 21-32):

```python
def _message_param_to_mapping(message: object) -> dict[str, object]:
    if hasattr(message, "model_dump"):
        return message.model_dump(exclude_none=True)
    if isinstance(message, Mapping):
        return dict(message)
    return {}


def _system_to_provider_value(system: object) -> object:
    if isinstance(system, list):
        return [item.model_dump(exclude_none=True) if hasattr(item, "model_dump") else item for item in system]
    return system
```

**Adapter request construction pattern** (lines 66-76):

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

**Apply:** conversion should centralize body/schema-to-canonical and canonical-to-`AdapterMessageRequest` logic. Preserve route alias vs provider model separation exactly as above.

---

### `src/llm_gateway_advisor/ledger/session.py` (service, CRUD)

**Analog:** `src/llm_gateway_advisor/app.py`

**Imports pattern** (lines 2-11):

```python
from __future__ import annotations

from collections.abc import Mapping

from fastapi import FastAPI

from llm_gateway_advisor.adapters.base import ProviderAdapter
from llm_gateway_advisor.config.settings import Settings, load_settings
from llm_gateway_advisor.ingress.errors import register_error_handlers
from llm_gateway_advisor.ingress.messages import router
```

**App-state dependency injection pattern** (lines 14-25):

```python
def create_app(
    settings: Settings | None = None,
    adapters: Mapping[str, ProviderAdapter] | None = None,
) -> FastAPI:
    """Create the gateway ASGI app with injected settings and adapters."""

    app = FastAPI(title="Anthropic Messages-compatible Gateway")
    app.state.settings = settings or load_settings()
    app.state.adapters = dict(adapters or {})
    register_error_handlers(app)
    app.include_router(router)
    return app
```

**Apply:** instantiate a process-local ledger in `create_app` and attach it to `app.state` alongside `settings` and `adapters`. Keep constructor injection testable; do not introduce durable storage or module-level global state.

---

### `src/llm_gateway_advisor/usage/aggregation.py` (service, transform)

**Analog:** `src/llm_gateway_advisor/adapters/base.py` and `src/llm_gateway_advisor/services/messages.py`

**Usage data source pattern** (`adapters/base.py` lines 9-18):

```python
@dataclass(frozen=True, slots=True)
class AdapterUsage:
    """Normalized token and cost metadata from provider responses."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    raw_provider_usage: Mapping[str, Any] | None = None
    cost_metadata: Mapping[str, Any] | None = None
```

**Current response usage mapping** (`services/messages.py` lines 95-107):

```python
usage = TokenUsage(
    input_tokens=adapter_response.usage.input_tokens or 0,
    output_tokens=adapter_response.usage.output_tokens or 0,
)
log_event(
    logger,
    "provider.call.end",
    request_id=request_id,
    route_alias=body.model,
    provider=route.executor.provider,
    input_tokens=usage.input_tokens,
    output_tokens=usage.output_tokens,
)
```

**Streaming usage extraction point** (`ingress/messages.py` lines 134-140):

```python
if event.usage is not None:
    payload["usage"] = {
        "input_tokens": event.usage.input_tokens,
        "output_tokens": event.usage.output_tokens,
        "total_tokens": event.usage.total_tokens,
    }
```

**Apply:** aggregate `AdapterUsage` by role (`executor`/`advisor`), provider, model, and source. Preserve `None` as missing/unavailable internally; only client compatibility layers may compact or default values. Do not fabricate precise cost.

---

### `src/llm_gateway_advisor/adapters/registry.py` (service, request-response)

**Analog:** `src/llm_gateway_advisor/config/settings.py`

**Imports pattern** (lines 2-10):

```python
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
```

**Alias validation pattern** (lines 12-13, 64-71):

```python
ALIAS_PATTERN = re.compile(r"^[a-z0-9._-]+$")
DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parents[3] / "config" / "gateway.example.yaml"
```

```python
@model_validator(mode="after")
def validate_route_aliases(self) -> "Settings":
    for alias in self.routes:
        if not ALIAS_PATTERN.fullmatch(alias):
            raise ValueError(
                "route aliases must match ^[a-z0-9._-]+$ and cannot contain @ or #"
            )
    return self
```

**Route resolution pattern** (lines 73-78):

```python
def resolve_route(self, client_model_alias: str) -> RouteConfig:
    """Resolve an opaque client model alias to configured provider internals."""

    if client_model_alias not in self.routes:
        raise KeyError(f"unknown route alias: {client_model_alias}")
    return self.routes[client_model_alias]
```

**Apply:** adapter registry should use a small allowlist/constructor map and fail closed. Config owns whether a route/provider is active; registry owns whether the adapter type can be constructed/exposed.

---

### `src/llm_gateway_advisor/adapters/anthropic.py` (service, streaming)

**Analog:** `src/llm_gateway_advisor/adapters/fake.py`

**Imports pattern** (lines 2-17):

```python
from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from pathlib import Path
from typing import Any

from llm_gateway_advisor.adapters.base import (
    AdapterCapabilities,
    AdapterContentBlock,
    AdapterError,
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterStreamEvent,
    AdapterUsage,
)
```

**Capabilities pattern** (lines 35-43):

```python
async def capabilities(self) -> AdapterCapabilities:
    return AdapterCapabilities(
        supports_non_streaming_messages=True,
        supports_streaming_messages=True,
        supports_tool_use_blocks=True,
        supports_usage_metadata=True,
        supports_error_normalization=True,
        provider_family="fake",
    )
```

**Non-streaming adapter pattern** (lines 45-58):

```python
async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
    """Load exactly one fixture and return its normalized response."""

    self.call_count += 1
    fixture = self._load_fixture()
    behavior = fixture.get("provider_behavior")
    if not isinstance(behavior, Mapping):
        raise self.normalize_error(ValueError("fixture missing provider_behavior"))
    if "error" in behavior:
        raise self.normalize_error(behavior["error"])
    raw_response = behavior.get("response") or fixture.get("expected_output", {}).get("body")
    if not isinstance(raw_response, Mapping):
        raise self.normalize_error(ValueError("fixture missing response"))
    return self._response_from_raw(raw_response, request)
```

**Streaming adapter pattern** (lines 60-88):

```python
async def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
    """Replay streaming events from the selected fixture."""

    del request
    fixture = self._load_fixture()
    behavior = fixture.get("provider_behavior")
    if not isinstance(behavior, Mapping):
        raise self.normalize_error(ValueError("fixture missing provider_behavior"))
    stream_events = behavior.get("stream_events")
    if not isinstance(stream_events, list):
        raise self.normalize_error(ValueError("fixture missing stream_events"))
    for raw_event in stream_events:
        if not isinstance(raw_event, Mapping):
            raise self.normalize_error(ValueError("fixture stream event must be an object"))
        event_name = raw_event.get("event")
        data = raw_event.get("data")
        if not isinstance(event_name, str) or not isinstance(data, Mapping):
            raise self.normalize_error(ValueError("fixture stream event missing event or data"))
        yield AdapterStreamEvent(
            event_type=event_name,
            message_id=data.get("message_id") if isinstance(data.get("message_id"), str) else None,
            block_index=data.get("block_index") if isinstance(data.get("block_index"), int) else None,
            block_type=data.get("block_type") if isinstance(data.get("block_type"), str) else None,
            delta=data,
            tool_use_id=data.get("tool_use_id") if isinstance(data.get("tool_use_id"), str) else None,
            stop_reason=data.get("stop_reason") if isinstance(data.get("stop_reason"), str) else None,
            usage=self.extract_usage(data.get("usage")),
            raw_event_ref=f"{self.fixture_id}:{raw_event.get('seq')}",
        )
```

**Usage extraction pattern** (lines 90-102):

```python
def extract_usage(self, raw: object) -> AdapterUsage:
    if not isinstance(raw, Mapping):
        return AdapterUsage()
    input_tokens = raw.get("input_tokens")
    output_tokens = raw.get("output_tokens")
    total_tokens = raw.get("total_tokens")
    if total_tokens is None and isinstance(input_tokens, int) and isinstance(output_tokens, int):
        total_tokens = input_tokens + output_tokens
    return AdapterUsage(
        input_tokens=input_tokens if isinstance(input_tokens, int) else None,
        output_tokens=output_tokens if isinstance(output_tokens, int) else None,
        total_tokens=total_tokens if isinstance(total_tokens, int) else None,
    )
```

**Error normalization pattern** (lines 104-126):

```python
def normalize_error(self, error: Exception | object) -> AdapterError:
    provider_code = None
    status_code = 503
    retryable = True
    if isinstance(error, Mapping):
        provider_code_value = error.get("provider_code")
        provider_code = provider_code_value if isinstance(provider_code_value, str) else None
        status_value = error.get("provider_status")
        status_code = status_value if isinstance(status_value, int) else status_code
    else:
        text = str(error)
        if "upstream_overloaded" in text:
            provider_code = "upstream_overloaded"
    kind = "provider_unavailable" if status_code == 503 else "provider_contract_error"
    message = "Provider is temporarily unavailable." if kind == "provider_unavailable" else "Provider contract failure."
    return AdapterError(
        kind=kind,
        status_code=status_code,
        retryable=retryable,
        message=message,
        provider_code=provider_code,
        raw_error_ref=self.fixture_id,
    )
```

**Apply:** Anthropic adapter must implement the existing `ProviderAdapter` protocol only. Keep SDK-specific payload mapping inside this file; return normalized responses/events/errors only.

---

### `src/llm_gateway_advisor/adapters/openai_compatible.py` (service, streaming)

**Analog:** `src/llm_gateway_advisor/adapters/fake.py`

Use the same adapter protocol patterns as `src/llm_gateway_advisor/adapters/anthropic.py`: imports from lines 2-17, capabilities from lines 35-43, complete from lines 45-58, stream from lines 60-88, usage from lines 90-102, error normalization from lines 104-126.

**Apply:** secondary adapter must be behind config + registry gates. Capability metadata must explicitly reject unsupported streaming/non-streaming/tool/usage paths rather than silently falling back.

---

### `src/llm_gateway_advisor/config/settings.py` (config, request-response)

**Analog:** same file

**Pydantic config pattern** (lines 16-24):

```python
class IngressConfig(BaseModel):
    """Ingress configuration shared by later HTTP handlers."""

    path: str = "/v1/messages"
    auth_header_allowlist: list[str] = Field(
        default_factory=lambda: ["authorization", "anthropic-version", "anthropic-beta"]
    )
    stream_timeout_seconds: float = Field(default=300.0, gt=0)
```

**Nested provider/route config pattern** (lines 26-38):

```python
class ProviderEndpoint(BaseModel):
    """Configured provider/model endpoint resolved from an opaque alias."""

    provider: str
    model: str


class RouteConfig(BaseModel):
    """Executor/advisor provider-model pair for a client-visible alias."""

    executor: ProviderEndpoint
    advisor: ProviderEndpoint
```

**Settings aggregate pattern** (lines 52-63):

```python
class Settings(BaseSettings):
    """Gateway settings with config-owned routing and optional local auth."""

    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    ingress: IngressConfig = Field(default_factory=IngressConfig)
    routes: dict[str, RouteConfig] = Field(default_factory=dict)
    providers: dict[str, dict[str, Any]] = Field(default_factory=dict)
    fixtures: FixtureConfig = Field(default_factory=FixtureConfig)
    observability: ObservabilityConfig = Field(default_factory=ObservabilityConfig)
    gateway_token: str | None = Field(default=None, validation_alias="LLM_GATEWAY_TOKEN")
```

**YAML/env load pattern** (lines 95-105):

```python
def load_settings(path: str | Path | None = None) -> Settings:
    """Load Settings from YAML plus LLM_GATEWAY_TOKEN from the environment."""

    data: dict[str, Any] = {}
    settings_path = Path(path) if path is not None else DEFAULT_SETTINGS_PATH
    if settings_path.exists():
        data.update(_load_yaml_mapping(settings_path))
    token = os.getenv("LLM_GATEWAY_TOKEN")
    if token:
        data["gateway_token"] = token
    return Settings(**data)
```

**Apply:** add ledger/session-header and adapter-gate config as nested `BaseModel` classes with safe defaults. Keep route aliases opaque and provider configs server-side only.

---

### `src/llm_gateway_advisor/app.py` (provider, request-response)

**Analog:** same file

**Dependency injection pattern** (lines 14-25):

```python
def create_app(
    settings: Settings | None = None,
    adapters: Mapping[str, ProviderAdapter] | None = None,
) -> FastAPI:
    """Create the gateway ASGI app with injected settings and adapters."""

    app = FastAPI(title="Anthropic Messages-compatible Gateway")
    app.state.settings = settings or load_settings()
    app.state.adapters = dict(adapters or {})
    register_error_handlers(app)
    app.include_router(router)
    return app
```

**Apply:** extend the factory signature minimally if tests need injected ledger/registry. Attach `app.state.ledger` and/or `app.state.adapter_registry` next to `settings` and `adapters`.

---

### `src/llm_gateway_advisor/ingress/messages.py` (controller, request-response + streaming)

**Analog:** same file

**Ingress schema pattern** (lines 33-71):

```python
class TextBlock(BaseModel):
    """Supported Phase 1 text content block."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["text"] = "text"
    text: str = Field(min_length=1)


class MessageParam(BaseModel):
    """Minimal user/assistant message accepted by the gateway."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str | list[TextBlock]
```

**Auth pattern** (lines 143-153):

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

**Route handler pattern** (lines 156-204):

```python
@router.post("/v1/messages", response_model=None)
async def create_message(
    raw_body: dict[str, Any],
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> MessagesResponse | EventSourceResponse:
    """Handle Messages requests with optional SSE streaming."""

    request_id = request.headers.get("x-request-id") or str(uuid4())
    request.state.request_id = request_id
    settings = request.app.state.settings
    adapters = request.app.state.adapters
    logger = get_logger()
```

**Validation error pattern** (lines 180-191):

```python
try:
    validation_body = dict(raw_body)
    if validation_body.get("stream") is True:
        validation_body.pop("tools", None)
    body = MessagesRequest.model_validate(validation_body)
except ValidationError as exc:
    raise GatewayError(
        error_type=INVALID_REQUEST_ERROR,
        message="Request did not match the expected schema.",
        status_code=400,
        request_id=request_id,
    ) from exc
```

**Streaming response pattern** (lines 260-269):

```python
async def sse_event_generator() -> Any:
    async for event in orchestrate_stream(
        executor_adapter.stream(executor_request),
        advisor_adapter,
        advisor_request_builder,
        stream_timeout_seconds=settings.ingress.stream_timeout_seconds,
    ):
        yield _render_sse(ServerSentEvent(event=event.event_type, data=_stream_event_payload(event)))

return EventSourceResponse(sse_event_generator())
```

**Apply:** extract explicit session key from a configured header here, mark stateless path if absent, and pass ledger/session context into service calls. Map transcript validation failures to `GatewayError` before provider calls.

---

### `src/llm_gateway_advisor/services/messages.py` (service, request-response)

**Analog:** same file

**Service signature pattern** (lines 35-41):

```python
async def handle_messages_create(
    request_id: str,
    body: "MessagesRequest",
    settings: Settings,
    adapters: Mapping[str, ProviderAdapter],
) -> "MessagesResponse":
    """Resolve an opaque route alias, call the provider adapter, and normalize the response."""
```

**Route/provider error handling pattern** (lines 45-64):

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

**Provider logging + adapter error mapping pattern** (lines 78-93):

```python
logger = get_logger()
log_event(
    logger,
    "provider.call.start",
    request_id=request_id,
    route_alias=body.model,
    provider=route.executor.provider,
)
try:
    adapter_response = await adapter.complete(adapter_request)
except AdapterError as exc:
    raise GatewayError.from_adapter_error(
        exc,
        request_id=request_id,
        provider_name=route.executor.provider,
    ) from exc
```

**Provider contract validation pattern** (lines 109-121):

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

**Apply:** insert canonical transcript construction/validation before adapter request; use registry/capability gate before adapter call; aggregate executor usage after response and write finalized ledger state only if session key exists.

---

### `src/llm_gateway_advisor/services/streaming.py` (service, streaming + event-driven)

**Analog:** same file

**Async iterator orchestration pattern** (lines 141-149):

```python
async def orchestrate_stream(
    executor_stream: AsyncIterator[AdapterStreamEvent],
    advisor_adapter: ProviderAdapter,
    advisor_request_builder: Callable[[AdvisorToolBlock], AdapterMessageRequest],
    advisor_tool_name: str = "advisor",
    *,
    stream_timeout_seconds: float | None = None,
) -> AsyncIterator[AdapterStreamEvent]:
    """Wrap executor stream with advisor hold/result/resume orchestration."""
```

**Event remap pattern** (lines 58-71):

```python
def _remap_event(event: AdapterStreamEvent, injected_block_count: int) -> AdapterStreamEvent:
    if event.block_index is None or injected_block_count == 0:
        return event
    return AdapterStreamEvent(
        event_type=event.event_type,
        message_id=event.message_id,
        block_index=event.block_index + injected_block_count,
        block_type=event.block_type,
        delta=event.delta,
        tool_use_id=event.tool_use_id,
        stop_reason=event.stop_reason,
        usage=event.usage,
        raw_event_ref=event.raw_event_ref,
    )
```

**Advisor injection pattern** (lines 111-138):

```python
def _tool_result_events(invocation: AdvisorToolBlock, response: AdapterMessageResponse | None, error: Exception | None) -> list[AdapterStreamEvent]:
    is_error = error is not None
    text = "Advisor request failed."
    if response is not None:
        texts = [block.text for block in response.content_blocks if block.type == "text" and block.text]
        text = "\n".join(texts) if texts else "Advisor returned no text."
    delta = {
        "type": "tool_result",
        "tool_use_id": invocation.tool_use_id,
        "content": [{"type": "text", "text": text}],
    }
    if is_error:
        delta["is_error"] = True
```

**Hold/resume logging pattern** (lines 193-213):

```python
if invocation is not None and event.event_type == "content_block_stop" and event.block_index == invocation.block_index:
    state = AdvisorState.ADVISOR_HOLD
    log_event(logger, EVENT_ADVISOR_HOLD, request_id=request_id, tool_use_id=invocation.tool_use_id)
    response: AdapterMessageResponse | None = None
    error: Exception | None = None
    try:
        advisor_request = advisor_request_builder(invocation)
        response = await advisor_adapter.complete(advisor_request)
    except json.JSONDecodeError:
        logger.warning("Malformed advisor tool input; skipping advisor subcall.")
        invocation = None
        state = AdvisorState.STREAMING
        continue
    except Exception as exc:  # noqa: BLE001 - subcall failures become tool_result errors.
        error = exc
    state = AdvisorState.ADVISOR_INJECTING
    for result_event in _tool_result_events(invocation, response, error):
        yield result_event
    injected_block_count += 1
    log_event(logger, EVENT_ADVISOR_RESULT, request_id=request_id, tool_use_id=invocation.tool_use_id)
    log_event(logger, EVENT_ADVISOR_RESUME, request_id=request_id, tool_use_id=invocation.tool_use_id)
```

**Apply:** extend stream orchestration with canonical event accumulation, usage aggregation across executor/advisor events, and final ledger write only after sufficient correlation/finalization. Preserve client-visible event ordering and internal marker suppression.

---

### Tests: `tests/test_transcript_model.py`, `tests/test_transcript_validation.py`, `tests/test_usage_aggregation.py`

**Analogs:** `tests/test_adapter_boundary.py`, `tests/test_advisor_orchestration.py`

**Simple unit-test import/style pattern** (`tests/test_adapter_boundary.py` lines 1-5):

```python
from pathlib import Path
from typing import get_type_hints

from llm_gateway_advisor.adapters.base import AdapterError, AdapterMessageRequest, ProviderAdapter
```

**Boundary field preservation test pattern** (`tests/test_adapter_boundary.py` lines 17-29):

```python
def test_adapter_message_request_preserves_alias_and_provider_model_boundary():
    hints = get_type_hints(AdapterMessageRequest)

    for field in [
        "request_id",
        "client_model_alias",
        "provider_model",
        "messages",
        "max_tokens",
        "stream",
    ]:
        assert field in hints
```

**Async orchestration test pattern** (`tests/test_advisor_orchestration.py` lines 107-115):

```python
@pytest.mark.asyncio
async def test_orchestrate_stream_text_passthrough_forwards_all_events() -> None:
    events = [AdapterStreamEvent(event_type="message_start"), *_text_events(), AdapterStreamEvent(event_type="message_stop")]
    advisor = RecordingAdvisorAdapter()

    output = await _collect(events, advisor)

    assert output == events
    assert advisor.calls == []
```

**Apply:** write failing tests first for field preservation, duplicate `tool_use_id`, orphan `tool_result`, block order, generated correlation ID marker, executor+advisor usage totals, and missing usage markers.

---

### Tests: `tests/test_session_ledger.py`, `tests/test_adapter_registry.py`

**Analog:** `tests/test_config_settings.py`

**Settings construction pattern** (lines 10-25):

```python
def test_aliases_allow_only_lowercase_digits_dots_underscores_and_hyphens():
    settings = Settings(
        routes={
            "glm51-with_gpt55.advisor": {
                "executor": {"provider": "provider1", "model": "glm-5.1"},
                "advisor": {"provider": "provider2", "model": "gpt-5.5"},
            }
        }
    )

    route = settings.resolve_route("glm51-with_gpt55.advisor")

    assert route.executor.provider == "provider1"
    assert route.executor.model == "glm-5.1"
    assert route.advisor.provider == "provider2"
    assert route.advisor.model == "gpt-5.5"
```

**Validation failure pattern** (lines 28-38):

```python
@pytest.mark.parametrize("alias", ["exec@glm", "exec#advisor", "UpperCase"])
def test_aliases_reject_reserved_or_uppercase_characters(alias):
    with pytest.raises(ValidationError):
        Settings(
            routes={
                alias: {
                    "executor": {"provider": "provider1", "model": "glm-5.1"},
                    "advisor": {"provider": "provider2", "model": "gpt-5.5"},
                }
            }
        )
```

**App-state test pattern** (lines 79-84):

```python
def test_create_app_without_explicit_settings_uses_default_routes(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_TOKEN", raising=False)

    app = create_app()

    assert "glm51-with-gpt55-advisor" in app.state.settings.routes
```

**Apply:** for ledger tests, assert explicit session key creates/updates state, absent key returns stateless context and does not write. For registry tests, assert config disabled and registry disallowed fail separately.

## Shared Patterns

### Authentication

**Source:** `src/llm_gateway_advisor/ingress/messages.py` lines 143-153  
**Apply to:** `ingress/messages.py` only; preserve optional local bearer auth before validation/provider calls.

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

**Source:** `src/llm_gateway_advisor/ingress/errors.py` lines 47-96  
**Apply to:** controllers, services, transcript validation, adapter registry, provider adapters.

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
        provider_code: str | None = None,
        retryable: bool | None = None,
        raw_error_ref: str | None = None,
    ) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.message = message
        self.status_code = status_code
        self.request_id = request_id
        self.provider_name = provider_name
        self.provider_code = provider_code
        self.retryable = retryable
        self.raw_error_ref = raw_error_ref
```

### Error Envelope Registration

**Source:** `src/llm_gateway_advisor/ingress/errors.py` lines 131-162  
**Apply to:** app factory and all raised `GatewayError` paths.

```python
def register_error_handlers(app: Any) -> None:
    """Register sanitized FastAPI exception handlers."""

    @app.exception_handler(GatewayError)
    async def gateway_error_handler(request: Request, exc: GatewayError) -> JSONResponse:
        if exc.request_id is None:
            exc.request_id = _request_id(request)
        return _json_error(exc)
```

### Logging and Redaction

**Source:** `src/llm_gateway_advisor/observability/logging.py` lines 18-41, 76-81  
**Apply to:** ledger, usage aggregation, adapter registry, provider calls, transcript validation failures.

```python
SAFE_KEYS = {
    "request_id",
    "route_alias",
    "provider",
    "status_code",
    "error_type",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "event",
}
SENSITIVE_KEY_PARTS = {
    "authorization",
    "bearer",
    "api_key",
    "token",
    "secret",
    "prompt",
    "messages",
    "content",
    "request_body",
    "provider_payload",
}
REDACTED = "[REDACTED]"
```

```python
def log_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    """Emit one JSON-serializable structured event with redacted fields."""

    safe_fields = {key: redact_value(value) for key, value in fields.items()}
    safe_fields["event"] = event
    logger.info(json.dumps(safe_fields, sort_keys=True, default=str))
```

### Adapter Boundary

**Source:** `src/llm_gateway_advisor/adapters/base.py` lines 31-45, 108-125  
**Apply to:** all real adapters and registry gate.

```python
@dataclass(frozen=True, slots=True)
class AdapterMessageRequest:
    """Normalized message request passed only after config route resolution."""

    request_id: str
    client_model_alias: str
    provider_model: str
    messages: Sequence[Mapping[str, Any]]
    system: str | Sequence[Mapping[str, Any]] | None = None
    max_tokens: int | None = None
    stream: bool = False
    temperature: float | None = None
    stop_sequences: Sequence[str] | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)
```

```python
@runtime_checkable
class ProviderAdapter(Protocol):
    """Async provider adapter boundary with no concrete provider SDK coupling."""

    async def capabilities(self) -> AdapterCapabilities:
        """Return stable provider capability metadata."""

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        """Execute a normalized non-streaming message request."""

    def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
        """Yield normalized stream events for future streaming orchestration."""

    def extract_usage(self, raw: object) -> AdapterUsage:
        """Extract normalized usage metadata from provider-specific data."""

    def normalize_error(self, error: Exception | object) -> AdapterError:
        """Convert provider-specific errors to sanitized gateway errors."""
```

### Fixture-backed Adapter Tests

**Source:** `tests/conftest.py` lines 42-52, 62-75, 111-127  
**Apply to:** adapter parity, session ledger, streaming fixtures.

```python
@pytest.fixture
def settings() -> Settings:
    return Settings(
        routes={
            MODEL_ALIAS: RouteConfig(
                executor=ProviderEndpoint(provider="fake", model="fake-executor-model"),
                advisor=ProviderEndpoint(provider="fake", model="fake-advisor-model"),
            )
        },
        providers={"fake": {"api_key": "sk-test-secret"}},
        gateway_token=None,
    )
```

```python
@pytest.fixture
def client(settings: Settings, fake_adapter: FakeProviderAdapter) -> TestClient:
    app = create_app(settings=settings, adapters={"fake": fake_adapter})
    return TestClient(app)
```

## No Analog Found

All proposed files have at least a role-match or data-flow-match analog. No existing file implements a process-local session ledger, canonical transcript model, Anthropic SDK adapter, OpenAI-compatible SDK adapter, or adapter registry gate exactly; use the assigned analogs plus `03-RESEARCH.md` for those new responsibilities.

| File | Role | Data Flow | Reason                                                                                      |
| ---- | ---- | --------- | ------------------------------------------------------------------------------------------- |
| —    | —    | —         | No file is wholly unmatched, but several are new capabilities with role-match analogs only. |

## Metadata

**Analog search scope:** `src/llm_gateway_advisor`, `tests`, Phase 3 planning artifacts  
**Files scanned:** 25 source/test/planning files listed or read from project context  
**Pattern extraction date:** 2026-06-02
