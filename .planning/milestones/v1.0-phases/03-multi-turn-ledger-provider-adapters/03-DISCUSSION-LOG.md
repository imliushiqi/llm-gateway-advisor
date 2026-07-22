# Phase 3: Multi-turn Ledger + Provider Adapters - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-02T15:27:59+08:00
**Phase:** 3-Multi-turn Ledger + Provider Adapters
**Areas discussed:** Transcript 模型, Session ledger 策略, Adapter 启用边界, Usage 聚合语义

---

## Transcript 模型

| Question                                                                                       | Option         | Description                                                                                                                                        | Selected |
| ---------------------------------------------------------------------------------------------- | -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| Transcript 应该作为 Phase 3 的一等运行时/domain model，还是按需从请求和事件重建？              | 一等模型       | 把 canonical transcript 做成明确的 runtime/domain model，streaming 与 non-streaming 都写入/读取它；最利于 multi-turn correctness 和测试不变量。    | ✓        |
| Transcript 应该作为 Phase 3 的一等运行时/domain model，还是按需从请求和事件重建？              | 按需重建       | 从 request messages + stream events 临时重建 transcript；改动较小，但 advisor result/history 的一致性更容易分散在各处。                            |          |
| Transcript 应该作为 Phase 3 的一等运行时/domain model，还是按需从请求和事件重建？              | Claude 决定    | 让 researcher/planner 基于最小改动原则决定，但必须满足 R10/R11 的可测试不变量。                                                                    |          |
| canonical transcript 应该覆盖所有消息路径，还是 Phase 3 先只覆盖 advisor/multi-turn 相关路径？ | 全路径统一     | Transcript 同时覆盖 non-streaming、streaming executor、advisor subcall 和 injected tool_result；测试可以直接验证统一不变量。                       | ✓        |
| canonical transcript 应该覆盖所有消息路径，还是 Phase 3 先只覆盖 advisor/multi-turn 相关路径？ | 先覆盖 advisor | Phase 3 先只覆盖 advisor orchestration / multi-turn history，non-streaming 保持现有路径；改动小但模型边界不够完整。                                |          |
| canonical transcript 应该覆盖所有消息路径，还是 Phase 3 先只覆盖 advisor/multi-turn 相关路径？ | Claude 决定    | 由 planner 选择最小覆盖面，但必须显式列出未纳入 transcript 的路径和风险。                                                                          |          |
| Transcript 对 ID 和 metadata 的策略应该多严格？                                                | 保真+补本地ID  | 严格保留 upstream/client IDs、tool_use_id、content block order、stop_reason、usage metadata；缺失时生成 gateway-local correlation IDs 并标记来源。 | ✓        |
| Transcript 对 ID 和 metadata 的策略应该多严格？                                                | 最小字段       | 只保留 adapter 需要的最小字段；更轻，但 multi-turn/debug 信息可能不足。                                                                            |          |
| Transcript 对 ID 和 metadata 的策略应该多严格？                                                | Claude 决定    | planner 定义字段集，但必须满足 R10 的全部字段保留要求。                                                                                            |          |
| 当客户端传入的 multi-turn history 与 advisor tool/result 语义不一致时，Phase 3 应该怎么处理？  | 硬失败         | 遇到 tool_result 无对应 tool_use、重复 tool_use_id、block order 不合法时返回一致 API error；能最早暴露错误 history。                               | ✓        |
| 当客户端传入的 multi-turn history 与 advisor tool/result 语义不一致时，Phase 3 应该怎么处理？  | 软修复         | 尽量修复/忽略异常 history 并继续调用 provider；兼容性更宽，但可能隐藏错乱状态。                                                                    |          |
| 当客户端传入的 multi-turn history 与 advisor tool/result 语义不一致时，Phase 3 应该怎么处理？  | 混合策略       | 核心关联错误硬失败，非关键 metadata 缺失软降级；由 planner 明确错误分类。                                                                          |          |

**User's choice:** 一等模型、全路径统一、保真+补本地ID、硬失败。
**Notes:** 用户先要求解释 transcript 模型问题的背景和影响；解释后选择 A（一等模型）。

---

## Session ledger 策略

| Question                                             | Option        | Description                                                                                                                             | Selected |
| ---------------------------------------------------- | ------------- | --------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| Session ledger 在 Phase 3 应该采用什么策略？         | 进程内 ledger | Gateway 按 session/thread 在进程内维护 ledger；不做 durable storage。最符合 R12 的“暂不持久化但定义进程内行为与边界”。                  | ✓        |
| Session ledger 在 Phase 3 应该采用什么策略？         | 无状态校验    | 不保存 server-owned ledger，只验证每次请求携带的 messages history；实现简单，但无法做 gateway-owned multi-turn 修复/聚合。              |          |
| Session ledger 在 Phase 3 应该采用什么策略？         | 持久化 ledger | 直接引入持久化 ledger；能力强，但超出 v1 当前 out-of-scope，容易扩大 Phase 3。                                                          |          |
| 进程内 ledger 应该如何识别一个 session/thread？      | 显式 key      | 由明确 session key（例如 gateway thread/session ID 或 config-defined header）索引；没有 key 时退化为单请求 validation，不创建跨轮状态。 | ✓        |
| 进程内 ledger 应该如何识别一个 session/thread？      | 启发式推断    | 按客户端 `model` + request metadata 等启发式推断 session；少配置但容易串线。                                                            |          |
| 进程内 ledger 应该如何识别一个 session/thread？      | Claude 决定   | 由 planner 选 key 形态，但禁止启发式串 session，必须可测试。                                                                            |          |
| 如果请求没有显式 session key，Phase 3 应该怎么处理？ | 退化单请求    | 缺少 session key 时仍处理单请求，但只验证当前 messages，不保存/读取 ledger；日志标记为 stateless path。                                 | ✓        |
| 如果请求没有显式 session key，Phase 3 应该怎么处理？ | 强制 key      | 所有 multi-turn/advisor 请求都必须带 session key，否则返回错误；一致性强但可能影响 Claude Code 初期接入。                               |          |
| 如果请求没有显式 session key，Phase 3 应该怎么处理？ | Claude 决定   | 由 planner 按 Claude Code 实际可传字段决定，但必须在 CONTEXT/PLAN 写清无 key 行为。                                                     |          |
| 进程内 ledger 应该保存什么级别的数据？               | 最小安全状态  | 只保留 canonical transcript、advisor correlation、usage aggregate 与必要 metadata；不保存 raw secrets/header/provider payload。         | ✓        |
| 进程内 ledger 应该保存什么级别的数据？               | 完整 raw 状态 | 保存更完整 raw provider/client payload 方便 debug；可观测性强但 secret/privacy 风险高，且与 Phase 4 hardening 冲突。                    |          |
| 进程内 ledger 应该保存什么级别的数据？               | Claude 决定   | planner 定义字段，但必须遵守 secret redaction 和最小必要原则。                                                                          |          |

**User's choice:** 进程内 ledger、显式 key、无 key 退化单请求、最小安全状态。
**Notes:** 未继续深挖 TTL、容量限制、并发/锁策略、重启后的行为。

---

## Adapter 启用边界

| Question                                                        | Option          | Description                                                                                                                                                          | Selected |
| --------------------------------------------------------------- | --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| Anthropic adapter 与 secondary adapter 应该怎样受控启用？       | Config+registry | Provider/adapter route 由 config 显式启用，同时 registry 只注册/暴露允许的 adapter types；双层 gate 最安全，也延续 config-owned routing。                            | ✓        |
| Anthropic adapter 与 secondary adapter 应该怎样受控启用？       | 仅 config flag  | 只通过 config flag 控制 secondary adapter；简单，但 adapter 类型注册和 capability 暴露边界较弱。                                                                     |          |
| Anthropic adapter 与 secondary adapter 应该怎样受控启用？       | 仅 registry     | 只通过代码 registry 决定可用 adapter；安全但不够运维友好。                                                                                                           |          |
| secondary adapter 在 Phase 3 的最低 capability bar 应该是什么？ | 完整 R14 gate   | Secondary adapter 必须覆盖 R14：non-streaming messages、streaming messages、capability metadata、usage extraction、error normalization；否则不得启用。               | ✓        |
| secondary adapter 在 Phase 3 的最低 capability bar 应该是什么？ | 非流式优先      | 先允许 non-streaming secondary adapter，streaming 暂不可用；更快但 Phase 3 exit criteria 的“两条 adapter 路径”会较弱。                                               |          |
| secondary adapter 在 Phase 3 的最低 capability bar 应该是什么？ | Claude 决定     | planner 按 provider 能力决定，但必须用 capability metadata 显式拒绝未支持路径。                                                                                      |          |
| secondary adapter 的具体路径现在要锁定吗？                      | 研究后择优      | Anthropic adapter 是首要真实 adapter；secondary adapter behind feature flag 可选 OpenAI-compatible 或 LiteLLM-backed，由 research 阶段基于最新文档验证后选更稳路径。 | ✓        |
| secondary adapter 的具体路径现在要锁定吗？                      | 锁 LiteLLM      | 现在锁 LiteLLM-backed；可覆盖多 provider，但当前文档验证缺口仍在。                                                                                                   |          |
| secondary adapter 的具体路径现在要锁定吗？                      | 锁 OpenAI       | 现在锁 OpenAI-compatible；边界清晰但 provider 广度较窄。                                                                                                             |          |

**User's choice:** Config+registry、完整 R14 gate、secondary adapter 研究后择优。
**Notes:** 未继续深挖 adapter error taxonomy、capability schema、provider config 示例。

---

## Usage 聚合语义

| Question                                                                       | Option           | Description                                                                                                                            | Selected |
| ------------------------------------------------------------------------------ | ---------------- | -------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| Usage/cost 在 Phase 3 应该聚合到什么粒度？                                     | 完整聚合         | 聚合 executor + advisor 的 tokens、raw provider usage、cost metadata，并保留 provider/model/role 维度；最适合 Phase 4 budget/control。 | ✓        |
| Usage/cost 在 Phase 3 应该聚合到什么粒度？                                     | 只聚合 tokens    | 只聚合 input/output token counts；简单但 cost/budget 与调试能力弱。                                                                    |          |
| Usage/cost 在 Phase 3 应该聚合到什么粒度？                                     | Claude 决定      | planner 决定最小聚合字段，但必须支持 R19/R20 的后续闭环。                                                                              |          |
| 聚合后的 usage/cost 应该保存和暴露在哪里？                                     | Ledger+响应摘要  | Usage aggregation 写入 canonical transcript/session ledger，同时 response/stream 最终 usage 暴露聚合摘要；ledger 保留分角色明细。      | ✓        |
| 聚合后的 usage/cost 应该保存和暴露在哪里？                                     | 仅响应摘要       | 只在 response/stream 尾部返回聚合 usage，不进入 ledger；简单但跨轮 budget/control 缺少状态基础。                                       |          |
| 聚合后的 usage/cost 应该保存和暴露在哪里？                                     | 仅内部记录       | 只写 ledger/log，不改变客户端可见 usage；兼容性稳但用户难以直接看到总消耗。                                                            |          |
| Phase 3 要不要实现真正的 budget enforcement？                                  | 只做 hook        | Phase 3 只做 aggregation 与基础 budget hook/metadata，不做强制限额拒绝；Phase 4 再 harden usage limit/control。                        | ✓        |
| Phase 3 要不要实现真正的 budget enforcement？                                  | 最小 enforcement | Phase 3 就实现最小 budget enforcement；更完整但会扩大范围并牵涉策略/错误语义。                                                         |          |
| Phase 3 要不要实现真正的 budget enforcement？                                  | Claude 决定      | planner 决定，但必须不阻塞 transcript/adapter 核心交付。                                                                               |          |
| 如果某个 provider adapter 没有返回 usage/cost metadata，Phase 3 应该怎么处理？ | 标记缺失         | Provider 缺失 usage 时继续请求，但 ledger/response 标记 usage source 为 missing/estimated unavailable；不伪造精确成本。                | ✓        |
| 如果某个 provider adapter 没有返回 usage/cost metadata，Phase 3 应该怎么处理？ | 硬失败           | 缺失 usage 就硬失败；保证统计完整但会让 provider 兼容变脆。                                                                            |          |
| 如果某个 provider adapter 没有返回 usage/cost metadata，Phase 3 应该怎么处理？ | 本地估算         | 用本地估算 token/cost 补齐；体验好但可能误导 budget/control。                                                                          |          |

**User's choice:** 完整聚合、Ledger+响应摘要、只做 hook、标记缺失。
**Notes:** 用户确认已准备写入 context。

---

## Claude's Discretion

- Planner 可选择 exact module names、class names、schema definitions、in-memory data structures、test file layout、error-code names。
- Secondary adapter 具体采用 OpenAI-compatible 还是 LiteLLM-backed，留给 research/planning 基于最新文档验证后择优。

## Deferred Ideas

- Durable session transcript storage and restart recovery。
- Multi-process or distributed ledger synchronization。
- Full budget enforcement and hard usage limit controls。
- Complete provider matrix and provider-specific optimization。
- Full raw provider/client payload audit storage。
