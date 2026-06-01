---
phase: 01-anthropic-messages-gateway-skeleton
verified: 2026-06-01T07:51:03Z
status: gaps_found
score: 4/6 must-haves verified
overrides_applied: 0
gaps:
  - truth: "默认启动的网关应用能加载可用路由配置并接受已配置的 model alias"
    status: failed
    reason: "create_app() 在未显式传入 settings 时调用 load_settings()，但 load_settings() 只有传入 path 时才读取 YAML，导致默认 settings.routes 为空。正常启动的应用会把所有 alias 请求都拒绝为 route_not_found。"
    artifacts:
      - path: "src/llm_gateway_advisor/app.py"
        issue: "默认分支使用 load_settings()，未提供默认配置路径"
      - path: "src/llm_gateway_advisor/config/settings.py"
        issue: "load_settings(path=None) 返回空 routes，而不是读取 config/gateway.example.yaml 或失败快报"
    missing:
      - "在 create_app()/load_settings() 中加载默认配置文件，或在未提供 settings 且无配置文件时直接失败"
  - truth: "provider/internal failure families serialize through one sanitized gateway error envelope"
    status: failed
    reason: "当 adapter 返回无 text block 的响应时，service 先丢弃非 text block，再构造 MessagesResponse；Pydantic ValidationError 直接冒泡，未被转换为 provider_contract_error，而是触发未归一化的 500 异常路径。"
    artifacts:
      - path: "src/llm_gateway_advisor/services/messages.py"
        issue: "过滤 content 后没有在构造 MessagesResponse 前显式校验空列表并转换为 GatewayError(provider_contract_error)"
      - path: "src/llm_gateway_advisor/ingress/errors.py"
        issue: "虽然定义了 provider_contract_error，但该服务路径未使用"
    missing:
      - "在 service 层检测空/不支持的 normalized content，并抛出 sanitized provider_contract_error"
      - "增加覆盖该 provider contract failure 路径的测试"
human_verification:
  - test: "在依赖安装前人工确认 pydantic、httpx、structlog、uvicorn 的 PyPI 合法性审批记录"
    expected: "存在明确的人类审批证据，说明这四个包在安装前已被接受"
    why_human: "代码库中只有 PLAN/SUMMARY 声明，没有可程序化核验的审批记录"
---

# Phase 1: Anthropic Messages Gateway Skeleton Verification Report

**Phase Goal:** Anthropic Messages gateway skeleton
**Verified:** 2026-06-01T07:51:03Z
**Status:** gaps_found
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| #   | Truth                                                                                                                                          | Status   | Evidence                                                                                                                                                                                                                                                                                                                                                         |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------- | -------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | `POST /v1/messages` non-streaming fake-provider path exists and returns Anthropic Messages-compatible JSON when settings/adapters are injected | VERIFIED | `tests/test_messages_contract.py`, `tests/test_auth_and_errors.py`; `cd /home/seven/data/coding/projects/seven/llm-gateway-advisor && python -m pytest tests/test_messages_contract.py tests/test_auth_and_errors.py tests/test_fake_provider.py tests/test_logging_redaction.py tests/test_config_settings.py tests/test_adapter_boundary.py -q` => `22 passed` |
| 2   | Optional auth hook works: no token allows local requests; configured token rejects missing/invalid bearer before provider call                 | VERIFIED | `src/llm_gateway_advisor/ingress/messages.py` `_require_gateway_auth`; covered by `tests/test_messages_contract.py` and `tests/test_auth_and_errors.py`                                                                                                                                                                                                          |
| 3   | Opaque config alias routing is separated from provider internals through adapter boundary                                                      | VERIFIED | `src/llm_gateway_advisor/config/settings.py`, `src/llm_gateway_advisor/services/messages.py`, `src/llm_gateway_advisor/adapters/base.py`; service uses `settings.routes[body.model]` and `AdapterMessageRequest(client_model_alias, provider_model)`                                                                                                             |
| 4   | Fake provider replays checked-in JSON fixtures without network calls                                                                           | VERIFIED | `src/llm_gateway_advisor/adapters/fake.py`; `tests/test_fake_provider.py` asserts fixture replay and `network_calls == 0`                                                                                                                                                                                                                                        |
| 5   | Default app startup loads usable route configuration for configured aliases                                                                    | FAILED   | `src/llm_gateway_advisor/app.py` calls `load_settings()` with no path; `src/llm_gateway_advisor/config/settings.py` only reads YAML when `path is not None`; probe `PYTHONPATH=src python - <<'PY' ... create_app(); print(app.state.settings.routes) ... PY` printed `{}`                                                                                       |
| 6   | Provider/internal failure families serialize through one sanitized gateway error envelope                                                      | FAILED   | `src/llm_gateway_advisor/services/messages.py` drops non-text blocks then builds `MessagesResponse(content=[])`; probe with adapter returning only `tool_use` block raised Pydantic `ValidationError` instead of `GatewayError(provider_contract_error)`                                                                                                         |

**Score:** 4/6 truths verified

### Required Artifacts

| Artifact                                                                                                             | Expected                                       | Status   | Details                                                                           |
| -------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------- | -------- | --------------------------------------------------------------------------------- |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/pyproject.toml`                                          | Python package metadata and dependency surface | VERIFIED | Defines `llm-gateway-advisor`, runtime deps, pytest optional-dep                  |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/config/settings.py`              | Typed settings and route alias config          | VERIFIED | Substantive and used by app/service/tests; but default load path gap remains      |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/adapters/base.py`                | Provider adapter boundary and normalized types | VERIFIED | Substantive, imported across app/service/tests                                    |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/config/gateway.example.yaml`                             | Concrete opaque alias config example           | VERIFIED | Contains required aliases and mappings                                            |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/fixtures/messages/success.basic.json`              | Deterministic non-stream success fixture       | VERIFIED | Used by fake provider and contract tests                                          |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/fixtures/messages/error.provider-unavailable.json` | Deterministic provider error fixture           | VERIFIED | Used by fake provider and auth/error tests                                        |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/errors.py`               | Sanitized gateway error envelope and handlers  | VERIFIED | Substantive and registered in app                                                 |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/adapters/fake.py`                | Fixture-backed fake provider adapter           | VERIFIED | Substantive, wired, tested                                                        |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/observability/logging.py`        | Structured logging with redaction              | VERIFIED | Substantive, wired in ingress/service/tests                                       |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/app.py`                          | App factory with injected settings and router  | WARNING  | Router/error-handler wiring exists, but default settings path leaves routes empty |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py`             | `POST /v1/messages` route and HTTP schemas     | VERIFIED | Substantive, wired, tested                                                        |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/messages.py`            | Non-stream message flow                        | WARNING  | Main happy path works, but provider-contract edge case escapes normalization      |

### Key Link Verification

| From                                               | To                                             | Via                                               | Status | Details                                                                                               |
| -------------------------------------------------- | ---------------------------------------------- | ------------------------------------------------- | ------ | ----------------------------------------------------------------------------------------------------- |
| `config/gateway.example.yaml`                      | `src/llm_gateway_advisor/config/settings.py`   | same route shape                                  | WIRED  | YAML shape matches `Settings.routes.*.executor/advisor`                                               |
| `src/llm_gateway_advisor/config/settings.py`       | `src/llm_gateway_advisor/adapters/base.py`     | route resolution provides adapter request values  | WIRED  | `services/messages.py` builds `AdapterMessageRequest(client_model_alias, provider_model)` from config |
| `tests/conftest.py`                                | `src/llm_gateway_advisor/app.py`               | `create_app(settings, adapters)`                  | WIRED  | Test clients instantiate app factory                                                                  |
| `src/llm_gateway_advisor/app.py`                   | `src/llm_gateway_advisor/ingress/messages.py`  | `include_router(router)`                          | WIRED  | Direct include in app factory                                                                         |
| `src/llm_gateway_advisor/ingress/messages.py`      | `src/llm_gateway_advisor/services/messages.py` | await `handle_messages_create`                    | WIRED  | Route delegates to service                                                                            |
| `src/llm_gateway_advisor/services/messages.py`     | `src/llm_gateway_advisor/adapters/base.py`     | `ProviderAdapter.complete(AdapterMessageRequest)` | WIRED  | Direct adapter invocation                                                                             |
| `src/llm_gateway_advisor/observability/logging.py` | `tests/test_logging_redaction.py`              | captured event names and redaction assertions     | WIRED  | Tests assert `request.start`, `provider.call.end`, and secret redaction                               |

### Data-Flow Trace (Level 4)

| Artifact                                       | Data Variable                | Source                                                   | Produces Real Data          | Status       |
| ---------------------------------------------- | ---------------------------- | -------------------------------------------------------- | --------------------------- | ------------ |
| `src/llm_gateway_advisor/ingress/messages.py`  | `body` / request fields      | FastAPI request JSON -> `MessagesRequest.model_validate` | Yes                         | FLOWING      |
| `src/llm_gateway_advisor/services/messages.py` | `route` / `adapter_response` | `settings.routes[body.model]` and `adapter.complete()`   | Yes on happy path           | FLOWING      |
| `src/llm_gateway_advisor/app.py`               | `app.state.settings.routes`  | `load_settings()` default path                           | No; empty routes by default | DISCONNECTED |

### Behavioral Spot-Checks

| Behavior                                | Command                                                                                                                                                                                                                                                                       | Result                                                | Status |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------- | ------ |
| Phase 1 pytest suite                    | `cd /home/seven/data/coding/projects/seven/llm-gateway-advisor && python -m pytest tests/test_config_settings.py tests/test_adapter_boundary.py tests/test_messages_contract.py tests/test_auth_and_errors.py tests/test_fake_provider.py tests/test_logging_redaction.py -q` | `22 passed in 0.13s`                                  | PASS   |
| Default app startup route loading       | `cd /home/seven/data/coding/projects/seven/llm-gateway-advisor && PYTHONPATH=src python - <<'PY' ... create_app(); print(app.state.settings.routes) ... PY`                                                                                                                   | Printed `{}`                                          | FAIL   |
| Provider contract failure normalization | `cd /home/seven/data/coding/projects/seven/llm-gateway-advisor && PYTHONPATH=src python - <<'PY' ... adapter returns only tool_use block ... PY`                                                                                                                              | Raised Pydantic `ValidationError` for empty `content` | FAIL   |

### Probe Execution

| Probe                          | Command | Result                                                  | Status |
| ------------------------------ | ------- | ------------------------------------------------------- | ------ |
| None documented for this phase | N/A     | No `scripts/*/tests/probe-*.sh` paths found for Phase 1 | SKIP   |

### Requirements Coverage

| Requirement | Source Plan                | Description                | Status    | Evidence                                                                                        |
| ----------- | -------------------------- | -------------------------- | --------- | ----------------------------------------------------------------------------------------------- |
| R1          | 01-01, 01-02, 01-04        | Anthropic Messages ingress | SATISFIED | `src/llm_gateway_advisor/ingress/messages.py` exposes `POST /v1/messages`; green contract tests |
| R2          | 01-01, 01-02, 01-04        | non-streaming path         | SATISFIED | `MessagesRequest.stream=False`, fake-provider success path, green tests                         |
| R4          | 01-01, 01-02, 01-03, 01-04 | unified error mapping      | BLOCKED   | Many paths normalized, but provider-contract edge leaks uncaught validation error               |
| R13         | 01-01, 01-02, 01-03, 01-04 | provider adapter boundary  | SATISFIED | `ProviderAdapter`, `FakeProviderAdapter`, service uses adapter seam                             |
| R21         | 01-01, 01-02, 01-03, 01-04 | structured observability   | SATISFIED | `observability/logging.py`; redaction tests green                                               |
| R23         | 01-01, 01-02, 01-03, 01-04 | fake provider/test double  | SATISFIED | `adapters/fake.py`, JSON fixtures, fake-provider tests green                                    |

Orphaned requirements for Phase 1: none found beyond the declared phase mapping in `.planning/REQUIREMENTS.md`.

### Anti-Patterns Found

| File                                           |    Line | Pattern                                       | Severity | Impact                                                                          |
| ---------------------------------------------- | ------: | --------------------------------------------- | -------- | ------------------------------------------------------------------------------- |
| `src/llm_gateway_advisor/app.py`               |      21 | Default `load_settings()` with no path        | BLOCKER  | App starts with empty routes, breaking configured alias flow                    |
| `src/llm_gateway_advisor/services/messages.py` | 109-113 | Filters to text blocks without pre-validation | BLOCKER  | Provider contract edge escapes normalized error envelope                        |
| `src/llm_gateway_advisor/ingress/messages.py`  |   84-85 | Exact `Bearer` string comparison              | WARNING  | Lowercase `bearer` scheme is rejected despite case-insensitive HTTP auth scheme |
| `src/llm_gateway_advisor/ingress/messages.py`  |      94 | Hard-coded `/v1/messages`                     | WARNING  | Documented `ingress.path` config is unused                                      |

### Human Verification Required

### 1. PyPI package legitimacy checkpoint evidence

**Test:** 确认 `pydantic`、`httpx`、`structlog`、`uvicorn` 在依赖安装前的人类审批记录。  
**Expected:** 有明确审批证据，而不是仅 SUMMARY 自述。  
**Why human:** 代码和测试无法证明审批动作发生过。

### Gaps Summary

该阶段的大部分骨架已经存在，而且注入式测试路径可以通过：入口、fake provider、adapter boundary、日志脱敏都能在受控测试环境中工作。但按目标倒推，阶段目标并未完全达成，因为两个必须具备的真值仍然失败：

1. 默认启动的应用没有加载任何实际路由配置，意味着“带 provider config 的网关 skeleton”在正常启动路径下不可用。
2. 统一错误包络并未覆盖 provider contract edge case；当 adapter 返回不含 text block 的响应时，会泄漏为未归一化的内部异常路径，而不是 `provider_contract_error`。

另外，代码评审中的两个 critical finding 与本次实测结果一致，不能忽略为 advisory-only。

---

_Verified: 2026-06-01T07:51:03Z_  
_Verifier: Claude (gsd-verifier)_
