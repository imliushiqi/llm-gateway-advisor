# Canonical Transcript Model Draft

Purpose: define the canonical transcript model used by ingress, advisor orchestration, provider adapters, and golden fixtures. This is a planning artifact only; it does not implement transcript storage, runtime state, adapters, or streaming code.

## Traceability

| Requirement | Draft coverage                                                                                           |
| ----------- | -------------------------------------------------------------------------------------------------------- |
| R10         | Preserves roles, content block order, block type, IDs, `tool_use_id`, `stop_reason`, and usage metadata. |
| R9          | Defines stream-to-transcript ordering invariants needed after advisor hold/resume.                       |
| R13/R14     | Provides normalized entities consumed and produced by provider adapters.                                 |

## Core Entities

### CanonicalTranscript

```yaml
transcript_id: gateway correlation id
turns:
  - CanonicalTurn
usage_summary:
  executor: CanonicalUsage
  advisor: CanonicalUsage
metadata:
  fixture_id: optional test-only id
  compatibility_status: verified|assumed|gap references
```

### CanonicalTurn

```yaml
turn_id: stable gateway id
role: user|assistant|tool|system-provisional|advisor-internal
content_blocks:
  - CanonicalContentBlock
stop_reason: CanonicalStopReason|null
usage_metadata: CanonicalUsage|null
source: client|executor_provider|advisor_provider|gateway
```

### CanonicalContentBlock

```yaml
block_id: provider id or gateway-generated id
block_index: integer preserving content block order
block_type: text|tool_use|tool_result|unknown-provisional
text: optional text payload
tool_name: optional tool name
tool_use_id: optional relationship id
raw_provider_type: optional redacted provider block type
metadata: redacted gateway/provider metadata
```

### CanonicalStopReason

```yaml
normalized: end_turn|max_tokens|tool_use|error|unknown
raw: original provider stop_reason when available
certainty: verified|assumed|gap
```

### CanonicalUsage

```yaml
input_tokens: integer|null
output_tokens: integer|null
total_tokens: integer|null
raw_provider_usage: redacted object|null
source: executor|advisor|gateway
```

## Field Semantics

- roles: normalized participant labels used by gateway logic; exact external role names remain provisional where the ledger marks them assumed/gap.
- content block order: `block_index` is authoritative and must be stable across request normalization, adapter calls, stream updates, and response formatting.
- block type: normalized into known values with `unknown-provisional` preserving raw provider type when validation is incomplete.
- IDs: provider IDs are preserved when present; gateway-generated IDs must be stable within a request and traceable in fixtures.
- tool_use_id: links a tool result/advisor result back to the tool use block that requested it.
- stop_reason: stores both normalized and raw values so unverified provider values are not lost.
- usage metadata: stores normalized counts plus redacted raw provider usage for later cost/observability work.

## Ordering Invariants

1. Turns are append-only during a request except for completing an in-progress streaming assistant turn.
2. Content blocks within a turn are ordered by `block_index`; deltas may update a block but cannot move it.
3. A tool result or advisor result must reference an existing `tool_use_id` unless the transcript is explicitly marked invalid by validation.
4. Advisor-injected result/history appears before resumed executor output that semantically depends on it.
5. Stop reason attaches to the assistant/provider turn it terminates.
6. Usage metadata attaches to the provider call that produced it and may also roll up into transcript summaries.
7. Unknown or provisional external fields are preserved under redacted raw metadata rather than silently discarded.

## Streaming Event to Transcript Mapping

| Stream event family   | Transcript update                                                                     |
| --------------------- | ------------------------------------------------------------------------------------- |
| `message_start`       | Open or identify the in-progress assistant turn.                                      |
| `content_block_start` | Append a new `CanonicalContentBlock` with its `block_index` and block type.           |
| `content_block_delta` | Append text/delta data to the current block without changing prior block order.       |
| `content_block_stop`  | Mark the current content block complete.                                              |
| `message_delta`       | Update stop reason or other turn-level metadata when present.                         |
| `message_stop`        | Close the in-progress turn and attach terminal usage metadata when present.           |
| `error`               | Close the stream with normalized error state without emitting further content blocks. |

Exact event names are provisional when marked as assumed/gap in the contract gap ledger. The mapping intent is stable: stream events must produce deterministic transcript updates.

## Advisor Tool Relationships

1. Executor emits or returns a tool use block with `tool_name` matching the configured advisor tool and a stable `tool_use_id`.
2. Gateway recognizes the complete advisor invocation and performs a non-streaming advisor subcall in v1 planning.
3. Gateway appends an advisor-internal turn for auditability when needed.
4. Gateway appends or injects a tool result block referencing the original `tool_use_id`.
5. Executor resume sees a transcript where the advisor result is ordered before dependent assistant output.

## Usage Metadata Handling

- Executor provider usage and advisor provider usage remain separately attributable.
- Raw provider usage is redacted and retained because exact usage fields are a ledger gap.
- Missing usage is represented as null/unknown, not zero, unless a provider explicitly reports zero.
- Later budget/cost controls can aggregate from canonical usage without reading provider-specific raw response shapes.

## Validation Expectations for Later Golden Tests

- Preserve roles through request normalization and response formatting.
- Preserve content block order across streaming deltas.
- Preserve block type, IDs, and `tool_use_id` relationships in advisor scenarios.
- Preserve `stop_reason` and usage metadata even when raw values are unknown.
- Reject or flag tool results that reference missing tool use IDs.
- Verify resumed streaming output follows advisor result injection in transcript order.

## Certainty and Ledger Links

- R10 fields are verified project requirements.
- External event names, exact stop reason values, and provider usage field names remain provisional per `.planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md`.
- Provider adapter outputs should cite the same certainty tags so transcript behavior does not pretend unverified external details are final.

## Phase 0 Non-Implementation Boundary

This document defines model semantics and invariants only. It does not create runtime storage, schema files, database tables, adapter code, or SSE handling.
