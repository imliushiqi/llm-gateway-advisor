# Phase 9: OpenAI Chat Completions Ingress - Context

**Gathered:** 2026-07-23
**Status:** Ready for planning
**Mode:** Auto-generated (autonomous flow — smart discuss condensed)

<domain>
## Phase Boundary

让 OpenAI-protocol Agent 经 `POST /v1/chat/completions` 使用与 Anthropic ingress 相同的 canonical transcript 与 advisor orchestration，不引入第二套业务流程：
- OAI-01：non-streaming 请求 → 协议正确的 `choices` / `finish_reason` / `usage` 响应。
- OAI-02：`stream=true` → 协议正确的 SSE chunk 流（delta 语义、terminal chunk 顺序、`[DONE]`、`stream_options.include_usage` 的 empty-choices usage final chunk）。
- OAI-03：tool-call 往返保真——`tool_calls`（id/name/arguments，含 streaming 分片 arguments 与单 chunk 多 tool-call）与 `role: tool` 回填 ↔ canonical transcript 可逆映射。
- OAI-04：advisor orchestration 全链路（注入/拦截/hold/非流式子调用/result 回填/stream 恢复）在 OpenAI ingress 可用，与 Anthropic 共享 orchestration 核心。
- OAI-05：错误以 OpenAI 协议 shape 返回（error object / SSE terminal error frame），不泄漏 Anthropic 或内部命名；含 Phase 7 预算 429/`budget_exceeded` 与 mid-stream cutoff 的 OpenAI 渲染。

Requirements: OAI-01..05。全程 fixture-first golden tests（网络无关）。

</domain>

<decisions>
## Implementation Decisions

### 架构（研究结论，非可选）
- OpenAI ingress 是 Phase 5 seam 上的第二个 wire translator/renderer（`ingress/chat_completions.py`）：request 翻译为 `GatewayRequest`，`GatewayResponse`/`GatewayStreamEvent` 渲染为 OpenAI wire 形态。绝不 fork services/orchestration。
- 内部工作流不得 emit `choices`/`delta` 或 Anthropic event 名——渲染职责全部在 ingress renderer。
- golden fixtures 钉死 OpenAI 流事件序列（含 multi-tool-call、分片 arguments、`content: null`、usage-only final chunk、terminal ordering、`[DONE]`）。ROADMAP research flag：规划前由 researcher 用 context7/官方文档钉死 `finish_reason` 枚举与 chunk 语义。
- auth：OpenAI 风格 `Authorization: Bearer` 进入现有 auth/header allowlist 边界。

### 预算与错误（继承 Phase 7 契约）
- pre-stream 429 + `budget_exceeded` 与 mid-stream terminal error frame 的 OpenAI shape 由本 phase renderer 映射并以 fixture 锁定（关闭 BUDG-02 的 OpenAI 分支验证）。

### Claude's Discretion
Pydantic wire model 命名、fixture 文件组织、renderer 内部结构，遵循 ingress/messages.py 的既有模式自定。

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/llm_gateway_advisor/services/gateway.py` — protocol-neutral 执行路径（non-stream + stream + advisor + budget 已就位）。
- `src/llm_gateway_advisor/ingress/messages.py` — 第一个 translator/renderer 的完整参照。
- `src/llm_gateway_advisor/adapters/openai_compatible.py`（Phase 8 已归一化 tool streams）— OpenAI wire 形态知识可参考。
- transcript conversion、advisor orchestration、SSE 测试基础设施。

### Established Patterns
- golden fixture 事件序列钉死、fake provider replay、frozen dataclass。

### Integration Points
- `app.py` 路由注册 `/v1/chat/completions`；auth allowlist；error envelope 渲染；Phase 7 budget 429/terminal frame 契约。

</code_context>

<specifics>
## Specific Ideas

遵循 `.planning/research/SUMMARY.md` Phase 6 节与 PITFALLS.md 第 1/2 条（thin-wrapper 反模式、SSE 开始后伪 4xx）。OpenCode 是本 ingress 的目标客户（AGENT-01 在 Phase 11 验收），Codex 明确不在 scope。

</specifics>

<deferred>
## Deferred Ideas

- OpenAI Responses API ingress（OTH-01，v3+）。
- Codex（CDX-01，需 Responses-wire spike）。
- advisor schema mode（Phase 10）。

</deferred>
