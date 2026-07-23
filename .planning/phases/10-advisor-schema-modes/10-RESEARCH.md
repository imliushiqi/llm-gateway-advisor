# Phase 10: Advisor Schema Modes - Research

**Researched:** 2026-07-23  
**Domain:** Config-selected advisor-tool schema policy across Anthropic Messages and OpenAI Chat Completions ingress  
**Confidence:** MEDIUM-HIGH — repository ownership/seams and generic Anthropic tool contract are directly verified; no current official Anthropic/Claude Code document found that publishes a distinct, versioned “advisor tool” schema.

## User Constraints

No `10-CONTEXT.md` existed when research began. The following Phase 10 scope is therefore authoritative from `PROJECT.md`, `REQUIREMENTS.md`, `ROADMAP.md`, and `STATE.md`:

### Locked Decisions

- Operator selects `behavioral` (default) or opt-in `high_fidelity`; a single `AdvisorSchemaPolicy` is the sole schema/compatibility decision point. [VERIFIED: codebase `.planning/REQUIREMENTS.md:42-45`; VERIFIED: codebase `.planning/ROADMAP.md:153-163`]
- Both ingress protocols must continue to use one shared orchestration workflow; do not fork `orchestrate_stream()`. [VERIFIED: codebase `.planning/REQUIREMENTS.md:44-45`; VERIFIED: codebase `.planning/STATE.md:79-84`]
- `high_fidelity` is only a strict, official-schema **subset**, not a claim of complete official advisor/beta-schema emulation. [VERIFIED: codebase `.planning/PROJECT.md:65-74`; VERIFIED: codebase `.planning/REQUIREMENTS.md:44-45`]
- Both modes need versioned, fixture-first validation through both ingress routes; existing v1 fixtures and the frozen 168-test baseline remain unchanged. [VERIFIED: codebase `.planning/ROADMAP.md:13,158-163`; VERIFIED: codebase `.planning/phases/05-shared-gateway-seam/05-VERIFICATION.md:22-33`]

### Claude's Discretion

- The config field nesting, policy module location, exact policy constructor/API, fixture namespace, and test-module organization are implementation decisions, provided the default remains behavioral and policy remains the one schema decision point. [ASSUMED]

### Deferred Ideas (OUT OF SCOPE)

- Claiming 100% field-for-field compatibility with any Anthropic advisor beta or Claude Code internal tool surface. [VERIFIED: codebase `.planning/PROJECT.md:65-74`]
- New provider integrations, OpenAI Responses ingress, Codex acceptance, streaming advisor subcalls, new runtime dependencies, or changing existing v1 golden fixtures. [VERIFIED: codebase `.planning/REQUIREMENTS.md:62-84`; VERIFIED: codebase `.planning/ROADMAP.md:207-209`]

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|---|---|---|
| SCHM-01 | Operator can configure default `behavioral` or opt-in `high_fidelity`; one `AdvisorSchemaPolicy` owns both modes without an orchestration fork. | Config model/validation design, shared-gateway insertion point, and policy interface below. |
| SCHM-02 | `high_fidelity` injection and interception/result behavior match a strict official advisor-tool subset; both modes have versioned fixtures across both ingress routes, preserving v1 goldens. | Verified official generic-tool subset, provider wire rendering split, local invocation validation, fixtures, and dual-ingress test matrix below. |
</phase_requirements>

## Summary

Use a new immutable `AdvisorSchemaPolicy(mode: Literal["behavioral", "high_fidelity"])` as the **only** component that decides the reserved name, emitted advisor specification, how that specification is rendered for a provider tool wire, and whether a completed tool invocation is a valid advisor invocation. Construct it from validated `Settings` once per dispatch (or inject it into `stream()`); retain exactly one call to `orchestrate_stream()`. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-177,258-391`; VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:161-305`]

The defensible `high_fidelity` target is **not** “the official Claude Code advisor tool”: current official Claude Code subagent documentation describes file-configured subagents and session delegation, while the inspected official Anthropic API documentation describes generic custom client tools; neither publishes a separately named, versioned advisor HTTP tool schema. `high_fidelity` must consequently be documented and tested as a gateway-owned `advisor` tool expressed in a stable strict subset of Anthropic’s generic custom-tool contract. Do not claim behavior, descriptions, beta headers, fields, or lifecycle semantics of an undisclosed/internal Claude Code advisor facility. [CITED: https://code.claude.com/docs/en/sub-agents; CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use]

There is a material existing wire gap: the shared gateway currently injects a `type: "custom"` advisor descriptor into adapter metadata, `OpenAICompatibleAdapter` forwards that metadata as `tools`, but `AnthropicAdapter._request_kwargs()` does **not** forward `metadata["tools"]` or `tool_choice` at all. Phase 10 must close this by rendering the policy’s logical tool spec in each provider adapter, rather than assuming either HTTP ingress determines the upstream provider wire. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-177,320-343`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:139-160`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/anthropic.py:104-118`]

**Primary recommendation:** Add a top-level validated `advisor_schema.mode: behavioral` setting and a policy module. Keep behavioral output byte/shape compatible with today’s injected descriptor; make high fidelity emit only a versioned generic Anthropic custom-tool subset, locally validate its `question` input before advisor dispatch, render it as Anthropic custom-tool wire or OpenAI function-tool wire in adapters, and fixture both ingress paths against the same shared policy.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|---|---|---|---|
| Select/configure schema mode | API / Backend configuration | — | `Settings` is the server-side authority and Pydantic already validates budget/ledger mode-like choices. [VERIFIED: codebase `src/llm_gateway_advisor/config/settings.py:53-101`] |
| Define advisor logical schema and validate completed invocation | API / Backend shared policy | orchestration | A common policy prevents ingress-specific schema/interception drift. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-177`; ASSUMED] |
| Merge one reserved advisor tool with client tools | API / Backend shared gateway | adapters | Gateway currently owns merge order and rejects client `advisor` collisions before dispatch. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:165-177,268-277`] |
| Render logical tool to upstream provider request | Adapter boundary | API / Backend shared policy | Anthropic and OpenAI-compatible providers use distinct wire representations while both consume the same policy decision. [VERIFIED: codebase `src/llm_gateway_advisor/adapters/anthropic.py:104-118`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:139-160`; ASSUMED] |
| Intercept advisor call, make non-stream advisor subcall, inject correlated tool result, resume | Shared orchestration | adapters | `orchestrate_stream()` owns the one state machine and its `tool_use_id` correlation. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:161-305`] |
| Translate/render Messages or Chat Completions HTTP requests/responses | Ingress boundary | — | Both current handlers translate to `GatewayRequest` then call shared `stream()`/`complete()`. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:187-340`; VERIFIED: codebase `src/llm_gateway_advisor/ingress/chat_completions.py:177-200,418-500`] |

## Project Constraints (from CLAUDE.md)

- No project-local `CLAUDE.md` exists in this worktree; no additional project-local instructions apply. [VERIFIED: local filesystem search]
- No project-defined `.claude/skills/*/SKILL.md` exists in this worktree. [VERIFIED: local filesystem search]
- Retrieval-led investigation and explicit treatment of ambiguity apply from the global user instructions; this research distinguishes confirmed generic tool facts from the unverified notion of an official advisor-specific schema. [VERIFIED: session instructions]

## Official Contract Boundary

### What can be represented as a stable high-fidelity subset

| Field / behavior | Include in `high_fidelity` | Confidence and rationale |
|---|---|---|
| `name: "advisor"` | Yes; reserve the fixed gateway-owned name. | The official custom-tool definition includes `name`, with a documented 1–64-character `[a-zA-Z0-9_-]` constraint; `advisor` conforms. It is **not** an officially reserved advisor name. [CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use] |
| Plaintext `description` | Yes; use the existing gateway-owned advisory purpose text. | `description` is a documented client-tool definition field. Its exact prose is a gateway decision, not official advisor text. [CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-153`] |
| `input_schema` JSON Schema object | Yes; pin one versioned object schema with a required, non-empty string `question`, no additional properties. | Official docs require an `input_schema` JSON Schema object for client tools. The precise `question` field and `additionalProperties: false` are gateway choices that make the subset strict and locally checkable. [CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use; ASSUMED] |
| `type: "custom"` | Yes on Anthropic upstream wire; treat as an explicit custom-tool discriminator. | Current official API reference documents optional `type: "custom"`; existing behavioral descriptor already uses it. [CITED: https://platform.claude.com/docs/en/api/messages; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-153`] |
| `tool_use` output `id` / `name` / object `input` | Yes; require name match and retain the existing generated tool ID. | Official tool-use blocks carry an ID, name, and input; a later result correlates through this ID. [CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use] |
| `tool_result` with matching `tool_use_id`, text content, optional `is_error` | Yes; preserve the current injection shape and assert correlation. | Official tool results require a matching `tool_use_id`, support content and `is_error`; current state machine creates exactly those fields. [CITED: https://platform.claude.com/docs/en/api/messages; VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:114-141`] |

### Do not include or claim in the stable subset

| Field / claim | Decision | Reason |
|---|---|---|
| “Official Claude Code advisor schema” | Do not claim it exists or is copied. | Inspected official Claude Code subagent docs do not define an advisor HTTP tool descriptor, and official API tool docs describe generic client tools. [CITED: https://code.claude.com/docs/en/sub-agents; CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use] |
| `strict: true` | Do not send in Phase 10’s portable subset; enforce the selected `question` schema locally instead. | The field is currently documented for generic tools, but turning it on shifts validation behavior to upstream providers and compatible-provider support is not established by current adapter capability declarations. [CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use; VERIFIED: codebase `src/llm_gateway_advisor/adapters/base.py:64-86`; ASSUMED] |
| `input_examples`, `cache_control`, `defer_loading`, `eager_input_streaming`, `allowed_callers`, or `caller` | Exclude. | These are optional/feature- or version-sensitive generic-tool capabilities, unnecessary for one required question input, and would enlarge an unverified compatibility surface. [CITED: https://platform.claude.com/docs/en/api/messages; CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use] |
| Official beta headers, server-tool types, tool-search lifecycle, code-execution caller semantics | Exclude. | They concern separate features/versioned server tools, not the gateway’s client-side advisor schema. [CITED: https://platform.claude.com/docs/en/api/messages] |
| Exact upstream stream ordering or a full official agentic loop | Do not claim. | The gateway’s hold/subcall/injected-result/resume loop is its own established behavior; no advisor-specific official contract was found. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:161-305`; ASSUMED] |

## Standard Stack

### Core

| Component | Version | Purpose | Why standard |
|---|---:|---|---|
| Existing Pydantic settings | installed project dependency | Parse and constrain `advisor_schema.mode`. | Current config types use Pydantic `Literal`, field validators, and model validators; no package is needed. [VERIFIED: codebase `src/llm_gateway_advisor/config/settings.py:7-101`; VERIFIED: codebase `pyproject.toml:10-23`] |
| New in-repo `AdvisorSchemaPolicy` | Phase 10 code | Single mode decision point for logical descriptor, recognition, and invocation validation. | It centralizes a decision currently split between gateway descriptor construction and orchestration name comparison. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-177`; VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:230-258`; ASSUMED] |
| Existing `GatewayRequest` / shared `stream()` | in-repo | Carry selected policy or validated mode through the one workflow. | Both ingress routes already converge at this protocol-neutral seam. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:39-82,258-391`; VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:195-206`; VERIFIED: codebase `src/llm_gateway_advisor/ingress/chat_completions.py:187-199`] |
| Existing adapter boundary | in-repo | Render policy logical tool for Anthropic versus OpenAI-compatible provider calls. | Upstream protocol selection belongs to adapters, never HTTP ingress. [VERIFIED: codebase `src/llm_gateway_advisor/adapters/base.py:31-58`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/anthropic.py:104-118`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:139-160`] |
| pytest fixture-first suite | existing dev extra | Freeze default behavior and high-fidelity contracts offline. | Existing v1, Phase 5, and Phase 9 verification use deterministic fixtures and fake adapters. [VERIFIED: codebase `.planning/phases/05-shared-gateway-seam/05-VERIFICATION.md:72-81`; VERIFIED: codebase `.planning/phases/09-openai-chat-completions-ingress/09-VERIFICATION.md:62-68`] |

### Supporting

| Component | Purpose | When to use |
|---|---|---|
| `transcript.validation.validate_advisor_history` | Preserve global duplicate/orphan/tool-result ordering validation. | Before both stream and non-stream dispatch; do not replace it with mode policy. [VERIFIED: codebase `src/llm_gateway_advisor/transcript/validation.py:62-100`; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:268-277,414-422`] |
| `AdvisorToolBlock` / `orchestrate_stream()` | Retain partial JSON accumulation, hold, non-stream advisor call, result event injection, index remap, and resume. | One shared path in both modes and both ingress routes. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:40-53,161-305`] |
| Existing config dry-run | Validate YAML without constructing adapters or network calls. | Add selected advisor schema mode diagnostics and invalid-mode tests. [VERIFIED: codebase `src/llm_gateway_advisor/config/validate.py:26-49`; VERIFIED: codebase `tests/test_config_dry_run.py:206-221`] |

### Alternatives Considered

| Instead of | Could use | Tradeoff |
|---|---|---|
| One policy plus adapter renderers | Fork `orchestrate_stream()` by mode | Rejected: would duplicate the proven hold/result/resume state machine and violate SCHM-01. [VERIFIED: codebase `.planning/REQUIREMENTS.md:44-45`; VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:161-305`] |
| Config-owned `Literal` mode | HTTP ingress parameter/header selects mode | Rejected: client control would produce per-request policy changes and violate the stated operator configuration boundary. [VERIFIED: codebase `.planning/REQUIREMENTS.md:44`; ASSUMED] |
| Adapter-local provider rendering from logical spec | Send Anthropic `type:"custom"` object unchanged to every provider | Rejected: OpenAI-compatible tool wire requires function-shaped tools, while Anthropic adapter currently does not forward tool metadata at all. [VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:157-160`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/anthropic.py:104-118`; ASSUMED] |
| Local high-fidelity input validation | Delegate it solely to upstream `strict:true` | Rejected: adapter capabilities do not model strict-tool support and compatible providers may differ. [VERIFIED: codebase `src/llm_gateway_advisor/adapters/base.py:64-86`; CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use; ASSUMED] |

**Installation:** No package installation. [VERIFIED: codebase `pyproject.toml:10-26`; VERIFIED: codebase `.planning/REQUIREMENTS.md:81-83`]

## Architecture Patterns

### System Architecture Diagram

```text
Operator YAML
  advisor_schema.mode: behavioral | high_fidelity
             |
             v
Settings -> AdvisorSchemaPolicy (the sole schema decision)
             |
             +-- logical advisor spec / invocation validator
             |
Anthropic Messages ingress ----> GatewayRequest ----+
OpenAI Chat Completions ingress -> GatewayRequest --+--> shared gateway.stream()
                                                           |
                                                           +-> merge client tools + policy advisor tool
                                                           |
                                                           v
                                          adapter-specific tool wire renderer
                                           |                         |
                              Anthropic custom tool        OpenAI function tool
                                           |                         |
                                           +------ executor provider stream ------+
                                                                                  |
                                                                                  v
                                                ONE orchestrate_stream() state machine
                                                recognize policy advisor invocation
                                                accumulate -> validate -> hold -> advisor complete
                                                -> correlated tool_result -> resume
                                                                                  |
                                                                                  v
                                         GatewayStreamEvent -> protocol-local ingress renderer
```

The ingresses must not select a schema, manufacture a special advisor loop, or inspect advisor state. The policy and shared gateway own semantics; adapters own provider request shape; ingress owns only its client wire protocol. [VERIFIED: codebase `.planning/phases/09-openai-chat-completions-ingress/09-VERIFICATION.md:42-52`; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:258-391`; ASSUMED]

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── config/
│   ├── settings.py             # AdvisorSchemaConfig(mode Literal)
│   └── validate.py             # mode diagnostic (Pydantic rejects invalid YAML first)
├── orchestration/
│   └── advisor_schema.py       # NEW: immutable AdvisorSchemaPolicy + logical spec/input validation
├── services/
│   ├── gateway.py              # obtain policy; merge one rendered logical advisor tool; one stream call
│   └── streaming.py            # accept policy/callback; never branch by mode or duplicate loop
├── adapters/
│   ├── anthropic.py            # render/pass high-fidelity custom tool + selection as supported
│   └── openai_compatible.py    # render logical spec as OpenAI `function` tool, pass tool_choice
└── ingress/
    ├── messages.py             # unchanged policy-agnostic translator/renderer
    └── chat_completions.py     # unchanged policy-agnostic translator/renderer

tests/
├── fixtures/advisor_schema/v1/ # named behavioral/high_fidelity policy + wire snapshots
├── test_advisor_schema_policy.py
├── test_advisor_schema_config.py
├── test_advisor_schema_adapters.py
└── test_advisor_schema_ingress.py
```

This layout is a recommendation, not a required filename contract; the non-negotiable boundary is one policy, shared gateway/orchestration, adapter-local provider rendering, and ingress-agnostic semantics. [ASSUMED]

### Pattern 1: Policy owns logical schema and semantic validation

**What:** Define a frozen policy with pure methods such as `tool_spec()`, `is_advisor_tool(name)`, and `validate_input(value)`. `tool_spec()` returns a logical definition, not an OpenAI or Anthropic request dictionary. `behavioral` reproduces the current descriptor; `high_fidelity` returns the pinned `advisor-tool-schema/v1` subset. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-177`; ASSUMED]

**Required high-fidelity logical schema:**

```json
{
  "schema_version": "advisor-tool-schema/v1",
  "name": "advisor",
  "description": "Consult the advisor model for strategic guidance",
  "input_schema": {
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "question": {
        "type": "string",
        "minLength": 1,
        "description": "The question or decision point to consult about"
      }
    },
    "required": ["question"]
  }
}
```

`schema_version` is an internal fixture/policy identifier and **must not** be forwarded as an Anthropic/OpenAI tool field. The remaining fields are a constrained generic-tool expression; `question`, prose, `minLength`, and closed-object choice are gateway-owned, not copied from a published advisor schema. [CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use; ASSUMED]

**Invocation rule:** after stream JSON accumulation succeeds, call `policy.validate_input(invocation.complete_input)` before `advisor_request_builder`. In high fidelity, reject non-object input, unknown keys, absent/blank/non-string `question`; convert validation failure to the existing correlated `tool_result` error path, never an unhandled generator exception. In behavioral, preserve today’s parsing/`question` extraction semantics. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:251-305`; ASSUMED]

### Pattern 2: Provider-specific wire rendering, not ingress-specific injection

**What:** The policy emits one logical spec. A narrow adapter helper renders this to each upstream API’s native representation:

| Upstream adapter | High-fidelity forwarded tool | Required alignment |
|---|---|---|
| Anthropic | `{type:"custom", name, description, input_schema}` in request `tools` | Forward `tools` from `AdapterMessageRequest.metadata`; if the gateway ever passes advisor selection, map it to Anthropic `tool_choice` only after explicit compatibility validation. [CITED: https://platform.claude.com/docs/en/api/messages; VERIFIED: codebase `src/llm_gateway_advisor/adapters/anthropic.py:104-118`; ASSUMED] |
| OpenAI-compatible | `{type:"function", function:{name, description, parameters: input_schema}}` | Do not forward Anthropic `type:"custom"` raw; pass selected client `tool_choice` as well, because it is currently dropped by the adapter. [VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:139-160`; ASSUMED] |

The reserved advisor is an injected gateway tool, while client tools retain their protocol-specific existing declarations. Therefore normalize only the policy-produced advisor logical spec at the adapter boundary; do not mutate ingress client tool definitions to “look Anthropic.” [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:165-177`; ASSUMED]

### Pattern 3: One stream loop with mode-independent interception/result injection

**What:** Pass the policy (or its `name` and validation callback) into the existing orchestrator. On a tool-use start, it uses `policy.is_advisor_tool(...)`; on block close it accumulates/validates input, calls the advisor non-streaming, emits two correlated `tool_result` events, increments injected count, then resumes. The state transitions and index remap are identical in both modes. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:61-74,114-141,230-305`; ASSUMED]

**Do not:** make `if mode == "high_fidelity"` branches around a second `orchestrate_stream()` call, fork `AdvisorState`, or put mode comparisons in either HTTP ingress. A test should prove exactly one `orchestrate_stream(` call remains in `services/gateway.py`, zero in ingress modules, and no mode branch exists in stream state transitions. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:369-384`; VERIFIED: codebase `.planning/phases/09-openai-chat-completions-ingress/09-VERIFICATION.md:23-27`; ASSUMED]

### Pattern 4: Config default and dry-run validation

Use:

```yaml
advisor_schema:
  mode: behavioral
```

Implement `AdvisorSchemaConfig.mode: Literal["behavioral", "high_fidelity"] = "behavioral"` on `Settings`. Pydantic must reject unknown values at load time; `validate_settings()` should add a safe deterministic diagnostic such as `advisor schema mode behavioral` or `advisor schema mode high_fidelity`, without constructing adapters or making network calls. Add the default to `config/gateway.example.yaml`. [VERIFIED: codebase `src/llm_gateway_advisor/config/settings.py:81-101,171-181`; VERIFIED: codebase `src/llm_gateway_advisor/config/validate.py:26-49,206-221`; ASSUMED]

## Don’t Hand-Roll

| Problem | Don’t build | Use instead | Why |
|---|---|---|---|
| A second advisor state machine | Per-mode or per-ingress hold/result/resume loop | Existing `orchestrate_stream()` with policy callback | It already handles partial JSON, errors, result correlation, block-index remapping, budgets, and finalization. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:161-325`] |
| A fresh transcript correlation system | Mode-specific tool ID bookkeeping | `validate_advisor_history()` plus existing `tool_use_id` flow | Existing validation rejects duplicate tool uses/results and orphan results. [VERIFIED: codebase `src/llm_gateway_advisor/transcript/validation.py:62-100`] |
| HTTP-ingress schema mode logic | Separate Messages/OpenAI injection choices | `Settings` + `AdvisorSchemaPolicy` at shared gateway | Both routes already converge to `GatewayRequest` and shared stream. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:325-340`; VERIFIED: codebase `src/llm_gateway_advisor/ingress/chat_completions.py:428-445`] |
| Custom JSON Schema engine | General JSON Schema implementation | Small explicit validator for the single pinned high-fidelity object shape | The permitted schema is one fixed object; a general validator introduces unnecessary surface. [ASSUMED] |
| New SDK/package | Official-schema runtime dependency | Existing Pydantic/dataclasses and in-repo adapters | Project scope excludes new dependencies; all required implementation support exists. [VERIFIED: codebase `.planning/REQUIREMENTS.md:81-83`; VERIFIED: codebase `pyproject.toml:10-26`] |

**Key insight:** “High fidelity” is a carefully bounded external schema promise, not an architecture fork. Provider-wire translation and strict local validation make that promise honest without contaminating ingress or duplicating orchestration. [ASSUMED]

## Common Pitfalls

### Pitfall 1: Calling the generic custom tool an official advisor clone

**What goes wrong:** Documentation or fixtures imply complete compatibility with Claude Code/private advisor behavior when only generic public tool fields were verified. [CITED: https://code.claude.com/docs/en/sub-agents; CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use]

**How to avoid:** Name the fixture/schema contract `advisor-tool-schema/v1`, state it is a strict generic Anthropic custom-tool subset, and include an explicit non-claim test/documentation assertion. [ASSUMED]

### Pitfall 2: Mode changes descriptor output but not real provider wire

**What goes wrong:** A unit snapshot passes while `AnthropicAdapter` silently omits metadata and never sends injected tools upstream. [VERIFIED: codebase `src/llm_gateway_advisor/adapters/anthropic.py:104-118`; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:320-343`]

**How to avoid:** Adapter contract tests must record exact kwargs for both adapter families and assert high-fidelity tool rendering plus no unexpected extra fields. [VERIFIED: codebase `tests/test_anthropic_adapter_contract.py`; VERIFIED: codebase `tests/test_litellm_openai_compatible_adapter_contract.py`; ASSUMED]

### Pitfall 3: Passing Anthropic custom-tool wire to OpenAI-compatible providers

**What goes wrong:** `type:"custom"`, `input_schema`, and an OpenAI function tool have different envelopes; a generic metadata pass-through can be malformed for OpenAI-compatible endpoints. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-153`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:157-160`; ASSUMED]

**How to avoid:** Render the policy logical tool as the provider’s native shape only in adapters; lock exact adapter kwargs in fixtures. [ASSUMED]

### Pitfall 4: Letting high-fidelity validation terminate the stream uncorrelated

**What goes wrong:** A blank/extra-key/non-object input raises after stream start, leaving no `tool_result` associated with the emitted `tool_use`. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:257-305`; CITED: https://platform.claude.com/docs/en/api/messages]

**How to avoid:** Map policy validation failures into the existing `_tool_result_events(..., error=...)` branch and assert the same `tool_use_id`, `is_error:true`, then resumed stream behavior. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:114-141,292-305`; ASSUMED]

### Pitfall 5: Default drift or config-only validation gap

**What goes wrong:** A missing YAML section changes effective behavior or an invalid mode reaches runtime because only `validate-config` was tested. [VERIFIED: codebase `src/llm_gateway_advisor/config/settings.py:81-101`; ASSUMED]

**How to avoid:** Test omitted configuration explicitly yields behavioral, invalid mode raises Pydantic `ValidationError`, example YAML loads behavioral, and `validate-config` is network-free for both valid modes. [VERIFIED: codebase `tests/test_config_settings.py:74-87`; VERIFIED: codebase `tests/test_config_dry_run.py:206-221`; ASSUMED]

### Pitfall 6: Altering frozen v1 fixtures to add mode coverage

**What goes wrong:** A regression is masked by rewriting the historical behavioral oracle. [VERIFIED: codebase `.planning/phases/05-shared-gateway-seam/05-VERIFICATION.md:22-33,72-81`]

**How to avoid:** Leave all existing fixture paths unchanged; add versioned Phase 10 fixtures under a new dedicated namespace and add a file-content/non-modification guard in the phase gate. [ASSUMED]

## Code Examples

### Policy-facing logical API

```python
# Proposed in-repo boundary; no external package.
@dataclass(frozen=True, slots=True)
class AdvisorSchemaPolicy:
    mode: Literal["behavioral", "high_fidelity"] = "behavioral"

    def tool_spec(self) -> AdvisorToolSpec: ...
    def is_advisor_tool(self, name: object) -> bool: ...
    def validate_input(self, value: object) -> dict[str, str]: ...
```

The policy owns semantic selection/validation only. Adapters convert `AdvisorToolSpec` to outbound provider dictionaries; ingresses must not import it merely to choose behavior. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:187-340`; VERIFIED: codebase `src/llm_gateway_advisor/ingress/chat_completions.py:418-500`; ASSUMED]

### High-fidelity provider renderings

```python
# Anthropic request tools entry
{
  "type": "custom",
  "name": "advisor",
  "description": "Consult the advisor model for strategic guidance",
  "input_schema": {
    "type": "object",
    "additionalProperties": False,
    "properties": {"question": {"type": "string", "minLength": 1}},
    "required": ["question"],
  },
}

# OpenAI-compatible request tools entry derived from the SAME logical spec
{
  "type": "function",
  "function": {
    "name": "advisor",
    "description": "Consult the advisor model for strategic guidance",
    "parameters": {
      "type": "object",
      "additionalProperties": False,
      "properties": {"question": {"type": "string", "minLength": 1}},
      "required": ["question"],
    },
  },
}
```

The first shape uses documented Anthropic custom-tool fields; the second is an adapter translation needed for the existing OpenAI-compatible adapter boundary, not a claim that both upstream APIs use the same object. [CITED: https://platform.claude.com/docs/en/api/messages; VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:157-160`; ASSUMED]

## State of the Art

| Older/current implementation | Phase 10 approach | Impact |
|---|---|---|
| `_advisor_tool_definition()` is a fixed dict in `gateway.py`; orchestration compares `advisor_tool_name="advisor"` independently. | One `AdvisorSchemaPolicy` produces descriptor/name/validation authority. | Eliminates split-brain schema and interception decisions. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-177`; VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:161-166`; ASSUMED] |
| Anthropic adapter ignores tools metadata; OpenAI-compatible adapter forwards raw metadata but drops `tool_choice`. | Each adapter explicitly renders/forwards policy output and selection where supported. | Enables real upstream contract testing and prevents cross-wire leakage. [VERIFIED: codebase `src/llm_gateway_advisor/adapters/anthropic.py:104-118`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:139-160`; ASSUMED] |
| Existing offline goldens cover Messages behavioral flow and OpenAI ingress flow separately. | Additive `advisor_schema/v1` fixtures matrix covers modes × ingress × provider-tool rendering. | Captures compatibility mode without changing historical fixtures. [VERIFIED: codebase `tests/fixtures/messages/`; VERIFIED: codebase `tests/fixtures/chat_completions/`; ASSUMED] |

**Deprecated/outdated:** Do not leave an unversioned, hard-coded advisor descriptor in `gateway.py` as a second authority after policy introduction. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-153`; ASSUMED]

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|---|---|---|
| A1 | `advisor_schema.mode` should be a top-level nested YAML section rather than a flat setting. | Config pattern | Low; field spelling can change, but Pydantic default/validation and operator ownership cannot. |
| A2 | A fixed local validator is preferable to sending `strict:true` to all configured upstream providers. | Official boundary / patterns | Medium; if future capability evidence proves universal strict support, policy can add a separately versioned option. |
| A3 | Adapter-local logical-spec rendering is the correct solution for Anthropic versus OpenAI-compatible shapes. | Architecture | Medium; existing adapter abstractions may need a small metadata representation change, but ingress must remain uninvolved. |
| A4 | High-fidelity input validation failures should use existing injected tool-result error/recovery behavior. | Pattern 1 | Medium; product may instead choose a terminal stream error, but that would be a new locked behavior and needs explicit user decision. |
| A5 | `additionalProperties:false` and `minLength:1` are acceptable constraints for the fixed JSON Schema subset. | Official boundary | Low-medium; official docs confirm JSON Schema object but do not publish this exact advisor shape. |

## Open Questions (RESOLVED)

1. **Does the product intend high-fidelity to enforce schema-invalid advisor inputs as recoverable `tool_result` errors or terminal errors? — RESOLVED**
   - What we know: malformed JSON is already converted to a correlated error result and stream continuation; the public generic tool-result contract supports `is_error`. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:292-305`; CITED: https://platform.claude.com/docs/en/api/messages]
   - Resolution: schema-invalid `high_fidelity` input becomes a recoverable, correlated `tool_result` error through the existing builder-exception path, preserving `invocation.tool_use_id`; it does not introduce a new terminal stream error contract. [DECIDED: `10-CONTEXT.md`; planned in 10-02]

2. **Should `behavioral` preserve the raw current outbound `type:"custom"` descriptor on OpenAI-compatible adapters, even though Phase 10 will add native rendering? — RESOLVED**
   - What we know: current gateway descriptor is custom and the OpenAI-compatible adapter forwards `tools` unchanged. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-153`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:157-160`]
   - Resolution: preserve the behavioral *logical descriptor* byte-for-byte at the policy boundary, while both modes use adapter-native provider wire rendering. Historical ingress fixtures remain frozen; exact provider kwargs receive new focused contract tests. [DECIDED: `10-CONTEXT.md`; planned in 10-01/10-02/10-03]

3. **Can Anthropic `tool_choice` be forwarded safely for all existing caller inputs? — RESOLVED**
   - What we know: `GatewayRequest.tool_choice` originated for OpenAI ingress, current Anthropic adapter omits it, and Anthropic’s tool-choice vocabulary differs from OpenAI’s. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:53-54,165-177`; VERIFIED: codebase `src/llm_gateway_advisor/adapters/anthropic.py:104-118`; CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use]
   - Resolution: out of scope for Phase 10. Do not broaden arbitrary OpenAI `tool_choice` forwarding to Anthropic without a dedicated normalized-choice translation decision and tests. [DECIDED: planned in 10-02]

## Environment Availability

| Dependency | Required by | Available | Version | Fallback |
|---|---|---:|---|---|
| Python | source/config tests | ✓ | 3.14.6 | — [VERIFIED: local environment] |
| `uv` | project test execution | ✓ | 0.11.31 | — [VERIFIED: local environment] |
| pytest in current worktree environment | Phase validation | ✗ | — | Run `uv sync --extra dev` before tests; `pytest` is declared in the dev optional dependency group. [VERIFIED: local environment; VERIFIED: codebase `pyproject.toml:25-26`] |
| External provider credentials/network | Phase tests | Not required | — | Existing fake adapters and JSON fixtures. [VERIFIED: codebase `tests/`; VERIFIED: codebase `.planning/PROJECT.md:23-25`] |

**Missing dependencies with no fallback:** None. [VERIFIED: local environment]

**Missing dependencies with fallback:** pytest is absent because the current `uv` environment was created without the `dev` extra; synchronize the declared dev group before execution. [VERIFIED: local environment; VERIFIED: codebase `pyproject.toml:25-26`]

## Validation Architecture

### Test Framework

| Property | Value |
|---|---|
| Framework | pytest, declared as `dev` optional dependency. [VERIFIED: codebase `pyproject.toml:25-33`] |
| Config file | `pyproject.toml` sets `pythonpath=["src"]` and the async marker. [VERIFIED: codebase `pyproject.toml:28-33`] |
| Quick run command | `uv sync --extra dev && uv run pytest -q tests/test_advisor_schema_policy.py tests/test_advisor_schema_config.py tests/test_advisor_schema_adapters.py tests/test_advisor_schema_ingress.py` [ASSUMED: proposed Wave 0 paths] |
| Full suite command | `uv sync --extra dev && uv run pytest -q` [VERIFIED: codebase `.planning/ROADMAP.md:13`; VERIFIED: local environment prerequisite] |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|---|---|---|---|---|
| SCHM-01 | Omitted config is behavioral; known modes load; unknown mode fails; dry run remains network-free and reports selected mode. | config unit/CLI | `uv run pytest -q tests/test_advisor_schema_config.py tests/test_config_dry_run.py` | ❌ Wave 0 / ✅ existing dry-run suite |
| SCHM-01 | Exactly one policy controls descriptor/name/input validation; one shared stream implementation serves both modes. | architecture/unit | `uv run pytest -q tests/test_advisor_schema_policy.py tests/test_gateway_seam.py` | ❌ Wave 0 / ✅ existing seam suite |
| SCHM-02 | High-fidelity policy equals `advisor-tool-schema/v1`; optional/beta fields absent; behavioral snapshot remains current shape. | fixture/snapshot unit | `uv run pytest -q tests/test_advisor_schema_policy.py` | ❌ Wave 0 |
| SCHM-02 | Anthropic adapter receives native custom-tool subset; OpenAI-compatible adapter receives native function-tool rendering; policy input invalidity produces correlated result error. | adapter + orchestration integration | `uv run pytest -q tests/test_advisor_schema_adapters.py tests/test_advisor_orchestration.py` | ❌ Wave 0 / ✅ existing orchestration suite |
| SCHM-02 | Both modes execute Messages hold/resume and Chat Completions hold/resume via shared stream; output does not expose internal markers. | HTTP integration / fixture | `uv run pytest -q tests/test_advisor_schema_ingress.py tests/test_streaming_contract.py tests/test_chat_completions_streaming.py` | ❌ Wave 0 / ✅ existing suites |
| SEAM-02 invariant | Existing v1 goldens byte/content unchanged and full suite passes. | regression | `uv run pytest -q` plus `git diff --exit-code -- tests/fixtures .planning/milestones/v1.0-phases/phase-0/fixtures` | ✅ existing fixtures/baseline guard [VERIFIED: codebase `.planning/phases/05-shared-gateway-seam/05-VERIFICATION.md:72-81`] |

### Versioned Fixture Matrix

Create additive files under `tests/fixtures/advisor_schema/v1/`; never rewrite `tests/fixtures/messages/**`, `tests/fixtures/streaming/**`, or `tests/fixtures/chat_completions/**`. [VERIFIED: codebase `.planning/phases/05-shared-gateway-seam/05-VERIFICATION.md:22-33`; ASSUMED]

| Fixture | Locks |
|---|---|
| `behavioral.policy.json` | Exact legacy logical descriptor and mode default. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:138-153`; ASSUMED] |
| `high_fidelity.policy.v1.json` | Only allowed custom-tool subset fields and fixed closed `question` schema. [CITED: https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use; ASSUMED] |
| `high_fidelity.anthropic-wire.v1.json` | Exact provider request `tools` entry, no beta/optional fields. [CITED: https://platform.claude.com/docs/en/api/messages; ASSUMED] |
| `high_fidelity.openai-wire.v1.json` | Same logical schema wrapped as OpenAI `function.parameters`. [VERIFIED: codebase `src/llm_gateway_advisor/adapters/openai_compatible.py:157-160`; ASSUMED] |
| `messages.behavioral-hold-resume.v1.json` and `messages.high_fidelity-hold-resume.v1.json` | Both modes use a single advisor call, correlated result, and resumed output through Messages ingress. [VERIFIED: codebase `tests/fixtures/streaming/stream-tool-use-advisor-hold.json`; ASSUMED] |
| `chat.behavioral-hold-resume.v1.json` and `chat.high_fidelity-hold-resume.v1.json` | Same shared behavior through Chat Completions; no `advisor_hold`/`advisor_result_injected`/`executor_resume` wire markers. [VERIFIED: codebase `tests/fixtures/chat_completions/stream.advisor-hold-resume.json`; VERIFIED: codebase `.planning/phases/09-openai-chat-completions-ingress/09-VERIFICATION.md:23-27`; ASSUMED] |
| `high_fidelity.invalid-input-result.v1.json` | Blank/extra/non-object input emits matching `tool_use_id`, `is_error:true`, then permitted continuation. [CITED: https://platform.claude.com/docs/en/api/messages; ASSUMED] |

### Sampling Rate

- **Per task commit:** the new focused Phase 10 modules plus `tests/test_gateway_seam.py`, `tests/test_advisor_orchestration.py`, `tests/test_streaming_contract.py`, and `tests/test_chat_completions_streaming.py`. [VERIFIED: codebase test files; ASSUMED]
- **Per wave merge:** full `uv run pytest -q` after synchronizing the dev extra. [VERIFIED: codebase `.planning/ROADMAP.md:13`; VERIFIED: codebase `pyproject.toml:25-33`]
- **Phase gate:** full suite green; all newly added versioned policy/wire/dual-ingress fixtures pass; no modification to v1 frozen or existing golden fixture content. [VERIFIED: codebase `.planning/ROADMAP.md:13,158-163`; ASSUMED]

### Wave 0 Gaps

- [ ] `tests/test_advisor_schema_policy.py` — default/explicit mode policy snapshots, allowed high-fidelity fields, excluded optional/beta fields, name recognition, and input validation.
- [ ] `tests/test_advisor_schema_config.py` — Pydantic default/invalid mode/example config/validate-config diagnostics.
- [ ] `tests/test_advisor_schema_adapters.py` — recorded Anthropic and OpenAI-compatible exact kwargs; proves the Anthropic metadata forwarding gap is closed.
- [ ] `tests/test_advisor_schema_ingress.py` — parametrized mode × ingress hold/resume plus invalid-input correlation; asserts shared invocation rather than a protocol-specific loop.
- [ ] `tests/fixtures/advisor_schema/v1/` — policy, provider-wire, dual-ingress, and invalid-input fixture matrix above.
- [ ] Development environment bootstrap: `uv sync --extra dev`, because pytest is not installed in this worktree’s current environment. [VERIFIED: local environment; VERIFIED: codebase `pyproject.toml:25-26`]

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---|---|---|
| V2 Authentication | Yes | No schema mode selection from client headers/body; retain existing gateway-token boundary at ingress. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:153-173`; ASSUMED] |
| V3 Session Management | Yes | Preserve body-derived ledger context and never add schema mode to session identity. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:176-205`; ASSUMED] |
| V4 Access Control | Yes | Mode remains operator config; route/provider authority stays config-owned and adapters remain capability-gated. [VERIFIED: codebase `src/llm_gateway_advisor/config/settings.py:135-154`; VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:289-318`] |
| V5 Input Validation | Yes | Strict Pydantic mode enum; policy validates high-fidelity object input and returns correlated error result rather than using untrusted values. [VERIFIED: codebase `src/llm_gateway_advisor/config/settings.py:7-11`; ASSUMED] |
| V6 Cryptography | No new cryptographic behavior | Do not add custom cryptography; preserve existing secret/header control. [VERIFIED: codebase `src/llm_gateway_advisor/ingress/messages.py:166-173`; ASSUMED] |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---|---|---|
| Client attempts to declare a tool named `advisor` | Tampering | Retain shared pre-dispatch reserved-name rejection in both modes. [VERIFIED: codebase `src/llm_gateway_advisor/services/gateway.py:165-177`; VERIFIED: codebase `tests/test_gateway_seam.py:444-461`] |
| Provider returns malformed or schema-invalid advisor input | Tampering / Denial of Service | Bound it to one accumulated tool block, validate locally in high fidelity, inject safe correlated error result, do not execute arbitrary nested data. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:251-305`; ASSUMED] |
| Mode expands to beta/server-tool fields unintentionally | Elevation / Integrity | Whitelist only `type/name/description/input_schema`; snapshot absent optional fields; no passthrough. [CITED: https://platform.claude.com/docs/en/api/messages; ASSUMED] |
| Provider/tool validation exception exposes raw prompt/arguments | Information Disclosure | Use existing safe generic error result text; never include raw input or upstream exception in wire output. [VERIFIED: codebase `src/llm_gateway_advisor/services/streaming.py:114-126,292-305`; ASSUMED] |

## Package Legitimacy Audit

Not applicable: Phase 10 installs no external packages. [VERIFIED: codebase `pyproject.toml:10-26`; VERIFIED: codebase `.planning/REQUIREMENTS.md:81-83`]

## Sources

### Primary (HIGH confidence)

- [Anthropic — Define tools](https://platform.claude.com/docs/en/docs/agents-and-tools/tool-use/implement-tool-use) — current generic client-tool fields, `input_schema`, tool-choice behavior, and tool-use example.
- [Anthropic Messages API reference](https://platform.claude.com/docs/en/api/messages) — current custom-tool/object and tool-result correlation field reference, including optional/version-sensitive tool properties.
- [Claude Code — Create custom subagents](https://code.claude.com/docs/en/sub-agents) — confirms public Claude Code documentation describes subagents, not an advisor HTTP tool schema.
- Repository source inspected 2026-07-23: `services/gateway.py`, `services/streaming.py`, `transcript/validation.py`, both ingress handlers, both provider adapters, settings/validation, and Phase 5/9 evidence.

### Secondary (MEDIUM confidence)

- [Phase 5 verification](../05-shared-gateway-seam/05-VERIFICATION.md) — frozen seam/baseline and single-workflow boundary evidence.
- [Phase 9 verification](../09-openai-chat-completions-ingress/09-VERIFICATION.md) — dual ingress convergence and fixture-first contract evidence.

### Tertiary (LOW confidence)

- None. Design inferences are marked `[ASSUMED]`; no web-search-only package or protocol claim is used.

## Metadata

**Confidence breakdown:**
- Standard stack: **HIGH** — no new package; current config, gateway, orchestration, adapters, and tests were inspected directly.
- Official high-fidelity subset: **MEDIUM-HIGH** — generic Anthropic custom-tool and result contracts are current official documentation, but no advisor-specific official schema was found.
- Architecture: **HIGH** — shared seam, current descriptor injection, adapter behavior, and both ingress paths are concrete code facts.
- Pitfalls: **HIGH** — notably the actual Anthropic metadata omission and existing split descriptor/name authority are observable in source.

**Research date:** 2026-07-23  
**Valid until:** 2026-08-06 for external Anthropic tool-field claims; recheck official docs immediately before release because tool-related optional fields and beta semantics evolve.
