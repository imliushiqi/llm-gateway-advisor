---
phase: 11-installable-cli-agent-acceptance
plan: 01
subsystem: packaging-and-cli
tags: [pep-621, hatchling, argparse, importlib-resources, pyyaml]
requires:
  - phase: 10-advisor-schema-modes
    provides: validated dual-ingress application factory and configuration contract
provides:
  - PEP 621 console-command metadata and Python module entrypoint
  - packaged gateway template with deterministic safe configuration discovery
  - argparse init, serve, validate-config, smoke-reservation, and ledger config command surfaces
affects: [11-02, wheel-installation, offline-smoke]
tech-stack:
  added: []
  patterns:
    - importlib.resources-based installed-package templates
    - explicit-to-environment-to-cwd-to-packaged configuration resolution
    - exclusive-create configuration initialization
key-files:
  created:
    - src/llm_gateway_advisor/__main__.py
    - src/llm_gateway_advisor/config/resources.py
    - src/llm_gateway_advisor/resources/templates/gateway.example.yaml
    - tests/test_cli_installable.py
  modified:
    - pyproject.toml
    - uv.lock
    - src/llm_gateway_advisor/config/settings.py
    - src/llm_gateway_advisor/cli.py
key-decisions:
  - "Use the locked explicit --config, LLM_GATEWAY_CONFIG, cwd gateway.yaml, packaged-template precedence without source-checkout fallback."
  - "Keep fake adapters unavailable to normal serve; serve validates and delegates only to create_app(settings=...) and uvicorn."
  - "Promote PyYAML to direct runtime metadata because runtime settings loading imports it."
patterns-established:
  - "Runtime assets are read through importlib.resources, not repository-relative parent traversal."
  - "All normal CLI config consumers accept --config and route compatible legacy paths through load_settings."
requirements-completed: [PKG-01, PKG-02]
duration: 7min
completed: 2026-07-23
---

# Phase 11 Plan 01: Installable CLI Foundation Summary

**PEP 621 console packaging, importable gateway template discovery, and safe argparse init/serve command wiring for the existing real dual-ingress app.**

## Performance

- **Duration:** 7 min
- **Started:** 2026-07-23T01:06:22Z
- **Completed:** 2026-07-23T01:13:05Z
- **Tasks:** 2/2
- **Files modified:** 9

## Accomplishments

- Added `llm-gateway-advisor` PEP 621 metadata, direct PyYAML runtime declaration, explicit Hatchling package selection, and `python -m llm_gateway_advisor` entrypoint.
- Moved the approved configuration template into an importable package resource and centralized exact safe discovery: explicit `--config`, `LLM_GATEWAY_CONFIG`, cwd `gateway.yaml`, then the packaged template.
- Added exclusive-create `init`, real-app `serve`, common `--config` support for validate-config and ledger compatibility paths, and a deliberately non-successful reserved `smoke` surface for Plan 11-02.

## Task Commits

1. **Task 1: Define package-resource and configuration-discovery contracts**
   - `9cfa880` test(11-01): add failing package config contracts
   - `e71260f` feat(11-01): package template and config discovery
2. **Task 2: Wire safe argparse entrypoints for init and real-adapter serve**
   - `52c0b39` test(11-01): add failing CLI entrypoint contracts
   - `ba969a6` feat(11-01): add safe installable CLI commands
   - `535c9d8` fix(11-01): accept ledger config option

## Files Created/Modified

- `pyproject.toml` — PEP 621 script, direct PyYAML dependency, Hatchling wheel package selection.
- `uv.lock` — lock metadata updated for direct runtime PyYAML declaration.
- `src/llm_gateway_advisor/config/resources.py` — package template reader and fail-closed resolver.
- `src/llm_gateway_advisor/config/settings.py` — resolver-backed YAML loading with typed parse failures and token merge.
- `src/llm_gateway_advisor/resources/templates/gateway.example.yaml` — approved runtime template copied into the installed package.
- `src/llm_gateway_advisor/cli.py` — init/serve/smoke parser registration, shared config dispatch, and real app startup.
- `src/llm_gateway_advisor/__main__.py` — direct module entrypoint delegation to `main()`.
- `tests/test_cli_installable.py` — TDD coverage for metadata, resources, precedence, init, serve, and module entrypoint.

## Decisions Made

- Selected explicit/env/cwd filesystem paths fail rather than falling through, preventing a stale selected configuration from silently changing authority.
- Only the final no-file-found tier uses the package template; no repository-root `config/` fallback remains.
- `serve` calls `validate_settings`, then `create_app(settings=settings)` and `uvicorn.run`; it exposes no YAML-selectable fake adapter.
- `smoke` is parser-reserved but returns a safe nonzero unavailable message until Plan 11-02 supplies the real offline runner.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Preserved ledger malformed-YAML safe failure after typed error narrowing**
- **Found during:** Task 2
- **Issue:** PyYAML parser errors escaped the existing safe ledger error path once generic exception handling was narrowed.
- **Fix:** Converted YAML parse errors into `ValueError` inside configuration loading, preserving typed, non-traceback CLI diagnostics.
- **Files modified:** `src/llm_gateway_advisor/config/settings.py`
- **Verification:** `uv run pytest -q tests/test_config_dry_run.py tests/test_ledger_cli.py`
- **Committed in:** `ba969a6`

**2. [Rule 2 - Missing Critical] Added `--config` to existing ledger command forms**
- **Found during:** Task 2
- **Issue:** The plan requires every normal CLI configuration consumer to use the deterministic `--config` contract; ledger still accepted only legacy positional paths.
- **Fix:** Added `--config` to both ledger subcommands while retaining positional compatibility, routing both through `load_settings`.
- **Files modified:** `src/llm_gateway_advisor/cli.py`
- **Verification:** focused CLI, config, and ledger tests plus full suite
- **Committed in:** `535c9d8`

**Total deviations:** 2 auto-fixed (1 Rule 1, 1 Rule 2).

## Issues Encountered

- The environment initially lacked the pytest development executable; `uv sync --extra dev` restored the already-declared development environment without adding a dependency.
- Context7 CLI was unavailable, so no package documentation could be retrieved through the prescribed fallback; implementation used the plan's locked contracts and existing project APIs.

## Known Stubs

- `src/llm_gateway_advisor/cli.py` — `smoke` intentionally returns a safe nonzero “not available until Plan 11-02” message. This reserves the required parser surface without faking smoke success; Plan 11-02 provides its offline runner.

## Next Phase Readiness

- Plan 11-02 can add package-owned offline fixture resources and replace the reserved smoke handler with the real fixture-backed runner.
- Wheel inspection confirms both `gateway.example.yaml` and `entry_points.txt` are present in the built wheel.

## Self-Check: PASSED

- Verified created package-resource and module-entrypoint files exist.
- Verified task commits `9cfa880`, `e71260f`, `52c0b39`, `ba969a6`, and `535c9d8` exist.
- Verification passed: focused CLI/resource suite (28 passed), `uv run pytest -q tests/ -x` (299 passed), and `uv run pytest -q` (299 passed); one pre-existing third-party TestClient deprecation warning remains.
