---
phase: 7
slug: hard-budget-enforcement
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-07-23
---

# Phase 7 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (uv-managed venv, test-local asyncio hook) |
| **Config file** | pyproject.toml + tests/conftest.py |
| **Quick run command** | `uv run pytest -q tests/ -x` |
| **Full suite command** | `uv run pytest -q` |
| **Estimated runtime** | ~25 seconds |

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
| config-gate | TBD | TBD | BUDG-01 | — | enforcement 默认关闭；validate-config 校验预算配置 | unit | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| preflight-429 | TBD | TBD | BUDG-02 | — | pre-stream 耗尽 → 429 + budget_exceeded（Anthropic shape） | integration | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| shared-settlement | TBD | TBD | BUDG-03 | T-07-01 | executor+advisor+retry 共享预算，幂等 settlement，无双计/漏计 | unit+fake-adapter matrix | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| midstream-cutoff | TBD | TBD | BUDG-04 | T-07-02 | 流中耗尽 → 停止调度 + 协议合法 terminal error frame + 结构化事件 | golden stream test | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] fake-adapter matrix fixtures：usage 正常 / 延迟 / 缺失 / retry 场景。
- [ ] 现有 SSE golden 测试基础设施复用（terminal error frame 断言）。

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| （无） | — | — | 本 phase 全部可自动验证 |
