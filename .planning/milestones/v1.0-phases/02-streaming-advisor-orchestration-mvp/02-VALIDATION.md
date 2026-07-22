---
phase: 02
slug: streaming-advisor-orchestration-mvp
status: approved
nyquist_compliant: true
wave_0_complete: true
created: 2026-06-02
---

# Phase 02 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property               | Value                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Framework**          | pytest                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| **Config file**        | `/home/seven/data/coding/projects/seven/llm-gateway-advisor/pyproject.toml`                                                                                                                                                                                                                                                                                                                      |
| **Quick run command**  | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_fixtures.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py -q` |
| **Full suite command** | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests -q`                                                                                                                                                                                                                                                                                                           |
| **Estimated runtime**  | ~1 second                                                                                                                                                                                                                                                                                                                                                                                                                                  |

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_fixtures.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py -q`
- **After every plan wave:** Run `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 1 second

---

## Per-Task Verification Map

| Task ID  | Plan | Wave | Requirement | Threat Ref | Secure Behavior                                                                                          | Test Type        | Automated Command                                                                                                                                                                                                                                                                                                                                                                                                                          | File Exists | Status   |
| -------- | ---- | ---- | ----------- | ---------- | -------------------------------------------------------------------------------------------------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------- | -------- |
| 02-01-01 | 01   | 1    | R3          | —          | Fake provider replays deterministic SSE event sequences offline for streaming verification.              | unit             | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_fixtures.py -q`                                                                                                                                                                                                                                                                                | ✅          | ✅ green |
| 02-01-01 | 01   | 1    | R22         | —          | Checked-in golden streaming fixtures exist and execute locally without network access.                   | unit             | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_fixtures.py -q`                                                                                                                                                                                                                                                                                | ✅          | ✅ green |
| 02-02-01 | 02   | 2    | R5          | —          | Gateway injects advisor tool definition before executor streaming request.                               | integration      | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py -q`                                                                                                                                                                                                                                                                                | ✅          | ✅ green |
| 02-02-01 | 02   | 2    | R6          | —          | Gateway recognizes advisor tool_use blocks, accumulates tool input, and intercepts for orchestration.    | unit             | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py -q`                                                                                                                                                                                                                                                                             | ✅          | ✅ green |
| 02-02-01 | 02   | 2    | R7          | —          | Stream pauses for advisor subcall, injects result or error, then resumes client-visible executor stream. | unit/integration | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py -q`                                                                                                                                       | ✅          | ✅ green |
| 02-02-01 | 02   | 2    | R8          | —          | Advisor subcall runs non-streaming and yields injected tool_result tied to the triggering tool_use_id.   | unit/integration | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py -q`                                                                                                                                       | ✅          | ✅ green |
| 02-02-02 | 02   | 2    | R3          | T-02-01    | `POST /v1/messages` with `stream=true` returns SSE response and consumable event stream.                 | integration      | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_auth_and_errors.py -q`                                                                                                                                             | ✅          | ✅ green |
| 02-02-02 | 02   | 2    | R9          | T-02-01    | Client-visible SSE ordering and block indices remain valid after advisor result injection.               | integration      | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py -q`                                                                                                                                                                                                                                                                                | ✅          | ✅ green |
| 02-03-01 | 03   | 3    | R3          | T-02-01    | Golden SSE contract test proves public streaming behavior end to end.                                    | integration      | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py -q`                                                                                                                                                                                                                                                                                | ✅          | ✅ green |
| 02-03-01 | 03   | 3    | R5          | —          | Hold/resume SSE contract includes gateway-driven advisor tool flow.                                      | integration      | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py -q`                                                                                                                                                                                                                                                                                | ✅          | ✅ green |
| 02-03-01 | 03   | 3    | R7          | —          | Failure and resume paths remain client-visible and complete with `message_stop`.                         | integration      | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py -q`                                                                                                                                                                                                                                                                                | ✅          | ✅ green |
| 02-03-01 | 03   | 3    | R8          | —          | Injected tool_result appears after advisor tool_use stop and before resumed text.                        | integration      | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py -q`                                                                                                                                                                                                                                                                                | ✅          | ✅ green |
| 02-03-01 | 03   | 3    | R9          | —          | Event ordering invariants and sequential block indices are asserted against golden fixtures.             | integration      | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py -q`                                                                                                                                                                                                                                                                                | ✅          | ✅ green |
| 02-03-02 | 03   | 3    | R6          | —          | State-machine unit tests prove interception, partial JSON accumulation, and malformed JSON fallback.     | unit             | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py -q`                                                                                                                                                                                                                                                                             | ✅          | ✅ green |
| 02-03-02 | 03   | 3    | R7          | —          | State-machine unit tests prove hold/result/resume and error continuation semantics.                      | unit             | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py -q`                                                                                                                                                                                                                                                                             | ✅          | ✅ green |
| 02-03-02 | 03   | 3    | R8          | —          | State-machine unit tests prove advisor result injection and non-advisor pass-through behavior.           | unit             | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py -q`                                                                                                                                                                                                                                                                             | ✅          | ✅ green |
| 02-03-02 | 03   | 3    | R22         | —          | Golden protocol behavior is enforced by checked-in contract and orchestration tests.                     | unit/integration | `python -m pytest /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_fixtures.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py -q` | ✅          | ✅ green |

_Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky_

---

## Wave 0 Requirements

Existing infrastructure covers all phase requirements.

---

## Manual-Only Verifications

All phase behaviors have automated verification.

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 1s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** approved 2026-06-02

## Audit Trail

- 2026-06-02: Nyquist audit reconstructed Phase 02 requirement-to-test coverage from plan and summary artifacts, read supporting source/tests for evidence, ran focused Phase 02 pytest targets, and ran the full pytest suite. All audited requirements R3, R5, R6, R7, R8, R9, and R22 were verified as COVERED.
