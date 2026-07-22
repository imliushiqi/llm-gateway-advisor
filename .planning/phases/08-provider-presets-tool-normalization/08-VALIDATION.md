---
phase: 8
slug: provider-presets-tool-normalization
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-07-23
---

# Phase 8 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (uv-managed venv, test-local asyncio hook) |
| **Config file** | pyproject.toml + tests/conftest.py |
| **Quick run command** | `uv run pytest -q tests/ -x` |
| **Full suite command** | `uv run pytest -q` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest -q tests/ -x`
- **After every plan wave:** Run `uv run pytest -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| baseline | all | all | (invariant) | — | 冻结 baseline 原样通过 | integration | `uv run pytest -q` | ✅ | ⬜ pending |
| adapter-config | TBD | TBD | PROV-01 | T-08-01 | adapter 实际消费 validated base_url/api_key_env | unit | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| tool-normalize | TBD | TBD | PROV-01 | — | OpenAI tool-call 流事件归一化为 canonical，驱动 advisor 拦截 | fake-provider replay | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| presets | TBD | TBD | PROV-02 | T-08-02 | DeepSeek/OpenRouter/GLM 版本化 preset + capability 声明 | unit + validate-config | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| capability-matrix | TBD | TBD | PROV-03 | — | per-preset matrix fixtures；缺能力 registry fail-closed | negative tests | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] per-preset fake-provider fixture 集（stream / non-stream / tool-call / usage / error）。
- [ ] LiteLLM streaming tool-call chunk 形态 fixtures（分片 arguments、多 tool-call）。

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| （无） | — | — | 全部 fixture-first 自动验证；真实 provider 连通性属 out-of-band |
