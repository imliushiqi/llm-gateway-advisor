# Phase 1: Anthropic Messages Gateway Skeleton - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-01T12:59:07+08:00
**Phase:** 1-Anthropic Messages Gateway Skeleton
**Areas discussed:** Compatibility Boundary, Provider Config and Routing, Gateway Auth, Fake Provider and Tests

---

## Compatibility Boundary

| Option     | Description                                                                             | Selected |
| ---------- | --------------------------------------------------------------------------------------- | -------- |
| 最小兼容集 | 先只承诺 Claude Code 当前闭环真正需要的字段与响应形状；其余字段明确返回一致错误或忽略。 | ✓        |
| 宽松接收   | 入口尽量接受更多 Anthropic Messages 常见字段，但内部仍只实现 non-streaming 骨架。       |          |
| 严格白名单 | 只接受一小组字段，未知字段直接拒绝。                                                    |          |

**User's choice:** 最小兼容集。
**Notes:** P1 应聚焦 Claude Code 优先的最小可工作 Anthropic-compatible ingress，不做泛 Anthropic Messages 全兼容。

---

## Provider Config and Routing

| Option / Idea        | Description                                                                                        | Selected |
| -------------------- | -------------------------------------------------------------------------------------------------- | -------- |
| 多个命名 provider    | Gateway config 一开始支持多组 provider/model 映射；executor 和 advisor 可以走不同 provider/model。 | ✓        |
| 客户端复合 model ID  | 形如 `exec@glm-5.1#advisor@gpt-5.5` 的客户端可见复合 ID。                                          |          |
| Opaque gateway alias | 客户端 `model` 是 gateway alias；executor/advisor 拆解完全在 config 内完成。                       | ✓        |

**User's choice:** 路由由 gateway config 决定；coding agent 只允许传入 model id。gateway config 支持多组映射，可以把一个客户端 model alias 映射到 executor provider/model 与 advisor provider/model。
**Notes:** 用户提出示例 `exec@glm-5.1#advisor@gpt-5.5`，并要求先调研 `@`、`#` 等符号是否安全。研究结论：`#` 不适合客户端可见 model id；`@` 可能与合法 provider model id 冲突。最终决策为使用 opaque gateway alias，如 `glm51-with-gpt55-advisor`。

---

## Gateway Auth

| Option                    | Description                                                                                   | Selected |
| ------------------------- | --------------------------------------------------------------------------------------------- | -------- |
| 本地开发默认可选 token    | 默认便于 Claude Code 本地接入；如果配置了 gateway token，就要求 `Authorization: Bearer ...`。 | ✓        |
| 从第一天强制 bearer token | 更安全，但本地 smoke path 会多一步配置。                                                      |          |
| 只做接口占位              | 最快，但安全债更明显。                                                                        |          |

**User's choice:** 本地开发默认可选 token。
**Notes:** P1 需要建立 auth hook 和一致错误行为，但不把完整 header allowlist/hardening 提前塞进本阶段。

---

## Fake Provider and Tests

| Option         | Description                                                                                    | Selected |
| -------------- | ---------------------------------------------------------------------------------------------- | -------- |
| Fixture replay | 用 JSON fixtures 固定请求/响应与错误场景，测试最稳定，也能延续 Phase 0 contract fixture 思路。 | ✓        |
| 场景 stub      | fake provider 提供少量可编排场景，比如按请求内容返回不同 stop_reason / error。                 |          |
| Fixture + stub | fixture replay 作为主路径，再保留一个极小场景 stub 接口给后续扩展。                            |          |

**User's choice:** Fixture replay。
**Notes:** P1 non-streaming 骨架验收应优先稳定可重放；丰富场景 stub 可留给 Phase 2 streaming/advisor tests。

---

## Claude's Discretion

- Planner may choose exact validation libraries, file layout, and error-code names if they preserve the locked decisions.

## Deferred Ideas

- Future externally expressible multi-route model IDs should use a structured contract or separate request field/header instead of ad hoc delimiters in `model`.
- Rich programmable fake-provider scenario stubs may be useful in Phase 2.
