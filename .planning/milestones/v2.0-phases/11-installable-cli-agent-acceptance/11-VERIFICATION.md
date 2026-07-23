---
phase: 11-installable-cli-agent-acceptance
verified: 2026-07-23T01:45:59Z
status: passed
score: 5/5 must-haves verified
overrides_applied: 0
---

# Phase 11: Installable CLI & Agent Acceptance Verification Report

**Phase Goal:** 用户可在仓库外安装并运行 gateway CLI，且 OpenCode 与既有 Claude Code 都可通过离线、fixture-first 路径验证真实使用场景。
**Verified:** 2026-07-23T01:45:59Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

Roadmap Success Criteria mapped to observable truths (all 5 derived from ROADMAP `Phase 11 → Success Criteria 1..5` and PKG-01/02/03, AGENT-01/02).

| # | Truth | Status | Evidence |
| --- | --- | --- | --- |
| 1 | 用户可通过 pip/uvx 安装 package，在仓库目录之外运行 console entrypoint；模板与 fixtures 从安装包资源加载（PKG-01） | ✓ VERIFIED | `pyproject.toml` declares `[project.scripts] llm-gateway-advisor = "llm_gateway_advisor.cli:main"` (line 27-28) and Hatchling wheel selection `packages = ["src/llm_gateway_advisor"]` (line 34). `src/llm_gateway_advisor/__main__.py` provides `python -m` entrypoint. `config/resources.py::packaged_template_text()` reads via `importlib.resources.files(...)` (no `parents[N]`, no `tests/fixtures`). Built wheel `/tmp/p11dist/llm_gateway_advisor-0.1.0-py3-none-any.whl` contains `entry_points.txt` (`[console_scripts] llm-gateway-advisor = llm_gateway_advisor.cli:main`), `resources/templates/gateway.example.yaml`, and the 3 packaged fixtures; no `tests/fixtures`. `python -m llm_gateway_advisor --help` lists all subcommands. |
| 2 | CLI 提供确定配置发现顺序的 `init`、`serve`、`validate-config`、离线 `smoke` 子命令；`init` 不覆盖已有配置（PKG-02） | ✓ VERIFIED | `cli.py` registers `init`/`serve`/`validate-config`/`smoke` (+`ledger`) subparsers (lines 28-52). `resolve_config_path` enforces explicit → `LLM_GATEWAY_CONFIG` → cwd `gateway.yaml` → packaged-template precedence; selected missing paths raise typed `ConfigPathError` instead of falling through (`resources.py` lines 24-48). `_init_config` uses `Path.open("x", ...)` exclusive-create, returns nonzero on `FileExistsError`, preserves bytes, no traceback (`cli.py` lines 78-90). `test_init_creates_once_without_traceback` + `test_config_discovery_precedence_and_selected_missing_paths` pass. |
| 3 | 自动化测试可在无网干净临时目录安装 wheel 并执行 CLI smoke（PKG-03） | ✓ VERIFIED | `tests/test_wheel_offline.py::test_local_wheel_offline_tool_runs_from_empty_cwd` builds wheel, runs `uv tool run --offline --from <abs-wheel>` from an empty cwd with `PYTHONPATH` removed and `UV_OFFLINE=1`; asserts both `validate-config` and `smoke --agent claude-code` exit 0 with pass markers. `test_offline_child_environment_excludes_checkout_and_credentials` asserts `PYTHONPATH`/`ANTHROPIC_API_KEY`/`OPENAI_API_KEY`/`LLM_GATEWAY_TOKEN` excluded. Both PASSED in focused run (20 passed). |
| 4 | OpenCode 可经 OpenAI-compatible 配置连接 gateway；stream/non-stream/tool/error/usage 离线 fixture-first smoke 验收通过；无 Codex claim（AGENT-01） | ✓ VERIFIED | `docs/opencode.jsonc` uses `@ai-sdk/openai-compatible`, `baseURL: "http://127.0.0.1:8000/v1"`, `apiKey: "{env:LLM_GATEWAY_TOKEN}"`, `glm51-with-gpt55-advisor` alias. `tests/test_agent_smoke_acceptance.py` covers all 5 categories against real `/v1/chat/completions`: non-stream text+tool, success streams (`[DONE]` + marker suppression + multi-tool fragments), include-usage empty-choice final chunk, pre-stream error envelope, mid-stream terminal error frame; asserts no internal markers (`advisor_hold`/`advisor_result_injected`/`executor_resume`), no `Anthropic` leakage, zero network calls. Grep for "codex support"/"supports codex" in docs → no match. |
| 5 | Claude Code 的 v1 离线 smoke 在双 ingress 并存后仍通过；v1.0 golden baseline 原样通过（AGENT-02） | ✓ VERIFIED | `cli_smoke.run_offline_smoke("claude-code")` regressed in both `test_smoke_offline_launcher.py` and `test_agent_smoke_acceptance.py::test_package_owned_claude_smoke_regression_remains_network_free`. `docs/claude-code-smoke.md` retains root-base `ANTHROPIC_BASE_URL=http://127.0.0.1:8000` and uses installed CLI commands. Direct `llm-gateway-advisor smoke --agent claude-code` emits all 4 pass markers. `tests/test_phase0_fixture_baseline.py` (frozen v1 golden baseline) → 24 passed. Full suite → 310 passed. |

**Score:** 5/5 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `pyproject.toml` | PEP 621 console script, direct PyYAML runtime, wheel package selection | ✓ VERIFIED | Lines 24 (`"PyYAML"` direct runtime dep), 27-28 (script), 34 (wheel packages). Metadata assertions in `test_module_entrypoint_delegates_to_cli_help` pass. |
| `src/llm_gateway_advisor/config/resources.py` | package template reader + deterministic resolver | ✓ VERIFIED | Exports `packaged_template_text`, `resolve_config_path`, `ConfigPathError`. Uses `importlib.resources`. Wired into `settings.load_settings`. |
| `src/llm_gateway_advisor/resources/templates/gateway.example.yaml` | runtime template in importable package | ✓ VERIFIED | Byte-identical to `config/gateway.example.yaml` (`diff` → IDENTICAL). Contains `glm51-with-gpt55-advisor` route alias. |
| `src/llm_gateway_advisor/cli.py` | argparse init/serve/validate-config/smoke + safe config dispatch | ✓ VERIFIED | All subcommands registered; `serve` → `validate_settings` + `create_app(settings=...)` + `uvicorn.run`; `"fake" not in _serve` source asserted in test. |
| `src/llm_gateway_advisor/cli_smoke.py` | package-owned fake-adapter app factory + offline smoke runner | ✓ VERIFIED | Exports `create_offline_app`, `run_offline_smoke`. Fakes injected only via `create_app(adapters=...)`; zero-network asserted. |
| `src/llm_gateway_advisor/resources/fixtures/{executor,advisor}/*.json` | minimal Claude smoke fixture subset | ✓ VERIFIED | 3 fixtures present (2 executor, 1 advisor) in distinct glob scopes. All shipped in wheel. |
| `tests/test_wheel_offline.py` | clean-cwd local-wheel uv tool offline gate | ✓ VERIFIED | Both tests pass. |
| `tests/test_cli_installable.py` | CLI entrypoint/resource/precedence/init/serve regression | ✓ VERIFIED | 6 tests pass. |
| `tests/test_smoke_offline_launcher.py` | package-owned Claude regression | ✓ VERIFIED | 4 tests pass. |
| `tests/test_agent_smoke_acceptance.py` | OpenCode 5-category matrix + Claude regression | ✓ VERIFIED | 5 tests pass. |
| `docs/opencode.jsonc` | official-shape OpenCode custom-provider example | ✓ VERIFIED | Correct shape per D-07. |
| `docs/opencode-smoke.md` | OpenCode fixture-first guide | ✓ VERIFIED | Contains `http://127.0.0.1:8000/v1`, no Codex claim. |
| `docs/claude-code-smoke.md` | installed-CLI Claude guide w/ root base | ✓ VERIFIED | Retains `ANTHROPIC_BASE_URL=http://127.0.0.1:8000`; uses `llm-gateway-advisor` commands. |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | --- | --- | ------ | ------- |
| `pyproject.toml` | `llm_gateway_advisor.cli:main` | PEP 621 mapping | ✓ WIRED | `llm-gateway-advisor = "llm_gateway_advisor.cli:main"`; confirmed in wheel `entry_points.txt`. |
| `config/resources.py` | `resources/templates/gateway.example.yaml` | importlib.resources | ✓ WIRED | `files("llm_gateway_advisor.resources").joinpath(...)`. |
| `cli.py` | `config/settings.py` | resolve_config_path before load_settings | ✓ WIRED | `load_settings(args.config)` in serve/validate-config/smoke/ledger; resolver owns precedence. |
| `cli.py` | `app.py` | serve → create_app → uvicorn.run | ✓ WIRED | `_serve` calls `validate_settings` then `create_app(settings=settings)` then `uvicorn.run`. |
| `cli.py` | `cli_smoke.py` | smoke subcommand → run_offline_smoke | ✓ WIRED | `cli.py` imports `run_offline_smoke`, smoke handler delegates. |
| `cli_smoke.py` | `resources/fixtures` | importlib.resources + as_file/temp materialization | ✓ WIRED | `files(_RESOURCE_PACKAGE).joinpath("fixtures", scope, name)`; materialized to scoped tempdirs for `FakeProviderAdapter` glob. |
| `scripts/smoke_offline.py` | `cli_smoke` | thin compatibility shim | ✓ WIRED | Imports `create_offline_app` from `llm_gateway_advisor.cli_smoke`. |
| `docs/opencode.jsonc` | `/v1/chat/completions` | baseURL ending `/v1` | ✓ WIRED | `baseURL: "http://127.0.0.1:8000/v1"`. |
| `tests/test_agent_smoke_acceptance.py` | `app.py` + `tests/fixtures/chat_completions` | create_app + fixtures | ✓ WIRED | Uses `create_app(settings=..., adapters=...)` and reads `FIXTURE_DIR = tests/fixtures/chat_completions`. |
| `docs/claude-code-smoke.md` | `llm-gateway-advisor smoke` | installed CLI invocation | ✓ WIRED | Doc references installed CLI commands. |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | ------------- | ------ | ------------------ | ------ |
| `cli.py` serve path | `settings` | `load_settings(path)` → real YAML / packaged template | Yes (template has real routes/providers) | ✓ FLOWING |
| `cli_smoke.py` | fake adapter fixtures | `importlib.resources` package fixtures materialized to tempdir | Yes (real fixture JSON, network_calls==0) | ✓ FLOWING |
| `test_agent_smoke_acceptance.py` | replay adapters | `tests/fixtures/chat_completions/*.json` | Yes (locked Phase 9 fixtures) | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| Module entrypoint lists subcommands | `uv run python -m llm_gateway_advisor --help` | Shows `init, serve, validate-config, smoke, ledger`; exit 0 | ✓ PASS |
| Installed CLI Claude smoke runs | `uv run --extra dev llm-gateway-advisor smoke --agent claude-code` | 4 pass markers emitted | ✓ PASS |
| `cli_smoke` exports present | `uv run python -c "...callable(run_offline_smoke), callable(create_offline_app)"` | `True True` | ✓ PASS |
| Wheel build + entrypoint | `uv build --wheel` + zipfile inspect | entry_points.txt + template + 3 fixtures; no tests/fixtures | ✓ PASS |

### Probe Execution

No conventional `scripts/*/tests/probe-*.sh` probes and no PLAN-declared shell probes exist for this phase. Acceptance is driven by pytest gates (PKG-03 wheel gate, agent acceptance matrix, Claude regression) — all listed under Behavioral Spot-Checks and the test suite below. Step 7c: N/A (no probe scripts of the required shape).

### Full Test Suite

| Command | Result | Status |
| ------- | ------ | ------ |
| `uv run --extra dev pytest -q` | 310 passed, 1 (pre-existing FastAPI TestClient) warning | ✓ PASS |
| `uv run --extra dev pytest -q tests/test_wheel_offline.py tests/test_cli_installable.py tests/test_smoke_offline_launcher.py tests/test_agent_smoke_acceptance.py` | 20 passed | ✓ PASS |
| `uv run --extra dev pytest -q tests/test_phase0_fixture_baseline.py` (frozen v1 golden baseline) | 24 passed | ✓ PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| ----------- | ----------- | ----------- | ------ | -------- |
| PKG-01 | 11-01 | pip/uvx 安装 + console entrypoint + 仓库外运行 + 模板/fixtures 经 importlib.resources | ✓ SATISFIED | PEP 621 script, `__main__`, wheel contents, offline gate test. |
| PKG-02 | 11-01, 11-02 | init/serve/validate-config/smoke 子命令 + 确定发现顺序 + init 不覆盖 | ✓ SATISFIED | argparse wiring, `resolve_config_path` precedence + `ConfigPathError`, exclusive-create init. |
| PKG-03 | 11-02 | 干净临时目录 wheel 安装 + CLI smoke 自动化验证（无网） | ✓ SATISFIED | `tests/test_wheel_offline.py` offline gate passes. |
| AGENT-01 | 11-03 | OpenCode OpenAI-compatible 配置 + 离线 fixture-first smoke（stream/non-stream/tool/error/usage） | ✓ SATISFIED | `docs/opencode.jsonc` + `test_agent_smoke_acceptance.py` 5-category matrix. |
| AGENT-02 | 11-02, 11-03 | Claude Code v1 离线 smoke 在双 ingress 后仍通过 | ✓ SATISFIED | `cli_smoke` package-owned regression + root-base docs + golden baseline passes. |

No orphaned requirements. `CDX-01`, `OTH-01/02/03` are explicitly listed under "Deferred (v2.1+)" in REQUIREMENTS.md and are out of Phase 11 scope.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| (none) | — | — | — | No TBD/FIXME/XXX; no TODO/HACK/PLACEHOLDER/placeholder/coming-soon; no hardcoded-empty render data in Phase 11 product files. |

The reserved-but-stub `smoke` surface noted in 11-01-SUMMARY was replaced by the real runner in 11-02 (`cli.py` smoke handler now calls `run_offline_smoke`); no stub remains. The `smoke failed: configuration unavailable` / `smoke failed` stderr paths are intentional safe-error handlers, not stubs.

### v1 Fixture Integrity

`git diff --name-only <pre-Phase-11> HEAD -- tests/fixtures/ config/` → empty. No v1 fixture or `config/gateway.example.yaml` was modified by Phase 11. Packaged resources are strictly additive copies. The frozen Phase-0 golden baseline test (24 tests) passes.

### Human Verification Required

None for Phase 11. The VALIDATION doc (`11-VALIDATION.md`) explicitly states "v2.0 自动验收内无手动门": PKG-01..03 and AGENT-01/02 are all offline, fixture-first, network-independent automated gates. The single out-of-band item listed (real Claude Code CLI / OpenCode binary + live credential client integration) is **OTH-03**, explicitly deferred out of v2.0 (v2.1+ candidate in REQUIREMENTS.md) and is not a Phase 11 requirement or success criterion.

### Gaps Summary

No gaps found. All 5 roadmap Success Criteria are verified against codebase evidence, all 5 requirements (PKG-01/02/03, AGENT-01/02) are satisfied, the full 310-test suite passes (including the frozen v1 168-test golden baseline carried by `test_phase0_fixture_baseline.py`), the offline local-wheel gate proves repository-external installation and smoke, the OpenCode acceptance matrix covers all five Chat Completions categories without internal/Anthropic marker leakage or Codex overclaiming, and the Claude Code regression remains green with root-base semantics preserved. No debt markers, no orphaned requirements, no anti-patterns.

Phase 11 goal achieved. Ready to proceed.

---

_Verified: 2026-07-23T01:45:59Z_
_Verifier: Claude (gsd-verifier)_
