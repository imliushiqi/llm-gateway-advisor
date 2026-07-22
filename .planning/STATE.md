---
gsd_state_version: 1.0
milestone: v2.0
milestone_name: Production-Ready Multi-Agent Gateway
status: planning
last_updated: "2026-07-22T17:12:06.706Z"
last_activity: 2026-07-22
progress:
  total_phases: 0
  completed_phases: 0
  total_plans: 0
  completed_plans: 0
  percent: 0
---

# STATE

Last updated: 2026-07-23 after v1.0 milestone

## Current Stage

v1.0 milestone 已交付（shipped 2026-07-23）。所有 v1-scoped phases（P0–P4）verification passed，milestone audit passed（25/25 requirements satisfied，4/4 E2E flows，1 accepted override R25）。项目进入 post-v1 阶段，下一里程碑（Post-v1 Expansion / P5）尚未规划。

## v1.0 Delivered Snapshot

- **定位：** advisor-orchestrating local gateway，非 generic LLM proxy。
- **入口：** Anthropic Messages API-compatible `POST /v1/messages`（non-streaming + SSE streaming 双路径）。
- **首发 Agent：** Claude Code 优先。
- **streaming：** 支持 non-streaming 与 SSE streaming；streaming advisor orchestration 为核心验收路径（已交付，golden contract tests 覆盖）。
- **advisor 兼容：** 行为等价优先，不追求官方 schema 完整兼容。
- **provider integration：** 所有 provider 调用经由 adapter boundary；双 adapter（Anthropic 主 + feature-flagged LiteLLM-backed OpenAI-compatible 次），config + registry 双门 fail-closed。
- **transcript/state：** canonical transcript model + gateway-owned advisor state machine；gateway session ID 仅存 runtime context，不进 provider-facing transcript 或出站 header。
- **安全与治理：** auth/header allowlist、secret redaction（含 nested fragments + 敏感 URL query）、config-owned provider target authority、`validate-config` dry-run CLI。
- **可观测性：** structured logging（request / provider call / advisor orchestration / error 维度），redaction-aware。
- **测试与验收：** fixture-first golden contract tests + fake provider replay（全网络无关），168 passed；Phase 0 golden YAML 作为 golden source 钉死运行时 fixture；Claude Code smoke 经 `scripts/smoke_offline.py` 离线复现。

### Phase Verification Status

| Phase | Plans | Verification | Date       |
| ----- | ----- | ------------ | ---------- |
| P0    | 3     | passed       | 2026-05-30 |
| P1    | 5     | passed       | 2026-06-01 |
| P2    | 3     | passed       | 2026-06-02 |
| P3    | 9     | passed (re-verified)  | 2026-07-22 |
| P4    | 4     | passed (re-verified, 1 override) | 2026-07-23 |

## Deferred Items

以下事项在 v1.0 明确后置 / out-of-band，需在 post-v1 处理或 operator 侧确认：

| Item                                  | Scope        | Disposition                                                                                   |
| ------------------------------------- | ------------ | --------------------------------------------------------------------------------------------- |
| R19 hard budget enforcement / cutoff  | post-v1      | v1 仅 metadata-only aggregation（`enforcement_enabled=False`）；硬性 cutoff 后置到 post-v1 phase。 |
| R25 operator client-integration (3 项) | out-of-band  | (1) 真实 Claude Code CLI session；(2) live `ANTHROPIC_API_KEY` 端到端；(3) client-specific header/field 行为。non-blocking，需真实 client / live credential。 |
| debug-invalid-transcript              | resolved     | `.planning/debug/debug-invalid-transcript.md` 记录的 root cause（schema 过窄 + 缺 `invalid_transcript` 通路 + `validate_advisor_history` 未接入 runtime）已随 Phase 03 全部落地关闭（transcript 包 + `invalid_transcript` 错误码 + provider 调用前校验）。 |
| pytest-asyncio 缺失                    | tech debt    | 项目未装 pytest-asyncio，改用 `tests/conftest.py` test-local `pytest_pyfunc_call` hook 运行 `pytest.mark.asyncio` 测试。可工作，非标准插件形态。 |
| Starlette/httpx TestClient deprecation | tech debt    | 全量测试有 1 个外部库 deprecation warning（非项目缺陷），未来需迁移到 `httpx2` 或等价方案。 |

## Completed In This Milestone

v1.0 实施期主要产出（按 phase）：

- **Phase 0：** protocol-spike artifacts（contract/config/adapter/transcript 草案 + fixture manifest + risk register + Nyquist validation）。
- **Phase 1：** Python 包骨架、Pydantic settings、adapter boundary protocol、fake provider、error envelope、structured logging、`POST /v1/messages` non-streaming path。
- **Phase 2：** streaming fixture replay、`orchestrate_stream` 状态机、SSE branch、golden contract + advisor orchestration tests。
- **Phase 3：** canonical transcript + 校验、session ledger、usage 聚合、LangGraph state contract、真实双 adapter、registry/capability gate 请求路径接入、sync/async cap 兼容 + malformed JSON fix。
- **Phase 4：** provider boundary allowlist、diagnostics redaction、dry-run config validation CLI、Claude Code smoke guide + 离线 launcher。

初始化阶段（v1.0 planning）产出：`.planning/config.json`、`PROJECT.md`、`REQUIREMENTS.md`、`ROADMAP.md`、`research/SUMMARY.md`。

## Decision Log

### Quick Tasks Completed

| #          | Description                                          | Date       | Commit  | Directory                                                                                   |
| ---------- | ---------------------------------------------------- | ---------- | ------- | ------------------------------------------------------------------------------------------- |
| 260602-ir5 | 执行上述修复：关闭 Phase 02 T-02-06 SSE 资源耗尽威胁 | 2026-06-02 | 4fe38ea | [260602-ir5-sse-stream-resource-controls](./quick/260602-ir5-sse-stream-resource-controls/) |

### Milestone Decisions (2026-05-29 ~ 2026-07-23)

- 2026-05-29: 确认 v1 必须支持 streaming。
- 2026-05-29: 确认 v1 advisor tool 追求行为等价，不追求官方 schema 完整兼容。
- 2026-05-29: 确认技术栈暂不锁定，Python/FastAPI/LiteLLM 仅作为候选。（已于 v1 实施期通过 spike + runtime 验证锁定）
- 2026-05-29: 确认 v1 首发 Agent 范围以 Claude Code 为优先。
- 2026-07-22: Phase 03 re-verification passed（7/7），两个 P3 blocker（sync/async cap、malformed advisor JSON）修复关闭（`afe5a53`、`8e20b47`）。
- 2026-07-23: Phase 04 re-verification passed（7/7，1 accepted override），R25 经离线 smoke 等价路径关闭。
- 2026-07-23: v1.0 milestone audit passed（25/25 requirements，4/4 flows，R25 accepted override，R19 scope note）。
- 2026-07-23: v1.0 milestone archived（归档至 `.planning/milestones/`，REQUIREMENTS.md 移除并归档）。

## Current Position

Phase: Not started (defining requirements)
Plan: —
Status: Defining requirements
Last activity: 2026-07-22 — Milestone v2.0 started
