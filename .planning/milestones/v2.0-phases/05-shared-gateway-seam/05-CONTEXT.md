# Phase 5: Shared Gateway Seam - Context

**Gathered:** 2026-07-23
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure phase — smart discuss skipped)

<domain>
## Phase Boundary

将 Anthropic wire protocol 从共享业务工作流中解耦：引入 protocol-neutral 的 `GatewayRequest` / `GatewayResponse` / `GatewayStreamEvent` 契约，`ingress/messages.py` 收敛为第一个 wire translator / renderer，业务流程（transcript / orchestration / usage / ledger）不再感知 ingress 协议细节。对外行为完全不变；v1.0 的 168-test golden baseline 原样通过并冻结为后续每个 phase 的不可变 exit gate。

Requirements: SEAM-01, SEAM-02.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion — pure infrastructure phase（协议中立 seam 重构，无新用户可见行为）。遵循 ROADMAP Phase 5 success criteria、`.planning/research/ARCHITECTURE.md` 的 seam 抽取建议（`services/gateway.py` extract，wire → canonical → shared workflow → wire）与既有代码约定。

关键约束（来自 research，非可选）：
- 内部工作流不得暴露 Anthropic wire event 命名或 response shape。
- 重构为行为等价重构：任何 golden fixture 不得修改。
- seam 契约需为 Phase 9（OpenAI ingress）预留第二个 translator/renderer 的接入位，但本 phase 不实现 OpenAI 协议。

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/llm_gateway_advisor/ingress/messages.py` — 现有 Anthropic ingress，将收敛为 translator/renderer。
- `src/llm_gateway_advisor/services/messages.py`、`services/streaming.py` — 现有业务流程，Anthropic-shaped 对象耦合点（research 已确认）。
- `src/llm_gateway_advisor/transcript/`、`orchestration/`、`usage/`、`ledger/` — seam 之下保持不变的核心域。

### Established Patterns
- fixture-first golden contract tests + fake provider replay（168 tests，全网络无关）。
- frozen slotted models、Pydantic 契约、structlog 结构化日志。

### Integration Points
- `app.py` 路由注册；`services/` 与 `ingress/` 之间的调用边界是本 phase 的手术位置。

</code_context>

<specifics>
## Specific Ideas

No specific requirements — infrastructure phase. Refer to ROADMAP Phase 5 success criteria and `.planning/research/ARCHITECTURE.md`.

</specifics>

<deferred>
## Deferred Ideas

None — infrastructure phase.

</deferred>
