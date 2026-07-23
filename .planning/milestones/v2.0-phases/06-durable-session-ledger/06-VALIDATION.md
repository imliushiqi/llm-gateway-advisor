---
phase: 6
slug: durable-session-ledger
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-07-23
---

# Phase 6 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (uv-managed venv, test-local asyncio hook in tests/conftest.py) |
| **Config file** | pyproject.toml + tests/conftest.py |
| **Quick run command** | `uv run pytest -q tests/ -x` |
| **Full suite command** | `uv run pytest -q` |
| **Estimated runtime** | ~20 seconds |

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
| store-port | TBD | TBD | PERS-01 | — | async SessionStore + memory/sqlite backends | unit | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| recovery | TBD | TBD | PERS-02 | — | restart/reopen 恢复 usage/预算累计 | integration | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| redaction | TBD | TBD | PERS-03 | T-06-01 | 落盘无 raw headers/secrets；schema versioned | unit | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| cli-inspect | TBD | TBD | PERS-04 | — | CLI 列表/汇总输出 redacted | unit | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] 新增 ledger store 测试文件（per-test temp DB + 显式 cleanup，网络无关）。
- [ ] aiosqlite 依赖加入 pyproject（唯一新增运行时依赖）。

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| （无） | — | — | 本 phase 全部可自动验证 |
