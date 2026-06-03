---
status: complete
phase: 03-multi-turn-ledger-provider-adapters
source: [03-00-SUMMARY.md, 03-01-SUMMARY.md, 03-02-SUMMARY.md, 03-03-SUMMARY.md, 03-04-SUMMARY.md, 03-05-SUMMARY.md, 03-06-SUMMARY.md, 03-07-SUMMARY.md, 03-08-SUMMARY.md]
started: "2026-06-03T14:09:07+08:00"
updated: "2026-06-03T06:09:19Z"
---

## Current Test

[testing complete]

## Tests

### 1. 非流式消息调用成功返回标准响应
expected: 发送 POST /v1/messages（stream=false）后，返回 200，响应体是 message 类型，role 为 assistant，model 回显请求模型名，content 为单段文本，stop_reason 为 end_turn，并包含 usage 输入/输出 token。
result: pass

### 2. 非流式调用真实适配器并通过能力门控
expected: 当路由映射到真实 adapter（如 anthropic 路径）且 provider gate 已开启时，请求应返回成功文本回复，不是“provider unavailable”，并按真实适配器能力执行（至少非流式返回）。
result: pass

### 3. 非法 advisor 历史返回 invalid_transcript
expected: 在一条 /v1/messages 请求中提交非法的多轮 advisor 历史（例如重复 tool_use_id / 孤儿 tool_result），网关应拒绝处理并返回 invalid_transcript 错误，而不是执行任何模型调用。
result: issue
reported: "非预期错误类型：返回 invalid_request_error，而非 invalid_transcript；且 payload 在 schema 层被拒绝。"
severity: major

### 4. 流式工具调用恢复时无悬空 tool_use（含 malformed JSON 兜底）
expected: 流式响应中出现 advisor tool_use 后，网关应注入对应 tool_use_id 的 tool_result（若 JSON 解析失败则为错误结果），之后继续发送后续 content 与 message_stop，不会留下未闭合的 tool_use。
result: pass

## Summary

total: 4
passed: 3
issues: 1
pending: 0
skipped: 0
blocked: 0

## Gaps

- truth: "在一条 /v1/messages 请求中提交非法的多轮 advisor 历史（例如重复 tool_use_id / 孤儿 tool_result），网关应拒绝处理并返回 invalid_transcript 错误，而不是执行任何模型调用。"
  status: failed
  reason: "手工/接口构造后返回 invalid_request_error（Request did not match the expected schema.），且 tool_use/tool_result 历史在 schema 阶段即被拒绝，未进入 transcript 校验。"
  severity: major
  test: 3
  artifacts: []
  missing: ["保持当前 API schema 对非法多轮历史的错误映射为 invalid_transcript（如需通过 API 层面覆盖该类异常可扩展 MessageParam/文本 block 支持）。"]
