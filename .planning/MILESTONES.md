# Project Milestones: llm-gateway-advisor

## v2.0 v2.0 (Shipped: 2026-07-23)

**Phases completed:** 7 phases, 23 plans, 46 tasks

**Key accomplishments:**

- Archived v1.0 golden fixtures are again executable, and immutable protocol-neutral gateway request, response, and stream-event contracts now protect the future shared workflow boundary.
- Anthropic non-streaming requests now retain their existing JSON and error contracts while executing route resolution, adapter dispatch, usage aggregation, and safe ledger finalization through protocol-neutral `gateway.complete()`.
- Streaming route resolution, adapter capability gates, advisor orchestration, usage aggregation, and terminal ledger finalization now execute through protocol-neutral `gateway.stream()`, while Anthropic ingress only renders unchanged SSE frames.
- Immutable async session-storage contracts and a v1-compatible in-memory backend preserve body-only identity, FIFO eviction, and safe finalized-record handling.
- Pinned `aiosqlite` durable session storage now recovers generated gateway session IDs and aggregated token usage after reopen while versioning schema migrations and excluding raw secrets and payloads from SQLite rows.
- Configured SQLite session storage is now the application default, opened and closed by FastAPI lifespan while ingress and both successful terminal gateway paths await the shared async port.
- The existing argparse entrypoint now safely lists configured SQLite ledger sessions and reports one session’s cumulative observed usage without exposing lookup keys, raw records, or provider secrets.
- Default-disabled session token budgets now use conservative `max_tokens` reservations and idempotent per-provider-call settlement contracts without coupling policy to an ingress or provider.
- Session budgets now have an atomic, restart-safe authority that reserves every distinct provider dispatch once and settles it idempotently without freeing unknown usage.
- Shared gateway dispatch now reserves executor and advisor calls against durable session budgets, rejects preflight overages with `budget_exceeded`, and turns observed stream exhaustion into one final Anthropic error frame.
- OpenAI-compatible provider calls now use their validated LiteLLM endpoint and selected credential source while non-stream and fragmented tool-call streams normalize into canonical advisor-interceptable events.
- DeepSeek, OpenRouter, and GLM now have immutable v1 endpoint, authentication-reference, model-alias, and capability contracts that offline validation resolves before any adapter or provider interaction.
- DeepSeek, OpenRouter, and GLM presets now have offline replay evidence, and selected-preset capability gates reject unsupported tool or usage streams before adapter/provider dispatch.
- OpenAI multi-tool history now maps losslessly into the canonical transcript, while the shared gateway retains client tools and reserves one advisor tool for orchestration.
- A strict `/v1/chat/completions` translator now executes through the shared gateway and returns fixture-backed OpenAI completion, tool-call, usage, authentication, validation, and budget-preflight contracts.
- The OpenAI ingress now turns shared gateway stream events into fixture-locked `chat.completion.chunk` SSE frames with dense tool indices, optional terminal usage, literal `[DONE]`, and transparent advisor hold/resume.
- Started OpenAI Chat Completions streams now turn shared budget exhaustion into exactly one sanitized `budget_exceeded` error chunk and close without any success completion marker.
- Frozen AdvisorSchemaPolicy preserves the legacy behavioral descriptor while defining a locally validated, gateway-owned strict high_fidelity custom-tool subset and fail-closed operator configuration.
- A settings-selected AdvisorSchemaPolicy now injects one reserved advisor through the shared stream and renders it as native Anthropic custom or OpenAI function tools without forking orchestration.
- Additive advisor-tool-schema/v1 high_fidelity goldens now replay the same shared hold/result/resume lifecycle as behavioral mode through both Messages and Chat Completions ingress, with v1 fixtures cryptographically frozen.
- PEP 621 console packaging, importable gateway template discovery, and safe argparse init/serve command wiring for the existing real dual-ingress app.
- Package-owned Claude Messages acceptance replays minimal fixtures through Python-injected fake adapters and proves a local wheel runs offline from an empty directory.
- OpenCode now has a documented OpenAI-compatible local provider and a five-category fixture matrix over the real Chat Completions ingress, while the installed Claude Code smoke path remains regression-tested.

---

[Entries in reverse chronological order - newest first]

## v1.0 Advisor-Orchestrating Local Gateway (Shipped: 2026-07-23)

**Delivered:** 一个面向 Coding Agent 的本地 advisor-orchestrating gateway，对外提供 Anthropic Messages API-compatible 的 `POST /v1/messages`（non-streaming + SSE streaming 双路径），对内完成 executor/advisor 的 tool 注入、拦截、pause/hold、非流式子调用、result 回填与 stream 恢复，全程保持可消费的 SSE event order。

**Phases completed:** P0–P4 (5 v1 phases, 24 plans total)

**Key accomplishments:**

- 交付 streaming advisor orchestration MVP：`orchestrate_stream` 状态机（hold/result/resume）、`stream=true` SSE branch、advisor tool 注入与 `tool_result` 回填，golden contract tests 覆盖 happy path 与 malformed 输入等边界。
- 建立 canonical transcript + 多轮 advisor-history 一致性校验：frozen slotted transcript model、`validate_advisor_history` 在 provider 调用前执行、`invalid_transcript` 错误码，保证多轮 tool_use/tool_result 语义自洽。
- 落地两个真实 provider adapter（受 config + registry 双门保护）：`AnthropicAdapter` 为主、LiteLLM-backed `OpenAICompatibleAdapter` 为 feature flag 后的次级路径，均覆盖 complete/stream/capabilities/usage/error normalization。
- 收敛安全与治理边界：auth/header allowlist、中心化 secret redaction（含 nested provider fragments 与敏感 URL query）、config-owned provider target authority、`validate-config` dry-run CLI。
- 打通 fixture-first 测试闭环：Phase 0 golden YAML 作为 golden source（24-test baseline）钉死运行时 JSON fixture 的事件序列/ordering，fake provider replay 驱动全网络无关的 168 passed 测试；Claude Code smoke 经离线 launcher 复现（无需 live API key）。

**Stats:**

- 325 files changed, +31980 / −539 lines (whole-repo diff, root..ship)
- Python: ~6990 LOC (src ~3171 / tests ~3698 / scripts ~121) across 56 files
- 5 phases, 24 plans, 193 commits
- 69 days from first commit (2026-05-15 gsd init) to ship (2026-07-23)
- 168 tests passing, 1 external deprecation warning

**Git range:** `chron(gsd): init gsd` (ded97a8, 2026-05-15) → `docs(milestone): v1.0 re-audit passed` (88dde68, 2026-07-23)

**Audit:** passed — 25/25 requirements satisfied, 4/4 E2E flows pass, 1 accepted override (R25). See `.planning/milestones/v1.0-MILESTONE-AUDIT.md`.

**Known deferred items: 2** (see `.planning/STATE.md`)

- **R19 hard enforcement / cutoff：** v1 budget 闭环仅做 metadata-only aggregation（`enforcement_enabled=False`），硬性 cutoff 后置到 post-v1。
- **R25 三项 operator client-integration 确认项：** 真实 Claude Code CLI session、live `ANTHROPIC_API_KEY` 端到端、client-specific headers（out-of-band / non-blocking）。

**What's next:** Post-v1 Expansion (P5) — OpenAI ingress 兼容层、更多 Agent 首方验收、official advisor schema 高兼容、持久化 ledger、provider 矩阵扩展、打包发行（详见 `.planning/ROADMAP.md` P5 节与 REQUIREMENTS v2 candidates）。

---
