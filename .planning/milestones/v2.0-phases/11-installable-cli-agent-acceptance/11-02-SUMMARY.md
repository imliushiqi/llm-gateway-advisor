---
phase: 11-installable-cli-agent-acceptance
plan: 02
subsystem: packaging-and-cli-acceptance
tags: [argparse, fastapi, importlib-resources, uv, offline-wheel, fake-adapter]
requires:
  - phase: 11-installable-cli-agent-acceptance
    provides: installable console entrypoint, package template, and stable smoke parser surface
provides:
  - package-owned Claude Messages offline smoke runner with Python-only fake injection
  - minimal wheel-scoped executor/advisor fixture resources
  - clean-cwd local-wheel uv tool offline acceptance gate
affects: [11-03, package-distribution, claude-code-acceptance]
tech-stack:
  added: []
  patterns:
    - importlib.resources plus app-lifetime temporary fixture materialization
    - isolated FakeProviderAdapter glob scopes for shared fixture IDs
    - uv tool run --offline local-wheel subprocess acceptance
key-files:
  created:
    - src/llm_gateway_advisor/cli_smoke.py
    - src/llm_gateway_advisor/resources/fixtures/executor/success.basic.json
    - src/llm_gateway_advisor/resources/fixtures/executor/stream-tool-use-advisor-hold.json
    - src/llm_gateway_advisor/resources/fixtures/advisor/non-stream-text-minimal.json
    - tests/test_wheel_offline.py
  modified:
    - src/llm_gateway_advisor/cli.py
    - scripts/smoke_offline.py
    - tests/test_cli_installable.py
    - tests/test_smoke_offline_launcher.py
key-decisions:
  - "Use distinct executor and advisor resource directories so each FakeProviderAdapter glob sees exactly one non_stream_text_minimal fixture."
  - "Run CLI smoke in process with TestClient, keeping one-shot verification socket-free while exercising the real Messages ingress."
  - "Prove PKG-03 with an absolute local wheel and uv tool run --offline from an empty PYTHONPATH-free child environment."
patterns-established:
  - "Offline fake adapters are instantiated only by cli_smoke.py and injected through create_app(adapters=...)."
  - "Runtime package resources are materialized to scoped temporary directories only when a legacy Path/glob adapter requires real files."
requirements-completed: [PKG-01, PKG-02, PKG-03, AGENT-02]
duration: 20min
completed: 2026-07-23
---

# Phase 11 Plan 02: Installed Offline Claude Smoke Summary

**Package-owned Claude Messages acceptance replays minimal fixtures through Python-injected fake adapters and proves a local wheel runs offline from an empty directory.**

## Performance

- **Duration:** 20 min
- **Started:** 2026-07-23T01:15:53Z
- **Completed:** 2026-07-23T01:35:53Z
- **Tasks:** 2/2
- **Files modified:** 9

## Accomplishments

- Moved the reusable Claude smoke app factory and scenario runner into `llm_gateway_advisor.cli_smoke`, with resources loaded from the installed package.
- Added only three Claude fixture payloads to the wheel, separated into executor and advisor glob scopes to prevent the shared `non_stream_text_minimal` identifier from becoming ambiguous.
- Wired `llm-gateway-advisor smoke --agent claude-code|all` to run real `/v1/messages` non-stream, advisor hold/result/resume streaming, safe rejection, and zero-network assertions in process without opening a socket.
- Preserved `scripts/smoke_offline.py` as a thin server-launch compatibility shim.
- Added a PKG-03 wheel gate that inspects distribution contents and runs `validate-config` plus Claude smoke via `uv tool run --offline --from <absolute-local-wheel>` from an empty child cwd with `PYTHONPATH` and credentials removed.

## Task Commits

1. **Task 1: Move the Claude offline smoke runner and minimal replay data into the package** — `1256e23` (`feat`)
2. **Task 2: Enforce the clean local-wheel uv-tool offline acceptance gate** — `4f7ce53` (`test`)

## Files Created/Modified

- `src/llm_gateway_advisor/cli_smoke.py` — package-owned fake-backed app factory and one-shot Claude scenario runner.
- `src/llm_gateway_advisor/cli.py` — runs the package smoke runner through `smoke --agent` rather than reserving the command.
- `src/llm_gateway_advisor/resources/fixtures/executor/success.basic.json` — packaged non-stream executor replay input.
- `src/llm_gateway_advisor/resources/fixtures/executor/stream-tool-use-advisor-hold.json` — packaged hold/resume stream input.
- `src/llm_gateway_advisor/resources/fixtures/advisor/non-stream-text-minimal.json` — isolated advisor replay input.
- `scripts/smoke_offline.py` — backwards-compatible import-only server launcher shim.
- `tests/test_smoke_offline_launcher.py` — package-owned Claude regression coverage, including zero fake network calls.
- `tests/test_cli_installable.py` — CLI smoke dispatch regression coverage.
- `tests/test_wheel_offline.py` — wheel archive inspection and clean-cwd offline uv tool acceptance gate.

## Decisions Made

- Retain temporary resource materialization on the app state for the full lifespan of `TestClient`/server use; this lets `FakeProviderAdapter` retain its existing `Path.glob()` contract without retaining repository paths.
- Keep normal `serve` unchanged and fake-free. The fake adapter seam is available only in package Python smoke code through `create_app(adapters=...)`.
- Fail closed if the offline tool cache cannot resolve declared dependencies; the test does not use an online retry or source checkout fallback.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- The first offline wheel run failed correctly because the shared uv cache lacked a resolvable `pydantic`/`litellm` dependency set. This was an offline infrastructure condition, not a code failure. The coordinator pre-warmed the trusted shared cache using a local wheel; the unchanged offline, empty-cwd, credential-free command then passed.

## TDD Gate Compliance

- The focused behavior tests were written before the package smoke implementation and failed during collection because `llm_gateway_advisor.cli_smoke` did not yet exist.
- Task 1's RED and GREEN changes were committed together as `1256e23` rather than separate `test(...)` and `feat(...)` commits. Task 2 is a test-only acceptance gate in `4f7ce53`.

## Known Stubs

None.

## User Setup Required

None - no external service configuration is required. The offline tool test depends only on the machine's pre-seeded trusted uv cache and intentionally fails if that cache cannot resolve declared dependencies offline.

## Next Phase Readiness

- The installed CLI now has a reusable, socket-free Claude acceptance path with no provider credentials or network activity.
- Phase 11-03 can build the OpenCode acceptance matrix without changing the packaged Claude fixture subset.

## Self-Check: PASSED

- Verified created package smoke runner, all three package fixture paths, and `tests/test_wheel_offline.py` exist.
- Verified task commits `1256e23` and `4f7ce53` exist.
- Verification passed: 15 focused tests, 305 full-suite tests, `git diff --check`, frozen-fixture diff gate, and runtime source lookup gate.
