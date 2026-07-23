---
phase: 10
slug: advisor-schema-modes
status: ready
nyquist_compliant: true
wave_0_complete: false
created: 2026-07-23
---

# Phase 10 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.
> Phase goal: Operator 可按配置选择 advisor tool 的 `behavioral`（默认）或 `high_fidelity`（opt-in）兼容方式；单一 `AdvisorSchemaPolicy` 是两种 mode 唯一的 schema / compatibility 决策点；orchestration 流程不分叉；两种 mode 在两个 ingress 上均有版本化 fixture 验证；既有 v1 golden fixtures 与 264-test baseline 不变。
> Requirements: SCHM-01, SCHM-02（见 `.planning/REQUIREMENTS.md`）。
> Scope 依据：`10-CONTEXT.md`、`10-PATTERNS.md`、`.planning/research/PITFALLS.md` 第 6 条与反模式表（"为每个 schema mode 或 ingress fork orchestrator — 永不"）。Plan/wave 已按 10-01..10-03 分解回填。

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest（uv-managed venv，`tests/conftest.py` 内 test-local asyncio hook，无外部 pytest-asyncio） |
| **Config file** | `pyproject.toml` + `tests/conftest.py` |
| **Quick run command** | `uv run pytest -q tests/ -x` |
| **Full suite command** | `uv run pytest -q` |
| **Scope-tight run command** | `uv run pytest -q tests/test_config_settings.py tests/test_config_dry_run.py tests/test_gateway_seam.py tests/test_advisor_orchestration.py tests/test_streaming_contract.py tests/test_chat_completions_streaming.py` |
| **Estimated runtime** | ~30 seconds（全量 ~264 tests，实际 < 2s；budget 为采样反馈延迟上限） |
| **Frozen baseline gate** | 全量 `uv run pytest -q` 必须含 v1 168-test golden baseline 原样通过（SEAM-02 不可变 exit gate） |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest -q tests/ -x`
- **After every plan wave:** Run `uv run pytest -q`
- **Before `/gsd:verify-work`:** Full suite must be green，且 `git diff` 证明既有 fixture 零修改
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| baseline | all | all | (invariant / SEAM-02) | T-10-02 | 冻结 264-test baseline（含 v1 168）原样通过；既有 v1 golden fixtures 字节级不变 | integration | `uv run pytest -q` | ✅ | ⬜ pending |
| config-mode | 10-01 | 1 | SCHM-01 | T-10-02 | operator 可配 `schema_mode`：默认 `behavioral`（保持 v1 行为路径）；未知 literal 经 pydantic `Literal` 拒绝（**fail-closed**）；`validate-config` dry-run 输出 advisor diagnostic 且不构造 adapter / 不触网 | unit | `uv run pytest -q tests/test_advisor_schema_config.py tests/test_config_dry_run.py` | ❌ W0 | ⬜ pending |
| policy-decision-point | 10-01 | 1 | SCHM-01 | T-10-02 | 单一 `AdvisorSchemaPolicy` 是唯一 schema/compatibility 决策点；`behavioral` mode 逐字节复现当前 `_advisor_tool_definition()` dict（**byte-level 兼容**）；reserved `advisor` 名守护在两种 mode 下均先于 adapter dispatch；executor-facing tool 名恒为 `"advisor"` | unit | `uv run pytest -q tests/test_advisor_schema_policy.py` | ❌ W0 | ⬜ pending |
| orchestration-invariant | 10-02 | 2 | SCHM-01, SCHM-02 | T-10-01 | 两种 mode 共用**同一 `orchestrate_stream`**（无第二 orchestrator、adapter/ledger/ingress 无散落 `if high_fidelity`）；schema-invalid advisor input 仍产出 bound 到同一 `tool_use_id` 的 recoverable error tool_result | contract + golden stream | `uv run pytest -q tests/test_advisor_schema_adapters.py tests/test_advisor_orchestration.py tests/test_gateway_seam.py` | ❌ W0 | ⬜ pending |
| high-fidelity-schema | 10-01, 10-02 | 1–2 | SCHM-02 | T-10-02 | `high_fidelity` 注入 gateway-owned、对齐 Anthropic documented generic custom-tool contract 的严格子集；字段抽取与 advisor request building 由 policy 驱动；未知 beta 字段绝不透传；Anthropic/OpenAI adapter 各自原生渲染 | fixture + adapter contract | `uv run pytest -q tests/test_advisor_schema_policy.py tests/test_advisor_schema_adapters.py` | ❌ W0 | ⬜ pending |
| fixture-matrix | 10-03 | 3 | SCHM-02 | T-10-02 | `behavioral` / `high_fidelity` × `Anthropic` / `OpenAI` 版本化 fixture 全覆盖；新增 fixture 严格 additive，v1 fixture 零改动且继续通过 | golden fixture | `uv run pytest -q tests/test_advisor_schema_ingress.py` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

**Threat refs:**
- **T-10-01** — orchestration fork：复制 `orchestrate_stream()` 或在 adapter / ledger / ingress 散落 `if high_fidelity` 改 tool definition / validation / rendering（PITFALLS #6；反模式表 "永不 fork orchestrator"）。
- **T-10-02** — schema mode 破坏 v1 path：`behavioral` 默认漂移、tool 名重命名、既有 golden fixture 被原地改写（risk matrix "schema mode 破坏 v1 path" / "高保真 schema fork"）。

---

## Wave 0 Requirements

### Fixtures（SCHM-02；新增严格 additive，v1 fixture 零修改）

`behavioral` 契约直接复用既有 v1 golden（**零修改、字节级保持**），无需新增：
- `tests/fixtures/streaming/stream-tool-use-advisor-hold.json`（`fixture_id: "stream_tool_use_advisor_hold"`，行为等价路径的合同）
- `tests/fixtures/chat_completions/stream.advisor-hold-resume.json`（OpenAI 侧 advisor hold/resume golden）

`high_fidelity` 契约为**新增**文件（命名遵循既有约定，mirror 同结构）：
- [ ] `tests/fixtures/streaming/stream-tool-use-advisor-hold-high-fidelity.json`（behavioral golden 的高保真镜像；strict 官方 advisor tool input 子集；带 `covered_requirements: ["SCHM-02"]` 与 `schema_version` 标签；内部 marker `advisor_hold`/`advisor_result_injected`/`executor_resume` 顺序与 behavioral 对齐以证明同一 workflow）
- [ ] `tests/fixtures/chat_completions/stream.advisor-hold-resume-high-fidelity.json`（OpenAI 侧 high_fidelity hold/resume；帧序列仍以 `[DONE]` 收尾、无 advisor marker 泄漏）
- [ ] （可选）`tests/fixtures/multi_turn/valid-advisor-session-high-fidelity.json`（high_fidelity 多轮 tool_use/tool_result 往返，`tool_use_id` linkage 不变、仅 `input` 字段集不同）

### Versioned fixture matrix（SCHM-02）

| Mode \ Ingress | Anthropic `/v1/messages` | OpenAI `/v1/chat/completions` |
|----------------|--------------------------|-------------------------------|
| `behavioral`（默认） | 既有 `stream-tool-use-advisor-hold.json`（**v1 frozen，不改**） | 既有 `stream.advisor-hold-resume.json`（**v1 frozen，不改**） |
| `high_fidelity`（opt-in） | 新增 `stream-tool-use-advisor-hold-high-fidelity.json` | 新增 `stream.advisor-hold-resume-high-fidelity.json` |

### Test prerequisites

- [ ] `AdvisorConfig` 单测：默认 `schema_mode == "behavioral"`；未知 literal → pydantic `ValidationError`（**fail-closed**）。analog：`test_config_settings.py::test_budget_config_defaults_off_and_requires_positive_limit_when_enabled`。
- [ ] `validate-config` dry-run 单测：advisor diagnostic 子串（如 `"advisor schema mode"`）；未知 mode 拒绝；复用 `test_validation_does_not_construct_adapters_or_call_network`（monkeypatch 所有 adapter 构造/方法为 raise）证明新增 validator 不触网 / 不构造 adapter。analog：`test_config_dry_run.py::test_validation_rejects_enabled_budget_without_allowance` + `test_example_config_validates_successfully`。
- [ ] Policy 单测：`behavioral` policy 产出的 dict 与当前 `_advisor_tool_definition()` 字面量逐字节相等；`high_fidelity` 产出严格子集且 `name=="advisor"`；reserved `advisor` 名守护在两种 mode 下均触发且 `stream_calls==0`。analog：`test_gateway_seam.py::test_stream_merges_neutral_client_tools_with_the_reserved_advisor_tool` + `test_stream_rejects_client_advisor_tool_before_adapter_dispatch`。
- [ ] Orchestration 不分叉证据：在两种 mode 下复用同一 `orchestrate_stream(...)` 调用；assert 无第二个 orchestrator symbol、无散落 `if high_fidelity`（grep gate）；malformed advisor JSON 在两种 mode 下仍产出绑定 `tool_use_id` 的 terminal error tool_result。analog：`test_advisor_orchestration.py` + `test_streaming_contract.py::test_streaming_malformed_advisor_json_injects_terminal_error_tool_result`。
- [ ] 双 ingress 双 mode end-to-end：parametrize `schema_mode` 跑 advisor hold/resume；assert `advisor.complete_calls==1`、内部 marker 不泄漏至 OpenAI wire。analog：`test_chat_completions_streaming.py::test_chat_completions_streams_shared_advisor_hold_and_resume_without_markers`。
- [ ] 现有 fake provider replay 复用（无新 fake 基础设施）。
- [ ] `tests/conftest.py` 增 `settings` override / parametrize `advisor={"schema_mode": mode}`，以最小改动在两种 mode 下复用既有 streaming suite。

### Explicit hard constraints（本 phase 的自审清单）

- [ ] **config invalid mode fail-closed**：未知 mode 经 pydantic Literal 与 `validate-config` 双重拒绝，绝不静默回退。
- [ ] **behavioral 默认字节级兼容**：`behavioral` policy 输出与现状 `_advisor_tool_definition()` dict 逐字节相等（v1 golden 字节级保持，event 顺序 / `tool_use_id` 不变）。
- [ ] **同一 `orchestrate_stream` 证据**：两种 mode 共用单一 orchestrator；`streaming.py` 无行为性编辑（视作 read-only 不变量）。
- [ ] **v1 fixtures 不修改**：新增 high_fidelity fixture 严格 additive；`git diff` 显示既有 fixture 零改动。
- [ ] **tool 名稳定**：executor-facing advisor tool 名恒为 `"advisor"`（不改名，否则 OpenAI renderer 抑制、Anthropic `ToolUseBlock.name: Literal["advisor"]`、interception 默认、v1 fixtures 全部漂移）。

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| （无） | — | — | 全部 fixture-first 自动验证；本 phase 网络无关、离线可复现 |

---

## Exit Criteria

- [ ] SCHM-01、SCHM-02 在 Per-Task Verification Map 中全部 ✅ green。
- [ ] 全量 `uv run pytest -q` 绿（含 v1 168-test golden baseline）。
- [ ] `git diff` 证明既有 v1 fixture 零修改、新增 fixture 严格 additive。
- [ ] 无第二个 stream orchestrator、adapter/ledger/ingress 无散落 `if high_fidelity`（grep gate）。
- [ ] Manual-Only 表为空（全量离线自动验证）。
