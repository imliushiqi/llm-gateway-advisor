---
phase: 9
slug: openai-chat-completions-ingress
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-07-23
---

# Phase 9 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (uv-managed venv, test-local asyncio hook) |
| **Config file** | pyproject.toml + tests/conftest.py |
| **Quick run command** | `uv run pytest -q tests/ -x` |
| **Full suite command** | `uv run pytest -q` |
| **Estimated runtime** | ~35 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest -q tests/ -x`
- **After every plan wave:** Run `uv run pytest -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 40 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| baseline | all | all | (invariant) | — | 冻结 baseline 原样通过 | integration | `uv run pytest -q` | ✅ | ⬜ pending |
| non-stream | TBD | TBD | OAI-01 | — | choices/finish_reason/usage 协议正确 | golden fixture | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| sse-stream | TBD | TBD | OAI-02 | — | delta/terminal/[DONE]/include_usage 顺序正确 | golden fixture | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| tool-roundtrip | TBD | TBD | OAI-03 | — | tool_calls 分片/多调用 + role:tool 可逆映射 | golden fixture | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| advisor-flow | TBD | TBD | OAI-04 | — | advisor 全链路共享 orchestration 核心 | golden stream test | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |
| error-shape | TBD | TBD | OAI-05 | T-09-01 | OpenAI error object / terminal frame；无 Anthropic 泄漏；budget 429 渲染 | negative + golden | `uv run pytest -q tests/` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] OpenAI golden fixture 集（multi-tool-call、fragmented args、content:null、usage-only final chunk、terminal ordering、[DONE]、budget 429、mid-stream cutoff）。
- [ ] 现有 fake provider replay 复用。

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| （无） | — | — | 全部 fixture-first 自动验证 |
