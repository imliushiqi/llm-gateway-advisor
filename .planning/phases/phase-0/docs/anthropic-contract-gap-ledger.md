# Anthropic Contract Gap Ledger

Purpose: record the Anthropic-compatible protocol facts that Phase 0 drafts rely on, while separating verified project requirements from assumed external details and open gaps. This ledger is a planning artifact only; it does not implement a gateway, real adapter, or SSE endpoint.

## Status Legend

- `Status: verified` means verified from project-owned planning docs or previously cited research evidence.
- `Status: assumed` means reasonable for an Anthropic Messages-compatible draft but not revalidated from official Anthropic docs in this environment.
- `Status: gap` means implementation must revalidate or decide before treating the detail as final.

## Minimum Request Fields

### Endpoint and Method

- Field/event: `POST /v1/messages`
- Status: verified
- Source notes: `.planning/PROJECT.md` and `.planning/REQUIREMENTS.md` define the v1 ingress as Anthropic Messages API-compatible `POST /v1/messages` for R1.
- Planning consequence: Phase 1 can design one ingress route around this path, but must still validate exact provider compatibility details before production release.

### Model Selection

- Field/event: `model`
- Status: assumed
- Source notes: provider model routing is required by project scope, but exact Anthropic request field validation was not reverified because official Anthropic docs remain a known gap.
- Planning consequence: drafts may include `model` as required for Phase 1 config and request examples, with validation rules kept provisional.

### Conversation Messages

- Field/event: `messages[]` with ordered role/content entries
- Status: assumed
- Source notes: R10 requires preserving roles and content block order in the canonical transcript; Anthropic-compatible message field details must be revalidated.
- Planning consequence: all transcript and adapter drafts must preserve ordering and roles, but exact allowed roles remain provisional.

### Content Blocks

- Field/event: content blocks with `type`, text/tool-related payloads, IDs where present, and `tool_use_id` relationships
- Status: assumed
- Source notes: R10 explicitly requires preserving block type, IDs, and `tool_use_id`; exact external block schema is not fully verified in this environment.
- Planning consequence: Phase 1 should normalize blocks losslessly where possible and reject/flag unsupported block types only after official contract validation.

### Stream Toggle

- Field/event: `stream: true|false`
- Status: assumed
- Source notes: R2 and R3 require non-streaming and SSE streaming paths; exact Anthropic request toggle spelling is not reverified.
- Planning consequence: API drafts can use `stream` as the project-owned switch, with a gap note requiring official revalidation.

### Advisor Fixture Marker

- Field/event: `fixture_id:` in planning examples/tests
- Status: verified
- Source notes: PLAN-01 verification requires API draft traceability to `fixture_id:` and R22 golden contract tests.
- Planning consequence: fixture identifiers are project-owned testing metadata, not external API fields, and must not leak into production request contracts unless explicitly scoped for test mode.

## Minimum Non-Streaming Response Fields

### Message Identity and Type

- Field/event: response `id` and message object type
- Status: assumed
- Source notes: IDs must be preserved per R10; exact response envelope naming is unverified.
- Planning consequence: canonical transcript should carry stable IDs where present and allow generated gateway IDs only when the upstream/provider response lacks one.

### Role and Content

- Field/event: assistant role plus ordered content blocks
- Status: assumed
- Source notes: role and content block preservation are verified project requirements; external response shape remains provisional.
- Planning consequence: adapter outputs must preserve content order before ingress formats the final response.

### Stop Reason

- Field/event: `stop_reason`
- Status: assumed
- Source notes: R10 requires stop_reason preservation; exact values need official revalidation.
- Planning consequence: drafts may define normalized stop reason handling but should include an unknown/other bucket until provider-specific values are verified.

### Usage Metadata

- Field/event: `usage` metadata including input/output token counts and provider-specific raw fields
- Status: assumed
- Source notes: R10 requires usage metadata preservation and R20 later requires usage/cost aggregation; exact Anthropic usage field names remain provisional.
- Planning consequence: canonical usage metadata must keep normalized counts plus raw provider usage for auditability.

## Streaming Event Names and Shapes

### SSE Transport Framing

- Field/event: `text/event-stream` with ordered named events and data payloads
- Status: verified
- Source notes: R3 and R9 require consumable SSE event sequences and correct event order; research confirms FastAPI/Starlette streaming candidates but does not lock implementation.
- Planning consequence: Phase 0 drafts must define event ordering invariants independent of the eventual Python/ASGI helper.

### Message Lifecycle Events

- Field/event: message start, content block start/delta/stop, message delta, message stop
- Status: assumed
- Source notes: these names reflect common Anthropic-compatible streaming concepts but were not revalidated from official docs in this environment.
- Planning consequence: fixtures may use these as provisional event families; Phase 1 must rerun official docs validation before locking exact event names.

### Advisor Hold/Resume Markers

- Field/event: gateway-owned hold/resume planning states around advisor orchestration
- Status: verified
- Source notes: R7/R9 planning requires hold/resume semantics, but PLAN-01 scope only drafts contracts and does not implement streaming.
- Planning consequence: these markers are internal state-machine concepts; external SSE output must remain compatible and ordered.

### Stream Terminal Event

- Field/event: final completion/stop event and final usage metadata
- Status: assumed
- Source notes: R3/R9 require a consumable ending; exact Anthropic terminal event shape is unverified.
- Planning consequence: drafts should require one unambiguous terminal condition and preserve usage when available.

## Stop Reasons

- Field/event: stop reason values such as normal end, max token limit, tool use, and error/interruption categories
- Status: gap
- Source notes: R10 requires stop_reason preservation, but exact official value set was not verified.
- Planning consequence: implementation must maintain an allowlist only after revalidation; Phase 0 drafts use provisional normalized categories.

## Usage Fields

- Field/event: input tokens, output tokens, cache/read/write or provider-specific accounting details
- Status: gap
- Source notes: project docs require usage metadata preservation and later aggregation, but exact provider usage fields are not verified.
- Planning consequence: adapter and transcript contracts must include both normalized totals and raw usage metadata to avoid losing data during later cost-control work.

## Error and Refusal Surface

- Field/event: normalized API error shape and provider error mapping
- Status: verified
- Source notes: R4 is in requirements, and R14 includes error normalization behind the adapter boundary.
- Planning consequence: Phase 1 can define gateway-owned error envelopes, but exact external Anthropic error schema remains a separate compatibility gap.

## Open Gaps Before Implementation

1. Revalidate official Anthropic Messages request, response, stream event, stop_reason, and usage field details from an allowed network/quota environment.
2. Decide whether gateway-owned advisor hold/resume states are observable only in logs/fixtures or represented by compatible SSE event sequences.
3. Define fixture families for non-streaming, normal streaming, tool-use streaming, advisor hold/resume, and provider error normalization before runtime implementation.
