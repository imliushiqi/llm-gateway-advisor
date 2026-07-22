# Phase 2: Streaming + Advisor Orchestration MVP - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-01T00:00:00Z
**Phase:** 2-Streaming + Advisor Orchestration MVP
**Areas discussed:** Tool 注入边界, Invocation 完整性, Stream 可见性, Golden 覆盖深度

---

## Tool 注入边界

| Option        | Description                                                                                                            | Selected |
| ------------- | ---------------------------------------------------------------------------------------------------------------------- | -------- |
| Always inject | 对所有 Phase 2 streaming executor requests 注入 advisor tool；最容易验证，保证 Claude Code 路径稳定，符合 MVP 窄路径。 | ✓        |
| Route opt-in  | 只有 config route 标记启用 advisor 时注入；更灵活，但会增加 config 与测试分支。                                        |          |
| Client opt-in | 由请求参数或 header 决定是否注入；不推荐，削弱 gateway-owned routing authority。                                       |          |
| You decide    | 由 planner 在保持 gateway config authority 的前提下选择最小实现。                                                      |          |

**User's choice:** Always inject.
**Notes:** 用户强调没有任何已知材料证明 Claude Code 可以自动发起 advisor 请求；项目通过 model-alias 在 gateway 执行 executor/advisor 能力。

| Option                      | Description                                                                                                             | Selected |
| --------------------------- | ----------------------------------------------------------------------------------------------------------------------- | -------- |
| Minimal behavior-equivalent | 注入一个行为等价的 minimal advisor tool：足够让 Claude Code/executor 发起 advisor 请求，不追求官方 beta schema 全字段。 | ✓        |
| Near official schema        | 尽量贴近官方 advisor schema；未来兼容性更好，但 Phase 2 研究/实现负担更高。                                             |          |
| Fixture-only mock           | 只在 fake provider/golden tests 中模拟 advisor tool，不作为真实 runtime 注入。                                          |          |
| You decide                  | 让 planner 基于最新 Anthropic docs 选择最小可行 schema。                                                                |          |

**User's choice:** Minimal behavior-equivalent.
**Notes:** 需要注意 Claude Code 看到的是一次普通模型调用，gateway 通过 alias 解析 executor/advisor 角色。

| Option            | Description                                                                                                                | Selected |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------- | -------- |
| Native + fallback | Anthropic executor 尝试 native advisor header/tool；非 Anthropic executor 注入 fallback `advisor` tool + executor prompt。 | ✓        |
| Fallback only     | Phase 2 统一走 fallback `advisor` tool。                                                                                   |          |
| Native only       | Phase 2 只实现 Anthropic native advisor header/tool。                                                                      |          |
| You decide        | 让 planner 在参考 docs/advisor-middleware.md 后选择。                                                                      |          |

**User's choice:** Native + fallback.
**Notes:** Anthropic 上游可以发送 advisor header；其他上游 provider 见到普通 executor 请求。参考 `docs/advisor-middleware.md`。

---

## Invocation 完整性

| Option         | Description                                                                              | Selected |
| -------------- | ---------------------------------------------------------------------------------------- | -------- |
| Complete block | 等 executor stream 形成完整 tool_use block 后再 hold；减少半截 JSON/partial input 误判。 | ✓        |
| Start marker   | 看到 advisor tool_use 开始就立刻 hold。                                                  |          |
| Stop boundary  | 等 provider stop_reason / message boundary 再处理。                                      |          |
| You decide     | 由 planner 基于 adapter event contract 选择。                                            |          |

**User's choice:** Complete block.
**Notes:** 完整边界是 pause/hold 的触发条件。

| Option            | Description                                             | Selected |
| ----------------- | ------------------------------------------------------- | -------- |
| Question string   | 把 advisor question/input 规范化为一个字符串问题。      |          |
| Structured object | 规范化为结构化对象。                                    | ✓        |
| Raw passthrough   | 原样把 tool input 透传给 advisor adapter。              |          |
| You decide        | 交给 planner，但必须保证 result 能按 tool_use_id 回填。 |          |

**User's choice:** Structured object.
**Notes:** 必须保留 result 回填所需 correlation。

| Option            | Description                                                             | Selected |
| ----------------- | ----------------------------------------------------------------------- | -------- |
| Per-request state | 把每次 invocation 绑定到 current streaming request 内的 state machine。 | ✓        |
| Session state     | Phase 2 就引入 session/thread 维度计数与历史。                          |          |
| Generator local   | 无显式状态，只在 generator 局部变量处理。                               |          |
| You decide        | 交给 planner，但不得实现 Phase 3 的持久 ledger。                        |          |

**User's choice:** Per-request state.
**Notes:** Phase 3 再处理跨 turn ledger。

| Option                | Description                                                                | Selected |
| --------------------- | -------------------------------------------------------------------------- | -------- |
| Inject failure result | 调用失败时生成 advisor tool result/error advice，让 executor 继续 resume。 | ✓        |
| Abort stream          | 直接终止 client stream 并返回 API error。                                  |          |
| Skip advisor          | 跳过 advisor，继续 executor stream。                                       |          |
| You decide            | 让 planner 按错误类型区分。                                                |          |

**User's choice:** Inject failure result.
**Notes:** 失败路径应进入 golden tests。

---

## Stream 可见性

| Option         | Description                                                                                                   | Selected |
| -------------- | ------------------------------------------------------------------------------------------------------------- | -------- |
| Hide internals | Client 只看到 Anthropic-compatible SSE；advisor hold/resume 与子调用细节只进入 logs/golden internal markers。 | ✓        |
| Expose events  | 在 SSE 中暴露 gateway-specific advisor events。                                                               |          |
| Debug toggle   | 默认隐藏，debug mode 可暴露。                                                                                 |          |
| You decide     | 让 planner 决定，但必须保证默认 Claude Code 可消费。                                                          |          |

**User's choice:** Hide internals.
**Notes:** 默认 client-visible SSE 不暴露 advisor 编排细节。

| Option            | Description                                             | Selected |
| ----------------- | ------------------------------------------------------- | -------- |
| Compatible events | 严格保持 Anthropic Messages-compatible event families。 | ✓        |
| Gateway events    | 允许少量 gateway-prefixed events。                      |          |
| Text-only         | Phase 2 client stream 只做文本 delta。                  |          |
| You decide        | 交给 planner，但必须用 Phase 0 fixtures 验证 order。    |          |

**User's choice:** Compatible events.
**Notes:** 内部 adapter events 映射后再输出。

| Option          | Description                                                                     | Selected |
| --------------- | ------------------------------------------------------------------------------- | -------- |
| Fixture markers | Golden fixtures 允许 internal markers 断言编排点；runtime 默认不发送给 client。 | ✓        |
| Black-box only  | 只断言外部 SSE，不记录内部 markers。                                            |          |
| Logs + fixtures | runtime logs 与 test fixtures 都记录 markers。                                  |          |
| You decide      | 让 planner 选择最小可验证方案。                                                 |          |

**User's choice:** Fixture markers.
**Notes:** marker 包括 advisor_hold、advisor_result_injected、executor_resume。

| Option             | Description                                                                                  | Selected |
| ------------------ | -------------------------------------------------------------------------------------------- | -------- |
| Atomic inject      | 先让 advisor 非流式结果完整生成，然后作为 tool_result/history 注入，再恢复 executor stream。 | ✓        |
| Progressive inject | advisor 结果边生成边喂给 executor。                                                          |          |
| Transcript only    | advisor result 只进入 transcript，不影响正在恢复的 executor。                                |          |
| You decide         | 交给 planner，但 advisor 子调用必须非流式。                                                  |          |

**User's choice:** Atomic inject.
**Notes:** 符合 v1 advisor 子调用非流式假设。

---

## Golden 覆盖深度

| Option          | Description                                                                                                   | Selected |
| --------------- | ------------------------------------------------------------------------------------------------------------- | -------- |
| Core + edges    | 覆盖 stream pass-through、advisor happy path、advisor failure result、malformed/partial tool block 主要边界。 | ✓        |
| Happy path only | 只覆盖基本 streaming 与一次 advisor happy path。                                                              |          |
| Broad matrix    | 覆盖大量 provider disconnect、reconnect、usage/cost、multi-turn。                                             |          |
| You decide      | 让 planner 选择，但必须覆盖 Phase 2 exit criteria。                                                           |          |

**User's choice:** Core + edges.
**Notes:** MVP 覆盖核心回归风险。

| Option         | Description                                                  | Selected |
| -------------- | ------------------------------------------------------------ | -------- |
| Fake fixtures  | 先完全基于 fake adapter fixture replay，确保 deterministic。 | ✓        |
| Real smoke too | Phase 2 同时跑真实 provider smoke。                          |          |
| Unit only      | 只测纯函数/state machine，不走 ASGI/SSE endpoint。           |          |
| You decide     | 交给 planner，但 golden tests 必须本地无网络稳定运行。       |          |

**User's choice:** Fake fixtures.
**Notes:** 真实 provider/Anthropic native smoke 不作为 Phase 2 golden test 依赖。

| Option          | Description                                                                               | Selected |
| --------------- | ----------------------------------------------------------------------------------------- | -------- |
| Order + markers | 断言 public SSE event order + internal fixture markers order + injected result position。 | ✓        |
| Final output    | 只断言最终文本/response 可消费。                                                          |          |
| Full snapshot   | 完整 snapshot 每个 event payload。                                                        |          |
| You decide      | 让 planner 定义 matcher，但必须避免脆弱无关字段。                                         |          |

**User's choice:** Order + markers.
**Notes:** 避免对无关字段做脆弱 snapshot。

| Option         | Description                                                  | Selected |
| -------------- | ------------------------------------------------------------ | -------- |
| Single request | Phase 2 只验证单 request 内一次 advisor orchestration。      | ✓        |
| Two-turn       | 加入两轮对话回归。                                           |          |
| No advisor     | 只验证 no-advisor stream。                                   |          |
| You decide     | 交给 planner，但不得把 Phase 3 ledger 作为 Phase 2 blocker。 |          |

**User's choice:** Single request.
**Notes:** multi-turn history/ledger 留给 Phase 3。

---

## Claude's Discretion

- Exact module boundaries, helper names, schema class names, and matcher implementation.
- Exact implementation details for Anthropic native advisor behavior after documentation verification.

## Deferred Ideas

None.
