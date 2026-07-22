# Phase 4: Hardening + Claude Code Acceptance - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-03T00:00:00Z
**Phase:** 4-Hardening + Claude Code Acceptance
**Areas discussed:** Allowlist 边界, Redaction 粒度, Provider 控制面, Claude Code 验收路径

---

## Allowlist 边界

| Option          | Description                                                                                                                                                                            | Selected |
| --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| 最小透传 (推荐) | 默认只允许极少数明确列入 allowlist 的请求头进入上游；其余一律在 gateway 截断。每条 route 如有特殊需要，再显式补充少量额外头。安全边界最清晰，也最符合当前“config owns routing”的方向。 | ✓        |
| 按 route 分层   | 保留全局 allowlist，同时允许不同 route 定义各自可透传的 headers 集合。灵活性更高，但配置和测试面会变大。                                                                               |          |
| 兼容优先        | 先放宽一批常见 Claude/Anthropic 相关 headers，尽量减少接入摩擦，再靠 redaction 和日志审计兜底。接入更顺，但安全边界最弱。                                                              |          |

**User's choice:** 最小透传 (推荐)
**Notes:** 用户希望 Phase 4 把 gateway 作为严格边界来实现，而不是做成默认宽松透传的兼容层。

---

## Redaction 粒度

| Option          | Description                                                                                                                                                                            | Selected |
| --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| 广泛脱敏 (推荐) | 日志、错误、观测事件里统一脱敏所有 credentials / tokens / API keys / Authorization 值，以及 URL 中可能携带的敏感查询参数；默认保留非敏感结构信息，方便排查问题。安全与可诊断性较平衡。 | ✓        |
| 基础脱敏        | 只脱敏最明显的 secrets 字段，例如 `api_key`、`Authorization`、`token`。实现最简单，但漏掉 query 参数、provider-specific 字段或嵌套错误上下文的风险更高。                               |          |
| 极严格脱敏      | 尽量严格：凡是可能含凭证或上游内部细节的值都整体遮蔽，日志只保留少量枚举/状态。最安全，但调试信息会明显变少。                                                                          |          |

**User's choice:** 广泛脱敏 (推荐)
**Notes:** 用户接受更广的脱敏覆盖面，但仍希望保留足够的非敏感结构信息来支持排障。

---

## Provider 控制面

| Option            | Description                                                                                                                                         | Selected |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| 全配置锁定 (推荐) | provider base URL、provider type、可用 model 组合都必须来自静态配置；客户端只能传 opaque alias，不能临时覆盖目标。最符合当前阶段的 hardening 目标。 | ✓        |
| 受限覆盖          | 默认走静态配置，但允许少量受限覆盖，例如为某些 route 放行少数 model 参数。灵活性更高，但需要额外定义覆盖规则与错误语义。                            |          |
| URL 锁定优先      | 只锁 base URL，model 仍允许较自由地透传给上游。接入阻力低，但会削弱 gateway 对 provider target 的控制。                                             |          |

**User's choice:** 全配置锁定 (推荐)
**Notes:** 用户确认 Phase 4 要把“routing authority belongs to gateway config”落实为真正的运行时约束，而不是只停留在原则层面。

---

## Claude Code 验收路径

| Option              | Description                                                                                                                                                                                               | Selected |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| 最小完整验收 (推荐) | 文档明确一条最窄真实操作路径：配置 gateway、启动服务、用 Claude Code 指向它、跑 1 条 non-stream smoke、1 条 streaming/advisor smoke、再验证 1 条预期的安全失败路径。覆盖完整，且仍保持 Phase 4 范围可控。 | ✓        |
| 窄 happy path       | 只要求 happy path：一条能工作的 Claude Code 基本请求即可。实现最省，但对 Phase 4 的发布前信心有限。                                                                                                       |          |
| 文档 + 半自动化     | 除了文档与手工 smoke，再加一个更正式的半自动验收脚本或命令。更稳，但会让 Phase 4 更偏向 tooling 工作。                                                                                                    |          |

**User's choice:** 最小完整验收 (推荐)
**Notes:** 用户把 R25 的完成定义锁定为一条可操作、可复现、但仍保持窄范围的 Claude Code setup + smoke 路径。

---

## Claude's Discretion

- dry-run config validation 的具体入口形式（CLI、module、command 名称）
- 归一化 error taxonomy 的具体 code 命名
- 测试与文档的精确组织方式

## Deferred Ideas

- 更宽松的 request-time provider/model 覆盖能力 — 不属于 Phase 4 hardening 范围
- 比“最小完整验收”更重的半自动化 acceptance tooling — 可后续再考虑
- 更完整的 budget policy engine / enforcement DSL — 超出本次讨论边界
