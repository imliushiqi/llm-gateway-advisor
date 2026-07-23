# Phase 11: Installable CLI & Agent Acceptance - Research

**Researched:** 2026-07-23  
**Domain:** Python wheel packaging, offline CLI acceptance, and OpenCode OpenAI-compatible integration  
**Confidence:** HIGH

## User Constraints

No `11-CONTEXT.md` exists. Locked scope is therefore taken from the Phase 11 roadmap and requirements only:

- Deliver PKG-01..03 and AGENT-01..02; do not expand into Codex/Responses support. [VERIFIED: `.planning/REQUIREMENTS.md`]
- Preserve the fixture-first, offline, no-live-credential acceptance model. [VERIFIED: `.planning/PROJECT.md`]
- Preserve the v1 Claude Code offline smoke path and the immutable v1 regression baseline. [VERIFIED: `.planning/ROADMAP.md`]
- Do not add Typer, the OpenAI SDK, an ORM, Redis, or Postgres; v2.0 explicitly excludes those dependencies. [VERIFIED: `.planning/REQUIREMENTS.md`]

## Project Constraints (from CLAUDE.md)

No repository-local `CLAUDE.md` exists in this worktree, so there are no repository-specific directives to add. [VERIFIED: filesystem scan]

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|---|---|---|
| PKG-01 | pip/uvx install, console entrypoint, repository-external operation, packaged templates/fixtures loaded with `importlib.resources` | PEP 621 entry point, package-resource layout, and wheel-content assertions below. |
| PKG-02 | `init`, `serve`, `validate-config`, `smoke`, deterministic config discovery, no overwrite | One argparse CLI, centralized resolver, safe init semantics, and command contracts below. |
| PKG-03 | Network-independent clean-temp wheel install and CLI smoke | Local wheel + `UV_OFFLINE=1` isolated subprocess test design below. |
| AGENT-01 | OpenCode config example and offline fixture-first stream/non-stream/tool/error/usage acceptance | Official OpenCode custom-provider shape plus five locked OpenAI fixture scenarios below. |
| AGENT-02 | Claude Code v1 offline smoke remains green | Promote the existing fake-adapter launcher behavior into installed-package smoke coverage; retain current regression test. |
</phase_requirements>

## Summary

Phase 11 should package the existing application rather than introduce a second runtime. The repository already has a substantive `argparse` CLI for `validate-config` and `ledger`, a deterministic fake-adapter launcher for the Claude Code Messages ingress, and fixture contracts for OpenAI Chat Completions. However, the wheel built from the current `pyproject.toml` contains neither a `console_scripts` entry point nor the example YAML/fixture resources; the current settings default and offline launcher instead resolve paths relative to the source checkout. Consequently, the current implementation cannot satisfy repository-external execution. [VERIFIED: `pyproject.toml`; local `uv build --wheel`; wheel archive inspection; `src/llm_gateway_advisor/config/settings.py`; `scripts/smoke_offline.py`]

Use PEP 621 `[project.scripts]` to expose one `llm-gateway-advisor` executable backed by the existing `cli.main`. Put the shipped example config and the narrowly selected acceptance fixtures inside a real package subtree, access them through `importlib.resources.files()`, and configure Hatchling to include those resources in the wheel. This changes source-relative assumptions into installed-package contracts without adding runtime dependencies. [CITED: https://packaging.python.org/en/latest/specifications/pyproject-toml/#entry-points] [CITED: https://docs.python.org/3/library/importlib.resources.html] [CITED: https://hatch.pypa.io/latest/config/build/#file-selection]

For acceptance, do not require an OpenCode binary or real upstream credentials. Test the gateway's genuine `/v1/chat/completions` route with fixture-replaying adapters, and ship an OpenCode JSONC example that points `@ai-sdk/openai-compatible` at the gateway `/v1` base URL. The installed `smoke` command must exercise deterministic non-stream, stream, tool/advisor, error, and usage cases locally. The Phase 4 Claude acceptance already proves the required no-network Messages behavior; port its launcher from `scripts/` to package-owned smoke code and retain its exact behavioral assertions. [VERIFIED: `.planning/milestones/v1.0-phases/04-hardening-claude-code-acceptance/04-VERIFICATION.md`; `scripts/smoke_offline.py`; `tests/test_smoke_offline_launcher.py`; Phase 9/10 verification reports] [CITED: https://opencode.ai/docs/providers/#custom-provider]

**Primary recommendation:** Add a package-owned resource/smoke layer and one PEP 621 console command; validate its wheel through a fresh temporary environment under `UV_OFFLINE=1`, while keeping all agent acceptance fixture-driven and credential-free.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|---|---|---|---|
| Console command dispatch and config selection | Local CLI / process | Filesystem | The installed entry point owns argument parsing and deterministic config selection before app startup. [VERIFIED: existing `src/llm_gateway_advisor/cli.py`] |
| Default template and fixture access | Python package / distribution | Filesystem | Resources must be read relative to the installed package, not the repository checkout. [CITED: https://docs.python.org/3/library/importlib.resources.html] |
| `serve` lifecycle | Local CLI / process | API backend | CLI loads validated settings and delegates ASGI serving to the existing FastAPI application/uvicorn. [VERIFIED: `src/llm_gateway_advisor/app.py`; `pyproject.toml`] |
| Offline acceptance replay | API backend | Local CLI / process | Fake adapters must be injected in Python, because YAML validation deliberately accepts only real adapter types. [VERIFIED: `scripts/smoke_offline.py`; `docs/claude-code-smoke.md`] |
| OpenCode connection configuration | OpenCode client | API backend | OpenCode owns its provider config and sends OpenAI-compatible requests; the gateway owns `/v1/chat/completions` translation and responses. [CITED: https://opencode.ai/docs/providers/#custom-provider] [VERIFIED: `src/llm_gateway_advisor/ingress/chat_completions.py`; Phase 9 verification] |
| Wheel installation verification | Python packaging / isolated environment | Local filesystem/cache | Build and installation use a local wheel and offline mode; the test must not contact registries/providers. [CITED: https://docs.astral.sh/uv/reference/cli/#uv-pip-install] [VERIFIED: local `uv --help`]

## Standard Stack

### Core

| Library / tool | Version | Purpose | Why Standard |
|---|---:|---|---|
| Python standard library `argparse` | Python 3.14.6 available | Extend the current CLI with subcommands without a new dependency. [VERIFIED: local `python3 --version`; `src/llm_gateway_advisor/cli.py`] | The repository already uses it; v2.0 excludes Typer. [VERIFIED: `.planning/REQUIREMENTS.md`] |
| PEP 621 `[project.scripts]` | packaging specification | Generate the `llm-gateway-advisor` console executable pointing at `llm_gateway_advisor.cli:main`. [CITED: https://packaging.python.org/en/latest/specifications/pyproject-toml/#entry-points] | It is the standardized metadata location for console-script entry points. [CITED: https://packaging.python.org/en/latest/specifications/pyproject-toml/#entry-points] |
| Hatchling | current project build backend | Build the wheel and explicitly include shipped resource directories. [VERIFIED: `pyproject.toml`] | The project already declares `hatchling.build`; Hatch supports wheel `packages` and `force-include` mappings. [CITED: https://hatch.pypa.io/latest/config/build/#file-selection] |
| `importlib.resources` | Python standard library | Read YAML/JSON shipped inside the package independent of current working directory. [CITED: https://docs.python.org/3/library/importlib.resources.html] | `files()` returns a package resource container and can read resource content without assuming a physical source path. [CITED: https://docs.python.org/3/library/importlib.resources.html] |
| uv | 0.11.31 available | Build local wheel; run the offline isolated install/smoke acceptance. [VERIFIED: local `uv --version`] | `uv` exposes `--offline`, which disables network access and restricts resolution to locally available/cached data. [CITED: https://docs.astral.sh/uv/reference/cli/#uv-pip-install] |

### Supporting

| Library / tool | Version | Purpose | When to Use |
|---|---:|---|---|
| FastAPI / uvicorn (existing) | existing dependency set | Run `serve`; no replacement server. [VERIFIED: `pyproject.toml`; `src/llm_gateway_advisor/app.py`] | `serve` delegates to the current ASGI factory. |
| `FakeProviderAdapter` (project code) | existing | Replay package-owned fixture data through real ingress handlers. [VERIFIED: `src/llm_gateway_advisor/adapters/fake.py`; `scripts/smoke_offline.py`] | Only for offline `smoke`, never selectable in YAML or normal `serve`. |
| OpenCode custom provider config | OpenCode current docs | Document a custom Chat Completions client against the local gateway. [CITED: https://opencode.ai/docs/providers/#custom-provider] | Ship as an example, not as a runtime dependency or a test prerequisite. |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|---|---|---|
| Existing `argparse` CLI | Typer | Rejected: explicitly out of scope and unnecessary for four commands. [VERIFIED: `.planning/REQUIREMENTS.md`] |
| Package resources | Relative `Path(__file__).parents[...]` into repo `config/` and `tests/` | Rejected: installed wheels do not contain those files today, and source-layout paths are invalid outside the repository. [VERIFIED: current wheel inspection; `settings.py`; `smoke_offline.py`] |
| Fixture-backed OpenCode acceptance | Live OpenCode process / real provider | Rejected for acceptance: unavailable locally and violates the credential-free, network-independent requirement. [VERIFIED: `opencode` unavailable locally; `.planning/PROJECT.md`] |
| `uv tool run --offline --from <wheel>` | `pip install` from PyPI | Rejected for the gate: index installation can need network; a local wheel plus offline mode detects accidental network resolution. [CITED: https://docs.astral.sh/uv/reference/cli/#uv-tool-run] |

**Installation:** No new external packages are required. [VERIFIED: `.planning/REQUIREMENTS.md`; `pyproject.toml`]

## Package Legitimacy Audit

Not applicable: Phase 11 should add no external package. It reuses the project’s declared dependencies and Python standard-library packaging/CLI modules. [VERIFIED: `.planning/REQUIREMENTS.md`; `pyproject.toml`]

## Architecture Patterns

### System Architecture Diagram

```text
operator shell / uvx
        |
        v
PEP 621 console entrypoint: llm-gateway-advisor -> cli.main
        |
        +--> resolve config: --config > LLM_GATEWAY_CONFIG > ./gateway.yaml > ~/.config/.../gateway.yaml
        |       |
        |       +--> init: package template -> requested/discovered target (exclusive create)
        |
        +--> validate-config: load + semantic validator, no adapters/network
        |
        +--> serve: validated selected config -> create_app -> uvicorn -> /v1/messages and /v1/chat/completions
        |
        +--> smoke --agent {claude-code,opencode,all}
                   |
                   v
           importlib.resources package fixtures
                   |
                   v
           create_app(adapters=fixture FakeProviderAdapter)
                   |
            +------+---------------------+
            |                            |
            v                            v
     Messages acceptance          Chat Completions acceptance
     Claude non-stream/stream     OpenCode non-stream/stream/tool/error/usage
```

The discovery sequence above is a recommendation for a single, testable policy. The packaged template is deliberately **not** a `serve` fallback: it names real provider endpoints and using it implicitly could turn a typo/missing config into an unintended upstream attempt. This is a design recommendation based on the current example config, not a pre-existing locked decision. [VERIFIED: `config/gateway.example.yaml`] [ASSUMED]

### Recommended Project Structure

```text
src/llm_gateway_advisor/
├── cli.py                         # existing command parser; add init/serve/smoke and --config
├── config/
│   ├── settings.py                # centralized resolver; no source-tree default path
│   └── resources.py               # package-template read/copy helpers
├── smoke/
│   ├── __init__.py
│   ├── offline.py                 # moves launcher logic out of scripts/
│   └── acceptance.py              # reusable Claude/OpenCode scenario runner
└── resources/
    ├── __init__.py
    ├── templates/gateway.example.yaml
    ├── examples/opencode.jsonc
    └── fixtures/                  # minimal copied JSON acceptance inputs/expectations

tests/
├── test_cli_installable.py        # subprocess console entry point + config discovery/init safety
├── test_wheel_offline.py          # local wheel, temp environment, UV_OFFLINE=1
└── test_agent_smoke_acceptance.py # fixture-backed Claude + OpenCode scenarios
```

Use only the small fixture subset needed by installed smoke; do not blindly package the entire `tests/` tree. This keeps runtime distribution intentional while retaining existing test fixtures as their normal test-only sources. [ASSUMED]

### Pattern 1: PEP 621 entry point plus package-owned assets

**What:** Map the installed command to `cli.main`, package `resources/`, then resolve defaults from an importable package anchor.

**When to use:** Every runtime template/example/fixture required after `pip install` or `uvx`, including the config template and offline smoke payloads.

**Example:**

```toml
# pyproject.toml
[project.scripts]
llm-gateway-advisor = "llm_gateway_advisor.cli:main"

[tool.hatch.build.targets.wheel]
packages = ["src/llm_gateway_advisor"]
```

```python
# src/llm_gateway_advisor/config/resources.py
from importlib.resources import files

PACKAGE = "llm_gateway_advisor.resources"

def template_text() -> str:
    return files(PACKAGE).joinpath("templates/gateway.example.yaml").read_text(encoding="utf-8")
```

The entry-point mapping is specified by the PyPA `[project.scripts]` table; `files().joinpath().read_text()` is the current resource access pattern. [CITED: https://packaging.python.org/en/latest/specifications/pyproject-toml/#entry-points] [CITED: https://docs.python.org/3/library/importlib.resources.html]

### Pattern 2: Centralized deterministic config resolution

**What:** Implement exactly one `resolve_config_path(explicit: Path | None, environ, cwd, home)` function. Every CLI subcommand passes its parsed `--config` to this function; `load_settings()` receives only the resolved path.

**When to use:** `serve`, `validate-config`, `ledger`, and `smoke` must not each implement path precedence.

**Recommended precedence:**

1. `--config PATH` (must exist and be a regular file)
2. `LLM_GATEWAY_CONFIG` (must exist and be a regular file)
3. `./gateway.yaml`
4. `~/.config/llm-gateway-advisor/gateway.yaml`
5. otherwise: a command-specific safe error that says to run `llm-gateway-advisor init` or pass `--config`; never silently use the shipped provider template for `serve`. [ASSUMED]

`init` must take an explicit output path or use the first writable discovery target (`./gateway.yaml` recommended); call `Path.open("x")`/exclusive creation, return non-zero on `FileExistsError`, and never replace an existing file. This makes “no overwrite” race-safe rather than a check-then-write convention. [ASSUMED]

### Pattern 3: Offline smoke is an in-process real-ingress replay

**What:** Reuse `create_app(settings=..., adapters=...)` and `FakeProviderAdapter`, then drive the actual FastAPI routes with `TestClient` or the existing test client mechanism. The console `smoke` command can call the same scenario functions and print one safe result per scenario.

**When to use:** Both installed CLI acceptance and CI tests. Do not start a background TCP server or call an external client binary merely to prove wire behavior already covered by real ingress routes.

**Example scenario matrix:**

| Agent profile | Wire route | Required fixture evidence |
|---|---|---|
| Claude Code regression | `/v1/messages` | non-stream success with alias/usage; stream advisor hold→tool result→resume; safe strict-schema error. [VERIFIED: `tests/test_smoke_offline_launcher.py`] |
| OpenCode | `/v1/chat/completions` | non-stream text; stream terminal `[DONE]`; client tool fragments; pre-stream error; `stream_options.include_usage` final empty-choice usage chunk. [VERIFIED: Phase 9 verification; `tests/fixtures/chat_completions/`] |

### Anti-Patterns to Avoid

- **Source-root defaults:** Do not retain `Path(__file__).resolve().parents[3] / "config" / ...`; that only identifies the checkout and is the direct installed-wheel breakage. [VERIFIED: `src/llm_gateway_advisor/config/settings.py`; wheel inspection]
- **Packaging `scripts/smoke_offline.py` as-is:** It imports fixtures from `tests/fixtures` and resolves `REPO_ROOT`; it must become package-owned code/resources. [VERIFIED: `scripts/smoke_offline.py`]
- **Configurable fake adapters:** Do not let YAML choose `fake`; Phase 4 established that fake injection is Python-only to preserve the adapter boundary. [VERIFIED: `docs/claude-code-smoke.md`; Phase 4 verification]
- **Network-dependent acceptance:** Do not execute `/connect`, download an OpenCode package, invoke live providers, or require API keys in PKG-03/AGENT gates. [VERIFIED: requirements/roadmap offline criteria; local `opencode` availability probe]
- **Treating `uvx` as proof without a local wheel:** A successful cache/index resolution is not proof that the built wheel contains entry points and resources. Inspect/install the actual `dist/*.whl`. [ASSUMED]

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---|---|---|---|
| Console launcher generation | Shell wrapper / platform-specific executable | PEP 621 `[project.scripts]` | Installers generate the appropriate console entry point from standard metadata. [CITED: https://packaging.python.org/en/latest/specifications/pyproject-toml/#entry-points] |
| Package-relative data location | Parent-directory traversal from source files | `importlib.resources.files()` | Package resources can be loader-backed and need not be physical repository files. [CITED: https://docs.python.org/3/library/importlib.resources.html] |
| Wheel file selection | Custom zip/wheel manipulation | Hatchling wheel `packages` and explicit file-selection configuration | Hatch owns wheel assembly and provides mappings for selected files. [CITED: https://hatch.pypa.io/latest/config/build/#file-selection] |
| OpenCode protocol client | Custom OpenAI client / embedded OpenCode | Official OpenCode custom-provider configuration example | The acceptance target is the gateway’s OpenAI-compatible wire contract, not a new client implementation. [CITED: https://opencode.ai/docs/providers/#custom-provider] |
| Offline provider simulator | A YAML-selectable or network mock server | Existing injected `FakeProviderAdapter` with fixture replay | It preserves production config restrictions and exercises actual FastAPI ingress. [VERIFIED: `scripts/smoke_offline.py`; Phase 4 verification] |

**Key insight:** Packaging and smoke are boundary tests. Reusing standard entry points, resource APIs, Hatch wheel selection, and the existing fake-adapter seam is safer than inventing a parallel launcher, resource locator, or client simulation. [CITED: https://packaging.python.org/en/latest/specifications/pyproject-toml/#entry-points] [CITED: https://docs.python.org/3/library/importlib.resources.html]

## Common Pitfalls

### Pitfall 1: The wheel builds successfully but is unusable

**What goes wrong:** A wheel can build with only Python modules, while excluding the example config, fixture files, and console entry-point metadata. The current generated wheel has no `entry_points.txt`, no `gateway.example.yaml`, and no fixtures. [VERIFIED: local `uv build --wheel`; local wheel archive inspection]

**Why it happens:** The current `pyproject.toml` has no `[project.scripts]` and the required assets live in top-level `config/` and `tests/`, outside the package. [VERIFIED: `pyproject.toml`; filesystem inventory]

**How to avoid:** Add an entry-point test and inspect the actual built wheel in CI; test that `importlib.resources.files("llm_gateway_advisor.resources")` locates every runtime asset after installation. [ASSUMED]

**Warning signs:** `python -m llm_gateway_advisor.cli` works in checkout but `llm-gateway-advisor` is absent or fails in a fresh temp directory. [VERIFIED: existing CLI only exposes module execution; wheel inspection]

### Pitfall 2: Accidental source checkout dependency

**What goes wrong:** `DEFAULT_SETTINGS_PATH` and `scripts/smoke_offline.py` both calculate repository-relative paths. An installed distribution cannot rely on these locations. [VERIFIED: `src/llm_gateway_advisor/config/settings.py`; `scripts/smoke_offline.py`]

**How to avoid:** Move every runtime-required artifact under the import package and test subprocess execution with `cwd` set to a new empty directory, with no `PYTHONPATH` pointing to the checkout. [ASSUMED]

### Pitfall 3: “Offline” only means no provider call

**What goes wrong:** An installer or `uvx` can still resolve dependencies from a registry even if smoke adapters do not contact providers. [CITED: https://docs.astral.sh/uv/reference/cli/#uv-pip-install]

**How to avoid:** Build the wheel first, execute install/run with `UV_OFFLINE=1` (or `--offline`), point `--from`/install at the local wheel, and fail the test if dependencies are unavailable locally. The test’s setup must document that the CI cache or a pre-seeded local wheelhouse supplies existing runtime dependencies. [CITED: https://docs.astral.sh/uv/reference/cli/#uv-pip-install] [VERIFIED: local `uv tool run --help`]

**Warning signs:** Test commands include a package name rather than a wheel path, lack `--offline`, or pass only because a previous environment already imports source code. [ASSUMED]

### Pitfall 4: OpenCode configuration points at the wrong protocol base

**What goes wrong:** OpenCode custom providers for Chat Completions require the OpenAI-compatible package and a `baseURL` appropriate for the Chat Completions endpoint; an Anthropic root-base convention must not be copied here. [CITED: https://opencode.ai/docs/providers/#custom-provider] [VERIFIED: Phase 9 route is `/v1/chat/completions`]

**How to avoid:** Ship a JSONC example with `npm: "@ai-sdk/openai-compatible"`, `options.baseURL: "http://127.0.0.1:8000/v1"`, an environment-expanded gateway token, and an exact configured route alias model. The gateway’s `/v1` recommendation is inferred from its registered literal `/v1/chat/completions` route and OpenCode’s documented `baseURL` field; validate it with a fixture-backed request, not an unverified live client run. [CITED: https://opencode.ai/docs/providers/#custom-provider] [VERIFIED: `src/llm_gateway_advisor/app.py`; Phase 9 verification] [ASSUMED]

### Pitfall 5: Regressing the Phase 4 Claude smoke while adding OpenAI smoke

**What goes wrong:** Moving launcher code/resources changes fixture paths or alters Messages behavior. [VERIFIED: Phase 4 verification; `scripts/smoke_offline.py`]

**How to avoid:** Keep the three established assertions unchanged in spirit and execute them from package resources: Messages non-stream shape/alias/usage, streaming advisor hold/injection/resume without internal-marker leakage, and safe invalid-request error. [VERIFIED: `tests/test_smoke_offline_launcher.py`; Phase 4 verification]

## Code Examples

Verified patterns from official sources and the current codebase:

### Package resource reading

```python
from importlib.resources import files

fixture = files("llm_gateway_advisor.resources").joinpath(
    "fixtures/chat_completions/stream.include-usage.json"
)
payload = fixture.read_text(encoding="utf-8")
```

`files()` and `read_text()` are the documented resource APIs; use `as_file()` only if an API requires an actual filesystem path. [CITED: https://docs.python.org/3/library/importlib.resources.html]

### Installed command metadata

```toml
[project.scripts]
llm-gateway-advisor = "llm_gateway_advisor.cli:main"
```

The table key is the entry-point name and the value is its Python object reference. [CITED: https://packaging.python.org/en/latest/specifications/pyproject-toml/#entry-points]

### OpenCode local gateway example

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "llm-gateway-advisor": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Local LLM Gateway Advisor",
      "options": {
        "baseURL": "http://127.0.0.1:8000/v1",
        "apiKey": "{env:LLM_GATEWAY_TOKEN}"
      },
      "models": {
        "glm51-with-gpt55-advisor": {
          "name": "Gateway advisor route"
        }
      }
    }
  }
}
```

The `npm`, `options.baseURL`, `options.apiKey`, and `models` shapes are official OpenCode custom-provider fields. The concrete localhost `/v1` value is a gateway-specific recommendation that must be locked by the offline fixture test. [CITED: https://opencode.ai/docs/providers/#custom-provider] [VERIFIED: Phase 9 verification] [ASSUMED]

### Offline local-wheel gate

```bash
uv build --wheel --out-dir "$TMPDIR/dist"
UV_OFFLINE=1 uv tool run --offline \
  --from "$TMPDIR/dist/llm_gateway_advisor-0.1.0-py3-none-any.whl" \
  llm-gateway-advisor smoke --agent all
```

`uv tool run`/`uvx` exposes both `--from` and `--offline`; offline mode disables network access. [VERIFIED: local `uv tool run --help`; local `uvx --help`] [CITED: https://docs.astral.sh/uv/reference/cli/#uv-tool-run]

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|---|---|---|---|
| Repository-relative default config (`parents[3]/config/...`) | Package resources plus user-selected/discovered config | Phase 11 | Required for installed-wheel operation. [VERIFIED: `settings.py`; current wheel inspection] [ASSUMED] |
| Standalone `scripts/smoke_offline.py` reading `tests/fixtures` | Importable package smoke runner reading packaged fixtures | Phase 11 | Makes the Phase 4 acceptance executable outside checkout. [VERIFIED: `scripts/smoke_offline.py`] [ASSUMED] |
| Claude-only offline Messages smoke | Claude regression plus OpenCode-profiled Chat Completions scenario matrix | Phase 11 | Covers both ingress contracts without claiming Codex support. [VERIFIED: requirements; Phase 9 verification] |

**Deprecated/outdated:**
- Source-tree-only default paths for runtime data: unsuitable for `pip`/`uvx` distribution because the actual wheel excludes those files. [VERIFIED: local wheel inspection]

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|---|---|---|
| A1 | Recommended deterministic config precedence is `--config` → env → cwd file → user config → safe error, and package template is never an implicit `serve` config. | Architecture Patterns | CLI UX decision differs from operator expectation; confirm during planning if needed. |
| A2 | Package only a minimized fixture subset rather than whole `tests/fixtures`. | Recommended Project Structure | An omitted fixture could make a smoke scenario fail. |
| A3 | `Path.open("x")` is the selected mechanism for race-safe init no-overwrite behavior. | Architecture Patterns | Platform/test handling may need a different equivalent primitive. |
| A4 | OpenCode should use `http://127.0.0.1:8000/v1` as its `baseURL`. | Common Pitfalls / Code Examples | A client URL-normalization detail could make it append a duplicate/missing `/v1`; fixture acceptance must lock it. |
| A5 | A local wheel plus `UV_OFFLINE=1`/`--offline` is sufficient evidence that the acceptance command cannot use the network, provided dependencies are pre-seeded in cache/wheelhouse. | Common Pitfalls | CI can fail without a dependency cache/wheelhouse; plan must make that prerequisite explicit. |

## Open Questions (RESOLVED)

1. **Should the default user config location be supported in Phase 11, or only `--config`/environment/current directory? — RESOLVED**
   - Resolution: lock the Phase 11 Context precedence exactly as `--config` → `LLM_GATEWAY_CONFIG` → `./gateway.yaml` → packaged default template. Do not add an unstated cross-platform user-config location in v2.0. Explicit/env/cwd paths that are selected but missing must fail safely; only the final packaged template is an intentional fallback. [DECIDED: `11-CONTEXT.md`]

2. **Which resource files must be shipped for `smoke`? — RESOLVED**
   - Resolution: package only the template and the minimal fixture subset needed by the package-owned Claude Code smoke runner. OpenCode acceptance keeps using checked-in Phase 9 fixtures in tests and does not require shipping the entire test fixture tree. CLI output exposes safe scenario labels and pass/fail status, not raw provider payloads. [DECIDED: `11-CONTEXT.md`]

3. **Should the clean wheel gate use uv’s tool environment or a temporary venv? — RESOLVED**
   - Resolution: use `uv tool run --offline --from <local-wheel>` (uvx-equivalent) as the primary installed entrypoint proof from an empty cwd with checkout/PYTHONPATH removed. A cache miss is a clear infrastructure failure, never permission to use network. [DECIDED: `11-CONTEXT.md`; official uv tool-run contract]

4. **How should the runtime `yaml` import be declared without violating the v2.0 dependency constraint? — RESOLVED**
   - Resolution: promote `PyYAML` from the dev extra to direct runtime project metadata. It is already present in the locked runtime dependency closure, so this is a declaration correction rather than a new resolved package; it preserves the intent that aiosqlite is the only new stack addition while making installed-wheel YAML behavior reliable. [DECIDED: `11-CONTEXT.md`; dependency audit]

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|---|---|---:|---|---|
| Python | installed CLI / wheel test | ✓ | 3.14.6 | — [VERIFIED: local probe] |
| uv | build and offline local-wheel test | ✓ | 0.11.31 | — [VERIFIED: local probe] |
| pip | pip installation documentation/sanity checks | ✓ | available | uv gate is primary. [VERIFIED: local probe] |
| curl | manual smoke documentation | ✓ | 8.7.1 | in-process tests for automated gate. [VERIFIED: local probe] |
| jq | manual smoke documentation | ✓ | 1.7.1 | raw JSON output / Python assertions. [VERIFIED: local probe] |
| OpenCode binary | live client confirmation | ✗ | — | Official JSONC example + offline real-ingress fixture test; do not block AGENT-01. [VERIFIED: local probe] |
| Live provider credentials | live provider smoke | not required | — | `FakeProviderAdapter` fixture replay. [VERIFIED: Phase 4 verification] |

**Missing dependencies with no fallback:** None for automated Phase 11 acceptance. [VERIFIED: environment audit]

**Missing dependencies with fallback:** OpenCode binary; use its official configuration example and gateway-side fixture acceptance. [VERIFIED: local probe] [CITED: https://opencode.ai/docs/providers/#custom-provider]

## Validation Architecture

### Test Framework

| Property | Value |
|---|---|
| Framework | pytest (current full suite: 293 passed) [VERIFIED: local `uv run --extra dev pytest -q`] |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` [VERIFIED: `pyproject.toml`] |
| Quick run command | `uv run --extra dev pytest -q tests/test_cli_installable.py tests/test_agent_smoke_acceptance.py` [ASSUMED] |
| Full suite command | `uv run --extra dev pytest -q` [VERIFIED: local run] |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|---|---|---|---|---|
| PKG-01 | Wheel has entry point and package resources; installed command works from empty cwd | integration/subprocess | `uv run --extra dev pytest -q tests/test_cli_installable.py::test_installed_console_command_runs_outside_checkout` | ❌ Wave 0 |
| PKG-02 | `init` creates exactly once; config precedence deterministic; `serve`/`validate-config`/`smoke` dispatch correctly | unit + subprocess | `uv run --extra dev pytest -q tests/test_cli_installable.py` | ❌ Wave 0 |
| PKG-03 | Build wheel then `UV_OFFLINE=1` install/run local wheel in temp directory | integration/subprocess | `uv run --extra dev pytest -q tests/test_wheel_offline.py` | ❌ Wave 0 |
| AGENT-01 | OpenAI non-stream, stream, tool, error, and include-usage fixture replay; packaged OpenCode JSONC example matches the approved shape | integration/contract | `uv run --extra dev pytest -q tests/test_agent_smoke_acceptance.py -k opencode` | ❌ Wave 0 |
| AGENT-02 | Current Messages offline smoke behavior remains identical after relocation into package code | regression/integration | `uv run --extra dev pytest -q tests/test_smoke_offline_launcher.py tests/test_agent_smoke_acceptance.py -k claude` | existing + ❌ Wave 0 |

### Sampling Rate

- **Per task commit:** targeted phase tests plus `uv build --wheel --out-dir <temp>`.
- **Per wave merge:** `uv run --extra dev pytest -q`.
- **Phase gate:** full suite green, wheel archive asserts entrypoint/resources, and offline local-wheel smoke green before `/gsd:verify-work`.

### Wave 0 Gaps

- [ ] `tests/test_cli_installable.py` — entrypoint metadata, resource discovery, external cwd, discovery precedence, `init` no-overwrite, command dispatch.
- [ ] `tests/test_wheel_offline.py` — `uv build` then a fresh temporary local-wheel run under `UV_OFFLINE=1`, with checkout removed from cwd/PYTHONPATH.
- [ ] `tests/test_agent_smoke_acceptance.py` — package-owned Claude/OpenCode smoke scenario matrix and OpenCode example structural assertion.
- [ ] Package resource test helper — use `importlib.resources`; no third-party test dependency.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---|---|---|
| V2 Authentication | yes | Keep `LLM_GATEWAY_TOKEN` and header allowlist behavior; examples reference `{env:LLM_GATEWAY_TOKEN}`, never literal secrets. [VERIFIED: `settings.py`; Phase 4 verification] [CITED: https://opencode.ai/docs/providers/#custom-provider] |
| V3 Session Management | no new session mechanism | Reuse existing ledger/session behavior; packaging must not change it. [VERIFIED: `.planning/STATE.md`] |
| V4 Access Control | yes | `init` must not overwrite a config and normal `serve` must not load untrusted arbitrary paths except explicit operator selection. [ASSUMED] |
| V5 Input Validation | yes | Continue Pydantic config validation and `validate-config` without adapter construction/network. [VERIFIED: `tests/test_config_dry_run.py`; Phase 4 verification] |
| V6 Cryptography | no new cryptography | Do not add custom cryptography; environment references and existing transport settings remain responsible. [VERIFIED: phase scope] |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---|---|---|
| Overwrite of an existing operator configuration | Tampering | Exclusive create (`"x"`), non-zero safe error, and regression test. [ASSUMED] |
| Secret committed in OpenCode/config example | Information Disclosure | Use documented environment substitution, scrub all fixture/example values, and retain redaction tests. [CITED: https://opencode.ai/docs/providers/#custom-provider] [VERIFIED: Phase 4 verification] |
| Malicious YAML enables fake/upstream override | Elevation of Privilege / Tampering | Retain static adapter validation and Python-only fake injection. [VERIFIED: Phase 4 verification; `docs/claude-code-smoke.md`] |
| Offline test silently reaches registry/provider | Information Disclosure / Tampering | `UV_OFFLINE=1`, local wheel path, fake adapters, and subprocess environment isolation. [CITED: https://docs.astral.sh/uv/reference/cli/#uv-pip-install] [ASSUMED] |

## Sources

### Primary (HIGH confidence)

- [PyPA pyproject entry points](https://packaging.python.org/en/latest/specifications/pyproject-toml/#entry-points) — `[project.scripts]` semantics.
- [Python `importlib.resources`](https://docs.python.org/3/library/importlib.resources.html) — package resource access through `files()`, `read_text()`, and `as_file()`.
- [Hatch build file selection](https://hatch.pypa.io/latest/config/build/#file-selection) — wheel package/resource inclusion configuration.
- [uv CLI reference: pip install](https://docs.astral.sh/uv/reference/cli/#uv-pip-install) — `--offline` behavior.
- [uv CLI reference: tool run](https://docs.astral.sh/uv/reference/cli/#uv-tool-run) — `--from` and `--offline` options, also confirmed by local CLI help.
- [OpenCode custom provider documentation](https://opencode.ai/docs/providers/#custom-provider) — OpenAI-compatible provider package, `baseURL`, env API key, models, config locations.
- `pyproject.toml`, current local wheel inspection, `cli.py`, `settings.py`, `scripts/smoke_offline.py`, and tests — current-state evidence. [VERIFIED: codebase]
- Phase 4, 9, and 10 verification reports — existing acceptance guarantees and regression baseline. [VERIFIED: `.planning/milestones/v1.0-phases/04-hardening-claude-code-acceptance/04-VERIFICATION.md`; `.planning/phases/09-openai-chat-completions-ingress/09-VERIFICATION.md`; `.planning/phases/10-advisor-schema-modes/10-VERIFICATION.md`]

### Secondary (MEDIUM confidence)

None.

### Tertiary (LOW confidence)

None; implementation policy recommendations are explicitly marked `[ASSUMED]` rather than presented as source facts.

## Metadata

**Confidence breakdown:**
- Standard stack: **HIGH** — it reuses the existing backend/tooling and is backed by official packaging/OpenCode docs plus local wheel inspection.
- Architecture: **HIGH** for the current gaps and package-resource direction; **MEDIUM** for config precedence and exact local-wheel test harness, which are marked assumptions needing planner lock-in.
- Pitfalls: **HIGH** — source-relative paths and omitted wheel resources are directly observed; offline/install concerns are verified against uv CLI/docs.

**Research date:** 2026-07-23  
**Valid until:** 2026-08-22 for stable Python packaging guidance; re-check OpenCode configuration documentation before execution if delayed beyond 30 days.

## Recommended Plan Split

1. **11-01 — Package contract and deterministic CLI foundation (PKG-01, PKG-02):** add PEP 621 entrypoint; move template/resources into the package; configure Hatchling inclusion; centralize config discovery; add `init`, `serve`, and retain/route existing `validate-config` and ledger behavior; test no-overwrite and external-cwd resource loading.
2. **11-02 — Package-owned offline smoke and wheel gate (PKG-03, AGENT-02):** migrate the Phase 4 launcher from source-tree script paths to importable resources; expose `smoke --agent claude-code|all`; preserve its three acceptance assertions; build a wheel and prove fresh-temp local-wheel execution with `UV_OFFLINE=1`.
3. **11-03 — OpenCode example and dual-agent acceptance matrix (AGENT-01):** package/document the official OpenCode custom-provider JSONC example; add fixture-first Chat Completions smoke cases for non-stream, stream, tools, error, usage; run alongside the Claude regression and full 293-test baseline.

The split keeps irreversible distribution/config behavior ahead of agent-specific acceptance, and allows the OpenCode matrix to reuse the installed smoke seam rather than duplicate a server/fixture loader. [VERIFIED: existing Phase 4/9 artifacts] [ASSUMED]
