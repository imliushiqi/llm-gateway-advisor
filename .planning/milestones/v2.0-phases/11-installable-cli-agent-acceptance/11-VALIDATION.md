---
phase: 11
slug: installable-cli-agent-acceptance
status: ready
nyquist_compliant: true
wave_0_complete: false
created: 2026-07-23
---

# Phase 11 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.
> Phase goal: 用户可在仓库外通过 pip/uvx 安装并运行 gateway console entrypoint（模板/fixtures 经 `importlib.resources` 打包），CLI 提供确定配置发现顺序的 `init` / `serve` / `validate-config` / 离线 `smoke` 子命令（`init` 拒绝覆盖），并存在无网络、干净临时目录 wheel 安装 + CLI 冒烟的自动化验证路径；OpenCode 经 OpenAI-compatible 配置接入，stream/non-stream/tool/error/usage 离线 fixture-first 验收通过；Claude Code v1 离线 smoke 在双 ingress 并存后仍通过；v1 golden fixtures 与全量 baseline 字节级不变。
> Requirements: PKG-01, PKG-02, PKG-03, AGENT-01, AGENT-02（见 `.planning/REQUIREMENTS.md`）。
> Scope 依据：`.planning/ROADMAP.md` Phase 11 success criteria、`config/gateway.example.yaml`、`scripts/smoke_offline.py`、`docs/claude-code-smoke.md`、`pyproject.toml`、`src/llm_gateway_advisor/cli.py`、`.planning/research/PITFALLS.md`（fake adapter 仅可经 Python 注入，绝不经 YAML；provider 边界永不放行任意 adapter）。
> Plan/wave 编号已按 `11-01..11-03` 分解回填；计划级 `<verify><automated>` 命令是执行时权威。

---

## Adversarial current-state findings（进入 Phase 11 前已核实，Phase 11 必须闭合的缺口）

> 本 phase 尚未开始（ROADMAP `0/TBD`）。下列事实由 Nyquist 审计实际读取代码与运行测试得出，不是实现声称。Phase 11 的全部 Wave 0 / 硬约束围绕闭合这些缺口设计。

| # | 缺口 | 证据（已核实） | 影响 |
|---|------|----------------|------|
| F-1 | **无 console entrypoint** | `pyproject.toml` 仅有 `[build-system]`，无 `[project.scripts]`；无 `src/llm_gateway_advisor/__main__.py` | pip/uvx 安装后无 `llm-gateway-advisor` 命令；PKG-01/02 未满足 |
| F-2 | **CLI 子命令不全** | `cli.py` 仅注册 `validate-config` 与 `ledger`（sessions/session）；无 `init` / `serve` / `smoke` | PKG-02 未满足 |
| F-3 | **无 importlib.resources** | `scripts/smoke_offline.py` 用 `Path(__file__).resolve().parents[1]/"tests"/"fixtures"`；`settings.py` 的 `DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parents[3]/"config"/"gateway.example.yaml"`（源码布局 repo 相对） | 仓库外安装运行会读不到 fixtures/模板 → 崩溃；PKG-01 未满足 |
| F-4 | **wheel 不打包资源** | `pyproject.toml` 无 `[tool.hatch.build.targets.wheel]` force-include / package-data；无 `MANIFEST.in` | hatchling 仅自动打 `src/llm_gateway_advisor` 代码包，`config/` 与 `tests/fixtures/` 不进 wheel |
| F-5 | **配置发现无确定链** | `load_settings(path=None)` 仅 `path or DEFAULT_SETTINGS_PATH`；无 `LLM_GATEWAY_CONFIG` env、无 cwd `./gateway.yaml` 回退 | PKG-02「配置发现顺序确定」未满足 |
| F-6 | **无 wheel 安装自动化** | 无任何"干净临时目录 build+install+invoke entrypoint"的测试 | PKG-03 未满足 |
| F-7 | **无 OpenCode 验收** | 产品侧无 OpenCode doc / 配置样例 / 离线 smoke 路径（仅在 `.planning/` 出现） | AGENT-01 未满足 |
| F-8 | **requires-python `>=3.14`** | `pyproject.toml` | uvx 默认解释器可能不满足；需在 PKG-03 wheel smoke 中显式证明可安装/可运行 |
| ✅ | OpenAI fixture 矩阵已存在 | `tests/fixtures/chat_completions/`（success.text/tool non-stream、stream.text-and-terminal、stream.include-usage、stream.multi-tool-fragments、stream.advisor-hold-resume(+high-fidelity)、stream.budget-terminal、error.budget-preflight） | AGENT-01 的 fixture 基底已就绪，Phase 11 复用而非新建协议 |
| ✅ | Claude Code smoke 基建已存在 | `scripts/smoke_offline.py` + `docs/claude-code-smoke.md` + `tests/test_smoke_offline_launcher.py`（实测 green） | AGENT-02 基底已就绪；Phase 11 需证明双 ingress 并存后仍 green |
| ✅ | 全量 baseline 实测 green | `uv sync --extra dev` 后 `uv run python -m pytest -q` → **293 passed**（含 v1 168 golden） | SEAM-02 进入门已就位 |

**Baseline 数字校正：** Phase 10 VALIDATION 写作时引用 "264-test"，当前实测为 **293**（Phase 10 完成后净增）。本 phase 以实测 **293** 为冻结进入基线，不再使用陈旧 264。

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest（uv-managed venv，`tests/conftest.py` 内 test-local asyncio hook，无外部 pytest-asyncio） |
| **Config file** | `pyproject.toml`（`[tool.pytest.ini_options]` pythonpath=`["src"]`）+ `tests/conftest.py` |
| **Prep（dev 依赖）** | `uv sync --extra dev`（安装 pytest/pyyaml；CI/本地首次必跑） |
| **Quick run command** | `uv run pytest -q tests/ -x` |
| **Full suite command** | `uv run pytest -q` |
| **Phase-scope run command** | `uv run pytest -q tests/test_cli_installable.py tests/test_wheel_offline.py tests/test_agent_smoke_acceptance.py tests/test_smoke_offline_launcher.py tests/test_ledger_cli.py tests/test_config_dry_run.py` |
| **Estimated runtime** | < 5 秒（含 293 baseline < 2s 实测；wheel build/install 是单次额外开销，预算反馈延迟上限 60 秒） |
| **Frozen baseline gate** | 全量 `uv run pytest -q` 必须含 v1 168-test golden baseline 原样通过（SEAM-02 不可变 exit gate），且 `git diff` 证明既有 v1 fixtures 零修改 |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest -q tests/ -x`
- **After every plan wave:** Run `uv run pytest -q`（全量）
- **Wheel/packaging 任务后：** 在干净临时目录额外跑 wheel build+install+entrypoint smoke（PKG-03，见 map）
- **Before `/gsd:verify-work`:** 全量 green，且 `git diff` 证明既有 v1 fixture 零修改、新增资源严格 additive
- **Max feedback latency:** 60 秒（wheel install 单次开销纳入预算）

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| baseline | all | all | (invariant / SEAM-02) | T-11-04 | 冻结 293-test baseline（含 v1 168 golden）原样通过；既有 v1 golden fixtures 字节级不变；新增 fixture/资源严格 additive | integration | `uv run pytest -q` | ✅ | ⬜ pending |
| console-entrypoint | TBD | W1 | PKG-01 | T-11-01, T-11-02 | `[project.scripts]` 暴露 console entrypoint；`uvx`/pip 安装后于仓库目录之外调用返回 0 并可执行子命令；`python -m llm_gateway_advisor` 与 entrypoint 行为一致（新增 `__main__.py`） | packaging smoke | `uv run pytest -q tests/test_console_entrypoint.py` | ❌ W0 | ⬜ pending |
| resource-packaging | TBD | W1 | PKG-01 | T-11-01, T-11-04 | 模板与 fixtures 经 `importlib.resources` 访问；构建后 wheel 内可见；安装到独立 prefix 后 `importlib.resources.files(...)` 仍可读取，不依赖仓库相对路径 | packaging unit | `uv run pytest -q tests/test_packaging_resources.py` | ❌ W0 | ⬜ pending |
| init-no-overwrite | TBD | W1 | PKG-02 | T-11-02 | `init` 从打包模板生成配置；目标已存在时**拒绝覆盖**（fail-closed，非零退出 + 安全信息），不静默改写 | unit | `uv run pytest -q tests/test_cli_subcommands.py -k init_overwrite` | ❌ W0 | ⬜ pending |
| serve-smoke-subcommands | TBD | W1 | PKG-02 | T-11-02 | CLI 暴露 `serve`（启动 `/v1/messages` + `/v1/chat/completions` 双 ingress）与离线 `smoke` 子命令；`smoke` 经 Python 注入 `FakeProviderAdapter`（**绝不**经 YAML），零网络/零凭证 | unit + smoke | `uv run pytest -q tests/test_cli_subcommands.py` | ❌ W0 | ⬜ pending |
| config-discovery-order | TBD | W1 | PKG-02 | T-11-05 | 确定配置发现顺序：`--config` 显式路径 → `LLM_GATEWAY_CONFIG` env → cwd `./gateway.yaml` → 打包默认模板（importlib.resources）；顺序固定且可在离线 fixture 中断言 | unit | `uv run pytest -q tests/test_cli_subcommands.py -k config_discovery` | ❌ W0 | ⬜ pending |
| validate-config-subcommand | TBD | W1 | PKG-02 | — | `validate-config` 子命令保持现状（Phase 6-10 既有），dry-run 不触网/不构造 adapter；本 phase 仅证明其在 console entrypoint 下仍可用 | unit（回归） | `uv run pytest -q tests/test_config_dry_run.py tests/test_ledger_cli.py` | ✅ | ⬜ pending |
| wheel-install-smoke | TBD | W2 | PKG-03 | T-11-01, T-11-03, T-11-08 | 干净临时目录 `uv build` → `pip install` wheel → 调用 console entrypoint `smoke`（离线）返回成功；全程**无网络、无凭证**；证明 `requires-python>=3.14` 下的可安装性 | integration（packaging） | `uv run pytest -q tests/test_wheel_install_smoke.py` | ❌ W0 | ⬜ pending |
| opencode-matrix | TBD | W2 | AGENT-01 | T-11-03, T-11-05 | OpenCode 经 OpenAI-compatible 配置接入；stream/non-stream/tool/error/usage 离线 fixture-first smoke 全过；复用 Phase 9 `chat_completions/` fixtures；新增 OpenCode 配置样例与验收 doc；error 形态为 OpenAI shape、无 Anthropic/内部 marker 泄漏 | golden fixture + smoke | `uv run pytest -q tests/test_opencode_acceptance.py` | ❌ W0 | ⬜ pending |
| claude-code-smoke-regression | TBD | W2 | AGENT-02 | T-11-03, T-11-04 | Claude Code v1 离线 smoke（`scripts/smoke_offline.py` + `/v1/messages` 路径）在双 ingress 并存后仍通过；既有 launcher 测试保持 green；内部 marker 不泄漏 | smoke（回归） | `uv run pytest -q tests/test_smoke_offline_launcher.py` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

**Threat refs:**
- **T-11-01** — repo 相对路径泄漏：wheel 安装的 entrypoint 仍依赖 `Path(__file__).parents[N]` 或 `tests/fixtures/` 相对路径，仓库外执行崩溃或读不到资源（PITFALLS：离线 fixture 必须随包可定位）。
- **T-11-02** — entrypoint/子命令缺失或覆盖：无 `[project.scripts]`/`__main__.py`；缺 `serve`/`init`/`smoke`；`init` 静默覆盖已有配置（非 fail-closed）。
- **T-11-03** — smoke 网络/凭证泄漏：离线 smoke 路径意外需要网络或 live `ANTHROPIC_API_KEY`，或绕过设计放行 YAML 伪造 adapter（fake adapter 仅可经 Python `create_app(adapters=...)` 注入，绝不经 YAML——provider 边界红线）。
- **T-11-04** — v1 fixture / baseline 回归：双 ingress 或打包改动原地改写 v1 golden fixtures，或破坏 293-test baseline / 168 golden 子集（SEAM-02 不可变门）。
- **T-11-05** — 配置发现不确定 / OpenAI error 形态泄漏：发现顺序不固定（隐式 cwd/env 难以复现）；OpenCode 验收路径上 error/usage 非 OpenAI shape 或泄漏 Anthropic / 内部 marker（构建于 Phase 9 OAI-05 之上，不得退化）。
- **T-11-08** — 解释器门：`requires-python>=3.14` 下 uvx 默认解释器不可用导致安装失败；需在 PKG-03 显式证明可装可跑。

---

## Wave 0 Requirements

### 打包配置（PKG-01/03；闭合 F-1/F-3/F-4）

- [ ] `pyproject.toml` 增 `[project.scripts]` console entrypoint（指向 `llm_gateway_advisor.cli:main`）。
- [ ] 新增 `src/llm_gateway_advisor/__main__.py`，使 `python -m llm_gateway_advisor` 与 entrypoint 一致。
- [ ] 增 `[tool.hatch.build.targets.wheel]` force-include / package-data：将 `config/gateway.example.yaml` 与 smoke 所需 fixtures 纳入 wheel；或迁移模板/fixtures 到包内（`src/llm_gateway_advisor/...`）并经 `importlib.resources` 访问。
- [ ] `scripts/smoke_offline.py` 与 `settings.DEFAULT_SETTINGS_PATH` 改为 `importlib.resources.files(...)` 解析，消除 `parents[N]` 仓库相对依赖（行为不变，仅定位方式更换）。

### CLI 子命令与配置发现（PKG-02；闭合 F-2/F-5）

- [ ] `cli.py` 注册 `init` / `serve` / `validate-config`（保留）/ `smoke`（离线）。
- [ ] `init`：从打包模板写配置；目标存在 → **fail-closed 非零退出 + 安全信息**，不覆盖。
- [ ] `serve`：启动双 ingress（`/v1/messages` + `/v1/chat/completions`）。
- [ ] `smoke`：经 Python 注入 `FakeProviderAdapter` 启动离线 app（与 `scripts/smoke_offline.py` 同路径），**绝不**经 YAML。
- [ ] `load_settings` 增确定发现链：`--config` → `LLM_GATEWAY_CONFIG` env → cwd `./gateway.yaml` → 打包默认模板；顺序固定、可在 fixture 中断言。

### OpenCode 验收（AGENT-01；闭合 F-7）

- [ ] 新增 OpenCode 配置样例（OpenAI-compatible provider 指向 gateway `http://127.0.0.1:8000`，`/v1/chat/completions`）与 `docs/opencode-smoke.md`。
- [ ] 复用 Phase 9 `tests/fixtures/chat_completions/` 矩阵，覆盖 stream / non-stream / tool / error / usage 五类；不新建协议 fixture，仅新增 OpenCode 驱动路径。
- [ ] error 形态断言为 OpenAI error object / terminal frame，无 Anthropic 命名、无内部 `advisor_*` marker 泄漏。

### 新增测试文件（Wave 0）

- [ ] `tests/test_console_entrypoint.py` — entrypoint 可调用、`__main__` 一致。
- [ ] `tests/test_packaging_resources.py` — `importlib.resources` 可定位模板/fixtures；模拟仓库外 prefix。
- [ ] `tests/test_cli_subcommands.py` — `init` 不覆盖、`serve` 接线、`smoke` 离线、配置发现顺序。
- [ ] `tests/test_wheel_install_smoke.py` — 干净临时目录 build+install+invoke `smoke`，无网无凭证。
- [ ] `tests/test_opencode_acceptance.py` — OpenCode OpenAI-compatible 五类 fixture-first smoke。

### Test prerequisites（analog 锚点）

- [ ] `init` 不覆盖：analog `test_ledger_cli.py::test_ledger_inspection_errors_are_safe_and_nonzero`（非零退出 + 安全信息、无 traceback）。
- [ ] `smoke` 离线不触网：analog `test_config_dry_run.py::test_validation_does_not_construct_adapters_or_call_network`（monkeypatch 所有 adapter 构造/方法为 raise）。
- [ ] OpenAI error/usage 形态、marker 不泄漏：analog `test_chat_completions_errors.py` + `test_chat_completions_streaming.py`（advisor hold/resume 不泄漏 marker 的用例）。
- [ ] Claude Code smoke 回归：既有 `test_smoke_offline_launcher.py` 直接复用（不改 v1 launcher 行为）。
- [ ] 现有 fake provider replay 复用（无新 fake 基础设施）。

### Explicit hard constraints（本 phase 自审清单）

- [ ] **console entrypoint 存在且仓库外可跑**：`[project.scripts]` + `__main__.py`；干净 venv 安装后 entrypoint 返回 0。
- [ ] **资源经 importlib.resources**：模板/fixtures 随 wheel 分发并经 `importlib.resources` 读取；无 `parents[N]` / 无 `tests/fixtures` 仓库相对路径残留（grep gate）。
- [ ] **init 拒绝覆盖**：目标存在即 fail-closed，绝不静默改写。
- [ ] **smoke 零网络/零凭证/不绕过 provider 边界**：fake adapter 仅 Python 注入，绝不经 YAML；`smoke` 路径 monkeypatch 证明不触网。
- [ ] **v1 fixtures 不修改**：新增资源严格 additive；`git diff` 显示既有 fixture 零改动；293 baseline（含 168 golden）原样通过。
- [ ] **config 发现顺序固定**：显式 → env → cwd → 打包默认，可在离线 fixture 中逐级断言。

---

## Manual-Only / Out-of-Band Verifications

| Behavior | Requirement | Why Out-of-Band | Test Instructions |
|----------|-------------|-----------------|-------------------|
| 真实 Claude Code CLI / OpenCode 二进制 + live `ANTHROPIC_API_KEY` 的客户端集成 | （OTH-03，**v2.0 之外**） | 需 operator 侧真实 credential 与真实客户端二进制，显式 deferred，非 v2.0 验收门 | 由 operator out-of-band 执行；不阻塞 v2.0。本 phase 的 AGENT-01/AGENT-02 验收**全部 fixture-first 离线自动**，不依赖此项 |

**v2.0 自动验收内无手动门**：PKG-01..03 与 AGENT-01/02 均为离线、fixture-first、网络无关的自动化验证。唯一列出的"手动"项是 OTH-03 真实客户端 live 集成，已显式归入 deferred（非本 phase、非 v2.0 验收门）。

---

## Exit Criteria

- [ ] PKG-01、PKG-02、PKG-03、AGENT-01、AGENT-02 在 Per-Task Verification Map 中全部 ✅ green。
- [ ] 全量 `uv run pytest -q` 绿（含 v1 168-test golden baseline；进入基线 **293**）。
- [ ] `git diff` 证明既有 v1 fixture 零修改、新增资源（fixtures/模板/entrypoint）严格 additive。
- [ ] 干净临时目录 wheel 安装 + 离线 `smoke` 自动化路径存在且通过（无网络、无凭证）。
- [ ] `grep` gate：仓库相对路径（`parents[N]`、`tests/fixtures` 相对引用）不在安装后运行的代码路径中。
- [ ] Manual-Only 表内无 v2.0 验收门（OTH-03 真实客户端为 deferred，不计入）。
