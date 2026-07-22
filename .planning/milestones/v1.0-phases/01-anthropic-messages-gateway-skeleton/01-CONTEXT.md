# Phase 1: Anthropic Messages Gateway Skeleton - Context

**Gathered:** 2026-06-01T12:59:07+08:00
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 1 delivers the narrow Anthropic Messages-compatible gateway skeleton for `POST /v1/messages`: non-streaming ingress, request/response normalization, provider config, basic auth, basic structured logging, basic error mapping, and a fake-provider-backed local test loop.

This phase is **not** the full streaming advisor orchestration MVP. Phase 1 must keep ingress and adapter boundaries clean enough for Phase 2 streaming/advisor work, but it should only implement the non-streaming skeleton required to make the gateway path testable.

</domain>

<decisions>
## Implementation Decisions

### Compatibility Boundary

- **D-01:** Phase 1 starts with a **Claude Code focused minimal compatibility set** for Anthropic Messages `POST /v1/messages`.
- **D-02:** The gateway should support the request fields and response shape needed for the local Claude Code non-streaming path first; it should not attempt full Anthropic Messages schema parity in Phase 1.
- **D-03:** Unknown or unsupported fields should be handled deliberately via consistent error behavior or explicit ignore rules documented by the planner, rather than accidental pass-through.
- **D-04:** Phase 1 should preserve clean seams for later streaming/advisor orchestration, but should not implement Phase 2 pause/hold/resume behavior.

### Provider Config and Routing

- **D-05:** Routing authority belongs to **gateway config**, not the coding agent.
- **D-06:** The coding agent is only allowed to pass a value through the Anthropic Messages `model` field; it does not directly choose provider internals.
- **D-07:** Phase 1 supports multiple named provider routes in config, including active configurations where executor and advisor use different provider/model pairs.
- **D-08:** The client-visible `model` value should be treated as an **opaque gateway alias** that resolves server-side to configured executor/advisor routes.
- **D-09:** Do **not** use client-visible composite model IDs such as `exec@glm-5.1#advisor@gpt-5.5` in Phase 1.
- **D-10:** Do not reserve `#` for externally visible model alias parsing; it is unsafe in URL, shell, config, and logging contexts.
- **D-11:** Do not reserve `@` as a gateway semantic separator; upstream provider model IDs may legitimately contain `@`, so using it as a gateway delimiter creates parsing collisions.
- **D-12:** Preferred Phase 1 gateway alias charset: lowercase letters, digits, `.`, `_`, and `-`, for example `glm51-with-gpt55-advisor` or `qwen35-with-opus48-advisor`.
- **D-13:** Example config shape to preserve during planning:

  ```yaml
  routes:
    glm51-with-gpt55-advisor:
      executor:
        provider: provider1
        model: glm-5.1
      advisor:
        provider: provider2
        model: gpt-5.5

    qwen35-with-opus48-advisor:
      executor:
        provider: provider1
        model: qwen-3.5
      advisor:
        provider: provider3
        model: claude-opus-4-8
  ```

### Gateway Auth

- **D-14:** Phase 1 auth should be local-development friendly: if no gateway token is configured, local requests may proceed without authentication.
- **D-15:** If a gateway token is configured, Phase 1 must require `Authorization: Bearer ...` and reject missing or invalid tokens consistently.
- **D-16:** Phase 1 should establish the auth hook and error behavior now, while leaving broader header allowlist and hardening work to later phases.

### Fake Provider and Tests

- **D-17:** Phase 1 fake provider should use **fixture replay** as the primary test strategy.
- **D-18:** JSON fixtures should define stable non-streaming request/response and basic error scenarios so local tests can replay deterministically.
- **D-19:** The fake provider should validate the ingress-to-adapter boundary without coupling tests to a real upstream provider.
- **D-20:** Scenario-stub behavior is not required for Phase 1 unless the planner finds it necessary for a minimal test harness; richer programmable stubs belong closer to Phase 2 streaming/advisor tests.

### Claude's Discretion

- Planner may choose exact validation libraries, file layout, and error-code names, as long as the implementation keeps the minimal compatibility boundary, config-owned routing, optional-token auth behavior, and fixture-replay testing strategy intact.

</decisions>

<canonical_refs>

## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Product and Phase Scope

- `.planning/PROJECT.md` — product boundary, v1 scope, and core constraints for advisor-orchestrating local gateway.
- `.planning/REQUIREMENTS.md` — requirement traceability, especially R1, R2, R4, R13, R21, and R23 for Phase 1.
- `.planning/ROADMAP.md` — Phase 1 goals, deliverables, exit criteria, and separation from Phase 2 streaming/advisor orchestration.
- `.planning/STATE.md` — current snapshot, active risks, and implementation-before-validation cautions.

### Phase 0 Contract Drafts

- `.planning/phases/phase-0/SUMMARY.md` — concise summary of viable decisions and unresolved caveats from the protocol spike.
- `.planning/phases/phase-0/docs/api-contract-draft.md` — draft `POST /v1/messages` request/response contract and fixture expectations.
- `.planning/phases/phase-0/docs/config-shape-draft.md` — initial provider/config shape, including route and model alias concepts.
- `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md` — adapter seam that keeps provider-specific behavior out of ingress/orchestrator code.

### Advisor and Original Design Context

- `docs/design-decisions-summary.md` — original product positioning and gateway workflow intent.
- `docs/advisor-middleware.md` — reference model for advisor behavior, native/fallback split, limits, context curation, and introspection design. Use as context only; Phase 1 should not implement full advisor orchestration.

</canonical_refs>

<code_context>

## Existing Code Insights

### Reusable Assets

- Phase 0 planning artifacts provide the current reusable assets: API contract draft, config shape draft, provider adapter interface draft, fixture baseline, and risk notes.
- `docs/advisor-middleware.md` provides a conceptual reference for future advisor behavior and why executor/advisor route separation matters.

### Established Patterns

- The project favors a narrow-first Claude Code path over generic proxy breadth.
- Compatibility target is behavior-equivalent enough for the gateway workflow, not full official schema reproduction.
- Provider-specific logic must stay behind an adapter boundary.
- Contract and fixture-driven validation are central to early implementation.
- Third-party provider/library behavior that is not verified should remain an explicit caveat, not an assumed fact.

### Integration Points

- New runtime code will connect at the Anthropic Messages-compatible `POST /v1/messages` ingress.
- Provider calls should pass through the configured adapter boundary.
- Fake provider fixtures should support local replay and CI-friendly verification.
- Structured logging should at minimum make request, provider call, and error paths observable without exposing secrets.

### Repository Maturity

- The repository is currently planning-heavy and implementation-light. No Phase 1 runtime source files were found during scouting; downstream planner should expect to create the initial runtime skeleton.

</code_context>

<specifics>
## Specific Ideas

- Preferred model routing example: a client sends `model: "glm51-with-gpt55-advisor"`; gateway config resolves that alias to executor `provider1/glm-5.1` and advisor `provider2/gpt-5.5`.
- Another desired mapping example: `model: "qwen35-with-opus48-advisor"` resolves to executor `qwen-3.5` and advisor `claude-opus-4-8`.
- User explicitly requested research before adopting `@` and `#` delimiters; research found both unsuitable as gateway-reserved separators for client-visible model IDs.

</specifics>

<deferred>
## Deferred Ideas

- If future product requirements need externally expressible multi-route model IDs, research an explicit structured routing contract or separate request field/header instead of overloading `model` with ad hoc delimiters.
- Rich programmable fake-provider scenario stubs may be useful for Phase 2 streaming/advisor orchestration tests, but Phase 1 should prefer fixture replay.

</deferred>

---

_Phase: 1-Anthropic Messages Gateway Skeleton_
_Context gathered: 2026-06-01T12:59:07+08:00_
