---
phase: 10-advisor-schema-modes
verified: 2026-07-23T00:31:34Z
status: passed
score: 7/7 must-haves verified
overrides_applied: 0
re_verification:
  previous_status: none
  previous_score: n/a
  gaps_closed: []
  gaps_remaining: []
  regressions: []
---

# Phase 10: Advisor Schema Modes Verification Report

**Phase Goal:** Operator 可按配置选择 advisor tool 的 `behavioral`（默认）或 `high_fidelity`（opt-in）兼容方式，同时两个 ingress 保持同一条 orchestration workflow。
**Verified:** 2026-07-23T00:31:34Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
| --- | --- | --- | --- |
| 1 | Operator 可选择默认 `behavioral` 或 opt-in `high_fidelity` mode；未知 mode 经 Pydantic `Literal` 与 `validate-config` 双重 fail-closed 拒绝（且 validator 不构造 adapter / 不触网） | ✓ VERIFIED | `src/llm_gateway_advisor/config/settings.py:82-99`（`AdvisorConfig.schema_mode: Literal["behavioral", "high_fidelity"] = "behavioral"`）；`config/validate.py:37,51,55-57`（`_validate_advisor_schema` + diagnostic 字符串）；`tests/test_config_settings.py:26-34`（默认 behavioral / 拒绝 unsupported）；`tests/test_config_dry_run.py:44-48`（两 mode diagnostic）+ `:213-227`（dry-run 不触网 / 不构造 adapter guard） |
| 2 | 一个 immutable `AdvisorSchemaPolicy` 是 name / schema / input validation / advisor request building 的唯一权威；behavioral 输出与 legacy descriptor 字节等价 | ✓ VERIFIED | `src/llm_gateway_advisor/services/advisor_schema.py:27-123`（frozen+slotted dataclass，`tool_name="advisor"`，`tool_definition()` / `validate_input()` / `build_advisor_request()`）；`gateway.py:252`（`policy = AdvisorSchemaPolicy(...)` 在 stream() 内构造）、`:255`（`_executor_tool_metadata(request, policy)`）、`:338`（`policy.build_advisor_request(...)`）；旧 `_advisor_tool_definition()` 已删除（gateway.py 无残留），descriptor 在 `tests/test_advisor_schema_policy.py:11-25,32-40` 与 legacy literal 字节相等；frozen 写入触发 `FrozenInstanceError` |
| 3 | `high_fidelity` 注入 gateway-owned 严格 generic-custom-tool 子集（`advisor-tool-schema/v1`），无 beta / strict / passthrough，且不宣称 Claude Code 官方 schema | ✓ VERIFIED | `advisor_schema.py:43-82`（`additionalProperties: False`、`minLength: 1`、无 `strict`/`schema_version` key）；`tests/test_advisor_schema_policy.py:43-68` 断言 descriptor 形态、`"strict" not in descriptor`、`"schema_version" not in descriptor`、`"official Claude Code" not in str(descriptor)`；`config/gateway.example.yaml:67-70` 注释明确 opt-in + 非官方 schema |
| 4 | 两种 mode 共用同一 `orchestrate_stream(...)`（无第二 orchestrator），`streaming.py` / adapters / ledger / ingress 均无 `high_fidelity` 分叉；`GatewayRequest` 字段未扩展 | ✓ VERIFIED | `grep -c "orchestrate_stream(" gateway.py` == 1；`grep -rn "high_fidelity" streaming.py adapters/ ingress/ ledger/` 返回零匹配；`gateway.py:41-56` 仍为 frozen+slotted 12 字段；`tests/test_gateway_seam.py:37-49`（架构守卫，AST `if` test 中无 `high_fidelity`，单 `orchestrate_stream(` 调用，仅 1 个 `*stream*.py` 模块）+ `:52-83`（字段集逐字断言） |
| 5 | Anthropic adapter 用 native `{type:"custom", name, description, input_schema}` 渲染；OpenAI-compatible adapter 用 native `{type:"function", function:{name, description, parameters}}` 渲染；无 cross-wire 原样透传，policy-internal schema_version 与 beta 字段被剥离 | ✓ VERIFIED | `adapters/anthropic.py:153-166`（`_render_anthropic_tool` 仅允许 advisor 名，输出 custom-tool shape，剥离 schema_version/beta_field）；`adapters/openai_compatible.py:274-289`（`_render_openai_tool` 输出 function-tool shape）；`tests/test_anthropic_adapter_contract.py:61-83`（含 beta_field + schema_version 的输入被 whitelist 渲染，剥离内部字段，不转发任意 `tool_choice`）+ `tests/test_litellm_openai_compatible_adapter_contract.py:166-189`（OpenAI function-tool + 剥离 beta） |
| 6 | Schema-invalid（blank / 非字符串 / missing / extra-key / 非对象）high_fidelity input 产出绑定原 `tool_use_id` 的 recoverable error `tool_result` 且 executor 后续事件 resume，advisor adapter 不被调用 | ✓ VERIFIED | `advisor_schema.py:84-96`（`validate_input` 对所有 4 类非法值 `raise ValueError`）；`streaming.py:264-305`（`advisor_request_builder(invocation)` 抛错被 `except Exception` 捕获，`_tool_result_events(invocation, None, error)` 输出 `is_error=True` 且 `tool_use_id=invocation.tool_use_id`，state 流转回 STREAMING）；`tests/test_advisor_orchestration.py:305-341` 参数化 4 类 invalid input 断言 `advisor.calls == []`、`result.delta["is_error"] is True`、`result.tool_use_id == "toolu_1"`、`output[-3].block_type == "text"`（resume） |
| 7 | 两 mode × 两 ingress 有版本化 fixture 覆盖；v1 advisor fixtures 字节级不变；293-test baseline（含 v1 168-test）原样通过；OpenAI wire 不泄漏 advisor 内部 marker；每 mode 调用恰好一次 advisor | ✓ VERIFIED | `tests/fixtures/streaming/stream-tool-use-advisor-hold-high-fidelity.json`（`covered_requirements:["SCHM-02"]`、`schema_version:"advisor-tool-schema/v1"`、内部 marker 顺序与 behavioral 对齐）+ `tests/fixtures/chat_completions/stream.advisor-hold-resume-high-fidelity.json`（`[DONE]` 结尾、`wire_assertions` 含 marker 抑制）；`tests/test_streaming_contract.py:249-272`（SHA-256 frozen + metadata 校验，实测 hash `4ed35366...` 与 `6f464860...` 与 fixture 实际 hash 字节匹配）+ `:304-362`（behavioral / high_fidelity 参数化，`advisor.call_count == 1`、`tool_use_id` 关联、`message_stop`）；`tests/test_chat_completions_streaming.py:176-212`（两 mode 参数化，`advisor.complete_calls == 1`、`frames[-1] == "[DONE]"`、marker 抑制）；`git diff --exit-code` 对 v1 fixtures clean；`uv run pytest -q` → 293 passed |

**Score:** 7/7 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
| --- | --- | --- | --- |
| `src/llm_gateway_advisor/services/advisor_schema.py` | Immutable policy + mode enum + behavioral legacy literal + high_fidelity strict subset + validate_input + build_advisor_request | ✓ VERIFIED | 124 行；frozen+slotted；3 个 method 全覆盖；test 覆盖 11 cases |
| `src/llm_gateway_advisor/config/settings.py` | `AdvisorConfig` 嵌套 model + `Literal` mode + behavioral default | ✓ VERIFIED | `AdvisorConfig` + `Settings.advisor = Field(default_factory=AdvisorConfig)`；默认 `behavioral` |
| `src/llm_gateway_advisor/config/validate.py` | Advisor diagnostic + fail-closed semantic check | ✓ VERIFIED | `_validate_advisor_schema` + `f"advisor schema mode: {mode}"` diagnostic |
| `src/llm_gateway_advisor/services/gateway.py` | 单一 `orchestrate_stream(` dispatch + policy-driven tool injection + thin advisor builder delegate | ✓ VERIFIED | `stream()` 第 252 行构造 policy，第 255 行注入 tool metadata，第 338 行委托 builder |
| `src/llm_gateway_advisor/adapters/anthropic.py` | Native custom-tool 渲染 advisor | ✓ VERIFIED | `_render_anthropic_tool` whitelist advisor 为 `{type:"custom",...}` |
| `src/llm_gateway_advisor/adapters/openai_compatible.py` | Native function-tool 渲染 advisor | ✓ VERIFIED | `_render_openai_tool` whitelist advisor 为 `{type:"function", function:{...}}` |
| `tests/fixtures/streaming/stream-tool-use-advisor-hold-high-fidelity.json` | Anthropic high_fidelity 版本化 fixture | ✓ VERIFIED | 存在；`fixture_id`、`covered_requirements:["SCHM-02"]`、`schema_version`、ordering/transcript assertions |
| `tests/fixtures/chat_completions/stream.advisor-hold-resume-high-fidelity.json` | OpenAI high_fidelity 版本化 fixture | ✓ VERIFIED | 存在；`expected_frames` 以 `[DONE]` 结尾；`wire_assertions` 含 marker 抑制 |
| `tests/test_advisor_schema_policy.py` | Policy 单测（legacy 兼容 / strict subset / 4 类 invalid / valid request） | ✓ VERIFIED | 5 tests，参数化 7 invalid values |
| `tests/test_streaming_contract.py` | Messages 双 mode 矩阵 + frozen hash 守卫 | ✓ VERIFIED | `test_streaming_advisor_frozen_fixture_hashes_and_high_fidelity_metadata` + 2 个 parametrize mode tests |
| `tests/test_chat_completions_streaming.py` | OpenAI 双 mode 矩阵 + marker 抑制 | ✓ VERIFIED | `test_chat_completions_advisor_mode_fixture_contract_hides_internal_markers` parametrize 两 mode |
| `tests/test_gateway_seam.py` | Architecture invariant + frozen field set + policy injection | ✓ VERIFIED | `test_gateway_keeps_one_mode_agnostic_orchestrator_dispatch` + frozen field test |
| `tests/test_advisor_orchestration.py` | high_fidelity invalid input correlated error + resume | ✓ VERIFIED | `test_high_fidelity_invalid_input_injects_correlated_error_and_resumes` 参数化 4 类 invalid |
| `tests/test_anthropic_adapter_contract.py` | Native custom-tool + 内部字段剥离 | ✓ VERIFIED | `test_anthropic_adapter_renders_only_logical_advisor_as_native_custom_tool` |
| `tests/test_litellm_openai_compatible_adapter_contract.py` | Native function-tool + 内部字段剥离 | ✓ VERIFIED | `test_openai_compatible_adapter_renders_logical_advisor_as_native_function_tool` |
| `tests/conftest.py` | `settings` fixture 支持 `schema_mode` 参数化 | ✓ VERIFIED | `settings` fixture 使用 `getattr(request, "param", "behavioral")` + `advisor={"schema_mode": schema_mode}` |
| `config/gateway.example.yaml` | behavioral 默认 + 高保真 opt-in 文档说明 | ✓ VERIFIED | `advisor.schema_mode: behavioral` + 注释 "high_fidelity is an opt-in gateway-owned strict generic custom-tool subset, not a Claude Code schema" |

### Key Link Verification

| From | To | Via | Status | Details |
| --- | --- | --- | --- | --- |
| `Settings.advisor.schema_mode` | `AdvisorSchemaPolicy` | `gateway.stream()` 第 252 行 `AdvisorSchemaPolicy(AdvisorSchemaMode(settings.advisor.schema_mode))` | ✓ WIRED | 单一构造点；mode 不从 ingress / request data 选取 |
| `AdvisorSchemaPolicy` | `_executor_tool_metadata` | `gateway.stream()` 第 255 行 `_executor_tool_metadata(request, policy)` → `policy.tool_definition()` | ✓ WIRED | tool descriptor 注入由 policy 提供 |
| `AdvisorSchemaPolicy` | advisor subcall | `gateway.stream()` 第 337-345 行 `advisor_request_builder` → `policy.build_advisor_request(...)` | ✓ WIRED | advisor 请求构造由 policy 提供 |
| `AnthropicAdapter._request_kwargs` | policy advisor spec | `_render_anthropic_tool` 第 153-166 行（whitelist advisor 名 → custom-tool shape） | ✓ WIRED | 仅 advisor 转译；client tools 原样保留 |
| `OpenAICompatibleAdapter._request_kwargs` | policy advisor spec | `_render_openai_tool` 第 274-289 行（whitelist advisor 名 → function-tool shape） | ✓ WIRED | 仅 advisor 转译；client tools 原样保留 |
| Policy validation failure | orchestrate_stream tool_result | `streaming.py:293-305`（`except Exception` 捕获 → `_tool_result_events` 输出 `is_error=True` 且绑定原 `tool_use_id`） | ✓ WIRED | high_fidelity invalid input 走既有 recovery path，不分叉 |
| 双 ingress 高保真 fixture | shared gateway stream | 真实 `TestClient` + fake provider replay（`test_streaming_contract.py:316-362` + `test_chat_completions_streaming.py:183-212`） | ✓ WIRED | 通过 `/v1/messages` 与 `/v1/chat/completions` 真实 handler；非直接调 orchestrator |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| --- | --- | --- | --- | --- |
| `AdvisorSchemaPolicy.tool_definition()` (behavioral) | descriptor literal | `_ADVISOR_TOOL_NAME` / `_ADVISOR_DESCRIPTION` 常量 | ✓ 与 v1 legacy literal 字节等价（test 字面量断言） | ✓ FLOWING |
| `AdvisorSchemaPolicy.tool_definition()` (high_fidelity) | descriptor literal | 同上 + `additionalProperties/minLength` 严格化 | ✓ 测试断言形态 + 内部字段排除 | ✓ FLOWING |
| `_executor_tool_metadata` | `metadata["tools"]` | `policy.tool_definition()` 追加到 client tools 末尾 | ✓ `RecordingToolPolicyAdapter.stream_request` 在 test 中断言 | ✓ FLOWING |
| `AdvisorSchemaPolicy.build_advisor_request` | `AdapterMessageRequest` | `validate_input(invocation.complete_input)` → `question` → messages/system | ✓ valid input test 断言完整 request shape | ✓ FLOWING |
| Anthropic adapter wire | `kwargs["tools"]` | `_render_anthropic_tool(policy advisor)` | ✓ `StubAnthropicClient.calls[0]["tools"]` 测试断言 | ✓ FLOWING |
| OpenAI adapter wire | `kwargs["tools"]` | `_render_openai_tool(policy advisor)` | ✓ `StubLiteLLMClient.calls[0]["tools"]` 测试断言 | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| --- | --- | --- | --- |
| Full pytest baseline（含 v1 168-test frozen subset） | `uv run pytest -q` | 293 passed, 1 pre-existing Starlette/httpx deprecation warning, 1.26s | ✓ PASS |
| Phase 10 focused tests | `uv run pytest -q tests/test_advisor_schema_policy.py tests/test_config_settings.py tests/test_config_dry_run.py tests/test_gateway_seam.py tests/test_advisor_orchestration.py tests/test_streaming_contract.py tests/test_chat_completions_streaming.py tests/test_anthropic_adapter_contract.py tests/test_litellm_openai_compatible_adapter_contract.py` | 122 passed | ✓ PASS |
| Architecture invariant：仅 1 个 `orchestrate_stream(` 调用 | `grep -c "orchestrate_stream(" src/llm_gateway_advisor/services/gateway.py` | 1 | ✓ PASS |
| Architecture invariant：streaming / adapter / ledger / ingress 无 `high_fidelity` 分支 | `grep -rn "high_fidelity" src/llm_gateway_advisor/{services/streaming.py,adapters,ingress,ledger}/` | exit code 1（无匹配） | ✓ PASS |
| v1 advisor fixtures SHA-256 与 test 守卫一致 | `shasum -a 256 ...` | `4ed35366...` / `6f464860...`（与 test 中字面量匹配） | ✓ PASS |
| v1 advisor fixtures vs HEAD 未修改 | `git diff --exit-code HEAD -- tests/fixtures/streaming/stream-tool-use-advisor-hold.json tests/fixtures/chat_completions/stream.advisor-hold-resume.json` | clean exit | ✓ PASS |
| Example config 加载为 behavioral mode | （由 `test_load_settings_reads_example_config_and_environment_token` 覆盖） | 122 passed 含此 test | ✓ PASS |

### Probe Execution

Step 7c: SKIPPED（本 phase 无 `scripts/*/tests/probe-*.sh` 约定，VALIDATION.md 未声明 probe；exit gate 由 pytest 全量套件 + frozen fixture 守卫替代）

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| --- | --- | --- | --- | --- |
| SCHM-01 | 10-01, 10-02, 10-03 | Operator 可通过配置选择 advisor schema mode（`behavioral` 默认 / `high_fidelity` opt-in），mode 由单一 `AdvisorSchemaPolicy` 承载，不 fork orchestration 流程 | ✓ SATISFIED | Truth 1 (mode + fail-closed) + Truth 2 (single policy) + Truth 4 (no fork) + 例 config 文档 + 全量测试通过 |
| SCHM-02 | 10-01, 10-02, 10-03 | `high_fidelity` mode 下注入的 advisor tool schema 与拦截/回填行为对齐官方 advisor tool 的严格子集，两种 mode 在两个 ingress 上均有版本化 fixture 验证，且 v1 golden fixtures 不变 | ✓ SATISFIED | Truth 3 (strict subset aligned with Anthropic documented generic custom-tool) + Truth 5 (native rendering) + Truth 6 (invalid input recovery) + Truth 7 (dual-ingress × dual-mode fixtures + v1 frozen + baseline pass) |

无 ORPHANED 需求（REQUIREMENTS.md 中 SCHM-01、SCHM-02 均被三个 plan 显式 claim，无遗漏）。

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| --- | --- | --- | --- | --- |
| （无） | — | — | — | Phase 10 涉及的源 / 测试 / fixture / config 文件均无 TBD/FIXME/XXX/TODO/HACK/PLACEHOLDER/placeholder/coming soon 标记；无 `return None`/`return {}` 空实现；无 hardcoded empty data 流向渲染 |

### Human Verification Required

（无）

VALIDATION.md 的 Manual-Only 表显式为空。本 phase 全程 fixture-first、离线可复现；mode 选择、schema 渲染、tool_result 关联、fixture 字节不变性、双 ingress 流式行为均由自动化测试覆盖。无视觉、实时、外部 service 集成项需要人工验证。

### Gaps Summary

无 gap。Phase 10 的 3 条 ROADMAP success criteria 与两条 SCHM 需求全部由代码、测试、fixture 与 git 状态直接证据支持：

- `behavioral` 默认与 legacy descriptor 字节等价；`high_fidelity` opt-in 且严格 gateway-owned；未知 mode fail-closed；validate-config 保持离线（不触网、不构造 adapter）。
- 单一 `AdvisorSchemaPolicy` 是 name / schema / input validation / advisor request building 的唯一权威；gateway.stream() 内唯一构造点；adapter / ledger / ingress / streaming 无 `high_fidelity` 分叉；`orchestrate_stream(` 在 gateway.py 内仅 1 次调用。
- Anthropic 与 OpenAI-compatible adapter 各自以原生 wire 形态渲染 advisor tool；schema-internal `advisor-tool-schema/v1` 与 beta 字段被剥离；OpenAI 侧 `[DONE]` 终止且无 advisor marker 泄漏。
- Schema-invalid high_fidelity input 经既有 builder-exception recovery 产出绑定原 `tool_use_id` 的 `is_error=True` tool_result 并 resume executor 事件，advisor adapter 未被调用。
- 双 ingress × 双 mode fixture 覆盖齐备（2 个新增 additive 版本化 fixture，v1 advisor fixtures 经 SHA-256 frozen 守卫 + `git diff` 验证字节级不变）。
- 全量 `uv run pytest -q` 293 passed；v1 168-test baseline 原样通过。

---

_Verified: 2026-07-23T00:31:34Z_
_Verifier: Claude (gsd-verifier)_
