---
phase: phase-0
plan: 01
subsystem: protocol-spike-contracts
tags:
  [planning, protocol-spike, anthropic-compatible, adapter-boundary, transcript]
dependency_graph:
  requires:
    [
      .planning/PROJECT.md,
      .planning/REQUIREMENTS.md,
      .planning/STATE.md,
      .planning/phases/phase-0/RESEARCH.md,
    ]
  provides:
    - .planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md
    - .planning/phases/phase-0/docs/api-contract-draft.md
    - .planning/phases/phase-0/docs/config-shape-draft.md
    - .planning/phases/phase-0/docs/provider-adapter-interface-draft.md
    - .planning/phases/phase-0/docs/canonical-transcript-model-draft.md
  affects:
    [
      phase-1-entry-contracts,
      phase-2-streaming-fixtures,
      phase-3-adapter-transcript-planning,
    ]
tech_stack:
  added: []
  patterns:
    [
      fixture-first protocol boundary,
      transport-agnostic provider adapter,
      canonical transcript model,
    ]
key_files:
  created:
    - .planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md
    - .planning/phases/phase-0/docs/api-contract-draft.md
    - .planning/phases/phase-0/docs/config-shape-draft.md
    - .planning/phases/phase-0/docs/provider-adapter-interface-draft.md
    - .planning/phases/phase-0/docs/canonical-transcript-model-draft.md
  modified: []
decisions:
  - Phase 0 artifacts keep Anthropic field/event uncertainty explicit through verified/assumed/gap tags.
  - Provider-specific behavior stays below the adapter boundary; ingress and orchestration consume normalized types only.
  - Canonical transcript preserves ordering, IDs, tool_use_id relationships, stop_reason, and usage metadata before runtime implementation starts.
metrics:
  duration: same-session
  completed_date: 2026-05-29
  tasks_completed: 3
---

# Phase 0 Plan 01: Contract Draft Artifacts Summary

Protocol-spike artifacts now define Anthropic-compatible ingress, config, adapter, and canonical transcript boundaries with explicit uncertainty tracking.

## Completed Tasks

| Task | Name                                                      | Commit  | Files                                                                                                                                    |
| ---- | --------------------------------------------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| 1    | Draft official-contract gap ledger                        | 99b35f8 | `.planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md`                                                                         |
| 2    | Draft API contract and config shape artifacts             | 13fc79d | `.planning/phases/phase-0/docs/api-contract-draft.md`, `.planning/phases/phase-0/docs/config-shape-draft.md`                             |
| 3    | Draft provider adapter and canonical transcript contracts | 4f57b0f | `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md`, `.planning/phases/phase-0/docs/canonical-transcript-model-draft.md` |

## What Changed

- Created a contract gap ledger that marks protocol details as `Status: verified`, `Status: assumed`, or `Status: gap`, with planning consequences for each field/event family.
- Created an API contract draft for `POST /v1/messages`, including non-streaming response expectations, streaming event framing, ordering invariants, and R1/R3/R9/R22 traceability.
- Created a config shape draft separating fields required for Phase 1 from fields deferred beyond Phase 1.
- Created a provider adapter interface draft covering non-streaming messages, streaming messages, capability metadata, usage extraction, and error normalization for R13/R14.
- Created a canonical transcript model draft covering roles, content block order, block type, IDs, `tool_use_id`, `stop_reason`, usage metadata, and stream-to-transcript mapping for R10.

## Verification Commands

```bash
python - <<'PY'
from pathlib import Path
ledger = Path('.planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md').read_text()
for token in ['# Anthropic Contract Gap Ledger','Status: verified','Status: assumed','Status: gap','Planning consequence:','stream','usage']:
    if token not in ledger:
        raise SystemExit(f'missing ledger token: {token}')
print('phase 0 contract gap ledger ok')
PY
```

Result: passed — `phase 0 contract gap ledger ok`.

```bash
python - <<'PY'
from pathlib import Path
api = Path('.planning/phases/phase-0/docs/api-contract-draft.md').read_text()
cfg = Path('.planning/phases/phase-0/docs/config-shape-draft.md').read_text()
for token in ['# API Contract Draft','POST /v1/messages','Non-streaming','Streaming','R1','R3','R9','R22','fixture_id:']:
    if token not in api:
        raise SystemExit(f'missing api token: {token}')
for token in ['# Config Shape Draft','provider','stream','advisor','required for Phase 1','deferred beyond Phase 1']:
    if token not in cfg:
        raise SystemExit(f'missing config token: {token}')
print('api and config drafts ok')
PY
```

Result: passed — `api and config drafts ok`.

```bash
python - <<'PY'
from pathlib import Path
adapter = Path('.planning/phases/phase-0/docs/provider-adapter-interface-draft.md').read_text()
transcript = Path('.planning/phases/phase-0/docs/canonical-transcript-model-draft.md').read_text()
for token in ['# Provider Adapter Interface Draft','non-streaming messages','streaming messages','capability metadata','usage extraction','error normalization','R13','R14']:
    if token not in adapter:
        raise SystemExit(f'missing adapter token: {token}')
for token in ['# Canonical Transcript Model Draft','roles','content block order','block type','tool_use_id','stop_reason','usage metadata','R10']:
    if token not in transcript:
        raise SystemExit(f'missing transcript token: {token}')
print('adapter and transcript drafts ok')
PY
```

Result: passed — `adapter and transcript drafts ok`.

```bash
python - <<'PY'
from pathlib import Path
text = Path('.planning/phases/phase-0/PLAN-01.md').read_text()
if '.claude/worktrees/' + 'agent-' in text:
    raise SystemExit('stale worktree path found')
if text.count('<task type=') >= 5:
    raise SystemExit('too many tasks in PLAN-01.md')
for token in ['api-contract-draft.md','config-shape-draft.md','provider-adapter-interface-draft.md','canonical-transcript-model-draft.md','anthropic-contract-gap-ledger.md']:
    if token not in text:
        raise SystemExit(f'missing deliverable path: {token}')
print('PLAN-01 structural checks ok')
PY
```

Result: passed — `PLAN-01 structural checks ok`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Added exact lowercase verification phrases to config draft**

- **Found during:** Task 2 verification
- **Issue:** The config draft headings used title case, while the PLAN-01 verification command searched for lowercase `required for Phase 1` and `deferred beyond Phase 1` substrings.
- **Fix:** Added short explanatory sentences containing the exact verification phrases without changing the draft scope.
- **Files modified:** `.planning/phases/phase-0/docs/config-shape-draft.md`
- **Commit:** 13fc79d

## Auth Gates

None.

## Known Stubs

None. The created artifacts are intentionally planning drafts; no runtime code paths, mock UI data, or placeholder implementation stubs were introduced.

## Threat Flags

No new runtime threat surface was introduced. The changes are documentation/protocol-spike artifacts only and add no network endpoints, auth paths, file access code, schema changes, provider clients, or SSE implementation.

## Deferred Issues

- Official Anthropic Messages field/event details, stop reason values, and usage field names still require revalidation before implementation.
- FastAPI/Starlette/LiteLLM candidate stack choices remain uncommitted until later spike evidence closes the known research gaps.

## Self-Check: PASSED

- Found all required artifacts:
  - `.planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md`
  - `.planning/phases/phase-0/docs/api-contract-draft.md`
  - `.planning/phases/phase-0/docs/config-shape-draft.md`
  - `.planning/phases/phase-0/docs/provider-adapter-interface-draft.md`
  - `.planning/phases/phase-0/docs/canonical-transcript-model-draft.md`
  - `.planning/phases/phase-0/phase-0-01-SUMMARY.md`
- Found task commits: `99b35f8`, `13fc79d`, `4f57b0f`.
