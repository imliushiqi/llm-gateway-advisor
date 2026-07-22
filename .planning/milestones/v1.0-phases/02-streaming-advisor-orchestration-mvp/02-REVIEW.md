---
phase: 02-streaming-advisor-orchestration-mvp
reviewed: 2026-06-02T12:00:00Z
depth: standard
files_reviewed: 13
files_reviewed_list:
  - src/llm_gateway_advisor/adapters/fake.py
  - src/llm_gateway_advisor/ingress/messages.py
  - src/llm_gateway_advisor/observability/logging.py
  - src/llm_gateway_advisor/services/streaming.py
  - tests/conftest.py
  - tests/fixtures/streaming/stream-advisor-failure.json
  - tests/fixtures/streaming/stream-text-minimal.json
  - tests/fixtures/streaming/stream-tool-use-advisor-hold.json
  - tests/test_advisor_orchestration.py
  - tests/test_auth_and_errors.py
  - tests/test_logging_redaction.py
  - tests/test_streaming_contract.py
  - tests/test_streaming_fixtures.py
findings:
  critical: 1
  warning: 4
  info: 3
  total: 8
status: issues_found
---

# Phase 2: Code Review Report

**Reviewed:** 2026-06-02T12:00:00Z
**Depth:** standard
**Files Reviewed:** 13
**Status:** issues_found

## Summary

Reviewed 13 files comprising the streaming + advisor orchestration MVP: a streaming orchestration state machine, an SSE-capable HTTP ingress, fixture-backed fake provider adapter, structured logging with redaction, and comprehensive test suites with fixture files.

The streaming state machine in `services/streaming.py` is well-structured with correct state transitions and proper error propagation. The fixture system is thorough and covers text passthrough, advisor hold/resume, and advisor failure scenarios.

One security issue was found (timing-unsafe auth comparison), along with several code quality and robustness concerns.

## Critical Issues

### CR-01: Timing-unsafe authentication token comparison

**File:** `src/llm_gateway_advisor/ingress/messages.py:148`
**Issue:** The `_require_gateway_auth` function compares the Authorization header against the expected bearer token using Python's `!=` operator (`if authorization != expected`). Standard string comparison short-circuits on the first mismatched byte, enabling timing side-channel attacks to extract the gateway token character-by-character. Even for a local gateway, this is a security vulnerability because the token protects access to the advisor/executor LLM calls.
**Fix:**

```python
import hmac

def _require_gateway_auth(settings: Any, authorization: str | None, request_id: str) -> None:
    if settings.gateway_token is None:
        return
    expected = f"Bearer {settings.gateway_token}"
    if not hmac.compare_digest(authorization or "", expected):
        raise GatewayError(
            error_type=AUTHENTICATION_ERROR,
            message="Authentication failed.",
            status_code=401,
            request_id=request_id,
        )
```

## Warnings

### WR-01: Double file I/O and JSON parse in `_load_fixture`

**File:** `src/llm_gateway_advisor/adapters/fake.py:129-137`
**Issue:** The `_load_fixture` method reads and parses every JSON file in the fixture directory at line 132 to find the matching `fixture_id`, then reads and parses the matched file again at line 137. This is wasteful I/O that also creates a subtle correctness risk: if the file changes between the two reads (unlikely in tests, but the pattern is still wrong), the second read could return different content than what was matched.
**Fix:** Return the already-parsed `data` from the matching iteration instead of re-reading:

```python
def _load_fixture(self) -> Mapping[str, Any]:
    for path in sorted(self.fixture_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("fixture_id") == self.fixture_id:
            return data
    raise self.normalize_error(ValueError(f"fixture_id not found: {self.fixture_id}"))
```

Note: This also removes the uniqueness check (`len(matches) != 1`). If uniqueness is required, accumulate matches and check after the loop.

### WR-02: `complete_input` property can raise unhandled `json.JSONDecodeError` at call sites beyond `orchestrate_stream`

**File:** `src/llm_gateway_advisor/services/streaming.py:49-52`
**Issue:** The `AdvisorToolBlock.complete_input` property calls `json.loads(self.partial_json)` which raises `json.JSONDecodeError` on malformed input. While `orchestrate_stream` catches this (line 185), the property has no docstring or type hint indicating it can raise. Any future caller accessing `complete_input` without a try/except will crash. The property silently transforms a potentially recoverable state into an exception.
**Fix:** Either add a `@throws` docstring note, or change to a method with explicit error handling:

```python
@property
def complete_input(self) -> Any:
    """Return the complete JSON input for the advisor invocation.

    Raises:
        json.JSONDecodeError: If accumulated partial_json is not valid JSON.
    """
    return json.loads(self.partial_json)
```

### WR-03: `streaming_client_factory` mutates shared settings object

**File:** `tests/conftest.py:126`
**Issue:** The `streaming_client_factory` fixture mutates `settings.routes[MODEL_ALIAS].advisor.provider` to `"fake-advisor"` on every call. Since `settings` is a function-scoped fixture, this works for sequential test execution, but if tests were ever run concurrently or if a test called the factory multiple times with different expectations, the mutation would cause subtle failures. The mutation also makes the factory's behavior non-obvious to readers.
**Fix:** Create a copy of the route config or create a fresh Settings for each factory call:

```python
@pytest.fixture
def streaming_client_factory(settings: Settings, streaming_fixture_dir: Path, message_fixture_dir: Path):
    def build(executor_fixture_id: str, advisor_fixture_id: str = "non_stream_text_minimal") -> TestClient:
        route = settings.routes[MODEL_ALIAS]
        modified_route = RouteConfig(
            executor=ProviderEndpoint(provider="fake", model=route.executor.model),
            advisor=ProviderEndpoint(provider="fake-advisor", model=route.advisor.model),
        )
        modified_settings = Settings(
            routes={MODEL_ALIAS: modified_route},
            providers=settings.providers,
        )
        # ... use modified_settings
    return build
```

### WR-04: Usage payload in SSE events may serialize `None` token counts

**File:** `src/llm_gateway_advisor/ingress/messages.py:136-140`
**Issue:** `_stream_event_payload` serializes `event.usage` into the SSE payload without filtering `None` values from the token counts. `AdapterUsage` fields default to `None`, so a client could receive `{"usage": {"input_tokens": null, "output_tokens": null, "total_tokens": null}}`, which is ambiguous -- the client cannot distinguish "zero tokens" from "unknown tokens". This violates the Anthropic Messages API contract where usage fields are expected to be integers.
**Fix:**

```python
if event.usage is not None:
    usage_payload = {}
    if event.usage.input_tokens is not None:
        usage_payload["input_tokens"] = event.usage.input_tokens
    if event.usage.output_tokens is not None:
        usage_payload["output_tokens"] = event.usage.output_tokens
    if event.usage.total_tokens is not None:
        usage_payload["total_tokens"] = event.usage.total_tokens
    if usage_payload:
        payload["usage"] = usage_payload
```

## Info

### IN-01: Test assertion coupled to Python dict string representation

**File:** `tests/test_advisor_orchestration.py:139`
**Issue:** The assertion `assert advisor.calls[0].messages == [{"role": "user", "content": "{'question': 'first second'}"}]` depends on Python's `str(dict)` output using single quotes. This is an implementation detail of CPython's dict repr that could theoretically change or differ under alternative Python implementations. Using `json.dumps` for the comparison would be more robust.
**Fix:** Use JSON for the expected value: `content=json.dumps({"question": "first second"})` or compare the parsed dict instead.

### IN-02: `_render_sse` is fragile for non-dict data values

**File:** `src/llm_gateway_advisor/ingress/messages.py:108-118`
**Issue:** `_render_sse` calls `json.dumps(data, ...)` on `event.data`. While currently always called with dict data (from `_stream_event_payload`), the function accepts `ServerSentEvent` whose `data` field can be any type. If `data` is a string, `json.dumps` would double-quote it, producing invalid SSE. Adding a guard or documenting the contract would prevent future misuse.
**Fix:** Add a comment or type narrowing:

```python
def _render_sse(event: ServerSentEvent) -> str:
    # Precondition: event.data must be a dict (from _stream_event_payload)
    ...
```

### IN-03: Unused variable `matches` pattern in `_load_fixture`

**File:** `src/llm_gateway_advisor/adapters/fake.py:130-136`
**Issue:** The `matches` list is accumulated across all fixture files, then checked for length exactly 1. If there were two fixtures with the same `fixture_id`, the error message would say "not found or ambiguous" but the actual problem would be "ambiguous" (two matches), not "not found." The error message is slightly misleading. This is a minor clarity issue.

---

_Reviewed: 2026-06-02T12:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
