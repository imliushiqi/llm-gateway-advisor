# PROJECT

Last updated: 2026-07-23 (v2.0 implementation complete; audit closeout)

## What This Is

`llm-gateway-advisor` 是一个面向 Coding Agent 的本地 advisor-orchestrating API gateway。它位于 Agent 与上游 LLM provider 之间，对外提供 Anthropic Messages API-compatible 的 `POST /v1/messages` 入口（non-streaming 与 SSE streaming 双路径），对内负责把 executor model 与 advisor model 的调用编排为一个可用、可测试、可观测的请求闭环。

v1 的产品定位不是 generic LLM proxy，而是一个以 advisor orchestration 为中心的 local gateway：优先让 Claude Code 通过兼容 Anthropic Messages API 的方式接入，并在网关内部完成 advisor tool 注入、`tool_use` 拦截、executor stream 暂停、advisor 非流式子调用、`tool_result` 回填与 stream 恢复，全程保持可消费的 SSE event order。所有 provider 调用经由 adapter boundary 收敛，canonical transcript、session ledger、usage 聚合与安全治理边界统一由 gateway 层承担。

v1.0 已于 2026-07-23 shipped（milestone audit passed，25/25 requirements satisfied）。

## Core Value

1. 让 Claude Code 等 Coding Agent 在不直接依赖单一 provider 原生 advisor 能力的前提下，获得跨 provider 的 advisor 升级路径。
2. 把复杂的 provider 差异、streaming 编排、usage 统计、错误归一化与安全边界收敛到 gateway 层。
3. 用行为等价而非 schema 全量兼容的方式，优先达成可工作的 v1 验收闭环。

## Current State

- **Milestone：** v1.0 shipped 2026-07-23（P0–P4，5 phases，24 plans，全部 verification passed）。
- **Audit：** passed — 25/25 requirements satisfied，4/4 E2E flows pass，1 accepted override (R25)。见 `.planning/milestones/v1.0-MILESTONE-AUDIT.md`。
- **规模：** Python ~6990 LOC（src ~3171 / tests ~3698 / scripts ~121），56 个 .py 文件；193 commits。
- **测试：** `uv run pytest -q` → 168 passed, 1 warning（外部 Starlette/httpx TestClient deprecation）。
- **Tech stack（v1 锁定，已通过 spike 验证）：** Python 3.14、FastAPI、Pydantic / pydantic-settings、httpx、structlog、uvicorn、LangGraph（orchestration state contract）、Anthropic SDK（主 adapter）、LiteLLM（次级 OpenAI-compatible adapter）、pytest。
- **验收路径：** fixture-first golden contract tests + fake provider replay（全网络无关）；Claude Code smoke 经 `scripts/smoke_offline.py` 离线 launcher 复现（无需 live API key）；`validate-config` dry-run CLI 抽查 exit 0。
- **Deferred：** R19 硬性 budget cutoff（metadata-only，`enforcement_enabled=False`）、R25 三项 operator client-integration 确认项。详见 `.planning/STATE.md`。

## Requirements Validated

以下方向在 v1.0 中已验证交付：

- ✓ non-streaming 与 SSE streaming 双路径 — v1.0（R1–R3, R9）
- ✓ 首发 ingress 为 Anthropic Messages API-compatible `POST /v1/messages` — v1.0（R1）
- ✓ streaming advisor orchestration 全链路（tool 注入 / 拦截 / hold / 子调用 / result 回填 / resume / event order） — v1.0（R5–R9）
- ✓ provider 调用经由 adapter boundary，provider 细节不泄漏到 ingress/orchestrator — v1.0（R13）
- ✓ adapter 覆盖 non-streaming / streaming / capability metadata / usage extraction / error normalization — v1.0（R14）
- ✓ 两个真实 adapter 路径（Anthropic 主 + feature flag 后 LiteLLM-backed OpenAI-compatible 次） — v1.0（R15）
- ✓ canonical transcript model（roles / block order / IDs / tool_use_id / stop_reason / usage metadata）与 multi-turn advisor history 一致性校验 — v1.0（R10, R11）
- ✓ session ledger 策略（process-local，metadata-derived identity） — v1.0（R12）
- ✓ auth/header allowlist、secret redaction、provider URL/model controls — v1.0（R16–R18）
- ✓ usage/cost aggregation（executor + advisor）与 budget metadata 姿态（metadata-only，cutoff 后置） — v1.0（R19, R20）
- ✓ structured observability（request / provider call / advisor orchestration / error） — v1.0（R21）
- ✓ golden contract tests、fake provider 测试替身、dry-run config validation、Claude Code smoke 离线路径 — v1.0（R22–R25；R25 satisfied-with-accepted-override）
- ✓ advisor 兼容策略为行为等价优先，不追求官方 schema 完整兼容 — v1.0
- ✓ 首发 Agent 范围以 Claude Code 为先 — v1.0

完整逐条 evidence 见 `.planning/milestones/v1.0-REQUIREMENTS.md` 与 `.planning/milestones/v1.0-MILESTONE-AUDIT.md`。

## Current Milestone: v2.0 Production-Ready Multi-Agent Gateway

**Goal:** 把 v1.0 的 Claude Code + Anthropic 窄路径闭环扩展为可日常使用的完整产品：多 Agent 入口、多 provider 矩阵、持久化状态、真实 budget enforcement 与可安装分发形态。

**Target features:**

- OpenAI ingress 兼容层（`POST /v1/chat/completions`，non-streaming + streaming），让 OpenCode 等 OpenAI-protocol Agent 接入同一 advisor orchestration 闭环；Codex 因依赖 Responses wire compatibility 不在 v2.0 承诺内。
- 持久化 session ledger / transcript storage（可插拔 backend，默认本地持久化，重启后 session 语义可恢复）。
- R19 硬性 budget enforcement / cutoff：`enforcement_enabled` 可配置，超限时按协议正确地终止/拒绝并返回结构化错误。
- Provider 矩阵扩展：DeepSeek / OpenRouter / GLM 等经 OpenAI-compatible adapter 的配置化 preset 与 fixture-backed 验证路径。
- Advisor schema 兼容度提升：提供更接近官方 advisor schema 的兼容 mode（行为等价仍为底线）。
- 打包与发行：pip/uvx 可安装、CLI entrypoint（serve / validate-config / smoke）、快速启动的本地开发体验。
- 更多 Agent 首方验收：OpenCode 的 Chat Completions fixture-first 离线 smoke 验收路径；Codex 延后至 Responses-wire compatibility spike 后再评估。

**Out-of-band（不计入 v2.0 承诺）：** R25 三项 operator client-integration 确认（真实 Claude Code CLI session / live API key / client-specific headers）仍需 operator 侧真实 credential，保持 out-of-band。

## Out of Scope

以下内容不属于 v2.0 承诺（在 v2.0 规划期确认）：

- 托管 SaaS 形态、复杂多租户控制面、集中式计费系统。
- 桌面应用、IDE plugin、图形化安装器（v2.0 分发形态为 pip/uvx CLI）。
- 官方 advisor beta schema 的 100% 逐字段逐 beta 复刻（v2.0 提升兼容度，行为等价仍为底线）。
- 面向所有 provider 的最优特性适配；provider 矩阵扩展仍走 OpenAI-compatible adapter 配置化路径。
- advisor 子调用 streaming 化（advisor 子调用仍按非流式处理）。
- R25 三项 operator client-integration 确认（真实 CLI session / live API key / client-specific headers）——out-of-band，需 operator 侧真实 credential。

## Context

目标用户是希望把 Claude Code 等 Coding Agent 接到多家 provider，同时保留 advisor-style 多模型协作能力的开发者或团队。现实问题在于：

- Agent 通常绑定某一入口协议，而 provider 能力与事件语义并不一致。
- 原生 advisor 能力具有 provider 绑定性，不利于多 provider 组合。
- streaming 过程中插入 advisor 子调用时，最难的是事件暂停、结果注入与恢复顺序。

因此，本项目优先解决的是"在一个 Anthropic-compatible gateway 中，以行为等价方式复现 advisor 编排"，而不是"把所有 provider 简单透传"。

## Constraints

- v1 技术栈已锁定（见 Current State），候选 FastAPI/LiteLLM 已在 P0 spike 与 P1–P4 runtime 中验证通过。
- v1 同时支持 non-streaming 与 SSE streaming。
- advisor 子调用在 v1 按非流式处理，以降低 orchestration 复杂度。
- 严格控制 header/auth 透传边界，避免 secret 泄露与未授权 provider 参数透传（allowlist + config-owned target authority）。
- usage/cost 统计纳入 gateway 责任域；budget 闭环在 v1 为 metadata-only，硬性 cutoff 后置。

## Key Decisions

v1.0 初始化阶段决策（PROJECT/REQUIREMENTS/ROADMAP 收敛期）：

1. 产品定位：v1 是 advisor-orchestrating local gateway，不是 generic LLM proxy。（outcome: delivered）
2. 首发入口：Anthropic Messages API-compatible `POST /v1/messages`。（outcome: delivered）
3. 首发 Agent：Claude Code 优先，其他 Agent 后置。（outcome: delivered，smoke 离线复现）
4. streaming：v1 必须支持，且 advisor orchestration 的 streaming 路径为核心验收。（outcome: delivered，golden contract tests 覆盖）
5. advisor 兼容目标：行为等价优先，不追求官方 schema 完整兼容。（outcome: delivered）
6. provider 集成方式：所有 provider 调用必须走 adapter boundary。（outcome: delivered，双 adapter）
7. 状态模型：需要 canonical transcript 与 gateway-owned advisor state machine。（outcome: delivered）
8. 安全与治理：需要 allowlist、redaction、usage/cost controls、structured observability。（outcome: delivered）

v1.0 实施期决策（从 SUMMARY / 审计提取，带 outcome）：

9. adapter 路线：`anthropic` 为主、`openai_compatible`（LiteLLM-backed）为 feature flag 后次级，config + registry 双门 fail-closed。（outcome: delivered）
10. session identity 只从 request body metadata / user 字段派生，绝不接受 session header 路由。（outcome: delivered）
11. capability 检查在 provider 调用前执行，且兼容 sync/awaitable 两种 `capabilities()` 形态（`inspect.isawaitable`）。（outcome: delivered，曾为 P3 blocker）
12. malformed advisor tool JSON 改为 emit 绑定 `tool_use_id` 的 terminal error `tool_result`，复用注入/resume 路径（不再 skip）。（outcome: delivered，曾为 P3 blocker）
13. usage/budget 范围：v1 交付 aggregation + `BudgetMetadata` metadata-only 姿态，`enforcement_enabled=False`，硬性 cutoff 后置。（outcome: delivered，R19 scope note）
14. Claude Code 配置：`ANTHROPIC_BASE_URL` 指向 gateway root，`/v1/messages` 路由由 gateway 拥有。（outcome: delivered）
15. Phase 0 golden YAML 作为 golden source，钉死运行时 JSON fixture 事件序列/ordering（24-test baseline）。（outcome: delivered，关闭 fixture 漂移 integration blocker）

## Evolution

### 当前阶段

v2.0（Production-Ready Multi-Agent Gateway）实现完成，正在进行 milestone audit closeout：OpenAI ingress、持久化 ledger、budget enforcement、provider 矩阵、advisor schema modes、可安装 CLI、OpenCode/Claude Code 离线验收均已交付并通过 phase verification。

### 已完成

- v1.0（P0–P4）：protocol spike、gateway skeleton、streaming advisor orchestration MVP、multi-turn ledger + 双 adapter、hardening + Claude Code acceptance。✓ shipped 2026-07-23

### 下一步演化

- v2.0 phases：由 v2.0 ROADMAP 定义（phase 编号从 5 继续）。
- 可选 follow-up（非阻塞、out-of-band）：关闭 R25 override（真实 Claude Code CLI + live API key 端到端）。

### 演化原则

- 先走窄而深的 Claude Code + Anthropic Messages 闭环。
- 先验证 streaming 编排正确性，再扩展 provider 广度。
- fixture-first：用 golden fixtures 与 fake provider replay 钉死协议与事件顺序，再扩 runtime。
- 对无法从仓库内证实的第三方文档细节，先标记验证缺口，不预设最终实现承诺（v1 期间这些缺口已通过 runtime 验证关闭）。
