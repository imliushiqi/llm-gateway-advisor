---
phase: 08-provider-presets-tool-normalization
verified: 2026-07-23T06:30:00Z
status: passed
score: 7/7 must-haves verified
overrides_applied: 0
---

# Phase 8: Provider Presets & Tool Normalization Verification Report

**Phase Goal:** Operator 可用版本化、能力受限的 preset 连接 OpenAI-compatible providers，并让其 tool-call 流可靠参与 advisor interception。
**Verified:** 2026-07-23T06:30:00Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

Roadmap success criteria merged with PLAN must-haves.

| #  | Truth | Status | Evidence |
| -- | ----- | ------ | -------- |
| 1 | OpenAI-compatible adapter consumes validated `base_url`/`api_key_env` (no generic credential fallback) | ✓ VERIFIED | `openai_compatible.py:146-151` — `_request_kwargs()` sets `kwargs["api_base"]=self._config.base_url` and resolves `os.getenv(self._config.api_key_env)` only. Negative test `test_openai_compatible_adapter_forwards_only_config_owned_endpoint_and_secret` (test_litellm_openai_compatible_adapter_contract.py:166-181) sets `LITELLM_OPENAI_COMPATIBLE_API_KEY`/`OPENAI_COMPATIBLE_API_KEY` and asserts `api_key=="selected-secret"` and `"generic-secret" not in calls[0].values()`. |
| 2 | Fragmented/multi-tool/usage OpenAI stream events normalize to canonical events driving advisor interception | ✓ VERIFIED | `openai_compatible.py:178-271` — choice/tool index correlation (`key=(choice_index,tool_index)`, :210), `input_json_delta` preserves raw fragments (:239), `content_block_stop` on `finish_reason=="tool_calls"` (:247-259), `tool_calls`→`tool_use` stop mapping (:247,334), usage-only empty-choice chunk → bare `usage` event (:188-189). Reachability: `test_normalized_openai_advisor_tool_call_reaches_orchestration_and_resumes` (test_advisor_orchestration.py:99-116) pipes normalized stream through `orchestrate_stream`, invokes advisor once, resumes executor text. |
| 3 | Text, finish reasons, and finish-attached + usage-only stream usage preserved without fabricating content | ✓ VERIFIED | `openai_compatible.py:265` carries `usage` on `message_stop` when attached; `:269-270` emits standalone usage event when not attached; `:188-189` usage-only path emits no text delta and no terminal stop. Test `test_openai_compatible_adapter_stream_maps_litellm_events_and_usage` (:200-213) asserts preserved `AdapterUsage` and `stop_reason=="stop"`. |
| 4 | Operator can select versioned DeepSeek/OpenRouter/GLM preset exposing endpoint, auth-env, model mapping, capability contract | ✓ VERIFIED | `presets.py:43-70` — three immutable frozen/slots `PresetV1` with `base_url`, `api_key_env`, `model_aliases`, `capabilities`. GLM explicitly `tool_streaming=False, streaming_usage=False` (:67). `test_catalog_exposes_versioned_static_provider_contracts` parametrized over all three (test_provider_presets.py:65-77). |
| 5 | Unknown/incompatible preset, unsupported alias, contradictory endpoint/auth override rejected during offline validation | ✓ VERIFIED | `validate.py:88-112` (`_validate_preset_provider`) + `:136-144` (route alias resolution). Tests: `test_unknown_or_malformed_preset_reference_is_rejected_offline` (:87), `test_preset_rejects_alias_outside_selected_mapping` (:120), `test_preset_rejects_server_owned_endpoint_and_auth_overrides` (:132), `test_preset_diagnostics_redact_secret_bearing_endpoint_override` (:137), `test_preset_validation_does_not_construct_adapters_read_secrets_or_call_network` (:151). |
| 6 | Each preset has network-free fake-provider capability matrix fixture | ✓ VERIFIED | `tests/fixtures/providers/{deepseek,openrouter,glm}-v1.json` exist; `test_versioned_provider_fixture_replays_exact_catalog_capability_matrix` (test_provider_presets.py:187-197) parametrized over all three, asserts schema/capability catalog agreement and expected canonical events. GLM fixture declares `tool.available:false`/`usage.available:false` with denial capabilities. |
| 7 | Capability deficit fails closed in registry/gateway before dispatch (no silent text-only degradation) | ✓ VERIFIED | `registry.require_capability` checks `config.get(capability_name) is False` BEFORE `build()` (registry.py:66). Tests assert `calls == 0` (test_adapter_registry.py:187,208). `gateway.stream` requires executor `supports_streaming_messages` AND `supports_streaming_tool_use` while advisor needs only `supports_non_streaming_messages` (gateway.py:253-276); tests `test_stream_gates_executor_and_advisor_capabilities_before_adapter_requests` and `test_stream_rejects_executor_without_streaming_tool_capability_before_dispatch` (test_gateway_seam.py:426,449) assert `UNSUPPORTED_FEATURE` before dispatch. |

**Score:** 7/7 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `src/llm_gateway_advisor/adapters/openai_compatible.py` | Config-owned dispatch + OpenAI→canonical normalization | ✓ VERIFIED | 339 lines; real `_request_kwargs`, stream normalizer, capability reporting; no `json.loads` in adapter |
| `src/llm_gateway_advisor/adapters/base.py` | Boolean capability contract incl. streaming tool/usage flags | ✓ VERIFIED | `AdapterCapabilities` (:62-73) with `supports_streaming_tool_use`/`supports_streaming_usage` |
| `src/llm_gateway_advisor/config/presets.py` | Immutable versioned catalog | ✓ VERIFIED | frozen/slots `PresetV1`, `MappingProxyType` catalog, `get_preset`/`resolve_model` |
| `src/llm_gateway_advisor/config/settings.py` | Preset→adapter config resolution | ✓ VERIFIED | `resolved_provider_config` (:114), `_resolve_endpoint` (:147) |
| `src/llm_gateway_advisor/config/validate.py` | Offline preset semantic validation | ✓ VERIFIED | `_validate_preset_provider`, redaction, no network/secret/adapter |
| `src/llm_gateway_advisor/adapters/registry.py` | Fail-closed capability gate | ✓ VERIFIED | `require_capability` pre-build rejection (:66) |
| `src/llm_gateway_advisor/services/gateway.py` | Executor streaming-tool admission | ✓ VERIFIED | `stream` executor tool-capability check (:261-268) |
| `tests/fixtures/providers/{deepseek,openrouter,glm}-v1.json` | Capability replay matrices | ✓ VERIFIED | All three present with preset_id, schema, capabilities, non-stream/stream/tool/usage/error cases |
| `tests/test_litellm_openai_compatible_adapter_contract.py` | Offline replay contracts | ✓ VERIFIED | config forwarding, non-stream tool blocks, fragmented multi-tool, usage, negative env-var |
| `tests/test_provider_presets.py` | Catalog + matrix tests | ✓ VERIFIED | parametrized over all three presets + fixtures |
| `tests/test_adapter_registry.py` | Pre-dispatch negative tests | ✓ VERIFIED | `calls == 0` assertions |
| `tests/test_gateway_seam.py` | Executor tool gate | ✓ VERIFIED | executor streaming-tool gate distinct from advisor non-stream gate |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | -- | --- | ------ | ------- |
| `openai_compatible.py` | LiteLLM acompletion | `api_base`/`api_key` request kwargs | ✓ WIRED | `_request_kwargs` (:140-161); test asserts both forwarded |
| `openai_compatible.py` | `services/streaming.py` | canonical tool_use start/delta/stop events | ✓ WIRED | `orchestrate_stream` consumes normalized events (test_advisor_orchestration.py:99) |
| `config/settings.py` | `config/presets.py` | preset identifier + resolved config | ✓ WIRED | `resolved_provider_config`/`_resolve_endpoint` import `get_preset` |
| `config/validate.py` | `config/presets.py` | offline lookup/alias/endpoint/auth checks | ✓ WIRED | `get_preset`/`resolve_model` called in validators |
| `config/presets.py` | `adapters/openai_compatible.py` | resolved capabilities in adapter config | ✓ WIRED | `resolved_provider_config` maps preset capabilities → `_OpenAICompatibleConfig` |
| `services/gateway.py` | `adapters/registry.py` | executor streaming-tool capability requirement | ✓ WIRED | `stream` calls `require_capability(...,"supports_streaming_tool_use")` (:261) |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | ------------- | ------ | ------------------ | ------ |
| `openai_compatible.py` stream | provider chunk deltas | fake provider JSON fixtures | Yes | ✓ FLOWING |
| `presets.py` catalog | PRESETS mapping | static declarations | Yes (not hardcoded-empty) | ✓ FLOWING |
| fixture replay tests | expected events | checked-in JSON | Yes | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| Full regression suite | `uv run pytest -q` | 247 passed, 1 warning | ✓ PASS |
| No JSON parsing in adapter | `grep json.loads openai_compatible.py` | NONE | ✓ PASS |
| Golden fixtures untouched | `git diff --stat -- tests/fixtures` | empty | ✓ PASS |

### Probe Execution

No conventional `scripts/*/tests/probe-*.sh` probes declared for this phase; verification contract is the offline pytest suite (executed above). N/A.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| ----------- | ----------- | ----------- | ------ | -------- |
| PROV-01 | 08-01 | OpenAICompatibleAdapter consumes validated config + normalizes tool-call stream | ✓ SATISFIED | Truths 1-3 |
| PROV-02 | 08-02 | Versioned DeepSeek/OpenRouter/GLM preset (endpoint/auth/model/capability) | ✓ SATISFIED | Truths 4-5 |
| PROV-03 | 08-03 | Fixture capability matrix + registry fail-closed | ✓ SATISFIED | Truths 6-7 |

No orphaned requirements (REQUIREMENTS.md maps only PROV-01/02/03 to Phase 8; all claimed by plans).

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| — | — | No TBD/FIXME/XXX/placeholder in phase-08 source or tests | — | None |

### Human Verification Required

None. The entire phase is offline and network-free; provider wiring is exercised via fake/stub clients and JSON fixtures. No visual, real-time, or external-service behavior requires human confirmation.

### Gaps Summary

No gaps. All seven merged must-have truths resolve to VERIFIED with substantive, wired, data-flowing artifacts. The 247-test regression suite passes, no debt markers were introduced, and the protected golden fixtures are unchanged. PROV-01/02/03 are satisfied; the phase goal — versioned, capability-bounded presets with tool-call streams that reliably participate in advisor interception — is achieved.

---

_Verified: 2026-07-23T06:30:00Z_
_Verifier: Claude (gsd-verifier)_
