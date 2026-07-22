# Phase 8: Provider Presets & Tool Normalization - Context

**Gathered:** 2026-07-23
**Status:** Ready for planning
**Mode:** Auto-generated (autonomous flow — smart discuss condensed)

<domain>
## Phase Boundary

让 OpenAI-compatible provider 路径真正可用并安全扩展 provider 矩阵：
1. 修复 `OpenAICompatibleAdapter` 的 v1 缺口——实际消费 validated 配置（base_url / api_key_env 等），并把 OpenAI tool-call 流事件（含分片 arguments、单 chunk 多 tool-call、usage/finish_reason 形态）归一化为 canonical 事件，足以驱动 advisor 拦截（PROV-01）。
2. 版本化 preset 配置接入 DeepSeek / OpenRouter / GLM（base_url、auth env、model 映射、capability 声明）（PROV-02）。
3. 每个 preset 有 fake-provider fixture 驱动的 capability matrix 验证；能力缺失在 registry capability gate fail-closed，不静默降级（PROV-03）。

Requirements: PROV-01, PROV-02, PROV-03。全程网络无关（fixture/fake provider replay）。

不包含：OpenAI ingress（Phase 9）、advisor schema mode（Phase 10）。

</domain>

<decisions>
## Implementation Decisions

### Adapter 修复（研究结论，非可选）
- `OpenAICompatibleAdapter` 必须 `from_config()` 消费 validated `base_url`/`api_key_env`；当前实现丢弃配置且只 emit 文本 + `message_stop`，无法驱动 advisor 拦截——这是本 phase 的核心缺口。
- OpenAI tool-call 流事件归一化为 canonical `AdapterStreamEvent` 语义（tool_use block 语义、分片 arguments 聚合、finish_reason → stop_reason 映射、usage 提取）。

### Presets
- preset 为静态版本化配置（非运行时探测）：endpoint、auth env var、model 映射、capability 声明（streaming / tool-call / usage 形态）。
- config + registry 双门 fail-closed 保持 v1 决策；preset 能力缺失 → capability gate 拒绝，不静默降级为纯文本。

### 测试
- 每 preset 一套 fake-provider capability matrix fixture（stream / non-stream / tool-call / usage / error）；registry fail-closed 负向测试。

### Claude's Discretion
preset 文件格式与存放位置（建议 config 模块内版本化 dict 或 YAML）、capability 声明字段命名，遵循既有 settings/registry 模式自定。

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/llm_gateway_advisor/adapters/openai_compatible.py` — 修复对象。
- `src/llm_gateway_advisor/adapters/registry.py` + capability gate — fail-closed 挂载点。
- `src/llm_gateway_advisor/adapters/base.py` — canonical AdapterStreamEvent 契约。
- `src/llm_gateway_advisor/config/settings.py` + `validate-config` CLI — preset 校验入口。
- tests 的 fake provider replay 基础设施。

### Established Patterns
- fixture-first、frozen dataclass、fail-closed 双门。

### Integration Points
- registry capability check（provider 调用前）；validate-config dry-run；LiteLLM-backed adapter 调用路径。

</code_context>

<specifics>
## Specific Ideas

遵循 `.planning/research/SUMMARY.md` Phase 5 节与 PITFALLS.md 第 5 条（provider 能力差异静默降级）。ROADMAP Research Flags：本 phase 规划前需复核 DeepSeek/OpenRouter/GLM 当前 tool-stream / reasoning / usage capability 漂移并固化 matrix（phase researcher 承担）。

</specifics>

<deferred>
## Deferred Ideas

- OpenAI ingress 与其 golden fixtures（Phase 9）。
- provider-specific reasoning content 透传优化（v2.1+）。

</deferred>
