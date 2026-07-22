---
phase: 5
slug: shared-gateway-seam
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-07-23
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (uv-managed venv) |
| **Config file** | pyproject.toml + tests/conftest.py |
| **Quick run command** | `uv run pytest -q tests/ -x` |
| **Full suite command** | `uv run pytest -q` |
| **Estimated runtime** | ~15 seconds |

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
| (由 planner 填充具体任务映射；核心不变量如下) | | | | | | | | | |
| baseline | all | all | SEAM-02 | — | 168-test golden baseline 原样通过 | integration | `uv run pytest -q` | ✅ | ⬜ pending |
| seam-contract | TBD | TBD | SEAM-01 | — | 业务工作流不暴露 Anthropic wire shape | unit | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] Existing infrastructure covers the frozen 168-test baseline（无需新框架安装）。
- [ ] 新增 seam 契约测试文件由 plan 任务创建（`tests/` 下，遵循既有 fixture-first 约定）。

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| （无） | — | — | 本 phase 为行为等价重构，全部可自动验证 |
