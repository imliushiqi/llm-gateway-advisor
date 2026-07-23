# Requirements: llm-gateway-advisor v2.0

**Defined:** 2026-07-23
**Core Value:** 让 Coding Agent 在不绑定单一 provider 的前提下获得跨 provider 的 advisor 编排能力；v2.0 把 v1.0 的窄路径闭环扩展为可日常使用的完整产品（多 Agent 入口、持久化、硬性预算、可安装分发）。

## v2.0 Requirements

Requirements for the v2.0 milestone. Each maps to roadmap phases.

### Gateway Core Seam (SEAM)

- [x] **SEAM-01**: Gateway 内部存在 protocol-neutral 的请求/响应/流事件契约（`GatewayRequest` / `GatewayResponse` / `GatewayStreamEvent`），Anthropic `/v1/messages` ingress 作为第一个 wire translator 接入，业务流程（transcript / orchestration / usage / ledger）不再感知 ingress 协议细节。
- [x] **SEAM-02**: v1.0 的既有 golden test suite（168 tests）在 seam 重构后原样通过，作为不可变 baseline gate，后续每个 phase 的 exit criteria 都包含该 gate。

### OpenAI Ingress (OAI)

- [x] **OAI-01**: OpenAI-protocol Agent 可通过 `POST /v1/chat/completions` 发起 non-streaming 请求并获得协议正确的响应（choices / finish_reason / usage）。
- [x] **OAI-02**: OpenAI-protocol Agent 可通过 `stream=true` 获得协议正确的 SSE chunk 流（delta 语义、terminal chunk 顺序、`[DONE]`、`stream_options.include_usage` 的 empty-choices final chunk）。
- [x] **OAI-03**: OpenAI ingress 上的 tool-call 往返保真：`tool_calls`（id/name/arguments，含 streaming 分片 arguments 与单 chunk 多 tool-call）与 `role: tool` 回填正确映射到 canonical transcript 并可逆渲染。
- [x] **OAI-04**: OpenAI ingress 上 advisor orchestration 全链路可用（advisor tool 注入 / 拦截 / hold / 非流式子调用 / result 回填 / stream 恢复），与 Anthropic ingress 共享同一 canonical transcript 与 orchestration 核心，不 fork 业务流。
- [x] **OAI-05**: OpenAI ingress 的错误以 OpenAI 协议 shape 返回（error object / SSE terminal error frame），不泄漏 Anthropic 或 gateway 内部事件命名。

### Persistent Ledger (PERS)

- [x] **PERS-01**: Session ledger 通过 async `SessionStore` 可插拔接口访问，提供 `MemorySessionStore`（保持 v1 行为语义）与默认 `SQLiteSessionStore` 两个 backend。
- [x] **PERS-02**: Gateway 重启后，同一 session identity 的 usage/预算累计与 session 记录可从 SQLite 恢复（restart/reopen 语义有 fixture 验证）。
- [x] **PERS-03**: 持久化内容仅含 redaction 后的 canonical 记录（不落盘 raw headers/secrets），schema 带显式版本与迁移策略。
- [x] **PERS-04**: Operator 可通过 CLI 检视本地 ledger（session 列表 / 单 session usage 汇总），输出经过 redaction。

### Budget Enforcement (BUDG)

- [x] **BUDG-01**: Operator 可配置 session 级硬性预算（enforcement 可开关，默认关闭保持 v1 行为），配置经 `validate-config` 校验。
- [x] **BUDG-02**: 预算耗尽时，pre-stream 请求被拒绝并返回 HTTP 429 + 稳定的 `budget_exceeded` 错误码（两个 ingress 各自协议正确的 error shape）。
- [x] **BUDG-03**: 预算 enforcement 采用 preflight reservation + post-call settlement（含幂等 settlement key），executor 与 advisor 子调用共享同一 session 预算，不双计、不漏计（含 retry 与 usage 延迟/缺失场景）。
- [x] **BUDG-04**: 流中预算耗尽时，gateway 停止调度新的 provider 调用并以协议合法的 terminal error frame 结束流（绝不伪装成功的 `finish_reason: stop` / `[DONE]`），事件被结构化记录。

### Provider Matrix (PROV)

- [x] **PROV-01**: `OpenAICompatibleAdapter` 实际消费 validated 配置（base_url / api_key_env 等），并将 OpenAI tool-call 流事件归一化为 canonical 事件（修复 v1 只 emit 文本的缺口），足以驱动 advisor 拦截。
- [x] **PROV-02**: Operator 可通过版本化 preset 配置接入 DeepSeek / OpenRouter / GLM（base_url、auth env、model 映射、capability 声明）。
- [x] **PROV-03**: 每个 preset 有 fake-provider fixture 驱动的 capability matrix 验证（streaming / tool-call / usage 形态），能力缺失在 registry capability gate fail-closed，不静默降级。

### Advisor Schema Mode (SCHM)

- [x] **SCHM-01**: Operator 可通过配置选择 advisor schema mode（`behavioral` 默认 / `high_fidelity` opt-in），mode 由单一 `AdvisorSchemaPolicy` 承载，不 fork orchestration 流程。
- [x] **SCHM-02**: `high_fidelity` mode 下注入 gateway-owned、与 Anthropic 文档化 generic custom-tool contract 对齐的严格子集；拦截/回填行为与该 schema 对齐，两种 mode 在两个 ingress 上均有版本化 fixture 验证，且 v1 golden fixtures 不变。

### Packaging & CLI (PKG)

- [x] **PKG-01**: 项目可通过 pip/uvx 安装并暴露 console entrypoint，在仓库目录之外可运行（模板/fixtures 经 `importlib.resources` 打包）。
- [x] **PKG-02**: CLI 提供 `init`（生成配置模板、拒绝覆盖已有文件）、`serve`、`validate-config`、`smoke`（离线）子命令，配置发现顺序确定。
- [x] **PKG-03**: 干净临时目录中的 wheel 安装 + CLI 冒烟有自动化验证路径（网络无关）。

### Agent Acceptance (AGENT)

- [x] **AGENT-01**: OpenCode 可通过 OpenAI-compatible provider 配置接入 gateway，其配置样例与离线 fixture-first smoke 验收路径（stream / non-stream / tool / error / usage）齐备并通过。
- [x] **AGENT-02**: Claude Code 的 v1 离线 smoke 验收路径在 v2.0 改造后仍然通过（双 ingress 并存不回归首发 Agent）。

## Deferred (v2.1+ candidates)

Tracked but not in the v2.0 roadmap.

### Codex Support

- **CDX-01**: Codex 自定义 provider 接入 —— 当前 Codex 公开配置仅支持 Responses-API `wire_api`，Chat Completions ingress 不足以宣称 Codex 支持；需先做 Responses-wire 兼容 spike 再排期。

### Other

- **OTH-01**: OpenAI Responses API ingress（独立协议/事件模型）。
- **OTH-02**: 多 uvicorn worker 共享 SQLite（WAL/busy-timeout 验证）与更大规模并发。
- **OTH-03**: R25 三项 operator client-integration 确认（真实 Claude Code CLI session / live `ANTHROPIC_API_KEY` / client-specific headers）——out-of-band，需 operator 侧真实 credential。

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| Codex 验收（v2.0 内） | Codex custom provider 仅支持 Responses `wire_api`；以 Chat Completions 冒充 Codex 支持是研究明确标记的反模式 |
| lossless field passthrough / 精确 mid-stream token cutoff | 协议与 provider usage 报告时机决定不可精确实现；采用 preflight reservation + 观测式 cutoff |
| session-header ledger 路由 | v1 安全决策保持：session identity 仅从 body metadata 派生 |
| 默认不 redaction 的持久化 | 安全边界回退，明确拒绝 |
| ORM/Alembic、Redis/Postgres、OpenAI SDK、Typer 等新依赖 | 研究结论：v2.0 仅新增 aiosqlite，其余复用锁定栈 |
| 托管 SaaS、多租户控制面、桌面/IDE 形态 | 维持 local-first 产品定位 |
| advisor 子调用 streaming 化 | 维持 v1 决策，控制 orchestration 复杂度 |

## Traceability

Which phases cover which requirements.

| Requirement | Phase | Status |
|-------------|-------|--------|
| SEAM-01 | Phase 5 — Shared Gateway Seam | Complete |
| SEAM-02 | Phase 5 — Shared Gateway Seam | Complete |
| PERS-01 | Phase 6 — Durable Session Ledger | Complete |
| PERS-02 | Phase 6 — Durable Session Ledger | Complete |
| PERS-03 | Phase 6 — Durable Session Ledger | Complete |
| PERS-04 | Phase 6 — Durable Session Ledger | Complete |
| BUDG-01 | Phase 7 — Hard Budget Enforcement | Complete |
| BUDG-02 | Phase 7 — Hard Budget Enforcement | Complete |
| BUDG-03 | Phase 7 — Hard Budget Enforcement | Complete |
| BUDG-04 | Phase 7 — Hard Budget Enforcement | Complete |
| PROV-01 | Phase 8 — Provider Presets & Tool Normalization | Complete |
| PROV-02 | Phase 8 — Provider Presets & Tool Normalization | Complete |
| PROV-03 | Phase 8 — Provider Presets & Tool Normalization | Complete |
| OAI-01 | Phase 9 — OpenAI Chat Completions Ingress | Complete |
| OAI-02 | Phase 9 — OpenAI Chat Completions Ingress | Complete |
| OAI-03 | Phase 9 — OpenAI Chat Completions Ingress | Complete |
| OAI-04 | Phase 9 — OpenAI Chat Completions Ingress | Complete |
| OAI-05 | Phase 9 — OpenAI Chat Completions Ingress | Complete |
| SCHM-01 | Phase 10 — Advisor Schema Modes | Complete |
| SCHM-02 | Phase 10 — Advisor Schema Modes | Complete |
| PKG-01 | Phase 11 — Installable CLI & Agent Acceptance | Complete |
| PKG-02 | Phase 11 — Installable CLI & Agent Acceptance | Complete |
| PKG-03 | Phase 11 — Installable CLI & Agent Acceptance | Complete |
| AGENT-01 | Phase 11 — Installable CLI & Agent Acceptance | Complete |
| AGENT-02 | Phase 11 — Installable CLI & Agent Acceptance | Complete |
| CDX-01 | Deferred — Responses-wire compatibility spike | Deferred |
| OTH-01 | Deferred — OpenAI Responses ingress | Deferred |
| OTH-02 | Deferred — multi-worker SQLite | Deferred |
| OTH-03 | Deferred — live operator integration | Deferred |

**Coverage:**

- v2.0 committed requirements: 25 total
- Mapped to phases: 25
- Unmapped: 0
- Deferred/out-of-scope tracked separately: 4

---
*Requirements defined: 2026-07-23*
*Last updated: 2026-07-23 after v2.0 roadmap creation*
