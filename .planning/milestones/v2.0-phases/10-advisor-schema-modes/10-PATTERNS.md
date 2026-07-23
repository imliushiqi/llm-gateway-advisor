# Phase 10: Advisor Schema Modes - Pattern Map

**Mapped:** 2026-07-23
**Phase goal:** Operator-configurable advisor tool schema with `behavioral` (default) and `high_fidelity` (opt-in) modes; a single `AdvisorSchemaPolicy` is the only schema/compatibility decision point; orchestration workflow is NOT forked; both modes covered by versioned fixtures on both ingresses; v1 golden fixtures + 168-test baseline unchanged.
**Requirements:** SCHM-01, SCHM-02
**Upstream inputs:** No `10-CONTEXT.md` / `10-RESEARCH.md` yet — scope derived from `.planning/ROADMAP.md` (Phase 10), `.planning/REQUIREMENTS.md` (SCHM-01/02), `.planning/research/FEATURES.md` ("advisor 高保真 schema mode"). This map is the first artifact of `/gsd:plan-phase` for Phase 10.
**Files analyzed:** 9 source modules + 8 test modules + 5 fixture files
**Analogs found:** all new surfaces have a same-role analog; no greenfield file.

---

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `src/llm_gateway_advisor/config/settings.py` (add `AdvisorConfig`) | config | request-response | `BudgetConfig` in same file (lines 69-79) | exact |
| `src/llm_gateway_advisor/config/validate.py` (add `_validate_advisor_schema`) | utility / config | request-response | `_validate_budget` in same file (lines 53-57) | exact |
| `src/llm_gateway_advisor/services/gateway.py` (introduce `AdvisorSchemaPolicy`, replace `_advisor_tool_definition`, thread policy into `advisor_request_builder`) | service | streaming + request-response | `_advisor_tool_definition` + `_executor_tool_metadata` + `advisor_request_builder` in same file | exact (refactor in place) |
| `src/llm_gateway_advisor/services/streaming.py` (NO behavioral change; verify mode-agnostic) | service | streaming | itself — already mode-agnostic | exact (read-only proof) |
| `src/llm_gateway_advisor/ingress/messages.py` (verify `ToolUseBlock` accepts both modes' history; likely no change) | controller / ingress | request-response | `ToolUseBlock` lines 38-46 | role-match (likely unchanged) |
| `src/llm_gateway_advisor/ingress/chat_completions.py` (verify advisor-name suppression still holds) | controller / ingress | streaming | `_OpenAIStreamRenderer.render` line 354-358 | role-match (likely unchanged) |
| `src/llm_gateway_advisor/config/presets.py` (NO change — only a structural analog for "versioned immutable contract") | config | n/a | `PresetV1` dataclass | structural analog only |
| `config/gateway.example.yaml` (add `advisor:` section) | config | request-response | `budget:` block at end of file | exact |
| `tests/fixtures/streaming/stream-tool-use-advisor-hold.json` (must stay unchanged — v1 golden) | test fixture | streaming | itself | baseline (frozen) |
| new `tests/fixtures/**/advisor-high-fidelity-*.json` | test fixture | streaming + request-response | `tests/fixtures/chat_completions/stream.advisor-hold-resume.json` + `tests/fixtures/streaming/stream-tool-use-advisor-hold.json` | exact |
| `tests/test_config_settings.py` (add advisor-mode default/opt-in tests) | test | request-response | `test_budget_config_defaults_off_and_requires_positive_limit_when_enabled` lines 11-23 | exact |
| `tests/test_config_dry_run.py` (add advisor-mode diagnostic/reject tests) | test | request-response | `test_validation_rejects_enabled_budget_without_allowance` lines 44-54 | exact |
| `tests/test_gateway_seam.py` (extend tool-injection policy tests for both modes) | test | streaming | `test_stream_merges_neutral_client_tools_with_the_reserved_advisor_tool` lines 415-441 | exact |
| `tests/test_advisor_orchestration.py` / `tests/test_streaming_contract.py` (add high_fidelity interception cases) | test | streaming | existing `test_orchestrate_stream_detects_advisor_tool_use` + `test_streaming_advisor_hold_resume_produces_tool_result` | exact |

---

## 关键文件与符号 (Key Files & Symbols)

### Primary modification site — advisor tool schema is currently a single hard-coded dict

**`src/llm_gateway_advisor/services/gateway.py` lines 139-154 — `_advisor_tool_definition()`:**
```python
def _advisor_tool_definition() -> dict[str, Any]:
    return {
        "type": "custom",
        "name": "advisor",
        "description": "Consult the advisor model for strategic guidance",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {
                    "type": "string",
                    "description": "The question or decision point to consult about",
                }
            },
            "required": ["question"],
        },
    }
```
This is the **single source of truth** for the advisor tool schema today. Phase 10's `AdvisorSchemaPolicy` must become the producer of this dict (and of the mode-specific input contract). `behavioral` mode must reproduce this exact dict byte-for-byte so v1 fixtures stay green.

### Tool metadata assembly — where the policy gets injected

**`src/llm_gateway_advisor/services/gateway.py` lines 166-178 — `_executor_tool_metadata(request)`:**
```python
def _executor_tool_metadata(request: GatewayRequest) -> dict[str, Any]:
    for tool_definition in request.client_tool_definitions:
        if _client_tool_name(tool_definition) == "advisor":
            raise GatewayError(
                error_type=INVALID_TRANSCRIPT_ERROR,
                message="Client tool name advisor is reserved.",
                status_code=400,
                request_id=request.request_id,
            )
    metadata: dict[str, Any] = {"tools": [*request.client_tool_definitions, _advisor_tool_definition()]}
    if request.tool_choice is not None:
        metadata["tool_choice"] = request.tool_choice
    return metadata
```
Note: `_executor_tool_metadata` currently takes only `request`. The policy must enter here — either (a) pass `policy: AdvisorSchemaPolicy` as a second arg sourced from `settings.advisor`, or (b) attach the policy to `GatewayRequest`. Option (a) is the smaller blast radius (see "Interfaces that must not break"). The reserved-name guard (`advisor` is reserved) MUST remain in both modes.

### Advisor subcall builder — mode-sensitive input parsing + system prompt

**`src/llm_gateway_advisor/services/gateway.py` lines 353-365 — `advisor_request_builder` (closure inside `stream()`):**
```python
def advisor_request_builder(invocation: AdvisorToolBlock) -> AdapterMessageRequest:
    input_value = invocation.complete_input
    question = input_value.get("question") if isinstance(input_value, dict) else None
    return AdapterMessageRequest(
        request_id=request.request_id,
        client_model_alias=request.client_model_alias,
        provider_model=route.advisor.model,
        messages=[{"role": "user", "content": str(question or input_value)}],
        system="Give concise strategic advice for the coding agent. Focus on tradeoffs and next actions.",
        max_tokens=request.max_tokens,
        stream=False,
        forwarded_headers=request.forwarded_headers,
    )
```
Two mode-sensitive coupling points live here: (1) `input_value.get("question")` assumes the behavioral single-field schema; (2) the hard-coded `system` prompt. In `high_fidelity` the policy must drive both field extraction and the system prompt. The policy object should expose a `build_advisor_request(invocation, *, request, route) -> AdapterMessageRequest` helper so the mode logic stays inside the policy, not inside the closure.

### Orchestration machinery — already mode-agnostic, must NOT fork

**`src/llm_gateway_advisor/services/streaming.py` lines 30-54 — `AdvisorState`, `AdvisorToolBlock`:**
```python
class AdvisorState(Enum):
    STREAMING = auto()
    ADVISOR_ACCUMULATING = auto()
    ADVISOR_HOLD = auto()
    ADVISOR_INJECTING = auto()
    COMPLETED = auto()
    ERROR = auto()

@dataclass(slots=True)
class AdvisorToolBlock:
    tool_use_id: str
    tool_name: str
    block_index: int
    partial_json: str = ""

    @property
    def complete_input(self) -> Any:
        return json.loads(self.partial_json)
```
**`orchestrate_stream(...)` signature (lines 162-182)** takes `advisor_tool_name: str = "advisor"` and `advisor_request_builder: Callable[[AdvisorToolBlock], AdapterMessageRequest]` — the interception keys off the tool *name* only and accumulates `partial_json` generically via `json.loads`. **This is the "do not fork orchestration" guarantee:** Phase 10 changes what the builder does with `complete_input`, not how the hold/inject/resume loop works. The streaming module should require no behavioral edit; treat it as a read-only invariant.

Interception trigger (lines 233-250) matches on `delta.get("name") == advisor_tool_name or delta.get("tool_name") == advisor_tool_name` — both modes must keep the executor-facing tool name as `"advisor"`.

### Config + validation surfaces

**`src/llm_gateway_advisor/config/settings.py` lines 69-92 — `BudgetConfig` + `Settings` field (the structural template for `AdvisorConfig`):**
```python
class BudgetConfig(BaseModel):
    enforcement_enabled: bool = False
    max_session_tokens: int | None = Field(default=None, gt=0, le=1_000_000_000)

    @model_validator(mode="after")
    def require_allowance_when_enabled(self) -> "BudgetConfig":
        if self.enforcement_enabled and self.max_session_tokens is None:
            raise ValueError("max_session_tokens must be positive when enforcement is enabled")
        return self

class Settings(BaseSettings):
    ...
    budget: BudgetConfig = Field(default_factory=BudgetConfig)
```
`AdvisorConfig` should mirror this: `schema_mode: Literal["behavioral", "high_fidelity"] = "behavioral"`, default-off (i.e. default = behavioral) to preserve v1 behavior. Register as `advisor: AdvisorConfig = Field(default_factory=AdvisorConfig)`.

**`src/llm_gateway_advisor/config/validate.py` lines 27-57 — `validate_settings` + `_validate_budget` (the template for `_validate_advisor_schema`):**
```python
def validate_settings(settings: Settings) -> list[str]:
    errors: list[str] = []
    diagnostics: list[str] = []
    _validate_header_allowlist(settings, errors)
    _validate_providers(settings, errors)
    _validate_routes(settings, errors)
    _validate_budget(settings, errors)
    if errors:
        raise ConfigValidationError(tuple(sorted(errors)))
    diagnostics.append(f"validated {len(settings.routes)} route aliases")
    ...
    if settings.budget.enforcement_enabled:
        diagnostics.append(f"budget enforcement enabled with {settings.budget.max_session_tokens} max_session_tokens")
    else:
        diagnostics.append("budget enforcement disabled; provider dispatch remains unchanged")
    return diagnostics

def _validate_budget(settings: Settings, errors: list[str]) -> None:
    if settings.budget.enforcement_enabled and (
        settings.budget.max_session_tokens is None or settings.budget.max_session_tokens <= 0
    ):
        errors.append("budget.max_session_tokens must be positive when budget.enforcement_enabled is true")
```
Add `_validate_advisor_schema(settings, errors)` (reject unknown mode literals — pydantic already enforces the Literal, but keep symmetry) and a diagnostic line such as `f"advisor schema mode: {settings.advisor.schema_mode}"`. **Hard constraint:** `test_validation_does_not_construct_adapters_or_call_network` (test_config_dry_run.py lines 207-221) monkeypatches all adapter constructors/methods to fail — the new validator must not touch adapters or networks.

### Ingress wire validators — likely unchanged, but verify

**`src/llm_gateway_advisor/ingress/messages.py` lines 38-61 — advisor history blocks:**
```python
class ToolUseBlock(BaseModel):
    model_config = ConfigDict(extra="allow")
    type: Literal["tool_use"]
    id: str = Field(min_length=1)
    name: Literal["advisor"]
    tool_use_id: str = Field(min_length=1)

class ToolResultBlock(BaseModel):
    model_config = ConfigDict(extra="allow")
    type: Literal["tool_result"]
    tool_use_id: str = Field(min_length=1)
```
`name: Literal["advisor"]` locks the wire history to the advisor tool name; `extra="allow"` already lets high_fidelity carry extra input fields without a schema edit. **Invariant to preserve:** the Anthropic ingress rejects client-supplied `tools`/`tool_choice` (lines 252-259), so the advisor tool is always gateway-injected — never client-supplied — in both modes.

**`src/llm_gateway_advisor/ingress/chat_completions.py` lines 354-358 — OpenAI renderer suppresses the advisor tool:**
```python
if event.kind == "content_block_start" and event.block_type == "tool_use" and event.delta is not None:
    name = event.delta.get("name") or event.delta.get("tool_name")
    if name == "advisor":
        return []
```
The hard-coded `"advisor"` name keeps the advisor subcall invisible to OpenAI clients. Keep the executor-facing tool name stable as `"advisor"` in both modes so this suppression continues to hold.

### Structural analog only — versioned immutable contract pattern

**`src/llm_gateway_advisor/config/presets.py` lines 10-37 — `PresetV1`:** frozen `@dataclass(slots=True)` with `identifier` + `schema_version`. If `AdvisorSchemaPolicy` is implemented as a catalog of versioned mode contracts (RESEARCH.md FEATURES line 33 "配 contract fixture 和版本标签"), this is the structural template. Not a runtime dependency.

---

## 数据流 (Data Flow)

**Streaming path (the path Phase 10 must not fork):**
1. Ingress (`messages.create_message` / `chat_completions.create_chat_completion`) parses wire request → builds `GatewayRequest` (protocol-neutral).
2. `services.gateway.stream(request, settings, ...)`:
   - `validate_advisor_history(request.transcript)` (transcript/validation.py) — mode-agnostic structural check (tool_use/tool_result ordering, dedup).
   - `_executor_tool_metadata(request)` → merges client tools with the gateway-injected advisor tool definition. **← Phase 10: policy produces the advisor tool dict here.**
   - Builds `executor_request` with `metadata=tool_metadata`.
   - Defines `advisor_request_builder` closure. **← Phase 10: policy drives input-field extraction + system prompt here.**
   - Returns `gateway_events()` async generator wrapping `orchestrate_stream(...)`.
3. `services.streaming.orchestrate_stream` intercepts executor stream events whose tool name == `advisor_tool_name`, accumulates `partial_json`, on `content_block_stop` calls `advisor_request_builder(invocation)`, awaits `advisor_adapter.complete(...)`, emits `tool_result` events via `_tool_result_events`, remaps downstream block indices (`_remap_event`, `injected_block_count`). **← Mode-agnostic; no Phase 10 edit.**
4. Ingress renders `GatewayStreamEvent` back to Anthropic SSE (`_stream_event_payload`) or OpenAI chunks (`_OpenAIStreamRenderer`).

**Non-streaming path:** `services.gateway.complete(...)` — currently does NOT inject the advisor tool (the advisor tool only surfaces in streaming executor output). Confirm whether Phase 10 scope touches non-streaming; SCHM-01/02 focus on injection + interception which today are streaming-only.

**Config path:** `load_settings(path)` → `Settings(**yaml)` (pydantic validates `AdvisorConfig.schema_mode` Literal) → `validate_settings(settings)` dry-run → CLI `validate-config` prints diagnostics.

---

## 最小改动边界 (Minimum Modification Boundary)

To satisfy "single `AdvisorSchemaPolicy` decision point, no orchestration fork":

1. **New module (recommended):** `src/llm_gateway_advisor/services/advisor_schema.py` (or `config/advisor_schema.py`) defining:
   - `class AdvisorSchemaMode(str, Enum): BEHAVIORAL = "behavioral"; HIGH_FIDELITY = "high_fidelity"`
   - `@dataclass(frozen=True, slots=True) class AdvisorSchemaPolicy` exposing:
     - `mode: AdvisorSchemaMode`
     - `tool_definition() -> dict[str, Any]` (`behavioral` returns the exact current dict)
     - `build_advisor_request(invocation, *, request, route, ...) -> AdapterMessageRequest` (encapsulates the mode-specific input parsing + system prompt)
     - optional `schema_version: int` for fixture traceability (RESEARCH guidance)
   - A factory `policy_from_settings(settings) -> AdvisorSchemaPolicy`.
2. **`config/settings.py`:** add `AdvisorConfig(BaseModel)` with `schema_mode: Literal["behavioral", "high_fidelity"] = "behavioral"`; add `advisor: AdvisorConfig` field on `Settings`.
3. **`config/validate.py`:** add `_validate_advisor_schema(settings, errors)` + one diagnostic line; no adapter construction.
4. **`services/gateway.py`:** `_advisor_tool_definition()` → delegates to policy; `_executor_tool_metadata(request, policy)`; `stream()` resolves policy from `settings.advisor` and passes it into `advisor_request_builder`. **No change to `complete()` unless scope expands.**
5. **`services/streaming.py`:** no behavioral edit (only docstring/clarification that interception is mode-agnostic).
6. **`ingress/*.py`:** no behavioral edit expected; verify both modes' history still passes `ToolUseBlock` / `ChatMessage` validators.
7. **`config/gateway.example.yaml`:** append `advisor:` section with commented `schema_mode: behavioral` default.
8. **New versioned fixtures + tests** (see next section).

**Explicitly OUT of the modification boundary:** `transcript/validation.py` (mode-agnostic), `orchestration/` package (LangGraph — not on the runtime advisor-schema path; has its own `advisor_metadata` state field but is NOT consulted by `services/gateway.py`), `adapters/*`, `ledger/*`, `usage/*`.

---

## 最接近的测试 / Fixture 模式 (Closest Test & Fixture Patterns)

### Fixtures — versioned, `fixture_id`-keyed, golden-contract style

**Anthropic advisor hold/resume golden (FROZEN baseline — must stay byte-identical):**
`tests/fixtures/streaming/stream-tool-use-advisor-hold.json` — `fixture_id: "stream_tool_use_advisor_hold"`, carries `covered_requirements`, `provider_behavior.stream_events` (with `internal: true` markers `advisor_hold`/`advisor_result_injected`/`executor_resume`), `expected_stream`, `ordering_assertions`, `transcript_assertions`. The advisor input shape is `{"question": "..."}` (behavioral). **This file is the contract that `behavioral` mode must keep reproducing.**

**OpenAI advisor hold/resume golden (closest analog for a new high_fidelity fixture):**
`tests/fixtures/chat_completions/stream.advisor-hold-resume.json` — compact `expected_frames` list of OpenAI chunks ending in `"[DONE]"`. No advisor markers leak to the client.

**Multi-turn advisor history golden (validator input):**
`tests/fixtures/multi_turn/valid-advisor-session.json` — shows the canonical tool_use/tool_result round-trip shape with `name: "advisor"`, `input: {"question": "..."}`, `tool_use_id` linkage. Use as the template for a high_fidelity multi-turn fixture (different `input` fields, same linkage).

**New fixtures to add (recommended naming, following existing convention):**
- `tests/fixtures/streaming/stream-tool-use-advisor-hold-high-fidelity.json` (mirror of the behavioral golden, with the strict input subset + `covered_requirements: ["SCHM-02"]`).
- `tests/fixtures/chat_completions/stream.advisor-hold-resume-high-fidelity.json`.
- Optionally `tests/fixtures/multi_turn/valid-advisor-session-high-fidelity.json`.

### Tests — analogs per modification site

| New test | Closest analog file / symbol | What to copy |
|----------|------------------------------|--------------|
| `AdvisorConfig` default = behavioral, rejects unknown mode | `tests/test_config_settings.py::test_budget_config_defaults_off_and_requires_positive_limit_when_enabled` (lines 11-23) | Assert `Settings().advisor.schema_mode == "behavioral"`; `pytest.raises(ValidationError)` for unknown literal. |
| `validate_settings` diagnostic for advisor mode; reject unknown | `tests/test_config_dry_run.py::test_validation_rejects_enabled_budget_without_allowance` (lines 44-54) + `test_example_config_validates_successfully` (lines 57-64) | Assert diagnostic substring `"advisor schema mode"`; monkeypatch-free. |
| Dry-run still constructs no adapters | `tests/test_config_dry_run.py::test_validation_does_not_construct_adapters_or_call_network` (lines 207-221) | Reuse as-is; it automatically covers the new validator. |
| Policy produces exact behavioral dict; high_fidelity produces strict subset | `tests/test_gateway_seam.py::test_stream_merges_neutral_client_tools_with_the_reserved_advisor_tool` (lines 415-441) | Assert `tool_definition()["name"] == "advisor"` in both modes; behavioral dict equals the v1 literal. |
| Reserved-name guard holds in both modes | `tests/test_gateway_seam.py::test_stream_rejects_client_advisor_tool_before_adapter_dispatch` (lines 445-461) | Reuse as-is across modes. |
| high_fidelity interception + resume still works, single orchestration path | `tests/test_advisor_orchestration.py::test_orchestrate_stream_detects_advisor_tool_use` (line 225) + `test_orchestrate_stream_accumulates_partial_json` (line 238) | Same `orchestrate_stream(...)` calls, high_fidelity input fields. |
| high_fidelity hold/resume end-to-end on both ingresses | `tests/test_streaming_contract.py::test_streaming_advisor_hold_resume_produces_tool_result` (lines 246-269) and `tests/test_chat_completions_streaming.py::test_chat_completions_streams_shared_advisor_hold_and_resume_without_markers` (lines 169-194) | Same assertion structure; parameterize over a `schema_mode` fixture. |
| CLI `validate-config` reports advisor mode | `tests/test_config_dry_run.py::test_cli_validate_config_reports_safe_actionable_failure` (lines 224-253) | Positive-path variant asserting the advisor diagnostic prints. |

`conftest.py` pattern: a new `settings` override (or parametrize the existing `settings` fixture) to set `advisor={"schema_mode": mode}` is the lightest way to run the existing streaming suite under both modes (see `conftest.py` lines 61-72 for the `settings` fixture shape).

---

## 不得破坏的接口 (Interfaces That Must Not Break)

1. **`GatewayRequest`** (`services/gateway.py` lines 40-55) — frozen `@dataclass(slots=True)`; `test_gateway_seam.py::test_gateway_contracts_are_frozen_slotted_dataclasses` asserts frozen+slots, and `test_gateway_request_exposes_protocol_neutral_execution_fields` asserts the exact field set. **Do NOT add a field to `GatewayRequest` to carry the mode** — prefer passing the policy as a function arg, otherwise this test breaks and the v1 golden baseline breaks.
2. **`orchestrate_stream(...)` signature** (`services/streaming.py` lines 162-182) — `advisor_tool_name: str = "advisor"` and `advisor_request_builder: Callable[[AdvisorToolBlock], AdapterMessageRequest]` are part of the frozen contract; `test_advisor_orchestration.py` calls it directly. Keep the executor-facing tool name `"advisor"` in both modes.
3. **`_advisor_tool_definition()` return shape** — `test_gateway_seam.py::test_stream_merges_neutral_client_tools_with_the_reserved_advisor_tool` asserts the merged tool list ends with name `"advisor"`. The top-level dict must keep `type`/`name`/`description`/`input_schema` keys in behavioral mode.
4. **Anthropic ingress wire invariants** — `MessagesRequest` rejects client `tools`/`tool_choice` (messages.py lines 252-259); `ToolUseBlock.name: Literal["advisor"]`. The advisor tool is always gateway-injected.
5. **`validate_settings(settings) -> list[str]` + `ConfigValidationError`** — return type and exception contract; CLI depends on it (cli.py lines 44-57).
6. **v1 168-test golden baseline** — every phase's exit gate (ROADMAP: "v1.0 的 168-test golden baseline 必须原样通过"). The `behavioral` policy output must be byte-identical to today's hard-coded dict.
7. **`_OpenAIStreamRenderer` advisor suppression** (chat_completions.py line 356) — depends on the executor emitting tool name `"advisor"`. Stable across modes.

---

## 可能的耦合陷阱 (Potential Coupling Traps)

1. **`advisor_request_builder` closure captures mode-sensitive state.** Today it hard-codes `input_value.get("question")` and a fixed `system` prompt. If the policy is not threaded into this closure, high_fidelity input fields will be silently stringified via `str(question or input_value)` and the system prompt won't match the strict mode. **Fix:** move the builder logic into `AdvisorSchemaPolicy.build_advisor_request(...)`; the closure becomes a thin delegate.
2. **Policy must flow from `settings`, not from `request`.** `GatewayRequest` is frozen + slot-locked + field-asserted. Adding a field risks the v1 baseline. Resolve the policy at the top of `stream()` from `settings.advisor` and pass it down explicitly.
3. **`_executor_tool_metadata` reserved-name guard.** The `"advisor"` reservation (raises `INVALID_TRANSCRIPT_ERROR`) MUST execute in both modes before any adapter dispatch; do not gate it on mode.
4. **Tool name stability vs. schema strictness.** high_fidelity changes the *input schema*, not the tool *name*. If a design tempts renaming the tool (e.g. `advisor_v2`), it will break: (a) OpenAI renderer suppression at `name == "advisor"`; (b) Anthropic `ToolUseBlock.name: Literal["advisor"]`; (c) streaming interception default `advisor_tool_name="advisor"`; (d) all v1 fixtures. Keep the name `"advisor"`.
5. **Single injected `tool_result` per advisor call.** `_remap_event` / `injected_block_count` in streaming.py (lines 62-75, 115-142) assume exactly one tool_result block is synthesized per advisor invocation. high_fidelity must not split the advisor response into multiple tool_result blocks, or block-index remapping drifts and `test_streaming_advisor_block_indices_are_sequential` (test_streaming_contract.py lines 285-293) breaks.
6. **`json.JSONDecodeError` handling path.** `orchestrate_stream` catches `json.JSONDecodeError` on malformed advisor input and synthesizes an `is_error` tool_result bound to the same `tool_use_id` (streaming.py lines 293-304; tested by `test_streaming_malformed_advisor_json_injects_terminal_error_tool_result`). high_fidelity's stricter input schema means malformed-input is more likely — this path must still produce the terminal error tool_result, not raise.
7. **Dry-run validator must stay network/adapter-free.** `test_validation_does_not_construct_adapters_or_call_network` monkeypatches every adapter constructor and method to raise. Any policy factory invoked during `validate_settings` must be pure-Python (no `from_config`, no `httpx`).
8. **`orchestration/` package is a red herring.** `orchestration/state.py` has an `advisor_metadata` dict field and `orchestration/graph.py` names an `"advisor"` node, but `services/gateway.py` (the real runtime) does NOT import or use this package for advisor tool decisions. Do NOT modify `orchestration/` for Phase 10 schema work — it is not on the advisor-schema path.
9. **Fixture byte-stability.** The behavioral golden `stream-tool-use-advisor-hold.json` is treated as immutable by the v1 baseline. New high_fidelity fixtures must be SEPARATE files; do not parameter the existing fixture in place.
10. **`ChatCompletionsRequest.tools` is accepted (unlike Anthropic).** OpenAI ingress DOES accept client `tools` (chat_completions.py lines 124-125) and forwards them as `client_tool_definitions`. The reserved-`advisor`-name guard in `_executor_tool_metadata` still applies — verify a high_fidelity OpenAI client cannot smuggle an `advisor` function tool past the guard in either mode.

---

## Shared Patterns (cross-cutting)

### Config section + dry-run validator
**Source:** `src/llm_gateway_advisor/config/settings.py` (`BudgetConfig` + `Settings.budget`) and `src/llm_gateway_advisor/config/validate.py` (`_validate_budget` + diagnostic).
**Apply to:** `AdvisorConfig` + `_validate_advisor_schema`. Default-off pattern (`enforcement_enabled=False` ↔ `schema_mode="behavioral"`) is the v1-compatibility mechanism.

### Single-decision-point object
**Source:** `src/llm_gateway_advisor/config/presets.py` (`PresetV1` frozen dataclass with `identifier` + `schema_version`, resolved via `get_preset`).
**Apply to:** `AdvisorSchemaPolicy` — frozen, versioned, the sole producer of the advisor tool definition and advisor-request builder behavior.

### Tool-injection policy (gateway-owned, client cannot supply)
**Source:** `services/gateway.py::_executor_tool_metadata` + ingress `unsupported_fields` rejection.
**Apply to:** both modes — the advisor tool is always appended by the gateway after the reserved-name guard.

## No Analog Found

None. Every new/modified surface for Phase 10 has a same-role analog already in the repository (config section, dry-run validator, tool-injection policy, versioned fixture, contract test).

## Metadata

**Analog search scope:** `src/llm_gateway_advisor/{services,config,ingress,transcript,orchestration}/`, `tests/`, `tests/fixtures/{streaming,chat_completions,multi_turn,messages}/`, `config/gateway.example.yaml`, `.planning/{ROADMAP,REQUIREMENTS}.md`, `.planning/research/FEATURES.md`.
**Files scanned:** 9 source modules, 8 test modules, 5 fixture files read in full; supporting grep across all src + tests.
**Pattern extraction date:** 2026-07-23.
**Greenfield files (no analog):** none — every new surface has a same-role analog in-repo.
