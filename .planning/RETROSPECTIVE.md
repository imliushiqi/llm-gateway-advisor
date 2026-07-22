# Project Retrospective

*A living document updated after each milestone. Lessons feed forward into future planning.*

## Milestone: v1.0 — Advisor-Orchestrating Local Gateway

**Shipped:** 2026-07-23
**Phases:** 5 (P0–P4) | **Plans:** 24 | **Commits:** 193

### What Was Built

- Anthropic Messages API-compatible `POST /v1/messages` gateway（non-streaming + SSE streaming 双路径），以 advisor orchestration 为核心。
- streaming advisor orchestration 全链路：advisor tool 注入 → `tool_use` 拦截 → executor stream hold → advisor 非流式子调用 → `tool_result` 回填 → executor stream resume，全程保持可消费的 SSE event order。
- canonical transcript model + multi-turn advisor-history 一致性校验（`validate_advisor_history`，provider 调用前执行，`invalid_transcript` 错误码）。
- 两个真实 provider adapter（Anthropic 主 + LiteLLM-backed OpenAI-compatible 次），受 config + registry 双门 fail-closed 保护。
- process-local session ledger（metadata-derived identity）、executor/advisor usage 聚合 + budget metadata 姿态。
- 安全治理：auth/header allowlist、中心化 secret redaction（含 nested fragments 与敏感 URL query）、config-owned provider target authority、`validate-config` dry-run CLI。
- fixture-first 测试闭环：Phase 0 golden YAML 作为 golden source 钉死运行时 JSON fixture，fake provider replay 驱动 168 passed 全网络无关测试；Claude Code smoke 经 `scripts/smoke_offline.py` 离线复现。

### What Worked

- **Golden-fixture 驱动：** Phase 0 的 YAML contract 直接作为运行时 fixture 的 golden source（`tests/test_phase0_fixture_baseline.py`，24 tests），事件序列/ordering/payload 一旦定义就钉死 runtime，协议漂移在 CI 即被捕获。这是关闭 R1/R3/R9/R22 integration blocker 的关键。
- **Fake provider 测试闭环：** `FakeProviderAdapter` 基于 checked-in JSON fixture replay（不 import 任何 provider/network SDK），让 streaming advisor orchestration、contract、ledger、usage 全部可在无网络、无 credential 下验证，显著降低了迭代与回归成本。
- **Adapter boundary 收敛：** 所有 provider 差异（payload / stream / usage / error）封在 adapter 文件内，ingress/orchestrator 只消费 normalized 类型——这让 Anthropic 与 OpenAI-compatible 两个 adapter 共享同一请求/流路径，hardening（allowlist / redaction / target authority）可在 boundary 一次性落地。
- **行为等价而非 schema 全兼容：** 不追求官方 advisor beta schema 逐字段复刻，v1 在可控工作量内交付了可工作的 advisor 编排闭环。
- **Worktree 并行 executor：** P3 多个 plan 在并行 worktree 推进（RED contracts、transcript、ledger、adapter、registry wiring），各自独立 commit，缩短了 phase 周期。

### What Was Inefficient

- **P0 fixture baseline 与测试 fixture 曾脱钩漂移：** Phase 0 golden YAML 与 P1/P2 运行时消费的 JSON fixture 一度各自演化，导致事件序列/ordering 不一致，直到审计才发现并补回 `test_phase0_fixture_baseline.py`（`207a62f`）。早该在 P1 起就把 P0 YAML 钉为 golden source。
- **sync/async capabilities 接口不一致返工：** registry gate 的 capability 检查原先只 `await` async 形态，而真实 adapter 的 `capabilities()` 是同步调用，导致请求路径失败，P3 re-verify 时作为 blocker 修复（`afe5a53`，`inspect.isawaitable` 兼容）。callable 契约的 sync/async 形态应在定义 adapter protocol 时就统一。
- **malformed advisor JSON 行为返工：** 原先 malformed advisor 输入 skip `tool_result`（已 emit 的 `tool_use` 无配对结果），P3 收敛为 emit 绑定 `tool_use_id` 的 terminal error `tool_result`（`8e20b47`），并需同步更新早先编码旧行为的测试。该行为（每个 tool_use 必须有配对 tool_result）应在 P2 state machine 设计时就明确。
- **pytest-asyncio 缺失的重复解决：** 多个 worktree（04-01/04-03/04-04）各自重新发现"无 pytest-asyncio 导致 `pytest.mark.asyncio` 测试失败"，各自加 test-local `pytest_pyfunc_call` hook。这是应该一次性固化到项目配置的基础设施债务。
- **AdapterError 非 exception：** `AdapterError` 初版是 dataclass，`except AdapterError` 触发 `TypeError`，P1 才改为 exception class（`c3061d1`）。属于 contract 定义阶段的疏漏。
- **Worktree reset 导致文件丢失：** P3 一个 worktree 被 reset 到 base 后丢失已 commit 的 transcript 文件，需 cherry-pick 恢复（03-02）。worktree 续跑时应更谨慎地核对 commit 与文件系统一致性。

### Patterns Established

- **Fixture-first / golden source：** planning artifact（YAML contract）与 runtime fixture（JSON）一一对齐，前者作为后者的 golden source，用 baseline test 钉死。
- **Fail-closed 双门：** provider 暴露需要同时满足 config enable + registry allowlist，缺席即 `enabled=false`。
- **Metadata-derived session identity：** session 身份只从 request body metadata / user 字段派生，绝不接受 session header 路由。
- **Capability gate before provider call：** 在 `complete()`/`stream()` 前查询 `capabilities()` 并强制 `supports_usage_metadata` / `supports_error_normalization`，兼容 sync/awaitable。
- **Config-owned target authority：** provider/model 目标由 `Settings.resolve_route` 静态解析，请求体 override 字段在 adapter 调用前即被拒。
- **Redaction at logging boundary：** `redact_value` / `log_event` 作为唯一 diagnostics redaction 边界，client error 只暴露 gateway-owned taxonomy + safe provider 诊断。
- **Frozen slotted dataclasses：** transcript / orchestration contract 用 frozen slotted dataclass，保持 runtime model 最小且不可变。

### Key Lessons

1. **把 planning artifact 和 runtime fixture 用 baseline test 钉死绑定**，否则它们会各自漂移并在审计期才暴露——这是本里程碑最大的效率损失来源。
2. **callable 契约（capability / error）在定义 boundary 时就统一 sync/async 形态与异常继承**，避免下游返工（`inspect.isawaitable`、`AdapterError` 改 exception 都是事后补丁）。
3. **测试基础设施（asyncio 运行、TestClient 选型）尽早固化到项目级配置**，不要让每个并行 worktree 重复造本地 hook。
4. **"每个 emitted tool_use 必须有配对 tool_result"这类不变量在设计 state machine 时就写进契约**，而不是在 P3 re-verify 时才发现并返工。
5. **行为等价 + 离线 smoke 等价路径**让验收不依赖 live credential（R25 accepted override 即此思路），显著降低 milestone gate 的外部依赖。
6. **审计（而非单一 phase verify）是跨 phase integration seam 的最终防线**：P0→P1/P2 的 fixture/transcript/capability 三个 BLOCKER 都是在里程碑审计而非单个 phase 内被捕获的——保留跨 phase 的独立审计环节是值得的。

### Cost Observations

- v1.0 跨度：首个 commit 2026-05-15（gsd init）→ ship 2026-07-23，约 69 天；实际 v1 实施（P0–P4）集中在 2026-05-29 ~ 2026-07-23。
- 规模：5 phases / 24 plans / 193 commits / Python ~6990 LOC（src ~3171 / tests ~3698 / scripts ~121）/ 56 个 .py 文件。
- 测试：168 passed（全网络无关，fake provider + golden fixtures 驱动）。
- 注：本里程碑未记录 per-model token 成本与 session 计数，后续里程碑可补充 Cost Observations 的量化维度。

---

## Cross-Milestone Trends

### Process Evolution

| Milestone | Phases | Plans | Key Change |
|-----------|--------|-------|------------|
| v1.0 | 5 (P0–P4) | 24 | 建立 fixture-first / golden-source 测试闭环与 adapter boundary 模式；引入跨 phase 独立审计作为 integration seam 防线 |

### Cumulative Quality

| Milestone | Tests | Coverage | Zero-Dep Additions |
|-----------|-------|----------|-------------------|
| v1.0 | 168 | 全网络无关（fake provider + golden fixtures） | 运行期新增 langgraph / langchain / langchain-core / anthropic / litellm（均经人工 package-legitimacy 审核） |

### Top Lessons (Verified Across Milestones)

1. Planning artifact 与 runtime fixture 必须用 baseline test 钉死绑定（v1.0 验证：未绑定导致漂移与审计期 BLOCKER）。
2. Boundary 契约在定义时就统一 callable 形态与异常继承（v1.0 验证：sync/async cap 与 AdapterError 均为事后补丁）。
