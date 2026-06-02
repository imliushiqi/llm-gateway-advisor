---
phase: 02-streaming-advisor-orchestration-mvp
slug: streaming-advisor-orchestration-mvp
status: open
threats_open: 1
asvs_level: 1
created: 2026-06-02
register_authored_at_plan_time: false
mode: retroactive-stride
---

# Phase 02 — Security

> Per-phase security contract: retroactive STRIDE register, accepted risks, and audit trail for the streaming advisor orchestration MVP.

---

## Trust Boundaries

| Boundary                                  | Description                                                                                                     | Data Crossing                                                                                                                                |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| HTTP ingress `/v1/messages`               | Client-controlled Messages request reaches gateway route handler; `stream=true` now opens an SSE response path. | Authorization header, model alias, messages, system, stream flag, generation controls, optional client `tools` field for streaming requests. |
| Gateway route config to provider adapters | Client model alias is resolved to configured executor/advisor provider endpoints.                               | Opaque alias converted to provider/model identifiers and adapter objects.                                                                    |
| Executor stream to gateway orchestration  | Provider adapter yields normalized `AdapterStreamEvent` objects consumed by `orchestrate_stream`.               | Stream event names, block indices, deltas, tool-use IDs, usage metadata.                                                                     |
| Gateway to advisor subcall                | Advisor tool invocation causes a gateway-owned non-streaming advisor request.                                   | Accumulated advisor tool JSON, question text, request ID, advisor model route.                                                               |
| Gateway to client SSE                     | Gateway serializes normalized stream events into EventSourceResponse frames.                                    | Public Anthropic-compatible SSE event names and sanitized payload dictionaries.                                                              |
| Local fake fixture replay                 | Test-only fake provider loads checked-in JSON fixtures from configured fixture directories.                     | Fixture IDs and fixture JSON event/response content.                                                                                         |
| Structured logs                           | Gateway logs request/advisor lifecycle and errors.                                                              | Request IDs, route aliases, status/error types, advisor tool IDs.                                                                            |

---

## Threat Register

| Threat ID | Category               | Component                                   | Disposition | Mitigation                                                                                                                                                                                  | Status |
| --------- | ---------------------- | ------------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| T-02-01   | Spoofing               | `POST /v1/messages` streaming branch        | mitigate    | Enforce configured gateway bearer token before validation and before the `body.stream` branch can create `EventSourceResponse`.                                                             | closed |
| T-02-02   | Tampering              | Request schema and streaming tools handling | mitigate    | Forbid unknown schema fields, reject unsupported fields, ignore client-supplied `tools` during streaming validation, and inject only the gateway-owned advisor tool into executor metadata. | closed |
| T-02-03   | Repudiation            | Streaming request/advisor lifecycle         | mitigate    | Emit structured `request.start`, `request.end`, `advisor.hold`, `advisor.result`, and `advisor.resume` events with request/tool correlation.                                                | closed |
| T-02-04   | Information Disclosure | Client-visible SSE stream                   | mitigate    | Filter internal advisor orchestration marker events before SSE serialization; tests assert marker absence.                                                                                  | closed |
| T-02-05   | Information Disclosure | Advisor/provider failure handling and logs  | mitigate    | Convert advisor subcall failures to generic `tool_result` errors; gateway error envelopes and logs avoid raw provider/prompt/secret disclosure through redaction/sanitized error types.     | closed |
| T-02-06   | Denial of Service      | Long-lived SSE streaming path               | mitigate    | Expected stream resource controls: disconnect cancellation, stream timeout/deadline, rate/concurrency limit, or equivalent bounded lifetime/backpressure control.                           | open   |
| T-02-07   | Elevation of Privilege | Provider/model route selection              | mitigate    | Treat client `model` as opaque route alias; resolve executor/advisor providers from server config and adapter registry rather than accepting provider/model identifiers directly.           | closed |
| T-02-08   | Tampering              | Advisor tool input accumulation             | mitigate    | Catch malformed accumulated advisor JSON and resume executor stream without advisor subcall or injected result.                                                                             | closed |
| T-02-09   | Tampering              | Test fake fixture file access               | mitigate    | Resolve fake streaming fixtures by fixture ID over `*.json` files in the configured fixture directory, not by client-controlled path.                                                       | closed |

_Status: open · closed_
_Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party)_

---

## Threat Verification

| Threat ID | Category               | Disposition | Evidence                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| --------- | ---------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| T-02-01   | Spoofing               | mitigate    | `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:143-153` defines `_require_gateway_auth`; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:170-194` calls it before validation and before the streaming branch; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_auth_and_errors.py:58-80` verifies configured token enforcement.                                                                                                                                                                                  |
| T-02-02   | Tampering              | mitigate    | `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:60-71` sets the request schema; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:172-184` rejects unsupported fields and removes streaming client `tools` before validation; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:89-104` defines the gateway-owned advisor tool; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:234-246` injects it into executor metadata. |
| T-02-03   | Repudiation            | mitigate    | `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:192-198` logs request start/end around streaming/non-streaming handling; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/observability/logging.py:14-16` declares advisor lifecycle event constants; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/streaming.py:178-196` logs hold/result/resume with request and tool-use IDs.                                                                                                                              |
| T-02-04   | Information Disclosure | mitigate    | `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/streaming.py:96-97` defines internal marker names; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/streaming.py:144-147` drops them before yielding client-visible events; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py:127-133` verifies marker absence in SSE output.                                                                                                                                                                                       |
| T-02-05   | Information Disclosure | mitigate    | `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/streaming.py:100-113` emits generic advisor failure text and `is_error`; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/errors.py:71-111` converts adapter errors to sanitized envelopes; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/observability/logging.py:30-81` redacts prompt/secret-bearing log fields.                                                                                                                                                       |
| T-02-06   | Denial of Service      | mitigate    | OPEN: searched `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py`, `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/streaming.py`, `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/config/settings.py`, and `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py`; no `is_disconnected`, timeout/deadline, rate/concurrency limit, or equivalent bounded stream control was found.                                                                                        |
| T-02-07   | Elevation of Privilege | mitigate    | `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/config/settings.py:63-77` validates and resolves route aliases; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:213-226` resolves executor/advisor adapters from server config; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py:234-259` builds provider requests from configured route models.                                                                                                                                                     |
| T-02-08   | Tampering              | mitigate    | `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/streaming.py:47-51` parses accumulated JSON; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/streaming.py:181-188` catches `json.JSONDecodeError`, skips advisor subcall, and resumes streaming; `/home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_advisor_orchestration.py:173-183` verifies graceful malformed JSON fallback.                                                                                                                                                          |
| T-02-09   | Tampering              | mitigate    | `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/adapters/fake.py:128-136` loads only `*.json` fixtures in the configured fixture directory and matches on `fixture_id`, avoiding direct path use.                                                                                                                                                                                                                                                                                                                                                                                                                   |

---

## Summary Threat Flags Incorporated

| Source                                                                                                                                | Flag                                                                                                                                                  | Mapping                                                              |
| ------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.planning/phases/02-streaming-advisor-orchestration-mvp/02-01-SUMMARY.md` | None - offline fixture replay/tests only.                                                                                                             | Covered by T-02-09 for fixture trust boundary; no unregistered flag. |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.planning/phases/02-streaming-advisor-orchestration-mvp/02-02-SUMMARY.md` | `threat_flag: streaming_network_surface` in `/home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py`. | Mapped to T-02-01, T-02-02, T-02-04, T-02-05, T-02-06, T-02-07.      |
| `/home/seven/data/coding/projects/seven/llm-gateway-advisor/.planning/phases/02-streaming-advisor-orchestration-mvp/02-03-SUMMARY.md` | None - tests and hardening only.                                                                                                                      | No unregistered flag.                                                |

### Unregistered Flags

No unregistered summary threat flags. The Plan 02 `streaming_network_surface` flag is registered above and includes one open DoS mitigation gap.

---

## Accepted Risks Log

No accepted risks.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By               |
| ---------- | ------------- | ------ | ---- | -------------------- |
| 2026-06-02 | 9             | 8      | 1    | gsd-security-auditor |

---

## Verification Commands

| Command                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | Result                                                                                                |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `find /home/seven/data/coding/projects/seven/llm-gateway-advisor/.claude/skills /home/seven/data/coding/projects/seven/llm-gateway-advisor/.agents/skills -maxdepth 1 -mindepth 1 -type d 2>/dev/null \| sort`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | No project skills directories found.                                                                  |
| `grep -R -n -E "_require_gateway_auth\|if body\\.stream\|EventSourceResponse\|_is_internal_marker\|Malformed advisor tool input\|Advisor request failed\|EVENT_ADVISOR_HOLD\|EVENT_ADVISOR_RESULT\|EVENT_ADVISOR_RESUME\|model_config = ConfigDict\\(extra=\\\"forbid\\\"\\)\|validation_body\\.pop\\(\\\"tools\\\"\|metadata=\\{\\\"tools\\\": \\[_advisor_tool_definition\\(\\)\\]\\}\|route = settings\\.routes\\[body\\.model\\]\|adapters\\[route\\.(executor\|advisor)\\.provider\\]\|gateway_token\|redact_value\|SENSITIVE_KEY_PARTS\|fixture_dir\\.glob\|fixture_id" /home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_auth_and_errors.py \| sort` | Found mitigation evidence for T-02-01, T-02-02, T-02-03, T-02-04, T-02-05, T-02-07, T-02-08, T-02-09. |
| `grep -R -n -E "is_disconnected\|timeout\|Timeout\|rate_limit\|rate limit\|Semaphore\|CapacityLimiter\|cancel\|disconnect\|max_tokens.*le\|Field\\(.*le=" /home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/ingress/messages.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/services/streaming.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/src/llm_gateway_advisor/config/settings.py /home/seven/data/coding/projects/seven/llm-gateway-advisor/tests/test_streaming_contract.py \|\| true`                                                                                                                                                                                                                                                                         | No SSE resource exhaustion control evidence found; T-02-06 remains open.                              |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [ ] `threats_open: 0` confirmed
- [ ] `status: verified` set in frontmatter

**Approval:** pending - open threat T-02-06 blocks phase shipment under `block_on: open`.
