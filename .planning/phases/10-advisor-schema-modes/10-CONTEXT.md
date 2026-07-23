# Phase 10: Advisor Schema Modes - Context

**Gathered:** 2026-07-23
**Status:** Ready for planning
**Mode:** Auto-generated (autonomous flow — smart discuss condensed)

<domain>
## Phase Boundary

在两个 ingress 与 tool normalization 都已稳定后，单独引入 advisor schema policy，让 operator 按配置选择 advisor tool 的兼容方式，而不分叉 orchestration 流程：

- **SCHM-01**：operator 可配置选择 advisor schema mode（`behavioral` 默认 / `high_fidelity` opt-in）；mode 由单一 `AdvisorSchemaPolicy` 承载，作为两种 mode 的唯一 schema / compatibility 决策点；不 fork orchestration 流程。
- **SCHM-02**：`high_fidelity` mode 注入严格、文档可证的 Anthropic custom-tool 子集，拦截 / 回填行为与该 schema 对齐；两种 mode 在 Anthropic 与 OpenAI 两个 ingress 上均有版本化 fixture 验证；既有 v1 golden fixtures 不变且继续通过。

Requirements: SCHM-01, SCHM-02。全程 fixture-first、网络无关。

不包含：可安装 CLI / OpenCode 与 Claude Code 双 Agent 验收（Phase 11）。

</domain>

<decisions>
## Implementation Decisions

### 提取点（研究结论，非可选）
- 从 `services/gateway.py:139` 的 `_advisor_tool_definition()`（当前注入 tool：`name="advisor"` + `input_schema.question`）提取出新的单一 `AdvisorSchemaPolicy(mode)` —— 这是两种 mode 唯一的 schema / compatibility 决策点。建议落位 `services/advisor_schema.py` 或同层 protocol-neutral 模块，避免误接到当前非运行时主路径的 `orchestration/` 包。
- 该 policy 只产出去注入的 tool descriptor 与严格模式已验证字段；两种 mode 必须进入同一条 canonical event workflow（`services/streaming.py:162` 的 `orchestrate_stream`），由 `gateway.stream()` 统一调度，绝不分叉出第二个 orchestrator。

### Mode 语义
- **`behavioral` = 默认，保持现状**：即当前 `_advisor_tool_definition()` 的行为等价形态（v1 行为路径），零行为变更。这是默认 config 值。
- **`high_fidelity` = opt-in**：opt-in 才启用；注入严格、文档可证的 Anthropic generic custom-tool 子集（gateway-owned advisor contract），拦截 / 回填行为与该 schema 对齐。不是默认。
- **兼容性表述必须准确**：当前没有可验证的公开“Claude Code 官方 advisor tool schema”。`high_fidelity` 仅声明为 gateway-owned、与 Anthropic 文档化 generic custom-tool contract 对齐的严格子集，不得宣称完整复刻 Claude Code 内部或 beta advisor schema；未知/实验字段走 allowlist / validation，绝不透传。

### 不 fork orchestration（Pitfall #6，硬约束）
- 禁止复制 `orchestrate_stream()`，禁止在 adapter / ledger / ingress 散落 `if high_fidelity` 修改 tool definition / validation / rendering。两条路径会在 block index、malformed JSON terminal `tool_result`、hold / resume、usage / budget、transcript 写入上漂移。
- mode / config 版本是可审计的配置，**不是**写进 canonical transcript / golden fixture 的临时 renderer flag（避免污染跨 ingress 重放）。transcript 持久化保持语义数据 + 配置版本。
- smell signals（plan / review 时拒绝）：出现第二个 stream orchestrator；`if high_fidelity` 散落在 adapter / ledger / ingress；开启新 mode 后 Anthropic v1 golden event 顺序或 `tool_use_id` 改变。

### Config 接入
- 在 `config/settings.py:82` 的 `Settings` 中新增 advisor schema mode 配置，默认 `behavioral`；经 `validate-config` dry-run 校验。

### Fixtures（SCHM-02）
- 为两种 mode × 两个 ingress 建立版本化 fixture（新增 fixture 严格 additive）。
- 既有 v1 golden fixtures 与 168-test frozen baseline（现并入 264-test 全量套件）必须原样不变且通过。

### Claude's Discretion
`AdvisorSchemaPolicy` 的内部结构与新建模块落位（建议 `orchestration/advisor_schema.py`，遵循既有 services / orchestration 模式）、`high_fidelity` 严格字段子集的具体选择与来源依据、新 fixture 文件命名与组织、config 字段命名，遵循既有 settings / registry / gateway 模式自定。

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/llm_gateway_advisor/services/gateway.py:139` — `_advisor_tool_definition()`，提取对象（当前唯一注入的 advisor tool schema）。
- `src/llm_gateway_advisor/services/gateway.py:166` — `_executor_tool_metadata(request)`，advisor tool 注入点（拒绝 client 占用保留 `advisor` 名 + 在 client tools 后追加 advisor tool，`:167-178`）；由 `stream()` 在 `:269-272` / `:343` 调用 —— policy 产出的 descriptor 接入此处。
- `src/llm_gateway_advisor/services/streaming.py:162` — `orchestrate_stream(...)`，拦截 / hold / 非流式子调用 / `tool_result` 回填 / resume 全链路（`:183-305`），由 `gateway.py:370` 调用 —— 两种 mode 共用，不改控制流。
- `src/llm_gateway_advisor/services/gateway.py` — `GatewayRequest`(`:41`) / `GatewayResponse`(`:59`) / `GatewayStreamEvent`(`:72`)、`stream()`(`:259`)、`complete()`(`:395`)，两个 ingress 共享的 protocol-neutral 执行路径。
- `src/llm_gateway_advisor/ingress/messages.py` 与 `src/llm_gateway_advisor/ingress/chat_completions.py` — 两个 wire translator / renderer，均只调共享 `complete()` / `stream()`，schema mode 透明于它们。
- `src/llm_gateway_advisor/config/settings.py:82` — `Settings(BaseSettings)`，新增 mode 配置落点（当前无 advisor mode 字段）。

### Established Patterns
- fixture-first golden 事件序列钉死、frozen dataclass、fake provider replay、validate-config dry-run、双门 fail-closed。

### Integration Points
- advisor tool 注入点（`_executor_tool_metadata` → `stream()`）；`validate-config` dry-run；`Settings` → gateway / orchestration 构造路径；新增 fixture 严格 additive 到 `tests/fixtures/`（现有 `tests/fixtures/streaming` 与 `tests/fixtures/chat_completions`）。

</code_context>

<specifics>
## Specific Ideas

遵循 `.planning/research/SUMMARY.md` Phase 7 节（"Advisor High-Fidelity Schema Policy"，对应本 Phase 10）与 `PITFALLS.md` 第 6 条（高保真 schema mode 分叉 v1 工作流）及反模式表（"为每个 schema mode 或 ingress fork orchestrator — 永不"）。两个 tool surface（Anthropic tool-use + OpenAI tool_calls）已在 Phase 5/9 稳定，schema policy 必须建立在两者之上而非触碰任一 renderer。ROADMAP 未对本 Phase 设 research flag（官方 advisor tool 字段以严格已验证子集声明 + 不透传未知 beta 字段为底线，无需运行时探测）。

</specifics>

<deferred>
## Deferred Ideas

- 官方 advisor beta schema 的 100% 逐字段逐 beta 复刻（v2.0 Out of Scope；行为等价仍为底线）。
- advisor 子调用 streaming 化（维持 v1 决策，控制 orchestration 复杂度）。
- 未知 beta 字段的透传优化（v2.1+，需逐字段验证）。
- 为每种 mode 或 ingress fork orchestrator（明确反模式，永不）。

</deferred>
