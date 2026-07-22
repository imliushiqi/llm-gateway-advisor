# API Contract Draft

Purpose: define the project-owned draft contract for Anthropic Messages-compatible `POST /v1/messages` before Phase 1 implementation. This document is a protocol-spike artifact only and does not implement a runtime gateway, real provider adapter, or SSE endpoint.

## Traceability

| Requirement | Draft coverage                                                                           |
| ----------- | ---------------------------------------------------------------------------------------- |
| R1          | Defines `POST /v1/messages` ingress boundary and request/response envelope expectations. |
| R3          | Defines SSE streaming response expectations and event ordering constraints.              |
| R9          | Captures event order invariants for normal stream and advisor hold/resume planning.      |
| R22         | Names fixture families and `fixture_id:` examples for golden contract tests.             |

## Contract Certainty

All external Anthropic-compatible fields below inherit certainty from `.planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md`:

- Endpoint/path is `Status: verified` from project requirements.
- Field-level request/response/event details are `Status: assumed` or `Status: gap` until official Anthropic docs are revalidated.
- Gateway-owned fixture metadata such as `fixture_id:` is project-owned and test-only.

## Endpoint

- Method/path: `POST /v1/messages`
- Request content type: JSON request body.
- Response modes:
  - Non-streaming when `stream` is absent or false according to the final validated compatibility rules.
  - Streaming when `stream` is true according to the final validated compatibility rules.
- Scope: v1 Anthropic Messages-compatible ingress for Claude Code first.

## Request Envelope Draft

### Required for Phase 1 Drafting

```yaml
model: provider-visible model or gateway route alias
messages:
  - role: user|assistant|tool|system-equivalent-provisional
    content:
      - type: text|tool_use|tool_result|provider-specific-provisional
        text: optional text payload
        id: optional provider/content block id
        tool_use_id: required when linking tool result to tool use
max_tokens: provisional required/optional pending official validation
stream: false
```

### Optional or Provisional Fields

- `system`: provisional until official field shape is revalidated.
- `tools`: allowed for advisor-tool injection planning, but official schema compatibility is intentionally not guaranteed in v1.
- `metadata`: allowed only if gateway validation explicitly permits it.
- Provider-specific parameters: rejected or placed behind adapter/config allowlists, not passed through by default.

## Non-streaming Response Shape

Non-streaming responses should preserve normalized message semantics and raw provider details needed for later auditing.

```yaml
id: provider message id or gateway-generated id
type: message-provisional
role: assistant
content:
  - type: text|tool_use|tool_result|unknown-provisional
    text: optional text payload
    id: optional content block id
    tool_use_id: optional tool relationship id
stop_reason: normalized stop reason plus raw value when available
usage:
  input_tokens: normalized integer when available
  output_tokens: normalized integer when available
  raw_provider_usage: preserved provider usage metadata
```

Rules:

1. Preserve content block order exactly as received or constructed.
2. Preserve IDs and `tool_use_id` relationships when present.
3. Preserve `stop_reason` and usage metadata even when the normalized value is unknown.
4. Do not expose unredacted provider secrets or unallowlisted provider parameters in response metadata.

## Streaming Response and Event Framing

Streaming responses use SSE semantics with `text/event-stream` framing and ordered named events. Exact event names remain provisional until the ledger gaps are closed.

### Provisional Event Families

```text
message_start
content_block_start
content_block_delta
content_block_stop
message_delta
message_stop
error
```

### Event Data Expectations

Each event payload should carry enough information to update the canonical transcript deterministically:

- message id or stream correlation id
- block index for content block events
- block type for block starts
- delta payload for delta events
- `tool_use_id` when a tool result or advisor result relationship is represented
- `stop_reason` and `usage` on terminal or final delta events when available

## Event Ordering Invariants

1. `message_start` precedes content block and message delta events.
2. `content_block_start` for a block precedes deltas for that block.
3. `content_block_stop` follows all deltas for that block.
4. Advisor hold/resume does not reorder already-emitted executor events.
5. Advisor result injection must appear in transcript order before resumed executor output that depends on it.
6. One terminal event closes the stream; no content events may follow terminal completion.
7. Error events must produce a consumable terminal state and preserve normalized error metadata.

## Advisor Hold/Resume Planning Contract

Gateway-owned advisor orchestration may pause executor processing internally, run an advisor non-streaming subcall, inject advisor result/history into the canonical transcript, then resume executor streaming. The public stream contract must stay consumable and ordered. Whether internal hold/resume markers appear only in observability or also in test fixtures is a Phase 0/Phase 2 fixture decision, not a runtime implementation in this plan.

## Golden Fixture Families

- `fixture_id: non_stream_text_minimal` covers basic `stream=false` request/response.
- `fixture_id: stream_text_minimal` covers ordered text deltas and terminal usage.
- `fixture_id: stream_tool_use_with_advisor_hold` covers tool use, advisor hold/resume planning, and resumed output ordering.
- `fixture_id: provider_error_normalized` covers adapter error mapping into a gateway-owned error shape.
- `fixture_id: unknown_stop_reason_preserved` covers raw stop reason preservation.

## Known Gaps from Ledger

- Official request field requirements and optional fields need revalidation.
- Official streaming event names, event payload shapes, and terminal event semantics need revalidation.
- Official stop reason and usage field value sets need revalidation.
- Exact behavior-equivalent advisor tool shape is intentionally not full official schema compatibility in v1.

## Phase 0 Non-Implementation Boundary

This draft defines shapes, constraints, and examples only. It does not create route handlers, provider clients, streaming code, middleware, or production test runners.
