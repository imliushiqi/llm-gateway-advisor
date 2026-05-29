# Streaming Orchestration Risk Register

Purpose: record Phase 0 streaming, advisor interception, and provider-adapter risks that must guide Phase 1 entry. This is a planning artifact only; it does not implement gateway runtime, real adapters, or an SSE endpoint.

## Disposition Legend

- `Disposition: blocking` means Phase 1 must not treat the stack or contract as ready until the mitigation probe is run and the result is recorded.
- `Disposition: caveated` means Phase 1 may proceed only with explicit spike tasks and no production lock-in.
- `Disposition: accepted-for-Phase-1` means the risk is understood and acceptable for a narrow Phase 1 skeleton.

## Risk Register

| ID     | Risk                                | Trigger                                                                                                                          | Impact                                                                                  | Mitigation probe                                                                                                        | Deliverable dependency | Owner artifact                                                   | Disposition           |
| ------ | ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ---------------------- | ---------------------------------------------------------------- | --------------------- |
| SOR-01 | SSE framing ambiguity               | Generic streaming bytes are mistaken for consumable named SSE events.                                                            | Clients may parse events inconsistently or miss terminal state.                         | Build a Phase 1 spike that emits named `text/event-stream` events and validates framing with golden fixtures.           | R3, R9, R22            | `fixtures/stream-hold-resume.yaml`, `api-contract-draft.md`      | Disposition: blocking |
| SOR-02 | Advisor interception boundary       | Gateway detects partial tool-use deltas as complete advisor invocations.                                                         | Advisor subcalls can run with incomplete input or duplicate tool_use_id values.         | Add a parser/state-machine spike that waits for content block completion before `advisor_hold`.                         | R9, R10                | `canonical-transcript-model-draft.md`, `stream-hold-resume.yaml` | Disposition: caveated |
| SOR-03 | hold/resume ordering drift          | Executor output resumes before advisor result injection is reflected in transcript order.                                        | Resumed stream can become semantically invalid for Claude Code and future golden tests. | Replay fixture ordering assertions against the first streaming orchestrator prototype.                                  | R9, R10, R22           | `fixtures/manifest.yaml`                                         | Disposition: blocking |
| SOR-04 | transcript/event divergence         | Public stream events and canonical transcript updates evolve independently.                                                      | Multi-turn history can disagree with emitted content, breaking advisor result replay.   | Require each stream event family to map to one transcript update or terminal state.                                     | R10                    | `canonical-transcript-model-draft.md`                            | Disposition: caveated |
| SOR-05 | Candidate SSE helper choice         | Raw FastAPI/Starlette `StreamingResponse` cannot express desired named events, keepalive, or disconnect behavior cleanly enough. | Phase 1 may either over-customize SSE framing or add a helper too late.                 | Compare generic `StreamingResponse` and optional SSE helper against fixture event ordering before locking the stack.    | R3, R9                 | `SUMMARY.md`                                                     | Disposition: caveated |
| SOR-06 | LiteLLM conformance gaps            | LiteLLM streaming or usage/error surfaces do not match the normalized adapter contract.                                          | Provider-specific behavior can leak above the adapter boundary and violate R13/R14.     | Run adapter conformance probes for streaming messages, usage extraction, error normalization, and capability metadata.  | R13, R14               | `provider-adapter-interface-draft.md`, `SUMMARY.md`              | Disposition: caveated |
| SOR-07 | Provisional Anthropic field details | Draft fixtures rely on assumed or gap ledger entries as if final.                                                                | Phase 1 could implement incompatible field/event semantics.                             | Revalidate Anthropic Messages streaming fields and update the contract gap ledger before production behavior is locked. | R1, R3, R9             | `anthropic-contract-gap-ledger.md`, `api-contract-draft.md`      | Disposition: blocking |

## Phase 1 Gate Implications

Phase 1 can start only as a narrow gateway skeleton if the blocking risks are treated as spike gates rather than solved facts. The highest-risk path is streaming hold/resume: SSE framing, complete advisor invocation detection, transcript injection, executor resume, and terminal `message_stop` ordering must be validated together.

## Caveat Summary

- FastAPI remains viable as a candidate ingress layer, but generic streaming is not yet proof of correct SSE semantics.
- LiteLLM remains viable as a candidate adapter substrate, but adapter conformance must be proven at the normalized boundary.
- Draft fixtures intentionally include internal planning markers for `advisor_hold`, `advisor_result_injected`, and `executor_resume`; these markers do not commit the public SSE schema.
