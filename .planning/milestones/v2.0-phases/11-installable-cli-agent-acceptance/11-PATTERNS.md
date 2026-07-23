# Phase 11: Installable CLI & Agent Acceptance - Pattern Map

**Mapped:** 2026-07-23
**Files analyzed:** 12 (new + modified)
**Analogs found:** 10 / 12 (2 net-new: wheel-install test, OpenCode doc — but both have strong partial analogs)

**Requirements in scope:** PKG-01, PKG-02, PKG-03, AGENT-01, AGENT-02 (see `.planning/REQUIREMENTS.md` lines 50-57).

---

## Current Entrypoint / CLI Commands & Gaps

### What exists today (`src/llm_gateway_advisor/cli.py`)

- `main(argv: Sequence[str] | None = None) -> int` — argparse-based entry, returns process exit code.
- Subcommands present: `validate-config` (dry-run), `ledger sessions`, `ledger session <id>`.
- Invocation path today: `uv run python -m llm_gateway_advisor.cli ...` (see `docs/claude-code-smoke.md:46`). There is **no** `__main__.py`, **no** `[project.scripts]` console entrypoint.

### Gaps for PKG-02 (CLI must offer `init` / `serve` / `validate-config` / `smoke`)

| Required subcommand | Status | Analog to copy from |
|---|---|---|
| `validate-config` | Present | `cli.py:24-25, 44-57` (self) |
| `init` (write template, refuse overwrite) | **Missing** | `_write_config` helper in `tests/test_ledger_cli.py:10-23` (file-write idiom); refuse-overwrite is net-new guard logic |
| `serve` (uvicorn + create_app) | **Missing** | `scripts/smoke_offline.py:106-117` (`uvicorn.run(create_offline_app(), host=..., port=...)`) |
| `smoke` (offline fixture-replay) | **Missing** | `scripts/smoke_offline.py:80-103` (`create_offline_app`) + `cli.py:60-86` (subcommand dispatch shape) |

---

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `pyproject.toml` (modify) | config | config | (self — hatchling build config) | exact (self-edit) |
| `src/llm_gateway_advisor/cli.py` (modify) | controller / CLI | request-response + file-I/O | `src/llm_gateway_advisor/cli.py` (self) | exact (self-extend) |
| `src/llm_gateway_advisor/__main__.py` (create) | entrypoint | request-response | `src/llm_gateway_advisor/cli.py:118-119` (`if __name__ == "__main__": raise SystemExit(main())`) | exact |
| `src/llm_gateway_advisor/resources/__init__.py` + packaged template/fixtures (create) | resource / package-data | file-I/O | `config/gateway.example.yaml` + `tests/fixtures/{messages,streaming}` | role-match (relocate + package) |
| `src/llm_gateway_advisor/config/settings.py` (modify) | config / model | file-I/O | `src/llm_gateway_advisor/config/settings.py:14,179-189` (self) | exact (self-edit) |
| `src/llm_gateway_advisor/cli_smoke.py` (create) — packaged offline smoke app builder | service | file-I/O | `scripts/smoke_offline.py:80-117` | exact (extract + resource-load) |
| `tests/test_cli_init.py` (create) | test | request-response | `tests/test_ledger_cli.py` | exact |
| `tests/test_cli_serve.py` (create) | test | request-response | `tests/test_smoke_offline_launcher.py:25-27,46-59` | role-match |
| `tests/test_cli_smoke.py` (create) | test | file-I/O | `tests/test_smoke_offline_launcher.py` | exact |
| `tests/test_wheel_install.py` (create) | test / infra | batch | (none — net-new) | **no analog** |
| `docs/opencode-smoke.md` (create) | docs | n/a | `docs/claude-code-smoke.md` | role-match |
| `docs/claude-code-smoke.md` (modify) | docs | n/a | `docs/claude-code-smoke.md` (self) | exact (self-edit) |

---

## Pattern Assignments

### `src/llm_gateway_advisor/cli.py` (controller / CLI, modify)

**Analog:** self (`src/llm_gateway_advisor/cli.py`)

**Subparser registration pattern** (lines 22-33) — copy this exact shape for new `init` / `serve` / `smoke`:
```python
parser = argparse.ArgumentParser(prog="llm_gateway_advisor")
subparsers = parser.add_subparsers(dest="command", required=True)
validate_parser = subparsers.add_parser("validate-config", help="dry-run validate gateway configuration")
validate_parser.add_argument("path", nargs="?", help="path to gateway YAML config")
```

**Dispatch + exit-code pattern** (lines 35-41) — each subcommand returns `int`; errors go to stderr and return nonzero:
```python
args = parser.parse_args(list(argv) if argv is not None else None)
if args.command == "validate-config":
    return _validate_config(args.path)
if args.command == "ledger":
    return _inspect_ledger(args.ledger_command, args.path, getattr(args, "gateway_session_id", None))
return 2
```

**Safe-failure pattern** (lines 44-57) — never print tracebacks; catch typed exceptions, print safe messages to `sys.stderr`, return `1`:
```python
def _validate_config(path: str | None) -> int:
    try:
        settings = load_settings(Path(path) if path is not None else None)
        diagnostics = validate_settings(settings)
    except (ConfigValidationError, ValidationError, ValueError) as exc:
        print("config validation failed", file=sys.stderr)
        for line in str(exc).splitlines():
            print(f"- {line}", file=sys.stderr)
        return 1
    print("config validation passed")
    for diagnostic in diagnostics:
        print(f"- {diagnostic}")
    return 0
```

**Module-run guard** (lines 118-119) — already correct, `__main__.py` should mirror it:
```python
if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
```

---

### `src/llm_gateway_advisor/__main__.py` (entrypoint, create)

**Analog:** `src/llm_gateway_advisor/cli.py:118-119`. Enables `python -m llm_gateway_advisor`. Entire file content:
```python
from llm_gateway_advisor.cli import main

raise SystemExit(main())
```

---

### `src/llm_gateway_advisor/config/settings.py` (config / model, modify)

**Analog:** self (`src/llm_gateway_advisor/config/settings.py`)

**THE repo-relative path risk to fix** (line 14):
```python
DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parents[3] / "config" / "gateway.example.yaml"
```
This resolves to `<repo_root>/config/gateway.example.yaml`. When installed from a wheel/uvx outside the repo, `config/` is not packaged and this path does not exist. Replace with an `importlib.resources` load of the packaged template (PKG-01 mandates `importlib.resources`).

**`load_settings` discovery shape to preserve** (lines 179-189) — keep explicit-path-wins + env-token merge; extend the `None` branch with a deterministic discovery order (PKG-02: "配置发现顺序确定"). Suggested order: explicit `path` arg → `LLM_GATEWAY_CONFIG` env → `~/.config/llm-gateway-advisor/gateway.yaml` → packaged default template.
```python
def load_settings(path: str | Path | None = None) -> Settings:
    data: dict[str, Any] = {}
    settings_path = Path(path) if path is not None else DEFAULT_SETTINGS_PATH
    if settings_path.exists():
        data.update(_load_yaml_mapping(settings_path))
    token = os.getenv("LLM_GATEWAY_TOKEN")
    if token:
        data["gateway_token"] = token
    return Settings(**data)
```

**PyYAML soft-dependency pattern to keep** (lines 165-176) — `pyyaml` is a dev/optional extra (`pyproject.toml:27`); the `RuntimeError` guard must be preserved when loading user YAML.

---

### `src/llm_gateway_advisor/cli_smoke.py` (service, create — packaged offline smoke builder)

**Analog:** `scripts/smoke_offline.py` (entire file). This module is the in-package replacement that loads fixtures via `importlib.resources` instead of `REPO_ROOT`.

**App-builder pattern to copy** (lines 80-103) — inject `FakeProviderAdapter` under the example config's provider names via `create_app(adapters=...)`:
```python
def create_offline_app(settings: Settings | None = None) -> Any:
    app_settings = settings or load_settings()
    executor = _OfflineExecutorAdapter(fixture=_build_merged_executor_fixture(), provider_name=EXECUTOR_PROVIDER)
    advisor = FakeProviderAdapter(fixture_dir=MESSAGES_FIXTURE_DIR, fixture_id="non_stream_text_minimal", provider_name=ADVISOR_PROVIDER)
    adapters: dict[str, ProviderAdapter] = {EXECUTOR_PROVIDER: executor, ADVISOR_PROVIDER: advisor}
    return create_app(settings=app_settings, adapters=adapters)
```

**Merged-fixture pattern to copy** (lines 43-77) — non-stream `complete()` + stream `stream()` shapes are split across two fixture files; the launcher merges them rather than authoring a new fixture:
```python
def _build_merged_executor_fixture() -> dict[str, Any]:
    non_stream = _load_fixture(MESSAGES_FIXTURE_DIR / "success.basic.json")
    streaming = _load_fixture(STREAMING_FIXTURE_DIR / "stream-tool-use-advisor-hold.json")
    return {"fixture_id": "offline-merged-executor", "provider_behavior": {
        "adapter": "fake",
        "response": non_stream["provider_behavior"]["response"],
        "stream_events": streaming["provider_behavior"]["stream_events"],
    }}
```

**Provider-name pinning to copy** (lines 39-40) — must match the example config route resolution so route resolution is unchanged from the live path:
```python
EXECUTOR_PROVIDER = "provider1"
ADVISOR_PROVIDER = "provider3"
```

**CRITICAL CHANGE for packaged form:** replace these repo-relative loaders (lines 32-34, 63-64):
```python
REPO_ROOT = Path(__file__).resolve().parents[1]
MESSAGES_FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "messages"
STREAMING_FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "streaming"
```
with `importlib.resources.files("llm_gateway_advisor.resources") / ...` pointing at the packaged fixture copies. `scripts/smoke_offline.py` can stay as the repo-dev convenience launcher and delegate to this module, or be deleted in favor of the CLI `smoke` subcommand.

**`FakeProviderAdapter` contract** (`src/llm_gateway_advisor/adapters/fake.py:24-34`) — constructor takes `fixture_dir: Path`, `fixture_id: str`, `provider_name: str`; `_load_fixture` (lines 129-137) globs `*.json` in `fixture_dir` matching `fixture_id`. So the packaged `resources/` dir must contain files whose `fixture_id` field matches.

---

### `pyproject.toml` (config, modify)

**Analog:** self (`pyproject.toml`)

**Build backend already correct** (lines 1-3):
```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

**GAP 1 — no console entrypoint.** Add (PKG-01):
```toml
[project.scripts]
llm-gateway-advisor = "llm_gateway_advisor.cli:main"
```

**GAP 2 — no package-data / force-include.** Hatchling by default packages only the importable `llm_gateway_advisor` package under `src/`. The `config/gateway.example.yaml` template and the smoke fixtures currently live OUTSIDE the package (`config/`, `tests/fixtures/`) and will NOT be in the wheel. Two viable options:

- **(Preferred, aligns with PKG-01 `importlib.resources`):** move template + minimal smoke fixtures into `src/llm_gateway_advisor/resources/` (a real subpackage). Hatchling auto-includes `.json`/`.yaml` inside a package only if configured; add explicit inclusion:
```toml
[tool.hatch.build.targets.wheel]
packages = ["src/llm_gateway_advisor"]

[tool.hatch.build.targets.wheel.force-include]
# only needed if any resource stays outside src/; otherwise hatchling includes
# all files under the packaged subpackage. Prefer relocating into resources/.
```
  Note: hatchling includes non-`.py` files inside a packaged directory by default when `force-include`/`artifacts` are not overriding, but verify with `uv build` + unzip inspection in the wheel test.

**Version pinning to keep** (line 7): `version = "0.1.0"` matches `src/llm_gateway_advisor/__init__.py:5` (`__version__ = "0.1.0"`). Bump together if releasing.

**Python pin to keep** (line 10): `requires-python = ">=3.14"`.

**No new runtime deps** — ROADMAP out-of-scope (`REQUIREMENTS.md:83`) explicitly forbids adding Typer/new deps; keep argparse. `pyyaml` stays a dev extra only (line 27).

---

### `src/llm_gateway_advisor/resources/` (package-data, create)

**Analog content sources:** `config/gateway.example.yaml` (template) + `tests/fixtures/messages/success.basic.json`, `tests/fixtures/messages/non_stream_text_minimal`-equivalent, `tests/fixtures/streaming/stream-tool-use-advisor-hold.json` (smoke fixtures).

Minimal set required by the packaged `cli_smoke` builder (derived from `scripts/smoke_offline.py:33-34,68-69`):
- `gateway.example.yaml` (copy of `config/gateway.example.yaml`)
- `success.basic.json` (messages)
- `stream-tool-use-advisor-hold.json` (streaming)
- a non-stream-text advisor fixture (`fixture_id="non_stream_text_minimal"`)
- `__init__.py` (empty, makes it an importable subpackage for `importlib.resources`)

---

### `tests/test_cli_init.py` (test, create)

**Analog:** `tests/test_ledger_cli.py`. Copy these exact idioms:

**tmp_path config-write helper** (lines 10-23):
```python
def _write_config(tmp_path: Path, database_path: Path, *, backend: str = "sqlite") -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    config_path = tmp_path / "gateway.yaml"
    config_path.write_text("\n".join(["ledger:", f"  backend: {backend}", ...]), encoding="utf-8")
    return config_path
```

**CLI invocation + capture + exit-code assertion** (lines 85-97):
```python
def test_ledger_sessions_lists_redacted_safe_projections(tmp_path: Path, capsys: object) -> None:
    from llm_gateway_advisor.cli import main
    ...
    exit_code = main(["ledger", "sessions", str(config_path)])
    captured = capsys.readouterr()
    assert exit_code == 0
```

**Apply to `init`:** assert (a) `init` writes the packaged template to the target path, (b) on an existing target it refuses to overwrite, prints a safe stderr message, and returns nonzero — mirror `test_ledger_inspection_errors_are_safe_and_nonzero` (lines 139-165) for the "safe nonzero exit, no traceback" contract:
```python
assert exit_code != 0
assert "traceback" not in (output.out + output.err).lower()
```

---

### `tests/test_cli_smoke.py` (test, create)

**Analog:** `tests/test_smoke_offline_launcher.py`. Copy these exact idioms:

**TestClient over offline app** (lines 25-27):
```python
def _client() -> TestClient:
    return TestClient(smoke_offline.create_offline_app())
```

**Non-stream assertion** (lines 46-59) — opaque alias preserved, usage non-negative, assistant text block present:
```python
with _client() as client:
    response = client.post("/v1/messages", json=body)
assert response.status_code == 200
payload = response.json()
assert payload["model"] == ALIAS
assert any(block["type"] == "text" for block in payload["content"])
```

**SSE parse + advisor hold/resume + no-internal-markers assertion** (lines 29-43, 62-80):
```python
names = [name for name, _ in events]
assert names[0] == "message_start"
assert names[-1] == "message_stop"
assert {"advisor_hold", "advisor_result_injected", "executor_resume"}.isdisjoint(set(names))
```

**For `cli_smoke` test:** replace the `sys.path.insert(0, scripts/)` hack (line 12) with a direct import of the new packaged `llm_gateway_advisor.cli_smoke`. The CLI `smoke` subcommand path (in-process) should also be exercised: `main(["smoke", "--dry-run"])` or equivalent that builds the app and runs the fixture request sequence without binding a socket.

---

### `tests/test_cli_serve.py` (test, create)

**Analog:** `tests/test_smoke_offline_launcher.py:25-27` + `scripts/smoke_offline.py:106-117`. `serve` calls `uvicorn.run(...)` which blocks — test the wiring without a real socket by asserting `serve` builds the app via `create_app`/`create_offline_app` and constructs the uvicorn run call with the right host/port (patch `uvicorn.run` to capture args). No existing analog for uvicorn patching in this repo; keep it minimal.

---

### `tests/test_wheel_install.py` (test / infra, create) — NET-NEW

**Analog:** none in repo. This is PKG-03 ("干净临时目录中的 wheel 安装 + CLI 冒烟"). Suggested pattern (no codebase precedent, so use RESEARCH.md if produced):

1. Build wheel out-of-source: `subprocess.run([sys.executable, "-m", "build", "--wheel", "--outdir", tmp], cwd=repo_root)` (or `uv build --wheel`).
2. Install into a fresh venv in `tmp_path`: `venv.create(venv_dir, with_pip=True)` then `pip install <wheel>`.
3. Run the console entrypoint from a CWD that is NOT the repo: `subprocess.run([venv_dir/"bin"/"llm-gateway-advisor", "validate-config"], cwd=tmp_path)`.
4. Assert exit 0 and that the entrypoint resolves (proves `[project.scripts]` + package-data shipped the template).
5. Run the offline `smoke` subcommand and assert the fixture smoke passes with no network.

**Constraint:** must be network-independent (PKG-03). Mark it so it can be skipped in offline CI if needed; pin to not require PyPI at runtime (install from the locally built wheel only).

---

### `docs/opencode-smoke.md` (docs, create) — NET-NEW for AGENT-01

**Analog:** `docs/claude-code-smoke.md` (the Phase 4 template). Copy its structure verbatim:
1. Prerequisites block (`docs/claude-code-smoke.md:5-13`).
2. Offline mode note pointing at the CLI `smoke` subcommand (replaces `docs/claude-code-smoke.md:15-33`).
3. Prepare + validate config step — `cli init` then `cli validate-config` (replaces `docs/claude-code-smoke.md:35-49`).
4. Start gateway — `cli serve` (replaces `docs/claude-code-smoke.md:51-59`).
5. **Configure the Agent** — OpenCode differs: it consumes an **OpenAI-compatible** provider config pointing at `http://127.0.0.1:8000/v1` (the `/v1/chat/completions` ingress), not `ANTHROPIC_BASE_URL`. This is the key delta vs Claude Code (`docs/claude-code-smoke.md:61-75`).
6. Smoke steps covering **stream / non-stream / tool / error / usage** (AGENT-01 mandates all five). Fixture anchors live in `tests/fixtures/chat_completions/`:
   - non-stream: `success.text-non-stream.json`, `success.tool-non-stream.json`
   - stream: `stream.advisor-hold-resume.json`, `stream.include-usage.json`, `stream.multi-tool-fragments.json`
   - error: `error.budget-preflight.json`, `stream.budget-terminal.json`, `stream.text-and-terminal.json`
7. Contract anchors block (pytest commands) mirroring `docs/claude-code-smoke.md:107-111,143-147,182-186,189-196`.

**OpenAI-side smoke test analog:** `tests/test_chat_completions_contract.py` (non-stream + tool) and `tests/test_chat_completions_streaming.py` (stream SSE + `[DONE]` + `include_usage`). These already assert the OpenAI protocol shape that OpenCode will consume.

---

### `docs/claude-code-smoke.md` (docs, modify)

**Analog:** self. Replace the two repo-relative invocation forms with the new CLI commands once PKG-02 ships:
- `docs/claude-code-smoke.md:20` `uv run python scripts/smoke_offline.py` → `llm-gateway-advisor smoke` (offline launcher now a CLI subcommand).
- `docs/claude-code-smoke.md:46` `uv run python -m llm_gateway_advisor.cli validate-config ...` → `llm-gateway-advisor validate-config ...`.
- `docs/claude-code-smoke.md:56` `uv run uvicorn llm_gateway_advisor.app:create_app --factory ...` → `llm-gateway-advisor serve ...`.
- Add an `llm-gateway-advisor init` step before validate-config (mirrors the new OpenCode doc).

---

## Shared Patterns

### CLI safe-failure contract (apply to ALL new subcommands)
**Source:** `src/llm_gateway_advisor/cli.py:44-57, 60-86`; test guard `tests/test_ledger_cli.py:139-165`.
**Apply to:** `init`, `serve`, `smoke` handlers.
- Return `int` exit codes; `0` success, nonzero failure.
- Catch typed exceptions only; print ONE safe line to `sys.stderr`; never emit tracebacks or secrets.
- Test invariant: `assert "traceback" not in (output.out + output.err).lower()`.

### Redaction (apply to any subcommand that emits ledger/usage data)
**Source:** `src/llm_gateway_advisor/cli.py:85` (`print(json.dumps(redact_value(result), ...))`); `tests/test_ledger_cli.py:66-82` (`_assert_no_sensitive_output`).
**Apply to:** `smoke` if it prints usage; `ledger` (already correct).

### App construction + lifespan (apply to `serve` and `smoke`)
**Source:** `src/llm_gateway_advisor/app.py:22-62`.
```python
def create_app(settings=None, adapters=None, ledger=None, adapter_registry=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await app.state.ledger.open()
        try: yield
        finally: await app.state.ledger.close()
    ...
```
`serve` calls `uvicorn.run(create_app(...), host=..., port=...)`. `smoke` calls `create_app(adapters=fake_adapters)` then exercises `/v1/messages` + `/v1/chat/completions` in-process. Offline adapters injected via `registry_from_adapters` path (`app.py:44-46`).

### Fixture-replay adapter injection (apply to `smoke`)
**Source:** `scripts/smoke_offline.py:80-103` + `src/llm_gateway_advisor/adapters/fake.py:21-137`.
The fake adapter is injectable ONLY through Python (`create_app(adapters=...)`), never through YAML — the validator rejects adapter types other than `anthropic`/`openai_compatible` (`src/llm_gateway_advisor/config/validate.py:14`, `SUPPORTED_ADAPTERS`). The CLI `smoke` subcommand is the supported bridge for this injection (`docs/claude-code-smoke.md:25`). Preserve this boundary.

### Config discovery order (apply to `load_settings` + `init`)
**Source:** `src/llm_gateway_advisor/config/settings.py:179-189` (current: explicit path OR `DEFAULT_SETTINGS_PATH`).
**Target (PKG-02):** deterministic order — explicit `--config` arg → `LLM_GATEWAY_CONFIG` env → `~/.config/llm-gateway-advisor/gateway.yaml` → packaged default template (via `importlib.resources`). `init` writes to the user-config location and refuses to overwrite.

---

## All Repo-Relative Resource Path Risks (PKG-01 blockers)

| Location | Current code | Risk | Fix |
|---|---|---|---|
| `src/llm_gateway_advisor/config/settings.py:14` | `Path(__file__).resolve().parents[3] / "config" / "gateway.example.yaml"` | resolves to repo-root `config/`, not packaged | load packaged template via `importlib.resources` |
| `scripts/smoke_offline.py:32-34` | `REPO_ROOT = Path(__file__).resolve().parents[1]`; `REPO_ROOT/"tests"/"fixtures"/...` | `tests/` is not packaged | move needed fixtures into `src/llm_gateway_advisor/resources/`, load via `importlib.resources` |
| `tests/test_smoke_offline_launcher.py:10-17` | same `REPO_ROOT` + `tests/fixtures` | test-only, OK in repo; but if the launcher moves to the package, point this test at the packaged module | import packaged `cli_smoke` directly |
| all `tests/*.py` | `Path(__file__).parent / "fixtures" / ...` | test-only, fine | no change |
| `config/gateway.example.yaml` | lives outside `src/` | not in wheel | copy into `src/llm_gateway_advisor/resources/` |

`grep` confirms **zero** `importlib.resources` usage exists today (search of `src/ tests/ scripts/`). PKG-01 introduces it.

---

## Hatchling Package-Data Status

- Build backend = hatchling (`pyproject.toml:1-3`). 
- **No `[tool.hatch.build.targets.wheel]` section** → hatchling auto-detects the package under `src/llm_gateway_advisor/` and includes only `.py`-importable content by default.
- `config/` and `tests/fixtures/` are **outside** `src/` → **not in the wheel today**.
- PKG-01 action: relocate template + smoke fixtures into `src/llm_gateway_advisor/resources/` (a real subpackage). Verify inclusion with `uv build --wheel` + `unzip -l` in the wheel test (PKG-03). Add `[tool.hatch.build.targets.wheel] packages = ["src/llm_gateway_advisor"]` explicitly for clarity if needed.

---

## Reusable Fake Provider / Fixture Acceptance (already proven)

- **Adapter:** `src/llm_gateway_advisor/adapters/fake.py:FakeProviderAdapter` — replays `tests/fixtures/**/*.json` keyed by `fixture_id`. Fully reusable; the CLI `smoke` reuses it unchanged.
- **App builder:** `scripts/smoke_offline.py:create_offline_app` — proven by `tests/test_smoke_offline_launcher.py` (3 tests: non-stream, stream advisor hold/resume, request-time override rejection). Extract into `src/llm_gateway_advisor/cli_smoke.py` with resource-loaded fixtures.
- **OpenAI fixtures** (`tests/fixtures/chat_completions/`, 10 files) cover all five AGENT-01 categories (stream/non-stream/tool/error/usage) and are asserted by `test_chat_completions_contract.py` + `test_chat_completions_streaming.py`. Reuse for the OpenCode doc's curl examples.

---

## No Analog Found

| File | Role | Data Flow | Reason |
|---|---|---|---|
| `tests/test_wheel_install.py` | test / infra | batch | No subprocess/venv-build test exists in repo; net-new PKG-03 harness |
| `docs/opencode-smoke.md` | docs | n/a | No OpenCode doc exists (only Claude Code); use `docs/claude-code-smoke.md` as structural template + `test_chat_completions_*.py` as protocol anchors |

Both have strong partial analogs listed above, so the planner is not blocked.

---

## Metadata

**Analog search scope:** `src/llm_gateway_advisor/**`, `tests/**`, `scripts/`, `config/`, `docs/`, `pyproject.toml`, `.planning/ROADMAP.md`, `.planning/REQUIREMENTS.md`, `.planning/milestones/v1.0-phases/04-hardening-claude-code-acceptance/`.
**Files scanned:** 18 source/doc/config files + 5 test analogs.
**Key symbols:** `cli.main`, `app.create_app`, `config.settings.load_settings` / `DEFAULT_SETTINGS_PATH`, `config.validate.validate_settings` / `SUPPORTED_ADAPTERS`, `adapters.fake.FakeProviderAdapter`, `adapters.registry.registry_from_adapters`, `scripts.smoke_offline.create_offline_app`.
**Pattern extraction date:** 2026-07-23.
