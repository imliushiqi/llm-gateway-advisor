---
phase: 4
slug: hardening-claude-code-acceptance
status: ready
nyquist_compliant: true
wave_0_complete: true
created: 2026-06-03
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property               | Value                                                                                                                      |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| **Framework**          | pytest 9.0.3                                                                                                               |
| **Config file**        | `pyproject.toml` (`[tool.pytest.ini_options]`, `pythonpath = ["src"]`)                                                     |
| **Quick run command**  | `uv run --extra dev pytest tests/test_auth_and_errors.py tests/test_logging_redaction.py tests/test_config_settings.py -q` |
| **Full suite command** | `uv run --extra dev pytest -q`                                                                                             |
| **Estimated runtime**  | ~30 seconds                                                                                                                |

---

## Sampling Rate

- **After every task commit:** Run `uv run --extra dev pytest tests/test_auth_and_errors.py tests/test_logging_redaction.py tests/test_config_settings.py -q`
- **After every plan wave:** Run `uv run --extra dev pytest -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID  | Plan | Wave | Requirement   | Threat Ref | Secure Behavior                                                                                                                                      | Test Type        | Automated Command                                                                                                                         | File Exists   | Status     |
| -------- | ---- | ---- | ------------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ------------- | ---------- |
| 04-01-01 | 01   | 1    | R16, R18      | T-04-01    | Only allowlisted auth/headers reach provider boundary; request-time provider target overrides are rejected                                           | unit/integration | `uv run --extra dev pytest tests/test_auth_and_errors.py tests/test_config_settings.py tests/test_adapter_registry.py -q`                 | ✅ extend     | ⬜ pending |
| 04-02-01 | 02   | 1    | R4, R17, R21  | T-04-02    | Errors remain gateway-owned and diagnostics are redacted across logs/errors/observability fields                                                     | unit/integration | `uv run --extra dev pytest tests/test_auth_and_errors.py tests/test_logging_redaction.py tests/test_phase01_observability_contract.py -q` | ✅ extend     | ⬜ pending |
| 04-03-01 | 03   | 2    | R24, R18      | T-04-03    | Dry-run config validation checks route/provider/base_url/model invariants without network calls                                                      | unit/CLI         | `uv run --extra dev pytest tests/test_config_dry_run.py tests/test_config_settings.py -q`                                                 | ❌ W0         | ⬜ pending |
| 04-04-01 | 04   | 2    | R22, R25, R20 | T-04-04    | Claude Code smoke path is documented, aligned to `/v1/messages`, and includes safe failure validation without regressing usage metadata expectations | contract/docs    | `uv run --extra dev pytest tests/test_messages_contract.py tests/test_streaming_contract.py tests/test_usage_aggregation.py -q`           | ✅ + docs add | ⬜ pending |

_Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky_

---

## Wave 0 Requirements

- [ ] `tests/test_config_dry_run.py` — add R24 dry-run success/failure and no-network coverage
- [ ] Extend `tests/test_auth_and_errors.py` — add forwarded allowlist and normalized error coverage
- [ ] Extend `tests/test_logging_redaction.py` — add nested provider fragments and URL query-parameter redaction
- [ ] Extend `tests/test_config_settings.py` — add static route/provider/model/base_url invariant coverage
- [ ] `docs/claude-code-smoke.md` — add setup, non-stream, streaming/advisor, and safe failure-path checklist

---

## Manual-Only Verifications

| Behavior                                                                                | Requirement | Why Manual                                                                                                        | Test Instructions                                                                                                                                                                                    |
| --------------------------------------------------------------------------------------- | ----------- | ----------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Claude Code points at the local gateway using the correct custom endpoint configuration | R25         | Official docs for exact endpoint syntax were unavailable during research; local operator confirmation is required | Follow `docs/claude-code-smoke.md`, verify exact Claude Code endpoint configuration syntax, then run one non-stream request, one streaming/advisor request, and one expected safe failure-path check |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all missing references
- [x] No watch-mode flags
- [x] Feedback latency < 30s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** approved 2026-06-03
