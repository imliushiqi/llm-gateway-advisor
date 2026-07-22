# ROADMAP

Last updated: 2026-07-23

## Planning Approach

本 roadmap 采用 coarse-grained phases，但每个 phase 都要求有明确的产出物与 requirement traceability。排序原则如下：

1. 先验证协议与 streaming 风险，再收敛实现。
2. 先完成 Claude Code + Anthropic Messages 的窄路径闭环，再扩 provider 广度。
3. 先保证可测性与可观测性，再讨论大范围兼容。

## Milestones

- ✅ **v1.0 — Advisor-Orchestrating Local Gateway** — Phases P0–P4，shipped 2026-07-23，24 plans。完整归档见 `.planning/milestones/v1.0-ROADMAP.md`。
- 📋 **Post-v1 Expansion (P5)** — 未规划，对应 v2 candidates。

## Phases

### v1.0 (shipped 2026-07-23)

<details>
<summary>v1.0 phase 明细（P0–P4，5 phases / 24 plans，全部 verification passed）</summary>

- ✅ **Phase 0 — Planning / Protocol Spike** — 3 plans — verified 2026-05-30
  - Goals：收敛 Anthropic Messages-compatible contract 边界、SSE streaming 事件模型与 advisor orchestration 约束，定义 adapter interface / transcript model / acceptance fixtures，重新验证候选技术栈。
- ✅ **Phase 1 — Anthropic Messages Gateway Skeleton** — 5 plans — verified 2026-06-01
  - Goals：实现 `POST /v1/messages` 基础入口与 non-streaming response shape，建立 provider config / auth / logging 基础与 fake provider 测试闭环。
- ✅ **Phase 2 — Streaming + Advisor Orchestration MVP** — 3 plans — verified 2026-06-02
  - Goals：实现 SSE pass-through 与 advisor orchestration 全链路（tool 注入、拦截、pause/hold、非流式子调用、result/history 注入、stream 恢复），golden event tests 验证。
- ✅ **Phase 3 — Multi-turn Ledger + Provider Adapters** — 9 plans — verified 2026-07-22（re-verified）
  - Goals：引入 canonical transcript 与 multi-turn correctness，明确 session ledger 策略，增加 usage/budget 基础，补齐 Anthropic adapter 与 feature flag 后的 OpenAI-compatible / LiteLLM-backed adapter。
- ✅ **Phase 4 — Hardening + Claude Code Acceptance** — 4 plans — verified 2026-07-23（re-verified，1 accepted override）
  - Goals：增强 auth/header allowlist、secret redaction、provider URL/model controls，完善错误 taxonomy、dry-run config validation、可观测性，完成 Claude Code smoke acceptance 文档与验证路径。

</details>

各 phase 的 goals / deliverables / exit criteria / requirement traceability、plan 清单与关键决策的完整细节已归档到 `.planning/milestones/v1.0-ROADMAP.md`。

## Progress

| Milestone        | Phases | Plans   | Status                          |
| ---------------- | ------ | ------- | ------------------------------- |
| v1.0             | P0–P4  | 24 / 24 | ✅ shipped 2026-07-23           |
| Post-v1 (P5)     | —      | 0       | 📋 未规划（v2 candidates）      |

## Future Direction: Phase 5 — Post-v1 Expansion

P5 不属 v1 承诺，不计入 v1 评分，仅作为未来方向记录。

### Goals

- 扩展更多 Agent 与 provider。
- 评估 OpenAI ingress。
- 提升 advisor schema 兼容度。
- 探索持久化存储与分发形态。

### Requirement Traceability

对应 v2 candidates，不计入 v1 承诺。

## Non-commitments

本 roadmap 不承诺：

- 所有 provider 在 v1 都能工作。
- OpenAI ingress 会在 v1 一并完成。
- 官方 advisor beta schema 在 v1 全量兼容。
- 在未完成文档重新验证前锁定 FastAPI/LiteLLM 为最终实现栈。

（v1 阶段的文档验证缺口已在 P1–P4 通过 fixture-backed 测试与真实 adapter 落地关闭。）
