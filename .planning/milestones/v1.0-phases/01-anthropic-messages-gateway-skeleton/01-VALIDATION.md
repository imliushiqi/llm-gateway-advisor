---
phase: 01
slug: anthropic-messages-gateway-skeleton
status: approved
nyquist_compliant: true
wave_0_complete: true
created: 2026-06-02
---

# Phase 01 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property               | Value                                                                                                                                                                                                                                                                                                  |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Framework**          | pytest                                                                                                                                                                                                                                                                                                 |
| **Config file**        | `pyproject.toml`                                                                                                                                                                                                                                                                                       |
| **Quick run command**  | `python -m pytest tests/test_messages_contract.py tests/test_auth_and_errors.py -q`                                                                                                                                                                                                                    |
| **Full suite command** | `python -m pytest tests/test_config_settings.py tests/test_adapter_boundary.py tests/test_messages_contract.py tests/test_auth_and_errors.py tests/test_fake_provider.py tests/test_logging_redaction.py tests/test_phase01_boundary_non_streaming.py tests/test_phase01_observability_contract.py -q` |
| **Estimated runtime**  | ~3 seconds                                                                                                                                                                                                                                                                                             |

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest tests/test_messages_contract.py tests/test_auth_and_errors.py -q`
- **After every plan wave:** Run `python -m pytest tests/test_config_settings.py tests/test_adapter_boundary.py tests/test_messages_contract.py tests/test_auth_and_errors.py tests/test_fake_provider.py tests/test_logging_redaction.py tests/test_phase01_boundary_non_streaming.py tests/test_phase01_observability_contract.py -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 3 seconds

---

## Per-Task Verification Map

| Task ID  | Plan  | Wave | Requirement  | Threat Ref | Secure Behavior                                                                                             | Test Type   | Automated Command                                                                                                                                            | File Exists | Status   |
| -------- | ----- | ---- | ------------ | ---------- | ----------------------------------------------------------------------------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------- | -------- |
| 01-01-T2 | 01-01 | 1    | R1           | —          | Default route alias loads usable gateway configuration                                                      | unit        | `python -m pytest tests/test_config_settings.py -q`                                                                                                          | ✅          | ✅ green |
| 01-01-T3 | 01-01 | 1    | R13          | —          | Provider adapter boundary stays opaque to ingress callers                                                   | unit        | `python -m pytest tests/test_adapter_boundary.py -q`                                                                                                         | ✅          | ✅ green |
| 01-02-T2 | 01-02 | 2    | R1, R2       | —          | `POST /v1/messages` non-stream path returns Anthropic-compatible JSON                                       | integration | `python -m pytest tests/test_messages_contract.py tests/test_phase01_boundary_non_streaming.py -q`                                                           | ✅          | ✅ green |
| 01-02-T2 | 01-02 | 2    | R4           | —          | Missing auth, validation, and unsupported feature paths serialize one sanitized error envelope              | integration | `python -m pytest tests/test_auth_and_errors.py -q`                                                                                                          | ✅          | ✅ green |
| 01-03-T2 | 01-03 | 3    | R23          | —          | Fake provider replays checked-in fixtures without network calls                                             | unit        | `python -m pytest tests/test_fake_provider.py -q`                                                                                                            | ✅          | ✅ green |
| 01-03-T3 | 01-03 | 3    | R21          | —          | Structured observability logs request/provider/error events with redaction guarantees                       | integration | `python -m pytest tests/test_logging_redaction.py tests/test_phase01_observability_contract.py -q`                                                           | ✅          | ✅ green |
| 01-04-T1 | 01-04 | 4    | R1, R2, R13  | —          | Non-stream request path uses `complete()` and never hits `stream()` on the Phase 01 compatibility path      | integration | `python -m pytest tests/test_phase01_boundary_non_streaming.py -q`                                                                                           | ✅          | ✅ green |
| 01-04-T2 | 01-04 | 4    | R4, R21, R23 | —          | Gateway service preserves sanitized failures, observability, and fixture-backed adapter behavior end-to-end | integration | `python -m pytest tests/test_auth_and_errors.py tests/test_logging_redaction.py tests/test_fake_provider.py tests/test_phase01_observability_contract.py -q` | ✅          | ✅ green |
| 01-05-T1 | 01-05 | 5    | R1           | —          | Startup configuration resolves configured alias routing without injected settings                           | unit        | `python -m pytest tests/test_config_settings.py -q`                                                                                                          | ✅          | ✅ green |
| 01-05-T2 | 01-05 | 5    | R4           | —          | Provider contract failures normalize into the gateway error envelope                                        | integration | `python -m pytest tests/test_auth_and_errors.py -q`                                                                                                          | ✅          | ✅ green |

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
- [x] Feedback latency < 3s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** approved 2026-06-02
