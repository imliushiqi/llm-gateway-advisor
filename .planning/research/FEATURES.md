# Feature Research

**Domain:** 本地优先、多 Agent、跨 provider 的 advisor-orchestrating LLM gateway（v2.0 增量）
**Researched:** 2026-07-23
**Confidence:** MEDIUM

## Feature Landscape

本研究只覆盖 v1.0 已交付能力之上的 v2.0 目标。结论以 OpenAI Chat Completions 的公开协议、OpenCode/Codex 的当前配置文档，以及 LiteLLM 和 OpenRouter 的 gateway 行为为依据。需要特别区分“OpenAI-compatible Chat Completions client”与“Codex client”：当前 Codex 自定义 provider 文档将 `responses` 列为唯一支持的 `wire_api`，因此仅实现 `/v1/chat/completions` 足以优先接入 OpenCode，但不能单独证明 Codex 可用。

### Table Stakes (Users Expect These)

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| 完整的 `POST /v1/chat/completions` non-streaming 映射 | OpenAI-compatible provider 和 OpenCode custom provider 都以该 API 作为互操作基线。请求需接受 `messages`、`model`、`tools`、`tool_choice`；响应需以 `choices[].message`、稳定 `id`、`usage` 与正确 `finish_reason` 表达 canonical result。 | HIGH | 映射到既有 canonical transcript，而非在 ingress 直接耦合 LiteLLM/provider payload。`finish_reason` 至少正确映射 `stop`、`length`、`tool_calls`、`content_filter`；遗留 `function_call` 仅为兼容输入/输出而非内部模型。依赖 v1 adapter boundary、transcript 和 error normalization。 |
| Chat Completions SSE 兼容与终止语义 | Chat clients 期待 `delta` chunk、工具调用的增量 arguments、终止 `finish_reason` 与 `[DONE]`。OpenAI 文档规定 `stream_options.include_usage=true` 时最后 usage chunk 的 `choices` 可为空。 | HIGH | 将现有内部 SSE 顺序转换为 OpenAI chunk 序列；advisor hold/inject/resume 不得暴露 Anthropic event。应固定 `id`/`created`/`model`，发送终止 chunk 后才 `[DONE]`。依赖现有 streaming orchestration 与 golden fixtures。 |
| Tool-call 往返的协议保真 | Coding agents 依赖 assistant 的 `tool_calls`（带 ID/name/JSON arguments）和后续 `role: tool` 消息继续多轮；无此保真，入口看似兼容但无法完成 agent loop。 | HIGH | 强制在 canonical transcript 保存 OpenAI tool-call ID、顺序及对应 tool result；JSON 未完整前不得当作完整调用。保留 gateway 注入 advisor tool 与用户工具的来源/命名空间，避免相撞。依赖 v1 multi-turn validation、tool backfill。 |
| 默认本地持久化 ledger 与 transcript 可检查性 | 本地 gateway 重启后仍能恢复 session 归属、累计 usage/budget 与可审计请求历史，是日常使用的基础；LiteLLM 等网关也将调用记录、spend logs 和 request identifier 作为 observability 基线。 | HIGH | 默认 SQLite 是 local-first 的合适默认值；定义 backend interface，避免把 SQLite ORM 细节渗入 orchestrator。持久化 canonical transcript、session metadata、每次 executor/advisor call、usage/cost、状态/错误摘要和 schema version；提供按 session/request ID 检查的只读 CLI 或 API。依赖 v1 process-local ledger 与 redaction policy。 |
| 硬预算的请求前拒绝与可审计计费 | 用户把 hard cutoff 理解为不再发起会收费的上游调用。LiteLLM 的预算测试/矩阵以 authentication/pre-call reservation 和超限 `429 budget_exceeded` 为参考。 | HIGH | 在 provider call 前原子检查并预留上限（至少基于已知累计 spend + 保守请求上限）；预算不足返回结构化 JSON error，推荐 HTTP 429、稳定 machine code `budget_exceeded`。完成或失败后结算/释放 reservation，并写入持久 ledger。依赖持久化、可靠 usage/cost 与并发控制。 |
| 流中预算策略明确且不会伪装为成功 | 部分兼容网关（OpenRouter）将流中错误作为 HTTP 200 内的 error SSE 与 `finish_reason: error`；客户端不能从已开始的 HTTP stream 接受普通 4xx。 | MEDIUM | v2.0 应优先通过请求前 reservation 避免流中超限。若仍遇不可预期上限/计费异常，使用目标 ingress 的合法 terminal error event/chunk，并记录 `budget_exceeded_mid_stream`；不得继续生成或发送误导性的 `[DONE]` 成功完成。该跨协议细节需要 phase-specific contract research。 |
| 配置化 OpenAI-compatible provider presets | DeepSeek、OpenRouter、GLM 均公开 OpenAI-compatible Chat Completions 设置；用户期待选择 preset 后仅提供密钥和模型，而不是手写 provider internals。 | MEDIUM | 每个 preset 明确 `base_url`、bearer auth env var、允许模型/alias、默认 headers、能力标志和参数 constraints。DeepSeek 当前 base URL 为 `https://api.deepseek.com`；OpenRouter 为 `https://openrouter.ai/api/v1`；GLM 文档示例为 `https://open.bigmodel.cn/api/paas/v4/`。所有目的地、认证和 headers 继续由 config-owned allowlist 控制。 |
| 安装后可发现的 CLI | pip/uvx 用户预期安装即可获得 `serve`、`validate-config` 和离线 `smoke`；不应要求从源码目录运行脚本。 | MEDIUM | 通过 package entry point 暴露同一应用服务；`init` 生成最小、安全、注释清晰的 config 模板而不写入 secret；`serve` 支持显式 config path；`validate-config` 保持网络无关；`smoke` 继续 fixture/fake provider。依赖将 v1 scripts 重构为 importable commands。 |
| 首方离线 client acceptance | 新入口必须有 fixture-first、无真实 key 的 OpenCode acceptance，覆盖 stream/non-stream、tool loop、错误、usage；这是对“兼容”主张的最小回归保护。 | HIGH | Codex 必须另做 capability discovery：当前 provider config 的 `wire_api` 是 Responses-only，故至少需要其后续协议 adapter 或官方确认，不能以 OpenCode smoke 替代。依赖 golden contract harness。 |

### Differentiators (Competitive Advantage)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| 单一 canonical transcript 支撑 Anthropic 与 OpenAI ingress 的 advisor orchestration | 多 Agent 不只是“两个 proxy routes”：不同入口都获得同一 advisor 子调用、usage 归因和安全治理，同时不会让 provider event 细节泄漏。 | HIGH | 用 protocol translators（ingress/egress）围绕 v1 canonical core；为每个 ingress 维护 fixture contract，避免双套 orchestrator 漂移。 |
| 跨 executor + advisor 的 session 级 budget reservation/settlement | 相比仅统计主模型，能限制整条 advisor loop 的真实成本，并在重启和并发时保持正确。 | HIGH | reservation 按 session/预算 scope 存储，幂等结算；向用户显示估计、已结算和保留金额。不能把未知 output cost 伪装为精确。 |
| 本地 transcript inspection 且默认脱敏/最小化保存 | 开发者能定位 tool loop、provider mapping 与预算问题，而不将 prompts/secrets 默认外传。 | MEDIUM | 默认 redaction 后存储；为内容持久化提供明确 opt-in 和 retention/clear 命令。LiteLLM 也提供“不要记录 messages/responses”的配置，说明隐私控制是实际运维需求。 |
| Preset capability matrix + fixture-backed quirks | 对 DeepSeek/OpenRouter/GLM 明确报告支持的 streaming/tool/reasoning/headers，而非笼统声称“OpenAI compatible”。 | MEDIUM | OpenRouter provider routing（fallback、parameter requirement、data policy、price ceiling）应为显式 opt-in passthrough/config，而非默认隐式策略；DeepSeek thinking 等非标准扩展放在受控 `extra_body` capability 中。 |
| advisor 高保真 schema mode | 从 v1 行为等价升级为可选择的官方风格 schema/validation，使依赖具体工具定义/metadata 的 clients 有迁移路径，同时不破坏默认稳定路径。 | HIGH | 独立 `compatibility_mode`，严格模式只接受/生成已验证字段；保留 behavioral 默认模式。将 official beta schema 的未知、实验字段隔离，配 contract fixture 和版本标签。 |
| `uvx` 零仓库启动体验 | `uvx llm-gateway-advisor init`、配置、`serve`、`smoke` 构成可复制 onboarding，降低 local gateway 试用成本。 | MEDIUM | 将 `init` 设计成非破坏性：目标 config 已存在时拒绝覆盖或生成新文件；示例使用 env variable，不落盘 token。 |

### Anti-Features (Commonly Requested, Often Problematic)

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| 把所有 OpenAI Chat Completions 字段无损透传到所有上游 | 看起来能迅速获得“100% compatible”宣传。 | provider 支持集、语义和安全边界不同；未知字段会绕过 config-owned provider authority/header allowlist，也使 fixtures 无法界定行为。 | 采用明确的 canonical 映射和 capability-gated allowlist；对已验证的 provider extension 使用命名 preset/`extra_body` 白名单。 |
| 为已开始的流在任意时点精确硬切预算 | 用户希望 token 级零超额。 | 输出 tokens/最终成本在生成前不可精确知道；HTTP streaming 已是 200，不能事后安全改成 429；强行断开会破坏 tool loop 和 transcript。 | 请求前保守 reservation，结束后结算；明确记录 reservation 和可能的有限 overshoot，只有不可恢复异常才协议化终止。 |
| 以 session header 接受任意 client 选择的 ledger 路由 | client 希望简单指定会话。 | 违反 v1 已确定的 body metadata/user 派生 identity，产生混淆、越权和跨入口 session collision 风险。 | 定义 canonical、验证过的 session identity 映射；若需显式 resume，增加 schema 字段及 ownership/scope validation，而非 header。 |
| 默认持久化未脱敏 prompt、tool arguments 和上游 auth | 排障和 history 看似更完整。 | 容易把 secret、源码或用户数据永久写入本地数据库/日志，并扩大备份泄露面。 | 默认红删敏感字段、保存索引/摘要/usage；内容捕获必须显式 opt-in，并提供 retention/clear。 |
| 宣称 Chat Completions route 已完成 Codex 支持 | Codex 是目标 agent，表面上同为 OpenAI ecosystem。 | 当前 Codex 文档说明自定义 provider 仅支持 Responses `wire_api`，与 chat-completions 并非同一 contract。 | 将 OpenCode Chat Completions acceptance 作为 v2.0 必交付；为 Codex 先做 config-wire spike，若保留目标则增加受控 Responses adapter/acceptance。 |
| 把 provider preset 做成自动模型/能力探测并任意动态切换 | 减少初始配置的吸引力。 | 破坏可重放 fixture、模型成本预测和 allowlist；OpenRouter 的 fallback/routing 还可改变实际 provider。 | 静态、版本化 preset + 显式 model aliases/capabilities；更新需要验证 fixtures，动态 routing 仅显式启用。 |

## Feature Dependencies

```
Canonical transcript + existing advisor state machine
    ├──requires──> OpenAI request translator
    │                  ├──requires──> OpenAI non-stream response translator
    │                  └──requires──> OpenAI SSE / tool-call chunk translator
    │                                      └──enables──> OpenCode offline acceptance
    └──requires──> Persistent ledger storage abstraction
                           ├──requires──> durable session/transcript inspection
                           └──requires──> atomic budget reservation + settlement
                                                   └──enables──> hard budget cutoff

Provider preset schema + adapter capability metadata
    ├──requires──> config-owned endpoint/auth/header allowlist
    └──enables──> DeepSeek / OpenRouter / GLM fixture matrix

Importable CLI application
    ├──requires──> package metadata + console entry points
    └──enables──> pip/uvx init, serve, validate-config, smoke

Codex custom-provider support
    └──blocked-by──> Responses-wire compatibility spike (current docs do not establish Chat Completions support)

Advisor high-fidelity mode
    └──requires──> versioned schema fixtures + compatibility-mode boundary
```

### Dependency Notes

- **OpenAI ingress requires canonical transcript and the existing advisor state machine:** 翻译层必须重用 v1 真实的 tool injection/hold/resume，而不是从 Chat Completions 路径复制一套编排逻辑。
- **Hard budget cutoff requires persistent ledger:** process-local累计值在重启和并发请求中不能构成可信上限；reservation 与结算需要持久、原子状态。
- **Streaming cutoff requires pre-call reservation:** 一旦开始 SSE，标准 HTTP 4xx 已不再可用；应先拒绝而非赌流中截断。
- **Provider presets require config authority and adapter capability metadata:** 这复用 v1 fail-closed adapter 选择与 header/URL 控制，不为“便利”绕过安全边界。
- **OpenCode acceptance depends on Chat Completions contract fixtures:** OpenCode custom provider 明确可用 `@ai-sdk/openai-compatible`，并要求自定义模型显式 context/output limits。
- **Codex acceptance is blocked by protocol discovery:** 当前文档只列 `responses` 为 `wire_api` 支持值；它的 provider config 还必须位于 user-level config，不能由 project config 覆盖。先验证实际版本和所需 endpoint，再承诺实现范围。
- **High-fidelity advisor mode requires versioned schema fixtures:** 否则 beta/实验字段漂移会损害已交付的行为等价路径。

## MVP Definition

### Launch With (v2.0)

- [ ] OpenAI Chat Completions non-streaming、SSE、tools/tool choice/tool result 和 usage/finish reason 的 canonical translator — 多 Agent 入口的协议基础，必须与 v1 orchestration 共用一套核心状态机。
- [ ] OpenCode OpenAI-compatible 配置样例与 offline fixture smoke — 这是能由公开 client contract 实证的首方新 Agent 验收。
- [ ] SQLite 默认 persistent ledger、可插拔 backend boundary、session/request inspection 和 redacted persistence — 重启恢复、usage history、budget 的基础设施。
- [ ] session-scoped hard budget reservation/preflight 429 + settlement，及 streaming 的明确 terminal-error contract — R19 从 metadata-only 升级为真实控制，同时不把已开始的 stream 误报为成功。
- [ ] DeepSeek、OpenRouter、GLM 的版本化 preset（endpoint/auth/model aliases/capabilities）及 fake-provider fixtures — provider 广度应是配置和测试矩阵扩展，而不是新编排路径。
- [ ] pip/uvx package 与 `init`、`serve`、`validate-config`、`smoke` entrypoints — 满足可安装、可复现的本地工作流。
- [ ] advisor compatibility mode 的最小严格 schema 子集和 golden fixtures — 仅覆盖已验证高价值字段，默认仍是 v1 behavioral-equivalence mode。

### Add After Validation (v2.1)

- [ ] Codex 真实 client acceptance，或有限 Responses compatibility adapter — 触发条件是先完成 Codex current-version wire/API spike，并取得不依赖真实 credential 的稳定 fixture evidence。
- [ ] 可选的 encrypted-at-rest transcript payload 与 retention/clear policy — 当本地长期保留敏感 content 的用户需求得到验证时添加，不阻塞默认脱敏 ledger。
- [ ] 更细粒度的 provider routing knobs（例如 OpenRouter provider policy）— 仅在静态 presets 确认不足且每个透传字段都有 capability/security contract 后添加。

### Future Consideration (v3+)

- [ ] 全量 OpenAI Responses API ingress — Codex 需求可能使其必要，但它是不同协议/事件模型，不能伪装成 Chat Completions 的小补丁。
- [ ] 官方 advisor beta schema 的逐字段复刻 — v2.0 明确不承诺 100% beta fidelity；仅在具体 client/reliability 价值证明后推进。
- [ ] 集中式多租户预算、hosted dashboard、远程控制面 — 与本项目 local-first、无 SaaS 的边界冲突。

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Chat Completions canonical ingress（含 SSE/tool loop） | HIGH | HIGH | P1 |
| OpenCode offline acceptance | HIGH | MEDIUM | P1 |
| SQLite ledger + inspection | HIGH | HIGH | P1 |
| Hard budget preflight/reservation/settlement | HIGH | HIGH | P1 |
| DeepSeek/OpenRouter/GLM presets + fixtures | HIGH | MEDIUM | P1 |
| pip/uvx CLI distribution | HIGH | MEDIUM | P1 |
| advisor high-fidelity compatibility mode | MEDIUM | HIGH | P1 |
| Codex Responses-wire support/acceptance | HIGH | HIGH | P2（先 spike） |
| full Responses API ingress | MEDIUM | HIGH | P3 |
| hosted multi-tenant control plane | LOW | HIGH | P3 |

**Priority key:**
- P1: v2.0 目标的必要交付
- P2: 依赖协议验证后再纳入的后续增量
- P3: 不属于当前 local-first milestone

## Competitor Feature Analysis

| Feature | LiteLLM Proxy | OpenRouter | Our Approach |
|---------|--------------|------------|--------------|
| OpenAI-compatible ingress | 统一 OpenAI format、streaming、tool/function compatibility 是其核心定位。 | Chat Completions endpoint 与 SSE，面向多 provider routing。 | 实现明确的 Chat Completions translator，但重心是复用 advisor orchestration，而非 generic passthrough。 |
| 预算 | 对 key/user/team 等管理预算与 spend；测试资料显示超限可为 `429 budget_exceeded`，且有 pre-call reservation。 | 有 provider `max_price`，当无 provider 符合上限时阻止请求。 | session 范围、executor+advisor 共同计入，以 durable reservation 先阻止上游调用；流中异常单列 terminal contract。 |
| 持久审计 | 维护 spend logs、call ID，支持把统一日志导向 DB/observability backend，也可禁止保存 message/response。 | generation ID、路由和计费信息服务于请求追踪。 | local SQLite 默认、canonical transcript/session/usage 为一等数据，默认 redaction，提供本地 inspection。 |
| 多 provider | 通过 provider adapters 与模型配置扩展。 | OpenRouter 自身会做价格/可用性路由，并支持 provider routing policy。 | 固定、显式的 DeepSeek/OpenRouter/GLM presets；OpenRouter routing knobs 只在明确选择和 capability 允许时启用。 |
| streaming error | 需按其 proxy contract 处理。 | 预流错误是普通 JSON HTTP error；流中错误仍为 200 + error SSE 且 `finish_reason: error`。 | 每个 ingress 固定、fixture 化的错误语义；优先预算 preflight，避免将不确定流中状态伪装为正常结束。 |
| Agent config | N/A | N/A | OpenCode 使用 `@ai-sdk/openai-compatible` + `baseURL`；Codex 现为 Responses-only custom wire API，因此用 spike 处理而非错误承诺。 |

## Sources

### HIGH confidence — official documentation / Context7

- [OpenAI Chat Completions API reference（Context7 extraction）](https://developers.openai.com/api/docs/api-reference/chat/create) — `POST /chat/completions`、`finish_reason` 值、stream chunk `delta`、`stream_options.include_usage` 末 chunk 行为。
- [OpenCode Providers documentation](https://opencode.ai/docs/providers/) — custom provider 使用 `@ai-sdk/openai-compatible` 对接 `/v1/chat/completions`，要求 `baseURL`、API key 与自定义模型 limits。
- [Codex config reference](https://learn.chatgpt.com/docs/config-file/config-reference) — `model_providers.*`、`base_url`、auth/header、user-level scope，及 `responses` 为唯一支持的 custom `wire_api`。
- [DeepSeek API documentation](https://api-docs.deepseek.com/) — OpenAI-compatible base endpoint、Bearer authentication、stream 与 tool calling 指引；模型 alias/deprecation 应在实现时以当天 provider docs 再确认。
- [OpenRouter API overview](https://openrouter.ai/docs/api-reference/overview) — OpenAI-compatible `/api/v1/chat/completions`、Bearer auth、SSE、tools 与 provider configuration。
- [OpenRouter streaming documentation](https://openrouter.ai/docs/api-reference/streaming) — SSE comments、连接取消、预流 JSON error 与流中 `200 + error SSE + finish_reason: error`。
- [OpenRouter provider routing documentation](https://openrouter.ai/docs/features/provider-routing) — fallback、`require_parameters`、privacy/ZDR、`max_price`、routing trade-offs。
- [GLM OpenAI-compatible introduction](https://docs.bigmodel.cn/cn/guide/develop/openai/introduction) — OpenAI SDK-compatible endpoint、API key、stream/tool calling 及参数限制。
- [LiteLLM documentation（Context7 extraction）](https://docs.litellm.ai/docs/proxy/cost_tracking) — spend tracking/persistence；预算测试与 code matrix 指向 pre-call reservation、`429 budget_exceeded`，但具体稳定产品行为仍应按锁定 LiteLLM version 做 integration verification。

### MEDIUM confidence — interpretation requiring phase verification

- SQLite 默认、可插拔 persistence interface、预算 reservation schema，以及 advisor high-fidelity mode 的具体字段范围，是基于 local-first constraints 和上述协议事实的架构建议，不是第三方产品保证。
- LiteLLM 的 budget matrix 来自其 repository test documentation；它支持本项目预检 429 设计，但应在锁定依赖版本上用 fixture/adapter tests 验证。

---
*Feature research for: llm-gateway-advisor v2.0 Production-Ready Multi-Agent Gateway*
*Researched: 2026-07-23*
