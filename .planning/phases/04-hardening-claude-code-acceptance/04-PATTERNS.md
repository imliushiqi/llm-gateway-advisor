# Phase 04: Hardening + Claude Code Acceptance - Pattern Map

**Mapped:** 2026-06-03
**Files analyzed:** 18
**Analogs found:** 17 / 18

## File Classification

| New/Modified File                                                         | Role                   | Data Flow                          | Closest Analog                                          | Match Quality |
| ------------------------------------------------------------------------- | ---------------------- | ---------------------------------- | ------------------------------------------------------- | ------------- |
| `src/llm_gateway_advisor/config/settings.py`                              | config/model           | request-response validation        | `src/llm_gateway_advisor/config/settings.py`            | exact         |
| `src/llm_gateway_advisor/config/validate.py`                              | utility/config         | batch validation                   | `src/llm_gateway_advisor/config/settings.py`            | role-match    |
| `src/llm_gateway_advisor/cli.py` or `src/llm_gateway_advisor/__main__.py` | cli/config             | file-I/O + batch validation        | `src/llm_gateway_advisor/config/settings.py`            | partial       |
| `src/llm_gateway_advisor/ingress/messages.py`                             | controller/route       | request-response + streaming       | `src/llm_gateway_advisor/ingress/messages.py`           | exact         |
| `src/llm_gateway_advisor/ingress/errors.py`                               | utility/model          | request-response                   | `src/llm_gateway_advisor/ingress/errors.py`             | exact         |
| `src/llm_gateway_advisor/observability/logging.py`                        | utility                | transform                          | `src/llm_gateway_advisor/observability/logging.py`      | exact         |
| `src/llm_gateway_advisor/adapters/base.py`                                | model/protocol         | request-response + streaming       | `src/llm_gateway_advisor/adapters/base.py`              | exact         |
| `src/llm_gateway_advisor/adapters/registry.py`                            | service/factory        | request-response validation        | `src/llm_gateway_advisor/adapters/registry.py`          | exact         |
| `src/llm_gateway_advisor/adapters/anthropic.py`                           | adapter/service        | request-response + streaming       | `src/llm_gateway_advisor/adapters/anthropic.py`         | exact         |
| `src/llm_gateway_advisor/adapters/openai_compatible.py`                   | adapter/service        | request-response + streaming       | `src/llm_gateway_advisor/adapters/openai_compatible.py` | exact         |
| `src/llm_gateway_advisor/services/messages.py`                            | service                | request-response + ledger append   | `src/llm_gateway_advisor/services/messages.py`          | exact         |
| `src/llm_gateway_advisor/services/streaming.py`                           | service                | streaming + event-driven           | `src/llm_gateway_advisor/services/streaming.py`         | exact         |
| `config/gateway.example.yaml`                                             | config                 | file-I/O                           | `config/gateway.example.yaml`                           | exact         |
| `docs/claude-code-smoke.md`                                               | docs/operator workflow | request-response + streaming smoke | `README.md`                                             | partial       |
| `tests/test_auth_and_errors.py`                                           | test                   | request-response                   | `tests/test_auth_and_errors.py`                         | exact         |
| `tests/test_logging_redaction.py`                                         | test                   | transform/logging                  | `tests/test_logging_redaction.py`                       | exact         |
| `tests/test_config_settings.py`                                           | test                   | file-I/O + config validation       | `tests/test_config_settings.py`                         | exact         |
| `tests/test_config_dry_run.py`                                            | test                   | CLI/file-I/O + batch validation    | `tests/test_config_settings.py`                         | role-match    |

## Pattern Assignments

### `src/llm_gateway_advisor/config/settings.py` (config/model, request-response validation)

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

**Typed nested config pattern** (lines 16-23, 26-38):

```python
class IngressConfig(BaseModel):
    path: str = "/v1/messages"
    auth_header_allowlist: list[str] = Field(
        default_factory=lambda: ["authorization", "anthropic-version", "anthropic-beta"]
    )
    stream_timeout_seconds: float = Field(default=300.0, gt=0)

class ProviderEndpoint(BaseModel):
    provider: str
    model: str

class RouteConfig(BaseModel):
    executor: ProviderEndpoint
    advisor: ProviderEndpoint
```

**Cross-field validator pattern** (lines 80-87):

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

**Provider gate/route resolution pattern** (lines 89-104):

```python
def provider_gate(self, provider_name: str) -> AdapterGateConfig:
    config = self.providers.get(provider_name, {})
    adapter_type = config.get("adapter", provider_name)
    return AdapterGateConfig(
        enabled=config.get("enabled") is True,
        adapter_type=adapter_type if isinstance(adapter_type, str) else provider_name,
    )

def resolve_route(self, client_model_alias: str) -> RouteConfig:
    if client_model_alias not in self.routes:
        raise KeyError(f"unknown route alias: {client_model_alias}")
    return self.routes[client_model_alias]
```

**YAML load pattern** (lines 121-131):

```python
def load_settings(path: str | Path | None = None) -> Settings:
    data: dict[str, Any] = {}
    settings_path = Path(path) if path is not None else DEFAULT_SETTINGS_PATH
    if settings_path.exists():
        data.update(_load_yaml_mapping(settings_path))
    token = os.getenv("LLM_GATEWAY_TOKEN")
    if token:
        data["gateway_token"] = token
    return Settings(**data)
```

---

### `src/llm_gateway_advisor/config/validate.py` (utility/config, batch validation)

**Analog:** `src/llm_gateway_advisor/config/settings.py`

Use typed `Settings`, `RouteConfig`, `provider_gate()`, and `load_settings()` rather than raw request-time provider passthrough.

**Settings source** (lines 67-78):

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", extra="ignore")
    ingress: IngressConfig = Field(default_factory=IngressConfig)
    routes: dict[str, RouteConfig] = Field(default_factory=dict)
    providers: dict[str, dict[str, Any]] = Field(default_factory=dict)
    fixtures: FixtureConfig = Field(default_factory=FixtureConfig)
    observability: ObservabilityConfig = Field(default_factory=ObservabilityConfig)
    ledger: LedgerConfig = Field(default_factory=LedgerConfig)
    gateway_token: str | None = Field(default=None, validation_alias="LLM_GATEWAY_TOKEN")
```

**No exact analog found:** create a small semantic validator that checks route provider references, enabled provider gates, adapter names, configured model aliases, base URLs, and header allowlist normalization without constructing adapters or making network calls.

---

### `src/llm_gateway_advisor/cli.py` or `src/llm_gateway_advisor/__main__.py` (cli/config, file-I/O + batch validation)

**Analog:** `src/llm_gateway_advisor/config/settings.py`

**Default path and file-I/O patterns** (lines 12-13, 107-118):

```python
DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parents[3] / "config" / "gateway.example.yaml"

def _load_yaml_mapping(path: Path) -> dict[str, Any]:
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("YAML config loading requires PyYAML in the execution environment") from exc
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"settings file must contain a mapping: {path}")
    return data
```

Keep CLI thin: parse path/command, call `load_settings()` and `config.validate`, print redacted/actionable diagnostics, exit non-zero on validation errors.

---

### `src/llm_gateway_advisor/ingress/messages.py` (controller/route, request-response + streaming)

**Analog:** `src/llm_gateway_advisor/ingress/messages.py`

**Strict schema pattern** (lines 88-100):

```python
class MessagesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(min_length=1)
    messages: list[MessageParam] = Field(min_length=1)
    max_tokens: int = Field(gt=0)
    system: str | list[TextBlock] | None = None
    stream: bool = False
    temperature: float | None = None
    stop_sequences: list[str] | None = None
```

**Auth guard pattern** (lines 171-181):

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

**Pre-provider validation pattern** (lines 210-235):

```python
_require_gateway_auth(settings, authorization, request_id)
unsupported_fields = ("tool_choice", "thinking", "service_tier", "output_config")
if any(field in raw_body for field in unsupported_fields) or (raw_body.get("stream") is not True and "tools" in raw_body):
    raise GatewayError(
        error_type=UNSUPPORTED_FEATURE,
        message="Requested feature is not supported in Phase 1.",
        status_code=400,
        request_id=request_id,
    )
try:
    validation_body = dict(raw_body)
    validation_body.pop("metadata", None)
    validation_body.pop("user_id", None)
    validation_body.pop("user", None)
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

**Branch/log/error pattern** (lines 235-256):

```python
ledger_context = _ledger_context(raw_body, request)
log_event(logger, "request.start", request_id=request_id, route_alias=body.model)
if body.stream:
    response = _create_streaming_response(request_id, body, settings, adapters, adapter_registry, request, ledger_context)
    log_event(logger, "request.end", request_id=request_id, route_alias=body.model, status_code=200)
    return response
response = await handle_messages_create(...)
log_event(logger, "request.end", request_id=request_id, route_alias=body.model, status_code=200)
return response
```

**Adapter request construction** (lines 301-312):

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
    metadata={"tools": [_advisor_tool_definition()]},
)
```

---

### `src/llm_gateway_advisor/ingress/errors.py` (utility/model, request-response)

**Analog:** `src/llm_gateway_advisor/ingress/errors.py`

**Taxonomy constants** (lines 14-21):

```python
INVALID_REQUEST_ERROR = "invalid_request_error"
AUTHENTICATION_ERROR = "authentication_error"
UNSUPPORTED_FEATURE = "unsupported_feature"
ROUTE_NOT_FOUND = "route_not_found"
PROVIDER_UNAVAILABLE = "provider_unavailable"
PROVIDER_CONTRACT_ERROR = "provider_contract_error"
INVALID_TRANSCRIPT_ERROR = "invalid_transcript"
INTERNAL_ERROR = "internal_error"
```

**Gateway envelope** (lines 24-45, 99-112):

```python
class ErrorProvider(BaseModel):
    name: str | None = None
    retryable: bool | None = None
    raw_code: str | None = None

class ErrorDetail(BaseModel):
    type: str
    message: str
    provider: ErrorProvider | None = None

class ErrorResponse(BaseModel):
    type: str = "error"
    error: ErrorDetail
    request_id: str | None = None
```

**Adapter error normalization** (lines 72-97):

```python
@classmethod
def from_adapter_error(cls, error: AdapterError, *, request_id: str | None = None, provider_name: str | None = None) -> "GatewayError":
    if error.kind == PROVIDER_UNAVAILABLE:
        message = "Provider is temporarily unavailable."
    elif error.kind == PROVIDER_CONTRACT_ERROR:
        message = "Provider response did not match the expected contract."
    else:
        message = "Provider request failed."
    return cls(...)
```

**FastAPI handler** (lines 132-163): copy `register_error_handlers()` for sanitized `GatewayError`, `RequestValidationError`, and fallback `Exception` mapping.

---

### `src/llm_gateway_advisor/observability/logging.py` (utility, transform)

**Analog:** `src/llm_gateway_advisor/observability/logging.py`

**Central constants and recursive redaction** (lines 18-41, 60-73):

```python
SAFE_KEYS = {"request_id", "route_alias", "provider", "status_code", "error_type", "input_tokens", "output_tokens", "total_tokens", "event"}
SENSITIVE_KEY_PARTS = {"authorization", "bearer", "api_key", "token", "secret", "prompt", "messages", "content", "request_body", "provider_payload"}
REDACTED = "[REDACTED]"

def redact_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key)
            redacted[key_text] = REDACTED if _sensitive_key(key_text) else redact_value(item)
        return redacted
    if isinstance(value, str):
        return REDACTED if _sensitive_text(value) else value
    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray)):
        return [redact_value(item) for item in value]
    return value
```

**Log serialization** (lines 76-81):

```python
def log_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    safe_fields = {key: redact_value(value) for key, value in fields.items()}
    safe_fields["event"] = event
    logger.info(json.dumps(safe_fields, sort_keys=True, default=str))
```

---

### `src/llm_gateway_advisor/adapters/base.py` (model/protocol, request-response + streaming)

**Analog:** `src/llm_gateway_advisor/adapters/base.py`

**Boundary dataclass** (lines 31-45):

```python
@dataclass(frozen=True, slots=True)
class AdapterMessageRequest:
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

**Protocol and normalized error** (lines 87-125): copy `AdapterError` and `ProviderAdapter` conventions; any forwarded header seam should be explicit typed metadata/field, not raw request headers.

---

### `src/llm_gateway_advisor/adapters/registry.py` (service/factory, request-response validation)

**Analog:** `src/llm_gateway_advisor/adapters/registry.py`

**Fail-closed build** (lines 42-54):

```python
def build(self, provider_name: str, settings: Settings) -> ProviderAdapter:
    if provider_name in self._instances:
        return self._instances[provider_name]
    gate = settings.provider_gate(provider_name)
    if gate.enabled is not True or gate.adapter_type not in self._allowed_adapters:
        raise AdapterRegistryError(DISABLED_MESSAGE)
    factory = self._factories.get(gate.adapter_type)
    if factory is None:
        raise AdapterRegistryError(DISABLED_MESSAGE)
    config = settings.providers.get(provider_name, {})
    adapter = factory(config)
    self._instances[provider_name] = adapter
    return adapter
```

**Capability gate** (lines 56-68):

```python
async def require_capability(self, provider_name: str, settings: Settings, capability_name: str) -> ProviderAdapter:
    adapter = self.build(provider_name, settings)
    capabilities = adapter.capabilities()
    if hasattr(capabilities, "__await__"):
        capabilities = await capabilities
    if getattr(capabilities, capability_name) is not True:
        raise AdapterRegistryError(_unsupported_capability_message(capability_name), status_code=400)
    return adapter
```

---

### `src/llm_gateway_advisor/adapters/anthropic.py` (adapter/service, request-response + streaming)

**Analog:** `src/llm_gateway_advisor/adapters/anthropic.py`

**Config-owned construction** (lines 29-39):

```python
@classmethod
def from_config(cls, config: Mapping[str, Any]) -> "AnthropicAdapter":
    try:
        from anthropic import AsyncAnthropic
    except ImportError as exc:
        raise AdapterError("provider_unavailable", 503, True, "Anthropic SDK is unavailable.") from exc
    api_key_env = config.get("api_key_env")
    kwargs: dict[str, Any] = {}
    if isinstance(api_key_env, str) and os.getenv(api_key_env):
        kwargs["api_key"] = os.environ[api_key_env]
    return cls(AsyncAnthropic(**kwargs))
```

**Provider call normalization** (lines 51-59) and **kwargs from adapter request only** (lines 104-118): copy these patterns when adding base URL/header support; values must come from config or explicit forwarded allowlist metadata.

---

### `src/llm_gateway_advisor/adapters/openai_compatible.py` (adapter/service, request-response + streaming)

**Analog:** `src/llm_gateway_advisor/adapters/openai_compatible.py`

**Client wrapper and construction** (lines 22-39):

```python
class _LiteLLMClient:
    async def acompletion(self, **kwargs: Any) -> Any:
        import litellm
        return await litellm.acompletion(**kwargs)

class OpenAICompatibleAdapter:
    def __init__(self, client: Any | None = None, *, supports_streaming_messages: bool = True) -> None:
        self._client = client or _LiteLLMClient()
        self._supports_streaming_messages = supports_streaming_messages

    @classmethod
    def from_config(cls, config: Mapping[str, Any]) -> "OpenAICompatibleAdapter":
        del config
        return cls()
```

**Streaming and kwargs pattern** (lines 58-68, 98-113): copy `_request_kwargs`/`stream` pattern; integrate config-owned base URL without exposing request-time override.

---

### `src/llm_gateway_advisor/services/messages.py` (service, request-response)

**Analog:** `src/llm_gateway_advisor/services/messages.py`

**Route resolution** (lines 109-117):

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
```

**Adapter capability/error gate** (lines 67-90): copy `_adapter_for_non_streaming()`; registry errors become `PROVIDER_UNAVAILABLE` or `UNSUPPORTED_FEATURE`.

**Adapter call and log pattern** (lines 154-169):

```python
log_event(logger, "provider.call.start", request_id=request_id, route_alias=body.model, provider=route.executor.provider)
try:
    adapter_response = await adapter.complete(adapter_request)
except AdapterError as exc:
    raise GatewayError.from_adapter_error(exc, request_id=request_id, provider_name=route.executor.provider) from exc
```

---

### `src/llm_gateway_advisor/services/streaming.py` (service, streaming + event-driven)

**Analog:** `src/llm_gateway_advisor/services/streaming.py`

**Async iterator/state machine** (lines 160-190): copy `orchestrate_stream()` signature style and local state initialization.

**Advisor subcall containment** (lines 233-251): copy pattern that converts advisor subcall failures into tool_result events and logs `advisor.hold`, `advisor.result`, `advisor.resume`.

---

### `config/gateway.example.yaml` (config, file-I/O)

**Analog:** `config/gateway.example.yaml`

**Ingress allowlist** (lines 0-5):

```yaml
ingress:
  path: /v1/messages
  auth_header_allowlist:
    - authorization
    - anthropic-version
    - anthropic-beta
```

**Static route/provider target** (lines 7-38):

```yaml
routes:
  glm51-with-gpt55-advisor:
    executor:
      provider: provider1
      model: glm-5.1
providers:
  provider1:
    enabled: true
    adapter: anthropic
    api_key_env: ANTHROPIC_API_KEY
    base_url: https://api.anthropic.com
```

---

### `docs/claude-code-smoke.md` (docs/operator workflow, request-response + streaming smoke)

**Analog:** `README.md`

**Docs style** (lines 0-10):

```markdown
# Advisor Mode

本项目旨在以第三方实现 Advisor Mode（顾问模式），为 Agent 提供一种多模型协作的编排机制，并支持接入多种第三方模型，例如 GLM、DeepSeek、MiniMax、Kimi、Qwen、Anthropic、ChatGPT 等。
```

No exact smoke-guide analog exists. Create a minimal guide covering setup/config, start service, Claude Code endpoint checkpoint, one non-stream request, one streaming/advisor request, and one expected safe failure. Keep endpoint syntax as a verification checkpoint due low confidence in research.

---

### `tests/test_auth_and_errors.py` (test, request-response)

**Analog:** `tests/test_auth_and_errors.py`

**Error helper** (lines 51-55):

```python
def assert_error_envelope(body: dict, expected_type: str) -> None:
    assert ERROR_FIELDS <= set(body)
    assert body["type"] == "error"
    assert body["error"]["type"] == expected_type
    assert body["error"]["message"]
```

**Auth test pattern** (lines 62-84) and **rejected-before-provider pattern** (lines 103-114): copy structure and always assert `fake_adapter.call_count == 0` for blocked request-time provider/base_url/model override fields.

---

### `tests/test_logging_redaction.py` (test, transform/logging)

**Analog:** `tests/test_logging_redaction.py`

**Forbidden log text and capture pattern** (lines 7-15, 18-40):

```python
FORBIDDEN_LOG_TEXT = ["Bearer secret-token", "sk-test-secret", "Explain the project goal in one sentence."]

def joined_logs(caplog) -> str:
    return "\n".join(record.getMessage() for record in caplog.records)
```

Add URL-query, nested dict/list provider error, authorization/API key/token tests using the same caplog style.

---

### `tests/test_config_settings.py` (test, file-I/O + config validation)

**Analog:** `tests/test_config_settings.py`

**Validation patterns** (lines 10-38, 49-63): use `Settings(...)`, `pytest.raises(ValidationError)`, `monkeypatch.setenv`, and `load_settings(Path(...))` to cover aliases, providers, base URLs, and allowlists.

---

### `tests/test_config_dry_run.py` (test, CLI/file-I/O + batch validation)

**Analog:** `tests/test_config_settings.py` and `tests/conftest.py`

**Fixture pattern** from `tests/conftest.py` (lines 42-52):

```python
@pytest.fixture
def settings() -> Settings:
    return Settings(
        routes={MODEL_ALIAS: RouteConfig(
            executor=ProviderEndpoint(provider="fake", model="fake-executor-model"),
            advisor=ProviderEndpoint(provider="fake", model="fake-advisor-model"),
        )},
        providers={"fake": {"api_key": "sk-test-secret"}},
        gateway_token=None,
    )
```

No exact CLI dry-run test exists. Create tests for success, unknown provider, disabled provider, unsupported adapter, invalid base URL, redacted diagnostics, and no provider network calls.

## Shared Patterns

### Authentication and Header Boundary

**Source:** `src/llm_gateway_advisor/ingress/messages.py` lines 171-181; `src/llm_gateway_advisor/config/settings.py` lines 16-23  
**Apply to:** ingress header allowlist, adapter request metadata, auth tests.  
Copy local bearer auth and build an explicit lowercased allowlist subset before adapter construction. Do not pass raw `request.headers`.

### Gateway-Owned Errors

**Source:** `src/llm_gateway_advisor/ingress/errors.py` lines 14-21, 72-112, 132-163  
**Apply to:** ingress validation, dry-run validation error reporting, adapter/provider failures.  
Use `GatewayError` constants and sanitized envelope. Preserve provider diagnostics only through `ErrorProvider`.

### Redaction Before Emission

**Source:** `src/llm_gateway_advisor/observability/logging.py` lines 18-81  
**Apply to:** logs, dry-run diagnostics, provider error fragments, nested observability payloads.  
Extend central `redact_value()` for URL query and nested provider fragments; avoid ad hoc call-site redaction.

### Config-Owned Provider Targets

**Source:** `src/llm_gateway_advisor/config/settings.py` lines 67-104; `src/llm_gateway_advisor/adapters/registry.py` lines 42-68  
**Apply to:** provider base URL/model/route controls, dry-run validation, adapter construction.  
Requests carry only opaque `body.model`; provider name/model/adapter/base URL come from settings.

### Tests: Rejected Before Provider Call

**Source:** `tests/test_auth_and_errors.py` lines 103-114, 117-134, 289-300  
**Apply to:** unsupported fields, request-time provider/base_url/model override, unknown route.  
Assert error envelope and `fake_adapter.call_count == 0`.

## No Analog Found

| File                                                                      | Role                   | Data Flow                          | Reason                                           |
| ------------------------------------------------------------------------- | ---------------------- | ---------------------------------- | ------------------------------------------------ |
| `src/llm_gateway_advisor/config/validate.py`                              | utility/config         | batch validation                   | No explicit dry-run validator module exists yet. |
| `src/llm_gateway_advisor/cli.py` or `src/llm_gateway_advisor/__main__.py` | cli/config             | file-I/O + batch validation        | No CLI entrypoint exists yet.                    |
| `docs/claude-code-smoke.md`                                               | docs/operator workflow | request-response + streaming smoke | No operator smoke guide exists yet.              |

## Metadata

**Analog search scope:** `src/llm_gateway_advisor`, `tests`, `config`, `README.md`  
**Files scanned:** 45+ source/test/config/docs paths listed; 16 analog files read  
**Pattern extraction date:** 2026-06-03
