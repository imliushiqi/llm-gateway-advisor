## ROOT CAUSE FOUND

**Debug Session:** .planning/debug/debug-invalid-transcript.md

**Root Cause:**
`POST /v1/messages` 的请求层仍是纯文本模型（Phase 1）schema：`MessageParam.content` 仅允许 `str` 或 `TextBlock`（只支持 `type: text`），导致含有 `tool_use`/`tool_result` 等 advisor 历史的非法 payload 在进入服务前被 Pydantic 拦截；拦截异常统一映射为 `invalid_request_error`。该工作树中的运行时代码还未实现可解析 advisor 历史的 transcript 语义校验通路，也未在错误码表中定义/使用 `invalid_transcript`。

**Evidence Summary:**
- `src/llm_gateway_advisor/ingress/messages.py` 定义了 `TextBlock` 仅支持 `type="text"`，`MessageParam.content` 仅允许 `str | list[TextBlock]`。
- `create_message()` 在校验失败时直接抛 `INVALID_REQUEST_ERROR`，而不是继续走多轮 transcript 校验路径。
- `src/llm_gateway_advisor/services/messages.py` 并未在 schema 校验后增加独立 transcript 一致性校验分支；不存在调用 `validate_advisor_history` 的运行时路径。
- `src/llm_gateway_advisor/ingress/errors.py` 在该快照中未体现用于 transcript 语义错误的 `invalid_transcript` 映射。
- UAT 复现中返回的错误为 `invalid_request_error`，且 adapter 调用计数为 0，证明问题发生于 schema 层，而非 provider 调用层。

**Files Involved:**
- `src/llm_gateway_advisor/ingress/messages.py`: 入参 schema 约束过窄，拦截了 advisor history 结构。
- `src/llm_gateway_advisor/services/messages.py`: 缺少非文本 block 的语义级 transcript 验证接入。
- `src/llm_gateway_advisor/ingress/errors.py`: 当前缺少 `invalid_transcript` 的错误规范与映射一致性。

**Suggested Fix Direction:**
扩展 ingress message schema 以兼容 advisor 历史 block 结构（tool_use/tool_result 等），并确保 schema 通过后再做 transcript 语义校验；当发现 advisor 历史非法关系时返回 `invalid_transcript`。
