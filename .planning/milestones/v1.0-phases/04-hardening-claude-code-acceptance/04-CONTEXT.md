# Phase 4: Hardening + Claude Code Acceptance - Context

**Gathered:** 2026-06-03T00:00:00Z
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 4 hardens the existing advisor-orchestrating gateway so it is safe and diagnosable enough for pre-release local use with Claude Code. The phase covers strict auth/header allowlist behavior, stronger secret redaction, provider target controls for URL/model/route selection, error taxonomy hardening, dry-run config validation, and a documented Claude Code setup + smoke acceptance path.

This phase is **not** a generic provider routing expansion, not durable security/audit storage, not a broad automation/tooling phase, and not a relaxation of the already-locked config-owned routing model. It should strengthen and verify the existing narrow path rather than expand scope.

</domain>

<decisions>
## Implementation Decisions

### Header and Auth Allowlist Boundary

- **D-01:** Phase 4 should enforce a **minimum-forwarding** posture by default: only explicitly allowlisted request headers/auth values may be forwarded upstream.
- **D-02:** The gateway should behave like a strict boundary, not a permissive compatibility shim; anything not explicitly permitted should be dropped before provider calls.
- **D-03:** Any future route-specific exceptions should be explicit config additions, not implied passthrough.
- **D-04:** The planner should preserve the existing config-owned routing model while making allowlist enforcement real in the provider forwarding path.

### Secret Redaction Boundary

- **D-05:** Phase 4 should use **broad redaction** rather than only masking obvious secret keys.
- **D-06:** Logs, errors, and observability payloads should redact credentials, API keys, bearer tokens, authorization values, and sensitive URL query parameters.
- **D-07:** Provider-specific error fragments or nested context that may leak credentials should also be covered by the redaction policy.
- **D-08:** Redaction should still preserve non-sensitive structural context so operators can diagnose failures without exposing secrets.

### Provider URL / Model / Route Controls

- **D-09:** Provider target selection should be **fully locked to static config**.
- **D-10:** Clients continue to send only opaque gateway model aliases; they must not override provider base URL, provider type, route target, or upstream model at request time.
- **D-11:** Reachable provider/model pairs should come only from declared config routes, not free-form passthrough fields.
- **D-12:** Phase 4 should turn the existing “routing authority belongs to gateway config” principle into explicit validation and enforcement behavior.

### Claude Code Smoke Acceptance

- **D-13:** R25 should be satisfied by a **minimal but complete** operator-facing acceptance path.
- **D-14:** The smoke guide should cover: gateway setup/configuration, starting the service, pointing Claude Code at the gateway, one non-stream smoke request, one streaming/advisor smoke request, and one expected safe failure-path check.
- **D-15:** The acceptance path should stay narrow and realistic for local operators; it does not need to become a broad automation framework in this phase.
- **D-16:** Existing fixture-backed happy paths and the current `/v1/messages` route should be reused where possible so the smoke path aligns with actual contract-tested behavior.

### Error Taxonomy and Validation Direction

- **D-17:** Error hardening in this phase should prioritize a more consistent gateway-owned taxonomy at ingress, while still allowing provider-specific detail to remain internal for diagnosis.
- **D-18:** Dry-run config validation should be an explicit workflow/entrypoint, not merely implicit validation during normal app startup.
- **D-19:** The planner may keep budget control focused on observability/metadata and normalized error/reporting behavior unless a tiny hard guard is necessary; this discussion did not expand Phase 4 into a broad policy engine.

### Claude's Discretion

- Planner may choose exact config field names, CLI/module entrypoint names for dry-run validation, exact normalized error-code names, and precise test/doc structure, as long as the implementation preserves minimum forwarding, broad redaction, config-locked provider targets, and the minimal-complete Claude Code smoke path.

</decisions>

<canonical_refs>

## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Product and Phase Scope

- `.planning/PROJECT.md` — product boundary, v1 scope, and the locked principles around config-owned routing, adapter boundaries, observability, and Claude Code-first acceptance.
- `.planning/REQUIREMENTS.md` — Phase 4 requirement traceability, especially R4, R16, R17, R18, R19, R20, R21, R22, R24, and R25.
- `.planning/ROADMAP.md` — Phase 4 goals, deliverables, exit criteria, and dependency notes.
- `.planning/STATE.md` — current snapshot and implementation-risk framing before Phase 4 hardening work.

### Prior Locked Decisions

- `.planning/phases/01-anthropic-messages-gateway-skeleton/01-CONTEXT.md` — config-owned routing, opaque model aliases, optional local auth baseline, fake-provider-first validation.
- `.planning/phases/02-streaming-advisor-orchestration-mvp/02-CONTEXT.md` — streaming/advisor orchestration boundary, client-visible compatibility rules, and internal-vs-public event separation.
- `.planning/phases/03-multi-turn-ledger-provider-adapters/03-CONTEXT.md` — process-local safe-state ledger, adapter registry gating, usage aggregation hooks, and explicit deferral of Phase 4 hardening.

### Existing Runtime Integration Points

- `src/llm_gateway_advisor/config/settings.py` — current config schema for routes, auth/header allowlist, and provider settings; likely home for target-control and validation hardening.
- `src/llm_gateway_advisor/ingress/messages.py` — ingress auth, request validation, route resolution, request context, and stream/non-stream branching.
- `src/llm_gateway_advisor/ingress/errors.py` — gateway-owned error envelope and sanitized exception mapping.
- `src/llm_gateway_advisor/observability/logging.py` — structured logging and current redaction behavior.
- `src/llm_gateway_advisor/services/messages.py` — non-streaming execution path and observability call sites.
- `src/llm_gateway_advisor/services/streaming.py` — streaming/advisor orchestration flow and stream-path observability call sites.
- `src/llm_gateway_advisor/adapters/base.py` — adapter boundary primitives and provider error types.
- `src/llm_gateway_advisor/adapters/registry.py` — fail-closed adapter enablement and capability gating.
- `src/llm_gateway_advisor/adapters/anthropic.py` — Anthropic adapter integration point for provider control enforcement.
- `src/llm_gateway_advisor/adapters/openai_compatible.py` — secondary adapter integration point for provider control enforcement.
- `src/llm_gateway_advisor/ledger/session.py` — current safe-state ledger behavior; relevant if header or metadata forwarding touches request context.
- `src/llm_gateway_advisor/usage/aggregation.py` — usage/budget metadata hook foundations.

### Existing Docs and Operator Surface

- `config/gateway.example.yaml` — current example config and the main operator-facing source for route/provider settings.
- `README.md` — current top-level project entry; likely needs Phase 4 smoke/setup references or links.
- `docs/advisor-middleware.md` — conceptual advisor behavior reference; useful context when describing streaming/advisor smoke behavior.
- `docs/design-decisions-summary.md` — original product positioning and boundary summary.

### Existing Tests and Acceptance Anchors

- `tests/test_auth_and_errors.py` — current auth and error behavior coverage.
- `tests/test_logging_redaction.py` — current redaction contract coverage.
- `tests/test_config_settings.py` — config settings validation coverage.
- `tests/test_adapter_registry.py` — adapter registry and fail-closed enablement behavior.
- `tests/test_phase01_observability_contract.py` — structured observability contract baseline.
- `tests/test_streaming_contract.py` — public streaming contract and ordering expectations.
- `tests/test_advisor_orchestration.py` — advisor orchestration flow coverage.
- `tests/test_session_ledger.py` — safe-state ledger guarantees.
- `tests/test_usage_aggregation.py` — usage aggregation behavior.
- `tests/test_anthropic_adapter_contract.py` — Anthropic adapter contract expectations.
- `tests/test_litellm_openai_compatible_adapter_contract.py` — secondary adapter contract expectations.
- `tests/fixtures/messages/` — fixture-backed non-stream request/response anchors for smoke-path alignment.
- `tests/fixtures/streaming/` — fixture-backed streaming/advisor anchors for smoke-path alignment.

</canonical_refs>

<code_context>

## Existing Code Insights

### Reusable Assets

- `src/llm_gateway_advisor/ingress/messages.py` already centralizes auth, validation, route resolution, request IDs, and stream/non-stream branching.
- `src/llm_gateway_advisor/ingress/errors.py` already provides a gateway-owned sanitized error envelope instead of raw provider exceptions.
- `src/llm_gateway_advisor/observability/logging.py` plus `tests/test_logging_redaction.py` already define a structured redaction/logging baseline.
- `src/llm_gateway_advisor/adapters/registry.py` plus `tests/test_adapter_registry.py` already provide fail-closed adapter enablement and capability gates.
- `src/llm_gateway_advisor/usage/aggregation.py` and `src/llm_gateway_advisor/ledger/session.py` already provide safe-state and budget/usage metadata foundations that Phase 4 can harden without changing product scope.

### Established Patterns

- Config owns routing and provider exposure; the client-visible `model` is an opaque gateway alias.
- Provider-specific behavior stays behind adapters and registry gates rather than leaking into ingress logic.
- Preflight validation and rejection happen before provider calls.
- Tests are fixture-first, local, and network-free where possible.
- Safety posture already prefers sanitization and bounded internal state over raw passthrough.

### Integration Points

- Header/auth allowlist enforcement should connect ingress request handling to adapter request construction without exposing raw passthrough by default.
- Provider URL/model/route controls should land in config validation plus adapter construction paths.
- Error taxonomy normalization should extend the existing ingress error mapping and adapter normalization seams.
- Dry-run validation should likely build on existing settings loading and adapter registry wiring.
- Claude Code smoke acceptance should reuse the existing `/v1/messages` ingress path and fixture-backed happy paths as operator guidance anchors.

### Creative Options

- Smallest-change enforcement path: forward only a sanitized explicit header subset via adapter metadata rather than broad raw-header plumbing.
- Dry-run validation can be a thin explicit command/module that loads config, checks route/provider references, and exits without network calls.
- Provider target controls can stay alias-centric by validating that every reachable provider/model pair is explicitly declared in config.
- Smoke documentation can stay narrow: one configured alias, one non-stream request, one streaming/advisor request, one expected sanitized failure case.

</code_context>

<specifics>
## Specific Ideas

- Preferred hardening posture: gateway behaves more like a strict boundary than a permissive compatibility layer.
- Preferred redaction posture: broad redaction that includes URL query params and provider-specific nested error fragments, while still preserving non-sensitive structure.
- Preferred provider control posture: static config fully determines provider base URL, route target, and model reachability.
- Preferred R25 completion shape: a minimal-but-complete Claude Code operator path covering setup, non-stream success, streaming/advisor success, and one safe expected failure check.
- Current implementation gap noted during scout: `auth_header_allowlist` exists in config shape, but provider forwarding enforcement is not yet a real integration boundary.
- Current implementation gap noted during scout: there is no clear dry-run config validation entrypoint or Claude Code smoke/setup artifact yet.

</specifics>

<deferred>
## Deferred Ideas

- Broader model passthrough or request-time provider overrides — out of scope because Phase 4 strengthens config-owned routing rather than relaxing it.
- Large automation framework for acceptance beyond the minimal-complete smoke path — deferred unless planning finds a tiny helper necessary.
- Broad budget-policy engine or complex enforcement DSL — outside the decisions captured here; Phase 4 may harden observability and basic validation without expanding into a full policy platform.
- Generic multi-provider compatibility expansion — belongs to later phases, not this hardening pass.

</deferred>

---

_Phase: 4-Hardening + Claude Code Acceptance_
_Context gathered: 2026-06-03T00:00:00Z_
