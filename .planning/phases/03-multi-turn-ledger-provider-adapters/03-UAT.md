---
status: complete
phase: 03-multi-turn-ledger-provider-adapters
source:
  [
    03-00-SUMMARY.md,
    03-01-SUMMARY.md,
    03-02-SUMMARY.md,
    03-03-SUMMARY.md,
    03-04-SUMMARY.md,
    03-05-SUMMARY.md,
    03-06-SUMMARY.md,
    03-07-SUMMARY.md,
    03-08-SUMMARY.md,
  ]
started: "2026-06-03T14:09:07+08:00"
updated: "2026-06-03T06:50:06Z"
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
result: pass
verified_by: |

- uv run pytest tests/test_auth_and_errors.py -q
- uv run pytest tests/test_transcript_validation.py -q
- uv run pytest tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_advisor_orchestration.py tests/test_transcript_validation.py tests/test_auth_and_errors.py -q
- 最小 API 复现实验：orphan tool_result -> 400 invalid_transcript，adapter_call_count = 0

### 4. 流式工具调用恢复时无悬空 tool_use（含 malformed JSON 兜底）

expected: 流式响应中出现 advisor tool_use 后，网关应注入对应 tool_use_id 的 tool_result（若 JSON 解析失败则为错误结果），之后继续发送后续 content 与 message_stop，不会留下未闭合的 tool_use。
result: pass

## Summary

total: 4
passed: 4
issues: 0
pending: 0
skipped: 0
blocked: 0

## Gaps

[resolved after re-verification]
