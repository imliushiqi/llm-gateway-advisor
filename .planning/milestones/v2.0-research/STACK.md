# Stack Research

**Domain:** 本地、面向多 Coding Agent 的 LLM advisor-orchestrating API gateway（v2.0 新增能力）
**Researched:** 2026-07-23
**Confidence:** HIGH（新增依赖）；MEDIUM（OpenAI/Codex/OpenCode 的精确客户端兼容矩阵仍须以离线 fixtures 证实）

## Scope and Decision

v2.0 应保持 v1 的依赖面和分层不变。OpenAI ingress、SSE 转码、预算终止、provider presets、advisor-schema compatibility mode 都是 gateway 自有协议适配/编排逻辑，而不是再引入 SDK、代理框架或 agent framework 的理由。唯一推荐新增的运行时依赖是 `aiosqlite`，用它实现默认的本地持久化 ledger backend；其余工作建立在已锁定的 FastAPI、Pydantic、httpx、LiteLLM、structlog、uvicorn 与 pytest 上。

当前 `pyproject.toml` 没有 `[project.scripts]`，但已有可测试的 `argparse` CLI（`validate-config`）和独立 `scripts/smoke_offline.py`。发行功能应在 Hatchling 的现有构建配置中增加标准 PEP 621 console-script metadata，而非把 CLI 重写为一个新框架。

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| `aiosqlite` | `==0.22.1` | 默认 SQLite ledger/transcript backend 的异步访问 | 是 `sqlite3` 风格的 async API；每个 connection 使用共享工作线程和队列，避免在 FastAPI event loop 上阻塞。对单机、local-first、fixture-first 的 v2.0 正合适，且不会引入 ORM/migration/server 运维面。 |
| Python stdlib `sqlite3`（经 `aiosqlite`） | Python `>=3.14` | SQLite 文件、显式 schema、事务与 `PRAGMA` 初始化 | 既满足重启后持久化又维持单文件、可临时目录 fixture 测试、可离线运行。将 schema 和 migration 作为 gateway-owned repository 实现，避免把 transcript 模型泄漏给 ORM。 |
| FastAPI `fastapi.sse` | 保持 lock 的 `0.136.3`；升级单列维护任务，不随 v2 功能混入 | 两套 ingress 的响应边界；Anthropic event 与 OpenAI `data: {chunk}` / `data: [DONE]` SSE 序列 | v1 已使用 `EventSourceResponse` 和 `ServerSentEvent`。OpenAI ingress 也应由独立 renderer 产生 protocol-specific wire events，而服务/编排仍输出 canonical events。不要增加独立 SSE 包。 |
| LiteLLM | 保持 lock 的 `1.87.0`；provider matrix 以每个 preset fixture 验证后再升级 | 既有 OpenAI-compatible adapter 的可配置调用路径 | DeepSeek、OpenRouter、GLM/Zhipu 是 provider preset/route config，不是新的 adapter 家族。继续经 adapter registry 的 fail-closed capability、URL authority 与 header allowlist 控制，防止 ingress 参数直接决定上游目标。 |
| Hatchling + PEP 621 `[project.scripts]` | 已锁定 Hatchling `1.31.0` | wheel/sdist 构建和 `llm-gateway-advisor` console entry point | 现有构建后端已满足分发需求。声明 `llm-gateway-advisor = "llm_gateway_advisor.cli:main"`，保留现有 `argparse`，提供 `serve`、`validate-config`、`smoke` subcommands；`uvx` 会在临时隔离环境运行包所提供的 executable。 |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `pytest`（既有 dev dependency） | 保持既有 lock `8.4.1` | SQLite 临时文件、迁移、预算前拒绝、流中 cutoff、OpenAI SSE golden fixtures 与 CLI exit code 的离线验证 | 所有 v2 交付路径都应 fixture-first；把 fake provider replay 和断言的 protocol wire bytes 留在 pytest，而非以 live API 验收。 |
| `typer` | **不新增** | 不适用 | 当前 CLI 很小，已有 `argparse` 且可用函数级测试。只有未来 CLI 出现大量独立命令树、自动完成和丰富 shell UX 时，才评估 Typer；其当前 PyPI 版本为 `0.27.0`，但不应为 v2 的三命令入口引入。 |
| SQLAlchemy / Alembic | **不新增** | 不适用 | 只有产品转向 PostgreSQL、多 worker 跨主机部署、复杂查询/关系或正式迁移治理时再采用。v2 的 ledger 是顺序写入和按 session 读取，`aiosqlite` + 明确 SQL schema 更小、确定且更易 fixture 验证。 |
| OpenAI Python SDK | **不新增** | 不适用 | v2 新增的是 OpenAI **ingress compatibility**，不是 gateway 到 OpenAI 的专用 egress。请求解析/响应渲染应是 Pydantic model + FastAPI；上游继续交给现有 LiteLLM adapter，避免多条上游调用路径和不一致 retry/usage 行为。 |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| `uv` / `uvx` | 本地同步、wheel 安装和从发布包启动 CLI | 在 clean temporary environment 中执行 `uvx --from . llm-gateway-advisor smoke`（或安装后的包）验证 entry point；不得把联网 provider 调用作为 smoke 前提。 |
| `pytest` | 协议与状态回归测试 | 用 `tmp_path` 建立实际 SQLite DB；断言重启后读回、事务失败回滚、schema 版本迁移、SSE terminal event 和 `[DONE]` 的确切顺序。 |

## Integration Plan and Boundaries

### Persistent ledger

定义一个小的 async `LedgerStore` protocol，保留目前 ingress 只从 request body 的 `metadata` / `user` 派生 identity 的安全决定；**绝不**用 session header 选择或恢复状态。建议接口按以下职责分割：

- `resolve_or_create(identity) -> LedgerContext`：以现有 `SessionLedger.lookup_key()` 的稳定语义解析 gateway-owned session ID；identity 缺失时仍为 stateless path。
- `append_finalized(...)`：只在 non-streaming 完成、或 streaming 发出协议终止事件后，原子提交 canonical transcript、usage summary、advisor correlation 和安全 provider metadata。
- `load(session_id)`：仅供 gateway 内部续接，不返回原始 headers、secret 或 raw provider payload。

把现有内存 `SessionLedger` 保留为可注入的测试/ephemeral backend；增加 `SqliteLedgerStore` 实现。应用 lifespan 负责打开连接、执行 `PRAGMA foreign_keys=ON`、设置 busy timeout、创建/迁移 schema，并在 shutdown flush/close。单个 gateway process 使用一个受锁保护或队列化的 writer connection；不要让每个 request 自由创建多个 writer connection。写入须显式 `commit()`，失败须 `rollback()`，以避免半个 turn 或半个预算记录在重启后被误当作完成。

建议最少 tables：`schema_migrations`、`sessions`、`turns`、`advisor_calls` / `usage_records`。持久化 canonical JSON（加 schema version）而不是 provider 原始 payload；可索引 session ID、identity lookup key 的不可逆 hash、turn ordinal 和 created time。SQLite DB path 是显式配置，默认位于用户数据目录，不应默默写入 repository 或 current working directory。

### OpenAI ingress and protocol rendering

新增 `ingress/chat_completions.py`，仅负责 `/v1/chat/completions` 的 OpenAI request validation、身份提取、调用现有 canonical conversion/service boundary、再把 canonical completion 转成 OpenAI response/chunks。不要在 endpoint 中调用 LiteLLM 或 LangGraph。

- `stream: false`：完成后产生 OpenAI chat completion object；预算在任何上游调用前已超限时，返回 OpenAI-shaped structured error。
- `stream: true`：每一 OpenAI chunk 按 `data: {JSON}\n\n` 编码，终止为 `data: [DONE]\n\n`。若执行中预算刚达到 cutoff，renderer 先输出一个协议有效的 terminal chunk（包含明确、可测试的 finish reason/usage-or-error policy），随后 `[DONE]`，并停止调度后续 executor/advisor 调用。
- Anthropic 和 OpenAI renderer 不得共享 wire-event 类型或偷改彼此的终止序列；它们只共享 canonical service result、usage/budget decision 和 orchestration state。

OpenAI Chat Completions 流式响应终止、`stream_options.include_usage` 等细节需要由 phase 的 OpenAI fixture contract 钉死；不要依据某一 provider 的非标准 OpenAI-compatible 输出推断该入口的 wire protocol。

### Budget enforcement

无需新增 budget library。扩展现有 `usage/aggregation.py` 为一个 gateway-owned `BudgetPolicy` / decision：

1. 在 executor/advisor provider call **之前**按已持久化 usage + configured cap 预检并拒绝；
2. provider call 完成/每个 stream usage update 后累积实际 usage；
3. 一旦 cutoff，取消/停止后续 orchestration transition，记录 terminal budget state，交给对应 ingress renderer 产生协议正确的终止；
4. 用同一数据库 transaction 写入 finalized usage 和 cutoff reason，确保重启不能绕过已消费预算。

不能承诺在 provider 尚未提供 usage 或 token 已经生成后“撤销”已消耗的 token；hard enforcement 的定义应是“不再安排新的 gateway-managed provider work，并尽快关闭已知流”，配置说明必须写清该边界。

### Provider presets and advisor schema mode

- 在既有 settings 中增加严格 Pydantic-validated preset names（如 `deepseek`、`openrouter`、`zhipu`），将 base URL、model ID 规则、允许 headers 和 LiteLLM model mapping 放在 config-owned data；preset 不接受 client supplied URL 或 arbitrary provider parameters。
- 保留一个 `openai_compatible` adapter，fixture 以 preset 参数化；对每个 provider 验证 capabilities、tool calling、usage mapping、错误映射及 streaming fragment，而不是复制 adapter 类。
- advisor compatibility mode 是 canonical advisor tool 的输入/输出 schema converter；用 discriminated Pydantic models 加 `extra="forbid"`（针对 gateway 接受的 public mode）校验。不会引入 LangChain tool abstraction、provider beta SDK 或 schema generator；这些会让 v1 已验证的 canonical transcript 和 tool-use ID 相关性变得不透明。

### Packaging and acceptance

在 `pyproject.toml` 添加 `[project.scripts]`，让一个 console executable 路由到已有 `cli.main`。推荐命令形态：

- `llm-gateway-advisor serve [config]`：加载 settings 后调用已锁定的 `uvicorn`；配置验证失败时非零退出。
- `llm-gateway-advisor validate-config [config]`：保留现有 dry run。
- `llm-gateway-advisor smoke [--agent claude-code|codex|opencode]`：把现有 offline smoke 的可复用函数移入 package；fixture transport/fake adapter 是默认，live key 不要求也不读取。

Codex/OpenCode acceptance 应仅新增 request/response/SSE fixtures 和 CLI configs，分别发至 Anthropic/OpenAI ingress；不要安装 Codex/OpenCode CLI 或在 CI 中调用它们。真实 CLI session 仍属于 PROJECT.md 已列的 out-of-band operator confirmation。

## Installation

```bash
# 唯一新增的运行时依赖：持久化 SQLite backend
uv add 'aiosqlite==0.22.1'

# 不新增 CLI framework；在 pyproject.toml 声明：
# [project.scripts]
# llm-gateway-advisor = "llm_gateway_advisor.cli:main"

# 离线、fixture-first 验证
uv run pytest -q
uvx --from . llm-gateway-advisor validate-config path/to/gateway.yaml
uvx --from . llm-gateway-advisor smoke --agent codex
uvx --from . llm-gateway-advisor smoke --agent opencode
```

`uvx` command names assume the console script metadata above has been added. Package build/release also needs an isolated wheel-install test; it must not use the checked-out source tree as accidental import fallback.

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| `aiosqlite` + explicit schema | SQLAlchemy async + Alembic | Future hosted/multi-process deployment needs PostgreSQL, relationship-heavy queries, independently managed migrations, or DB portability. Not justified by v2 local-first ledger. |
| Existing `argparse` + PEP 621 scripts | Typer `0.27.0` | Future CLI needs many user-facing command groups, shell completion, rich argument help and its maintenance cost is accepted. |
| FastAPI built-in SSE response | Third-party `sse-starlette` | Only if a FastAPI version in the future removes/does not supply the needed SSE API. Current locked v1 already imports `fastapi.sse`. |
| One LiteLLM-backed OpenAI-compatible adapter plus config presets | Dedicated DeepSeek/OpenRouter/Zhipu SDK adapters | Only when a provider requires a capability that LiteLLM cannot represent and a documented, acceptance-tested business requirement exists. |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| PostgreSQL/Redis/Kafka for v2 ledger | Adds services, credentials, backup, network failure modes and integration-test burden that contradict local-first persistence; no multi-tenant/high-availability requirement exists. | SQLite via `aiosqlite`, with a narrow pluggable `LedgerStore` boundary for later backend replacement. |
| SQLAlchemy/Alembic now | Makes a few append/read operations into an ORM/migration subsystem and reduces JSON transcript fixture transparency. | Versioned explicit SQLite DDL and repository-level migration tests. |
| OpenAI Python SDK at ingress | An SDK client cannot make the gateway more protocol-compatible; it risks conflating inbound API models with outbound provider calls. | Pydantic ingress models + FastAPI renderer; existing adapter boundary for egress. |
| Provider-specific SDKs / direct REST from routes | Bypasses LiteLLM adapter capabilities, usage accounting, error normalization, target authority and header allowlist. | Provider presets routed through the existing OpenAI-compatible adapter. |
| A generic LLM proxy/router product (e.g. proxy server embedded in-process) | Conflicts with the product's advisor orchestration ownership and duplicates authentication/usage/stream semantics. | Keep gateway-owned canonical transcript and services. |
| Live network acceptance as a release gate | Makes Codex/OpenCode/provider tests credential- and service-state-dependent, breaking the established fixture-first contract. | Golden request/SSE fixtures + fake provider replay; real sessions remain explicit out-of-band checks. |
| “Abort HTTP connection” as a stream budget policy | It leaves OpenAI/Anthropic clients with malformed/incomplete SSE and no durable cutoff record. | Ingress-specific terminal SSE/error policy followed by the protocol terminator, then persist cutoff state atomically. |

## Stack Patterns by Variant

**If `ledger.backend=memory`:**
- Use the current injectable `SessionLedger` behavior.
- Because tests that do not need restart semantics remain fast and no DB file is created.

**If `ledger.backend=sqlite` (v2 default):**
- Use `aiosqlite==0.22.1`, a configured absolute/user-data DB path, startup migration, explicit transactions, and the identical `LedgerStore` contract.
- Because production local use requires restart recovery without changing ingress or service callers.

**If one configured provider preset lacks tool/usage capability:**
- Fail closed in registry/capability validation before routing the request.
- Because provider presets must not weaken advisor orchestration, hard-budget accounting, or security boundaries merely to maximize provider coverage.

**If `budget.enforcement_enabled=false`:**
- Preserve v1 metadata/observability aggregation only.
- Because a staged opt-in avoids accidental new refusals while customer configuration and canonical accounting fixtures mature.

**If `budget.enforcement_enabled=true`:**
- Persist cumulative accounting, preflight each provider call, and use protocol-specific terminal paths for both response modes.
- Because stopping only after an endpoint renderer has started cannot prevent the next advisor/executor call.

## Version Compatibility

| Package A | Compatible With | Notes |
|-----------|-----------------|-------|
| Python `>=3.14` | `aiosqlite==0.22.1` | aiosqlite official docs state Python `>=3.8`; it therefore fits the locked Python baseline. Pin the first v2 addition exactly and update intentionally with lock/test refresh. |
| FastAPI lock `0.136.3` | Existing `fastapi.sse.EventSourceResponse` usage | Repo lock and v1 source demonstrate this import path already works. Preserve it for dual ingress rather than adding an SSE dependency; any FastAPI upgrade requires replaying both wire-contract suites. |
| LiteLLM lock `1.87.0` | Existing `openai_compatible` adapter | Provider presets must be tested against the locked implementation. Do not silently rely on currently published LiteLLM `1.93.0`; provider mappings may change across releases. |
| Hatchling lock `1.31.0` | PEP 621 `[project.scripts]`, `uvx` | Standard build metadata can expose executable entry points without a new packaging tool. Validate built wheel installation in a clean environment. |
| Existing `argparse` CLI | Package console script | `cli.main(argv) -> int` should be adapted/wrapped so the console entry point raises `SystemExit(main())`; preserve direct unit invocation for exit-code fixtures. |

## Sources

- [aiosqlite documentation](https://aiosqlite.omnilib.dev/en/stable/) — async standard-library-style API, context managers, and one worker thread/serialized request queue per connection. HIGH confidence.
- [Context7: `/omnilib/aiosqlite`](https://context7.com/omnilib/aiosqlite/llms.txt) — current connect/commit/rollback and concurrent-operation examples. HIGH confidence.
- [FastAPI SSE documentation](https://fastapi.tiangolo.com/tutorial/server-sent-events/) — `EventSourceResponse` / `ServerSentEvent` streaming semantics. HIGH confidence.
- [FastAPI StreamingResponse documentation](https://fastapi.tiangolo.com/advanced/custom-response/) — async generators and cancellation consideration for streaming responses. HIGH confidence.
- [Typer testing documentation](https://typer.tiangolo.com/tutorial/testing/) — CLI test alternative; considered but intentionally not adopted. HIGH confidence.
- [uv tools guide](https://docs.astral.sh/uv/guides/tools/) — `uvx` runs tools in temporary isolated environments and installs executables offered by a package. MEDIUM confidence (the fetched page did not enumerate console-script metadata details).
- [OpenAI Chat Completions reference](https://platform.openai.com/docs/api-reference/chat/create) — target protocol reference; direct page fetch was blocked with HTTP 403 in this environment, so exact stream terminal/usage behavior must be frozen by v2 golden fixtures before implementation. MEDIUM confidence.
- PyPI JSON APIs queried 2026-07-23: `aiosqlite==0.22.1`, `typer==0.27.0`, `fastapi==0.139.2`, `uvicorn==0.51.0`, `litellm==1.93.0`, `hatchling==1.31.0`. Version facts HIGH confidence; these are available releases, not an instruction to update v1 locked packages.

---
*Stack research for: llm-gateway-advisor v2.0 Production-Ready Multi-Agent Gateway*
*Researched: 2026-07-23*
