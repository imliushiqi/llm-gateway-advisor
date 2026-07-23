---
phase: 11-installable-cli-agent-acceptance
plan: 03
subsystem: agent-acceptance
tags: [opencode, openai-chat-completions, claude-code, fastapi, fixtures]
requires:
  - phase: 11-installable-cli-agent-acceptance
    provides: installed CLI and package-owned Claude smoke runner
provides:
  - OpenCode custom-provider JSONC for the local Chat Completions ingress
  - fixture-backed OpenCode Chat Completions acceptance matrix
  - retained installed-CLI Claude Code smoke guide and regression evidence
affects: [agent-integration, operator-documentation, openai-ingress]
tech-stack:
  added: []
  patterns:
    - real FastAPI ingress exercised through create_app with injected replay adapters
    - locked Phase 9 fixture inputs and expectations reused without mutation
key-files:
  created:
    - docs/opencode.jsonc
    - docs/opencode-smoke.md
    - tests/test_agent_smoke_acceptance.py
  modified:
    - docs/claude-code-smoke.md
key-decisions:
  - "Scope OpenCode acceptance strictly to OpenAI-compatible Chat Completions; defer Codex until Responses-wire work exists."
  - "Keep OpenCode verification gateway-side and fixture-first, so it needs no client binary, credentials, or network."
metrics:
  duration: 16 min
  completed: 2026-07-23
---

# Phase 11 Plan 03: Dual-Agent Acceptance Summary

**OpenCode now has a documented OpenAI-compatible local provider and a five-category fixture matrix over the real Chat Completions ingress, while the installed Claude Code smoke path remains regression-tested.**

## Performance

- **Duration:** 16 min
- **Tasks:** 2/2
- **Files modified:** 4
- **Full regression:** 310 passed

## Accomplishments

- Added the OpenCode custom-provider example using `@ai-sdk/openai-compatible`, the `/v1` local base, an environment gateway token, and the configured route alias.
- Added fixture-backed OpenCode acceptance covering text and tool non-stream responses, text/multi-tool/advisor stream behavior, usage-frame ordering, pre-stream errors, and mid-stream error terminals.
- Asserted OpenAI-only public JSON/SSE rendering, successful literal `[DONE]`, no internal advisor lifecycle markers, no Anthropic leakage, and zero fake-adapter network calls.
- Added the package-owned Claude Messages smoke regression to the same focused dual-agent evidence module.
- Replaced source-checkout Claude operator commands with installed `llm-gateway-advisor init`, `validate-config`, `serve`, and `smoke` guidance while preserving root-base `ANTHROPIC_BASE_URL=http://127.0.0.1:8000` semantics.

## Task Commits

1. **Task 1: Add the fixture-backed OpenCode Chat Completions acceptance matrix** — `401b471` (`test`)
2. **Task 2: Publish accurate OpenCode and retained Claude CLI acceptance guides** — `5f7bf29` (`docs`)

## Files Created/Modified

- `tests/test_agent_smoke_acceptance.py` — real-ingress OpenCode fixture matrix and Claude package-smoke regression.
- `docs/opencode.jsonc` — official-shape custom-provider configuration example.
- `docs/opencode-smoke.md` — fixture-first OpenCode scope, setup, and contract-anchor guide.
- `docs/claude-code-smoke.md` — installed CLI workflow and preserved root-base semantics.

## Decisions Made

- Document Chat Completions acceptance precisely and leave Codex deferred rather than suggesting protocol compatibility that does not exist.
- Reuse checked-in Phase 9 fixture files only as immutable test inputs and expected-output contracts; do not package, duplicate, or rewrite them.
- Keep the no-network boundary observable through adapter counters and injected Python fakes, not an emulated OpenCode executable.

## Verification

- `uv run --extra dev pytest -q tests/test_agent_smoke_acceptance.py tests/test_chat_completions_contract.py tests/test_chat_completions_errors.py tests/test_chat_completions_streaming.py tests/test_smoke_offline_launcher.py` — 21 passed.
- Documentation scope/configuration grep gate — passed.
- `uv run --extra dev pytest -q` — 310 passed.
- `git diff --check` — passed.
- Changed-file check verified no Phase 9/10 fixture modifications.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking issue] Used the declared development test extra for pytest execution**
- **Found during:** Task 1
- **Issue:** The plan's literal `uv run pytest` command could not spawn `pytest` because the base project environment intentionally does not include test tooling.
- **Fix:** Used `uv run --extra dev pytest` for the focused and complete verification commands, preserving the same test suite and no-network behavior.
- **Files modified:** None
- **Commit:** N/A (verification-environment adjustment only)

## Known Stubs

None.

## Self-Check: PASSED

- Verified all four deliverable files exist.
- Verified task commits `401b471` and `5f7bf29` exist.
- Verified focused, documentation, full-suite, whitespace, and frozen-fixture checks passed.
