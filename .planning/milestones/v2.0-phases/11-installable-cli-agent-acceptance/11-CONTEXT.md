# Phase 11: Installable CLI & Agent Acceptance - Context

**Gathered:** 2026-07-23
**Status:** Ready for planning
**Mode:** Auto-generated (autonomous flow — smart discuss condensed)

<domain>
## Phase Boundary

把 v2.0 已稳定的双 ingress gateway 收敛为可安装、可在仓库外运行的离线 CLI，并以 fixture-first、网络无关的方式闭环 OpenCode 与既有 Claude Code 两条 Agent 验收路径。本 Phase 不触碰 orchestration / transcript / budget / schema 核心业务流，只在外围（打包、CLI、配置发现、离线 smoke、Agent 配置样例）交付：

- **PKG-01**：项目可通过 pip/uvx 安装并暴露 PEP 621 console entrypoint，在仓库目录之外可运行；运行所需的模板与 fixtures 经 `importlib.resources` 从安装包内加载（不依赖仓库相对路径）。
- **PKG-02**：CLI 提供 `init`、`serve`、`validate-config`、`smoke`（离线）子命令；`init` 拒绝覆盖已有配置文件；配置发现顺序确定、文档化。
- **PKG-03**：自动化验证可在无网络的干净临时目录中安装 wheel 并执行 CLI 冒烟（网络无关）。
- **AGENT-01**：OpenCode 可经 OpenAI-compatible provider 配置接入 gateway；其配置样例与离线 fixture-first smoke 验收路径（stream / non-stream / tool / error / usage）齐备并通过。
- **AGENT-02**：Claude Code 的 v1 离线 smoke 验收路径在 v2.0 双 ingress 改造后仍然通过（首发 Agent 不回归）。

Requirements: PKG-01, PKG-02, PKG-03, AGENT-01, AGENT-02。全程 fixture-first、网络无关、无真实 credential。

不包含：Codex 验收（CDX-01，需先做 Responses-wire spike）、OpenAI Responses API ingress（OTH-01）、多 uvicorn worker 共享 SQLite（OTH-02）、R25 三项 live operator client-integration（OTH-03，需真实 CLI session / live API key / client-specific headers）。

</domain>

<decisions>
## Implementation Decisions

### 打包：PEP 621 console script + hatchling（研究结论，非可选）
- 在 `pyproject.toml` 新增 PEP 621 `[project.scripts]` console entrypoint，目标 `llm_gateway_advisor.cli:main`（`main(argv)` 已存在并返回 exit code）。建议命令名 `llm-gateway-advisor`（与包名一致、hyphenated）。构建后端沿用现有 `hatchling`，不引入新构建依赖。
- 必须配置 hatchling 把运行所需资源打进 wheel：当前 `config/gateway.example.yaml`（仓库根）与 smoke 依赖的 fixtures（`tests/fixtures/...`）都在包目录之外、仓库相对引用，**wheel 安装后这两条路径不存在** —— 这是 PKG-01「仓库外可运行」的两个具体阻塞点。决策：将运行时模板与 smoke fixtures 移/复制到可导入的包命名空间下（如 `src/llm_gateway_advisor/templates/`、`src/llm_gateway_advisor/_smoke_fixtures/`），并经 `importlib.resources` 加载，使 wheel 安装即可用。
- `settings.py` 在 runtime 直接 `import yaml`，但 `PyYAML` 当前仅列于 dev extra；它虽已由锁定 runtime 依赖传递解析，依赖传递关系并不可靠。Phase 11 将 `PyYAML` 提升为直接 runtime metadata，并从 dev extra 移除。这是对已安装依赖闭包的声明性修正（不新增解析包），符合“v2.0 仅新增 aiosqlite”的栈膨胀约束意图。
- **只打包运行所需的最小子集**：`init` 模板（gateway.example.yaml）+ `smoke` 实际 replay 的 fixture 子集。`tests/fixtures/` 全量仍属测试侧，不整包打入发行 wheel（保持包精简、测试 fixture 不泄漏进发行物）。OpenCode 验收用的 chat_completions fixtures 保留在 tests/ 由 fixture-first 验收测试消费，无需打进 wheel。

### importlib.resources（PKG-01，首次引入）
- 仓库当前**没有任何** `importlib.resources` / `importlib_resources` 使用。本 Phase 首次引入，统一作为「安装包内资源」加载入口，替换两条仓库相对路径：
  1. `src/llm_gateway_advisor/config/settings.py:13-14` 的 `DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parents[3] / "config" / "gateway.example.yaml"` —— 解析到仓库根 `config/gateway.example.yaml`，仓库外安装即失效。改为读包内模板资源。
  2. `scripts/smoke_offline.py:31-34` 的 `REPO_ROOT = Path(__file__).resolve().parents[1]` 与 `tests/fixtures/messages`、`tests/fixtures/streaming` —— 仓库相对，仓库外安装即失效。CLI `smoke` 子命令改读包内 smoke fixture 资源。
- `FakeProviderAdapter`（`src/llm_gateway_advisor/adapters/fake.py`）当前以 `fixture_dir` + `Path.glob()` 读盘；smoke 路径在注入前需把包内资源解析为它可消费的形态（保持 adapter 边界不变，资源解析在 CLI/launcher 层完成）。

### CLI 子命令（PKG-02，扩展现有 argparse）
- 现有 `src/llm_gateway_advisor/cli.py` 为标准库 `argparse`，已有 `validate-config [path]`、`ledger sessions [path]`、`ledger session <gateway_session_id> [path]`（`prog="llm_gateway_advisor"`，`main()` 返回 exit code）。**无** `serve` / `init` / `smoke`，无 `__main__.py`，无 `[project.scripts]`。本 Phase 在既有 subparser 结构上**新增**三个子命令，沿用 argparse，不引入 Click/Typer：
  - **`serve`**：基于 `create_app(...)`（`src/llm_gateway_advisor/app.py`，FastAPI factory，已注册 `/v1/messages` 与 `/v1/chat/completions` 双 ingress）启动 uvicorn；支持 `--host`/`--port`/`--config`。
  - **`init [target]`**：把包内 `gateway.example.yaml` 模板写到目标路径（默认 cwd `gateway.yaml`）；**目标已存在则拒绝覆盖、非零退出、不写文件**（no-overwrite 硬约束）。
  - **`smoke`**（离线）：把 `scripts/smoke_offline.py` 的 `create_offline_app()` 逻辑（注入 `FakeProviderAdapter` replay 包内 fixtures、provider 名映射保持 route resolution 不变）迁入 CLI，资源改走 `importlib.resources`；可起服务或一次性自检。`validate-config`、`ledger` 子命令保持现状。
- **配置发现顺序（确定、文档化）**：当前 `load_settings(path=None)` 仅支持「显式 path → 仓库根 example yaml」，无 cwd/env/XDG 发现。本 Phase 锁定确定优先级（高 → 低）：
  1. 显式 `--config <path>` CLI 参数；
  2. `LLM_GATEWAY_CONFIG` 环境变量；
  3. 当前工作目录 `./gateway.yaml`；
  4. 包内默认模板（`importlib.resources`，即 `init` 写出的同一份 example）。
  不存在的已选 YAML 不再静默吞掉默认值之外的路径，发现顺序对 operator 明确可见。`serve` 落到模板默认即可在仓库外启动（真实 provider 仍由 operator 通过 env 提供 key，模板不含 secret）。

### PKG-03：干净临时目录 wheel 安装冒烟（网络无关）
- 自动化验证路径：构建 wheel（`uv build` / `python -m build --wheel`）→ 在干净临时目录建独立 venv → `pip install <wheel>`（离线、依赖已缓存）→ 在**空 cwd、仓库外**运行 `llm-gateway-advisor smoke`（及 `validate-config`）→ 断言 exit 0 与 fake-provider 预期输出、断言无网络调用。
- 网络无关性由 `smoke` 的 fake adapter replay + 包内 fixture 资源保证；`FakeProviderAdapter.network_calls` 维持 `0`（`tests/test_fake_provider.py` 已断言此不变量）。不接触 PyPI index 发布（见 Deferred）。

### AGENT-01：OpenCode 仅 OpenAI-compatible / Chat Completions 验收（非 Codex）
- OpenCode 经 **OpenAI-compatible provider 配置**接入，走 Phase 9 的 `POST /v1/chat/completions` ingress（与 Anthropic ingress 共享同一 canonical transcript / advisor orchestration，不 fork 业务流）。
- 验收为 **fixture-first、离线、网络无关**：复用 Phase 9 已锁定的 `tests/fixtures/chat_completions/` fixtures（覆盖 stream / non-stream / tool / error / usage：`success.text-non-stream`、`success.tool-non-stream`、`stream.text-and-terminal`、`stream.advisor-hold-resume`、`stream.multi-tool-fragments`、`stream.include-usage`、`stream.budget-terminal`、`error.budget-preflight`、`request.tool-round-trip`），以 fake adapter 经 `create_app(adapters=...)` 注入，按既有 conftest `TestClient(create_app(...))` 模式编写验收测试。
- **配套交付一份 OpenCode 配置样例 + 说明文档**（当前仓库无任何 OpenCode 工件，本 Phase net-new；落位建议 `docs/`，与 `claude-code-smoke.md` 并列）。
- **兼容性表述必须准确（PROJECT/REQUIREMENTS Out of Scope，反模式）**：本 ingress 仅构成 OpenCode 的 Chat Completions acceptance；**不得宣称 Codex 支持**。Codex 公开 custom-provider 配置依赖 Responses API `wire_api`，Chat Completions ingress 不足以充当 Codex 接入 —— 以 Chat Completions 冒充 Codex 是研究明确标记的反模式。Codex 归 CDX-01 deferred。

### AGENT-02：Claude Code v1 离线 smoke 回归
- 现有 Claude Code 离线 smoke 路径（`docs/claude-code-smoke.md` + `scripts/smoke_offline.py` + `tests/test_smoke_offline_launcher.py`）在双 ingress（Phase 9/10）改造后必须原样通过。Claude Code 配置为 `ANTHROPIC_BASE_URL=http://127.0.0.1:8000`（gateway root，不含 `/v1`；Claude Code 自行追加 `/v1/messages`）。
- 回归目标：`tests/test_smoke_offline_launcher.py`（已构建 `TestClient(smoke_offline.create_offline_app())`，断言 non-stream / streaming advisor hold→result→resume / strict-schema 400 / `network_calls == 0`）在 smoke 逻辑迁入 CLI + 资源改走 `importlib.resources` 后继续通过；`smoke` CLI 子命令成为该路径的统一入口（`scripts/smoke_offline.py` 可保留为薄 shim 或并入 CLI，由 plan 决定）。

### 跨切：fixture-first、fake provider、无真实 credential（边界硬约束）
- 全部验收走 `FakeProviderAdapter`（Python 层 `create_app(adapters=...)` 注入），**绝不**走真实 provider / live API key / 真实 CLI session。
- **provider 边界不可绕过（既有安全决策）**：config validator（`src/llm_gateway_advisor/config/validate.py`）只接受真实 adapter 类型（`anthropic` / `openai_compatible`）；fake adapter 只能经 Python 注入，**绝不能**经 YAML wire 任意 adapter（`docs/claude-code-smoke.md:22-24` 明示）。`smoke` CLI 子命令须维持此边界：离线 fake 注入在 Python 层完成，YAML 驱动的 `serve` 只接真实 adapter。

### Claude's Discretion
console script 命令名确切拼写（建议 `llm-gateway-advisor`）、包内资源目录命名与布局（`templates/` / `_smoke_fixtures/` 等，遵循 importable package 约定）、hatchling 打包非 `.py` 资源的配置形式（force-include 或目录内默认包含）、`init`/`serve`/`smoke` 的具体 flag 名与默认值、配置发现顺序中各优先级的确切命名（env 变量名、cwd 文件名）、PKG-03 测试 harness 形态（pytest subprocess + venv / shell 脚本）、`scripts/smoke_offline.py` 是保留为薄 shim 还是整体并入 CLI `smoke`、OpenCode 配置样例与说明文档的确切落位与格式、OpenCode fixture-first 验收的具体用例切分 —— 遵循既有 argparse / conftest `TestClient(create_app(adapters=...))` / `validate-config` dry-run / fail-closed 模式自定。

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `pyproject.toml` — hatchling backend（`[build-system]`）、PEP 621 `[project]` 元数据与依赖（`uvicorn` 已在依赖内）、`[tool.pytest.ini_options]`；**缺** `[project.scripts]`、缺包外资源打包配置、version `0.1.0`。
- `src/llm_gateway_advisor/cli.py` — `main(argv) -> int` argparse 入口（`:21`），现有 `validate-config`（`_validate_config` `:44`）、`ledger sessions` / `ledger session`（`_inspect_ledger` `:60`）。新增 `serve`/`init`/`smoke` 的落点；`if __name__ == "__main__"` guard 已在（`:118`）。
- `src/llm_gateway_advisor/app.py:22` — `create_app(...)` FastAPI factory（`app_settings or load_settings()`、可选 `adapters=` 注入、注册 `/v1/messages` + `/v1/chat/completions` 双 ingress）。`serve` 与 `smoke` 均经此 factory。
- `src/llm_gateway_advisor/config/settings.py:13-14` — `DEFAULT_SETTINGS_PATH`（仓库相对，**阻塞点**）；`load_settings(path=None)`（`:179`）配置发现入口；`Settings(BaseSettings)`（`:88`）、`LedgerConfig.database_path` 默认 `~/.local/share/llm-gateway-advisor/ledger.db`（`:58`）。
- `config/gateway.example.yaml` — `init` 写出的模板（ingress / routes / providers / observability / ledger / budget / advisor 全字段），需移入包内并经 `importlib.resources` 读取。
- `scripts/smoke_offline.py` — `create_offline_app()`（`:80`，fake adapter 注入 + provider 名映射 `provider1`/`provider3` 保持 route resolution）、`_build_merged_executor_fixture()`（`:67`，合并 non-stream response + stream events）、`main()` uvicorn 启动（`:106`）；`REPO_ROOT` + `tests/fixtures/` 仓库相对（**阻塞点**）。
- `src/llm_gateway_advisor/adapters/fake.py` — `FakeProviderAdapter`（`:20`，`network_calls=0`，replay fixtures、支持 non-stream/stream/tool/usage/error normalization），离线验收引擎。
- `src/llm_gateway_advisor/config/validate.py:26` — `validate_settings()`（网络无关 dry-run），`validate-config` 已用。
- `tests/conftest.py` — 既有 fake 注入与 app 构造模式：`TestClient(create_app(settings=..., adapters={"fake": fake_adapter}))`（`:94-97` 等），streaming executor/advisor 双 adapter 注入（`:132-149`）。OpenCode 验收测试按此模式编写。
- `tests/test_smoke_offline_launcher.py` — 已对 `create_offline_app()` 做 `TestClient` 回归（non-stream / streaming / 400 / no-network）；AGENT-02 回归目标。
- `tests/fixtures/chat_completions/` — Phase 9 锁定的 OpenAI fixtures（stream/non-stream/tool/error/usage 全覆盖），AGENT-01 fixture-first 验收基础。
- `docs/claude-code-smoke.md` — Claude Code v1 离线 smoke 指南（`ANTHROPIC_BASE_URL=http://127.0.0.1:8000`、offline 无 key、fake 经 Python 注入）；AGENT-02 回归依据，OpenCode 文档可与之并列。

### Established Patterns
- argparse subparser CLI、exit-code 返回、stderr 错误输出。
- fake provider 经 Python `create_app(adapters=...)` 注入、`network_calls=0` 不变量。
- fixture-first golden 事件序列、fake provider replay、frozen dataclass。
- `validate-config` dry-run、config validator 只接真实 adapter 类型（fail-closed provider 边界）。
- 双 ingress 共享 `create_app` / canonical transcript / orchestration，renderer 职责在 ingress 层。

### Integration Points
- `pyproject.toml`：`[project.scripts]` console entrypoint；hatchling 资源打包；可选 version bump。
- `cli.py:main()`：新增 `serve`/`init`/`smoke` subparser 与 handler。
- `config/settings.py`：`DEFAULT_SETTINGS_PATH` 改包内资源；`load_settings()` 实现确定配置发现顺序。
- `gateway.example.yaml` → 包内模板资源（`importlib.resources`）。
- `scripts/smoke_offline.py` `create_offline_app()` 逻辑 → CLI `smoke` 子命令（资源改 `importlib.resources`）。
- `app.py:create_app(settings, adapters=)`：`serve`（真实 adapter）/ `smoke`（fake adapter）共用 factory。
- `docs/`：新增 OpenCode 配置样例 + 说明；`claude-code-smoke.md` 保持回归。
- PKG-03 验收：新增「干净临时目录 wheel 安装 + CLI smoke」自动化测试（pytest/subprocess，网络无关）。

</code_context>

<specifics>
## Specific Ideas

遵循 `REQUIREMENTS.md` PKG-01..03 / AGENT-01..02 与 Out of Scope 表（Codex 验收、新依赖仅 aiosqlite 已加、Typer 等不引入）、`ROADMAP.md` Phase 11 goal 与 success criteria（含「v1.0 的 168-test golden baseline 原样通过」这一里程碑级 exit gate）、`PROJECT.md` Out of Scope（分发形态为 pip/uvx CLI；Codex 不在 v2.0）。两条仓库相对路径（`settings.py` 的 `DEFAULT_SETTINGS_PATH`、`smoke_offline.py` 的 `REPO_ROOT`/`tests/fixtures/`）是「仓库外不可运行」的具体根因，须由 `importlib.resources` + 包内资源根治。OpenCode 是本 Phase 的 net-new 客户验收（无既有工件），仅限 OpenAI-compatible / Chat Completions；Codex 明确不在 scope（CDX-01，Responses-wire spike 前置）。ROADMAP 未对本 Phase 设 research flag（打包/CLI/离线 smoke 均有既有代码与明确决策，无需运行时协议探测）。

里程碑级 exit gate：`uv run pytest -q` 全量套件（当前 293 tests）通过，其中 v1.0 的 168-test golden baseline 原样冻结不变。

</specifics>

<deferred>
## Deferred Ideas

- Codex 自定义 provider 接入（CDX-01）—— 需先做 Responses-wire 兼容 spike，再排期；v2.0 内不得以 Chat Completions 冒充 Codex 支持。
- OpenAI Responses API ingress（OTH-01，独立协议/事件模型，v3+）。
- 多 uvicorn worker 共享 SQLite（WAL / busy-timeout 验证）与更大规模并发（OTH-02）。
- R25 三项 operator client-integration 确认（真实 Claude Code CLI session / live `ANTHROPIC_API_KEY` / client-specific headers，OTH-03）—— out-of-band，需 operator 侧真实 credential。
- PyPI / 公共 index 发布（v2.0 仅承诺本地 pip/uvx 安装形态；index 发布与签名不在本里程碑）。
- 打包全部测试 fixtures 进发行 wheel（仅打包运行所需模板与 smoke fixture 子集，测试 fixture 保留 tests/）。

</deferred>
