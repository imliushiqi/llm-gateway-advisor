# Provider Adapter Interface Draft

Purpose: define the normalized provider adapter boundary for Phase 1+ planning. This draft keeps provider-specific SDK, transport, retry, and event semantics below the adapter boundary so ingress and advisor orchestration can stay provider-agnostic.

## Traceability

| Requirement | Draft coverage                                                                                                                |
| ----------- | ----------------------------------------------------------------------------------------------------------------------------- |
| R13         | All provider calls cross this adapter boundary instead of appearing in ingress/orchestrator code.                             |
| R14         | Adapter v1 covers non-streaming messages, streaming messages, capability metadata, usage extraction, and error normalization. |
| R10         | Adapter outputs feed the canonical transcript model without losing roles, IDs, stop reasons, or usage metadata.               |

## Boundary Rule

Ingress and orchestration may know only normalized request, response, event, capability, usage, and error types. Provider-specific request parameters, SDK clients, auth headers, base URL handling, pagination, retry quirks, and raw streaming chunk formats stay below the adapter boundary.

## Draft Interface Shape

```python
class ProviderAdapter:
    def capabilities(self) -> AdapterCapabilities: ...
    def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse: ...
    def stream(self, request: AdapterMessageRequest) -> Iterable[AdapterStreamEvent]: ...
    def extract_usage(self, raw: object) -> AdapterUsage: ...
    def normalize_error(self, error: Exception | object) -> AdapterError: ...
```

This pseudocode names contract responsibilities only. It is not a committed Python implementation or final technology choice.

## Draft Types

### AdapterMessageRequest

- `request_id`: gateway correlation id.
- `model`: configured provider model or route alias resolved before adapter call.
- `messages`: canonical transcript-derived message list.
- `tools`: behavior-equivalent advisor tool definitions when enabled.
- `stream`: boolean request mode.
- `metadata`: gateway-owned metadata allowed by config.
- `raw_compat`: optional provisional compatibility fields explicitly allowed by config.

### AdapterMessageResponse

- `message_id`: provider id or gateway id.
- `role`: normalized assistant role.
- `content_blocks`: ordered normalized content blocks.
- `stop_reason`: normalized value plus raw provider stop reason.
- `usage`: `AdapterUsage`.
- `raw_response_ref`: opaque reference or redacted raw metadata for debugging.

### AdapterStreamEvent

- `event_type`: normalized stream event family.
- `message_id`: optional message correlation id.
- `block_index`: optional content block index.
- `block_type`: optional content block type.
- `delta`: normalized delta payload.
- `tool_use_id`: optional tool relationship id.
- `stop_reason`: optional terminal stop reason.
- `usage`: optional usage metadata.
- `raw_event_ref`: redacted provider event reference.

### AdapterCapabilities

- `supports_non_streaming_messages`: true/false.
- `supports_streaming_messages`: true/false.
- `supports_tool_use_blocks`: true/false/provisional.
- `supports_usage_metadata`: true/false/partial.
- `supports_error_normalization`: true/false.
- `provider_family`: opaque provider classification for logs and conformance tests.

### AdapterUsage

- `input_tokens`: normalized count when available.
- `output_tokens`: normalized count when available.
- `total_tokens`: normalized count when available.
- `raw_provider_usage`: redacted raw usage metadata.
- `cost_metadata`: optional later-use metadata, not required for Phase 1.

### AdapterError

- `kind`: gateway-owned error category.
- `status_code`: HTTP-facing status candidate.
- `retryable`: boolean or unknown.
- `message`: sanitized client-safe message.
- `provider_code`: redacted raw provider code when safe.
- `raw_error_ref`: internal redacted diagnostic reference.

## Required Adapter Methods by R14

### non-streaming messages

`complete()` accepts `AdapterMessageRequest(stream=False)` and returns one `AdapterMessageResponse`. It must preserve content block order, IDs, `tool_use_id`, stop reason, and usage metadata.

### streaming messages

`stream()` accepts `AdapterMessageRequest(stream=True)` and yields ordered `AdapterStreamEvent` values. It must not expose provider-native chunk shapes above the boundary.

### capability metadata

`capabilities()` returns a stable capability object that the gateway can use for validation, routing, and fixture conformance checks.

### usage extraction

`extract_usage()` converts provider-specific usage surfaces into `AdapterUsage` while preserving redacted raw usage metadata for later audit and cost work.

### error normalization

`normalize_error()` converts provider-specific exceptions and error payloads into `AdapterError` without leaking secrets, raw headers, or unallowlisted provider details.

## Provider-Specific Behavior Below the Boundary

The following remain adapter-internal:

- SDK client construction and authentication.
- Provider base URL handling and API versions.
- Raw request/response parameter naming.
- Raw SSE chunk/event parsing.
- Provider retry/backoff quirks.
- Provider-specific stop reason and usage field names.
- LiteLLM-specific or Anthropic-specific abstractions if those candidates are used later.

## Certainty and Ledger Links

- Endpoint/path and adapter boundary requirements are verified from project docs.
- Exact stream event names, stop reason values, and usage field sets remain provisional per the contract gap ledger.
- Adapter conformance tests should cite ledger status for every provider-visible field/event they assert.

## Phase 0 Non-Implementation Boundary

This document defines a seam and normalized type vocabulary. It does not create source files, install packages, instantiate clients, or implement a provider adapter.
