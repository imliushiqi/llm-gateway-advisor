# ROADMAP

Last updated: 2026-07-23

## Milestones

- ✅ **v1.0 — Advisor-Orchestrating Local Gateway** — Phases P0–P4，shipped 2026-07-23，24 plans。完整归档见 `.planning/milestones/v1.0-ROADMAP.md`。
- 📋 **v2.0 — Production-Ready Multi-Agent Gateway** — Phases P5–P11，executing。

## Planning Approach

v2.0 从已交付的 Anthropic + Claude Code 窄路径扩展为可日常运行的多 Agent gateway。分期由本里程碑需求和不可逆依赖驱动：先抽离 protocol-neutral gateway seam，再建立可恢复的 SQLite ledger 与预算原子记账；随后验证 provider preset/tool-call 归一化，才交付 OpenAI Chat Completions advisor 路径。两种 tool surface 完整后再引入 advisor schema mode，最后以可安装 CLI 和离线 Agent 验收闭环。

所有 v2.0 phase 的共同 exit criterion：v1.0 的 `uv run pytest -q` 168-test golden baseline 必须原样通过。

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

各 v1.0 phase 的 goals / deliverables / exit criteria / requirement traceability、plan 清单与关键决策的完整细节已归档到 `.planning/milestones/v1.0-ROADMAP.md`。

### v2.0 (planned)

**Milestone Goal:** 用户可通过 Anthropic 或 OpenAI 协议让 Coding Agent 使用同一 advisor orchestration，在重启后保留 redacted ledger，执行可配置的硬性 session 预算，并以离线可验证的 pip/uvx CLI 安装和使用 gateway。

- [x] **Phase 5: Shared Gateway Seam** - 将 Anthropic wire protocol 从共享业务工作流中解耦，并冻结 v1 回归基线。
- [x] **Phase 6: Durable Session Ledger** - 通过 async store port 和默认 SQLite backend 提供可恢复、redacted 的 session ledger。
- [x] **Phase 7: Hard Budget Enforcement** - 在共享工作流中为 executor 与 advisor 调用执行可审计的 session 硬预算。
- [x] **Phase 8: Provider Presets & Tool Normalization** - 以 verified preset 和 canonical OpenAI tool events 安全扩展 provider 矩阵。
- [x] **Phase 9: OpenAI Chat Completions Ingress** - 让 OpenAI-protocol Agent 经独立 wire translator 使用同一 advisor workflow。
- [x] **Phase 10: Advisor Schema Modes** - 在不分叉 orchestration 的前提下提供 behavioral 与 high_fidelity schema mode。 (completed 2026-07-23)
- [x] **Phase 11: Installable CLI & Agent Acceptance** - 交付可安装的离线 CLI，并完成 OpenCode 与 Claude Code 的验收闭环。 (completed 2026-07-23)

## Phase Details

### Phase 5: Shared Gateway Seam

**Goal**: 用户通过既有 Anthropic Messages 入口获得不变的行为，而 gateway 内部以 protocol-neutral 契约运行共享 transcript、orchestration、usage 与 ledger 工作流。
**Depends on**: Phase 4 (v1.0 shipped)
**Requirements**: SEAM-01, SEAM-02
**Success Criteria** (what must be TRUE):

  1. Anthropic `POST /v1/messages` 的 non-streaming、streaming 与 advisor orchestration 用户行为保持兼容，且 ingress 仅承担 wire-to-gateway translator / renderer 职责。
  2. Gateway 的请求、响应和流事件可由 protocol-neutral `GatewayRequest`、`GatewayResponse`、`GatewayStreamEvent` 表达，业务工作流不暴露 Anthropic wire event 或 response shape。
  3. v1.0 的 168-test golden baseline 原样通过，作为后续每个 phase 的不可变 exit gate。

**Plans**: TBD

### Phase 6: Durable Session Ledger

**Goal**: Operator 可使用默认 SQLite ledger 安全检视 session，并在 gateway 重启后恢复同一 session 的 usage 与预算累计。
**Depends on**: Phase 5
**Requirements**: PERS-01, PERS-02, PERS-03, PERS-04
**Success Criteria** (what must be TRUE):

  1. Operator 可选择保持 v1 语义的内存 backend，或使用默认 SQLite backend 保存 session ledger，所有调用经 async `SessionStore` 契约完成。
  2. Gateway 重启或重新打开 SQLite 后，同一 session identity 的 session 记录、usage 和预算累计可以恢复，并有 fixture 验证该行为。
  3. 落盘记录仅包含 redaction 后的 canonical 数据，绝不包含 raw headers 或 secrets，并具有可识别的 schema version 与迁移路径。
  4. Operator 可通过 CLI 列出本地 sessions 并查看单个 session 的 usage 汇总，显示内容保持 redacted。
  5. v1.0 的 168-test golden baseline 原样通过。

**Plans**: 4 plans

Plans:

- [x] 06-01-PLAN.md — Define the async SessionStore port and v1-compatible memory backend.
- [x] 06-02-PLAN.md — Implement approved SQLite durability, migration, recovery, and raw-row redaction tests.
- [x] 06-03-PLAN.md — Wire config-owned SQLite and lifespan-owned async ledger into ingress and gateway finalizers.
- [x] 06-04-PLAN.md — Add redacted local ledger session and usage inspection commands to the existing CLI.

**UI hint**: yes

### Phase 7: Hard Budget Enforcement

**Goal**: Operator 可为 session 启用硬性预算，gateway 在请求开始前可靠拒绝超额调用，并以协议合法方式结束已开始且确认耗尽预算的流。
**Depends on**: Phase 6
**Requirements**: BUDG-01, BUDG-02, BUDG-03, BUDG-04
**Success Criteria** (what must be TRUE):

  1. Operator 可配置并用 `validate-config` 验证 session 级预算；enforcement 默认关闭时保留 v1 行为。
  2. 预算在 stream 开始前耗尽时，Anthropic 与 OpenAI ingress 分别返回协议正确的 HTTP 429 错误，并都包含稳定的 `budget_exceeded` machine code。
  3. executor、advisor 子调用和 retry 共享一次 session 预算；reservation 与幂等 settlement 不会双计或漏计，即使 provider usage 延迟或缺失。
  4. 流中确认预算耗尽后，gateway 停止调度新的 provider 调用，以该协议合法的 terminal error frame 结束并结构化记录事件，不伪装为成功 completion。
  5. v1.0 的 168-test golden baseline 原样通过。

**Plans**: 3 plans

Plans:

- [x] 07-01-PLAN.md — Define default-off budget configuration and shared policy contracts.
- [x] 07-02-PLAN.md — Add atomic durable reservation and idempotent settlement to SessionStore.
- [x] 07-03-PLAN.md — Enforce shared gateway dispatch budgets and Anthropic terminal errors.

### Phase 8: Provider Presets & Tool Normalization

**Goal**: Operator 可用版本化、能力受限的 preset 连接 OpenAI-compatible providers，并让其 tool-call 流可靠参与 advisor interception。
**Depends on**: Phase 5
**Requirements**: PROV-01, PROV-02, PROV-03
**Success Criteria** (what must be TRUE):

  1. `OpenAICompatibleAdapter` 实际使用已验证的 `base_url`、`api_key_env` 等配置，并将文本、usage 与 OpenAI tool-call 流事件归一化为 canonical events，足以触发 advisor interception。
  2. Operator 可选择版本化 DeepSeek、OpenRouter 或 GLM preset；每个 preset 明确提供 endpoint、认证环境变量、model 映射和 capability 声明。
  3. 每个 preset 的 streaming、tool-call 与 usage 形态由 fake-provider fixture capability matrix 验证；不支持所需能力时 registry fail-closed，而不是静默降级。
  4. v1.0 的 168-test golden baseline 原样通过。

**Plans**: 3 plans

Plans:

- [x] 08-01-PLAN.md — Normalize config-owned OpenAI-compatible adapter calls and tool-call streams.
- [x] 08-02-PLAN.md — Define and validate static versioned DeepSeek, OpenRouter, and GLM presets.
- [x] 08-03-PLAN.md — Replay provider capability matrices and enforce fail-closed dispatch gates.

### Phase 9: OpenAI Chat Completions Ingress

**Goal**: OpenAI-protocol Agent 可经 `POST /v1/chat/completions` 使用与 Anthropic ingress 相同的 canonical transcript 和 advisor orchestration，而不引入第二套业务流程。
**Depends on**: Phase 7, Phase 8
**Requirements**: OAI-01, OAI-02, OAI-03, OAI-04, OAI-05
**Success Criteria** (what must be TRUE):

  1. OpenAI-protocol Agent 可发送 non-streaming Chat Completions 请求，并收到协议正确的 `choices`、`finish_reason` 和 `usage` 响应。
  2. 使用 `stream=true` 时，Agent 可收到语义正确、顺序正确的 SSE delta chunks、terminal chunk 与 `[DONE]`；启用 `stream_options.include_usage` 时会收到 empty-choices 的 usage final chunk。
  3. OpenAI `tool_calls`（包括分片 arguments 与单 chunk 多调用）和 `role: tool` 回填可无损映射到 canonical transcript 并可逆渲染回 OpenAI wire format。
  4. OpenAI ingress 可完整执行 advisor tool 注入、拦截、hold、非流式子调用、result 回填与 stream 恢复，并与 Anthropic ingress 共用一套 orchestration 核心。
  5. OpenAI 请求错误和流式终止错误都以 OpenAI protocol error shape 返回，不泄漏 Anthropic 或内部 event 命名；v1.0 的 168-test golden baseline 原样通过。

**Plans**: 4 plans

Plans:

- [x] 09-01-PLAN.md — Define neutral client-tool policy and reversible OpenAI tool-history conversion.
- [x] 09-02-PLAN.md — Add strict OpenAI non-stream endpoint, completion rendering, and JSON error envelopes.
- [x] 09-03-PLAN.md — Render OpenAI SSE text/tool/usage streams and shared advisor hold-resume flow.
- [x] 09-04-PLAN.md — Render fixture-locked OpenAI mid-stream budget terminal errors.

**UI hint**: yes

### Phase 10: Advisor Schema Modes

**Goal**: Operator 可按配置选择 advisor tool 的 behavioral 或 high_fidelity 兼容方式，同时两个 ingress 保持同一条 orchestration workflow。
**Depends on**: Phase 9
**Requirements**: SCHM-01, SCHM-02
**Success Criteria** (what must be TRUE):

  1. Operator 可选择默认 `behavioral` 或 opt-in `high_fidelity` mode，且一个 `AdvisorSchemaPolicy` 是两种 mode 的唯一 schema / compatibility 决策点。
  2. `high_fidelity` mode 注入 gateway-owned、与 Anthropic 文档化 generic custom-tool contract 对齐的严格子集，并使拦截与回填行为与该 schema 对齐，而不分叉 orchestration 流程。
  3. 两种 mode 在 Anthropic 和 OpenAI ingress 上均有版本化 fixture 验证，既有 v1 golden fixtures 与 168-test baseline 保持不变且通过。

**Plans**: 3 plans

Plans:

- [x] 10-01-PLAN.md — Define immutable advisor schema policy and fail-closed operator configuration.
- [x] 10-02-PLAN.md — Wire policy through the shared gateway without forking orchestration.
- [x] 10-03-PLAN.md — Add dual-ingress versioned schema fixtures and contract coverage.

### Phase 11: Installable CLI & Agent Acceptance

**Goal**: 用户可在仓库外安装并运行 gateway CLI，且 OpenCode 与既有 Claude Code 都可通过离线、fixture-first 路径验证真实使用场景。
**Depends on**: Phase 10
**Requirements**: PKG-01, PKG-02, PKG-03, AGENT-01, AGENT-02
**Success Criteria** (what must be TRUE):

  1. 用户可通过 pip 或 uvx 安装 package，并在仓库目录之外运行 console entrypoint；运行所需模板与 fixtures 从安装包资源中加载。
  2. CLI 提供确定配置发现顺序的 `init`、`serve`、`validate-config` 和离线 `smoke` 子命令，且 `init` 不会覆盖已有配置文件。
  3. 自动化测试可在无网络的干净临时目录安装 wheel 并执行 CLI smoke。
  4. OpenCode 可经 OpenAI-compatible 配置连接 gateway，且 stream、non-stream、tool、error、usage 的离线 fixture-first smoke 验收路径均通过。
  5. Claude Code 的 v1 离线 smoke 验收在双 ingress 并存后仍然通过，且 v1.0 的 168-test golden baseline 原样通过。

**Plans**: 3 plans

Plans:

- [x] 11-01-PLAN.md — Package contract and deterministic CLI foundation.
- [x] 11-02-PLAN.md — Package-owned offline Claude smoke and clean local-wheel gate.
- [x] 11-03-PLAN.md — OpenCode custom-provider acceptance and dual-agent regression evidence.

**UI hint**: yes

## Research Flags

以下 phase 在 `/gsd:plan-phase` 时必须使用 `--research-phase`：

- **Phase 7 — Hard Budget Enforcement：** 钉死每个 ingress 的 pre-stream 429 与 mid-stream terminal error frame 顺序及 client contract。
- **Phase 8 — Provider Presets & Tool Normalization：** 复核 DeepSeek、OpenRouter、GLM 当前 tool-stream、reasoning 与 usage capability 漂移，并固化 matrix。
- **Phase 9 — OpenAI Chat Completions Ingress：** 通过 contract spike / golden fixtures 钉死 `finish_reason`、tool-call fragments、terminal ordering 及 `stream_options.include_usage` 的 empty-choices 行为。

## Progress

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| P0–P4 | v1.0 | 24/24 | Complete | 2026-07-23 |
| P5. Shared Gateway Seam | v2.0 | 3/3 | Complete | 2026-07-22 |
| P6. Durable Session Ledger | v2.0 | 4/4 | Complete | 2026-07-23 |
| P7. Hard Budget Enforcement | v2.0 | 3/3 | Complete | 2026-07-23 |
| P8. Provider Presets & Tool Normalization | v2.0 | 3/3 | Complete | 2026-07-22 |
| P9. OpenAI Chat Completions Ingress | v2.0 | 4/4 | Complete | 2026-07-23 |
| P10. Advisor Schema Modes | v2.0 | 3/3 | Complete | 2026-07-23 |
| P11. Installable CLI & Agent Acceptance | v2.0 | 3/3 | Complete | 2026-07-23 |

## Requirement Coverage

All 25 v2.0 requirements are assigned exactly once. See `.planning/REQUIREMENTS.md` for the authoritative traceability table.

## Non-commitments

v2.0 不承诺 Codex support：其公开 custom-provider 配置依赖 Responses API `wire_api`，Chat Completions ingress 仅构成 OpenCode acceptance。OpenAI Responses API、multi-worker shared SQLite、lossless field passthrough、精确 mid-stream token cutoff 与未 redacted 的持久化仍不在本里程碑范围内。
