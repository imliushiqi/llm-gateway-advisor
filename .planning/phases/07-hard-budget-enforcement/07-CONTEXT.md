# Phase 7: Hard Budget Enforcement - Context

**Gathered:** 2026-07-23
**Status:** Ready for planning
**Mode:** Auto-generated (autonomous flow — smart discuss condensed)

<domain>
## Phase Boundary

在共享 gateway workflow（Phase 5 seam + Phase 6 durable ledger 之上）实现可审计的 session 级硬性预算：`BudgetPolicy` preflight reservation（pre-stream 耗尽 → 协议正确的 HTTP 429 + 稳定 `budget_exceeded` machine code）+ `BudgetController` 运行时观测与 cutoff（流中耗尽 → 停止调度新 provider 调用，以协议合法 terminal error frame 结束，绝不伪装成功）+ post-call 幂等 settlement。executor、advisor 子调用与 retry 共享同一 session 预算，不双计不漏计（含 usage 延迟/缺失）。enforcement 默认关闭（保留 v1 行为），配置经 `validate-config` 校验。

Requirements: BUDG-01, BUDG-02, BUDG-03, BUDG-04.

**范围说明（BUDG-02 的 OpenAI 分支）：** OpenAI ingress 在 Phase 9 才存在。本 phase 交付协议中立的 `budget_exceeded` 错误契约 + Anthropic ingress 的 429 渲染；OpenAI shape 由 Phase 9 的 renderer 映射并在该 phase 的 fixture 中验证（OAI-05）。预算决策逻辑必须放在 shared workflow，不得 per-ingress fork。

</domain>

<decisions>
## Implementation Decisions

### Enforcement 架构（来自研究，非可选）
- 两段式：preflight reservation（可拒绝，尚未开流时 429）+ 运行时观测 cutoff（可证明耗尽时停止调度新调用）。不承诺精确 mid-stream token cutoff。
- `UsageAggregator` 只记事实；`BudgetPolicy` 基于 durable snapshot + reservation + observed usage 做决策 —— 职责分离。
- settlement 以 request ID 为幂等 key；provisional vs final per call ID 对账，不盲加；retry 有上限。
- 预算记账走 Phase 6 的 durable store，事务短小原子；provider await/SSE yield 不在事务内。
- 流中 cutoff：以协议合法 terminal error frame 结束（Anthropic SSE error event），持久化 `budget_exceeded_mid_stream` 结构化事件，绝不 emit 成功的 `message_stop` 语义伪装。

### 配置
- `enforcement_enabled` 默认 False（v1 行为不变）；session 级预算额度可配置；`validate-config` 校验。

### Claude's Discretion
模块命名（建议 `usage/budget.py`）、reservation 估算策略、错误 envelope 细节在遵循研究与既有 error taxonomy 约定下自行决定。

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/llm_gateway_advisor/usage/`（aggregation、BudgetMetadata metadata-only 姿态）— 演化起点。
- `src/llm_gateway_advisor/services/gateway.py` — 预算 gate 挂载点（preflight + 流中观测）。
- Phase 6 `SessionStore`（memory/SQLite）— durable 记账。
- 现有 error taxonomy / envelope 与 `validate-config` CLI。

### Established Patterns
- frozen dataclass 契约、fixture-first fake provider replay、structlog 结构化日志。

### Integration Points
- `services/gateway.py` non-stream 与 stream 生命周期；advisor 子调用路径（orchestration）；ledger settlement 写入。

</code_context>

<specifics>
## Specific Ideas

遵循 `.planning/research/SUMMARY.md` Phase 4（budget）建议与 PITFALLS.md 第 2/3/4 条（mid-stream 4xx、非原子记账、双计）。ROADMAP Research Flags 要求本 phase планning 前 research：钉死 pre-stream 429 与 mid-stream terminal error frame 的顺序与 client contract（Anthropic 侧）。

</specifics>

<deferred>
## Deferred Ideas

- OpenAI ingress 的 429/terminal frame 渲染（Phase 9）。
- 精确 token-level mid-stream cutoff（明确拒绝，anti-feature）。

</deferred>
