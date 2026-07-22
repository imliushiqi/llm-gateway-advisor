# Pitfalls Research

**Domain:** 面向 Coding Agent 的本地、多协议、advisor-orchestrating 流式 LLM gateway（v2.0 增量）
**Researched:** 2026-07-23
**Confidence:** HIGH（既有仓库边界、OpenAI/aiosqlite/FastAPI 协议事实）；MEDIUM（各 agent 与 provider 的实际兼容子集须由离线 fixture 验收确认）

## Critical Pitfalls

### Pitfall 1: 将 OpenAI Chat Completions 当成 Anthropic Messages 的薄包装

**What goes wrong:**
新增的 `/v1/chat/completions` 把 OpenAI payload 伪装成 `MessagesRequest`、调用现有 Messages service，最后再改写 JSON。non-streaming 文本演示可能通过，但 tool loop、协议错误、session identity、usage、budget 和 SSE 会继续带有 Anthropic 语义。尤其会错误处理 `choices[].delta.tool_calls[]` 的 `index`、ID/name 的首次出现与后续 `function.arguments` 字符串片段，或者把多个 tool call 合并为一个。

**Why it happens:**
v1 的入口、服务和 stream setup 仍存在耦合；复用现有 route 看似最短路径。开发者也容易只用纯文本单 chunk fixture 验证，遗漏 OpenAI 的 `content: null`、多 choice/tool call、`role: tool` 回填和 `finish_reason`。

**How to avoid:**
先提取协议无关的 `GatewayRequest`、normalized result 和 normalized stream event，使 Anthropic 与 OpenAI 都是“wire → canonical transcript → shared workflow → wire”的翻译器。为 OpenAI 明确、逐字段实现 message role、`tool_call_id`、工具调用 ID/顺序、arguments fragment、`finish_reason`、usage 和错误 envelope 的映射；未支持的多模态/response-format 字段以 OpenAI-shaped error 拒绝，不能静默丢弃。内部 workflow 绝不产生 `choices`、`delta` 或 Anthropic event 名。

**Warning signs:**
- `chat_completions.py` 导入 `MessagesRequest`、`MessagesResponse` 或直接调用 HTTP handler。
- OpenAI stream fixture 只检查文本，不含至少两个并发 tool calls、分片 JSON arguments、`content: null` 与 `role: tool` 后续轮次。
- OpenAI client 收到 `event: content_block_delta`、`tool_use` 或内部 `advisor_hold` marker。
- 同一 canonical transcript 经两个 ingress 得到不同的 advisor interception 或 usage 总数。

**Phase to address:**
共享 gateway seam 与 Anthropic 回归基线阶段；随后在 OpenAI ingress 阶段以 non-stream、stream、tool loop 的 golden contracts 验证。

---

### Pitfall 2: 把已开始的 SSE 当作仍可返回 HTTP 4xx 的普通请求

**What goes wrong:**
预算、provider error 或 cancellation 在第一帧之后发生时，代码试图返回 JSON `429`/`500`，或突然断开并仍发送表示正常完成的 `[DONE]`。客户端已收到 HTTP 200，因而无法重新解释状态；Coding Agent 可能把不完整的 tool arguments 当作完成消息、重试整轮，造成重复调用和错误 transcript。

**Why it happens:**
非流式 error handler 被错误复用；“截止后返回 429”这一正确的 preflight 策略被误用到 mid-stream。不同 client 对 SSE error chunk 和 `[DONE]` 的解释也不完全一致。

**How to avoid:**
预算优先通过 dispatch 前的 reservation 拒绝，发送任何 SSE 前才可使用协议化 HTTP 429 + 稳定 `budget_exceeded` machine code。为每一个 ingress 定义、fixture 钉死已开始 stream 的 terminal contract：停止/关闭上游 iterator，持久化明确的 `budget_exceeded_mid_stream` 或 provider failure 状态，输出该协议的合法 terminal error/stop frame；只有在该 client contract 明确需要时才附加 `[DONE]`，绝不能把失败伪装成 `finish_reason: stop`。OpenAI 与 Anthropic serializer 必须完全分离。

**Warning signs:**
- stream generator 内抛 `HTTPException(429)`，或在 yield 后构造普通 JSON response。
- budget error 仍被计为 completed turn 或输出 `finish_reason: stop`。
- error/cutoff fixture 只验证 socket 关闭，没有验证终止帧顺序、ledger status 和一次性 settlement。
- agent 在失败后重复执行先前 tool call，或日志显示一个 request 有两次 terminal record。

**Phase to address:**
预算 policy/enforcement 阶段先定义 preflight/terminal contracts；OpenAI ingress 阶段再分别验收两种协议的 renderer。

---

### Pitfall 3: 用 process-local 或非原子 SQLite 写入实现“硬” session budget

**What goes wrong:**
两个同 session 请求同时读到尚余预算并同时向 executor/advisor 发起调用；重启后 reservation 消失；stream 结束和异常清理都结算一次，或都不结算。最终实际 spend 超限、usage 被重复统计，ledger 与用户看到的余额不一致。

**Why it happens:**
v1 的 `SessionLedger` 是进程内状态，适用于 metadata-only usage；简单地把 dict 序列化或在每次事件写 SQLite 并不提供“read remaining + reserve”的原子性。`aiosqlite` 虽避免阻塞 event loop，但单连接每个操作经共享队列执行，不会自动替应用定义 reservation 事务与幂等性。

**How to avoid:**
定义 async `SessionStore` port，使用 `MemorySessionStore` 保持离线测试，默认 `SQLiteSessionStore` 保存 schema version、session、finalized turn 和 reservation。以短事务原子执行 `resolve/create session + check remaining + reserve`；provider await 与 SSE yield 绝不位于事务中。用 request ID 作为 reservation/settlement idempotency key；正常完成结算实际 usage，失败/取消显式释放或按已知 usage 结算。启动时执行版本化 migration，FastAPI lifespan 负责 open/close；测试覆盖重启恢复、并发 reserve、重复 finalize、崩溃后未结算 reservation。

**Warning signs:**
- `await provider...` 或 async stream iteration 位于 SQLite transaction 内。
- ledger 的 `remaining` 由内存缓存决定，或没有 reservation status/request ID。
- `asyncio.gather()` 双请求 fixture 可突破同一 session 上限。
- DB 文件复制到新进程后 session/usage/budget 无法恢复，或 shutdown 期间出现未提交写入。

**Phase to address:**
先引入 async storage port 和 memory compatibility backend，再交付 SQLite migration/recovery；预算 enforcement 只能在此后开始。

---

### Pitfall 4: executor 与 advisor usage 混算、迟到 usage 或重试造成重复收费

**What goes wrong:**
仅统计最终 executor response，遗漏 advisor 子调用；既把 adapter final usage 又把 stream usage chunk 累加；provider 在最后一帧才给 usage 时，cutoff 判断太晚。异常后的 retry 复用原 reservation 却再次记账，或上游成功但本地持久化失败导致不确定 spend。

**Why it happens:**
usage extraction 目前属于 adapter 规范化职责，但 budget enforcement 是新 policy；二者若混在同一 accumulator，难以区分 observed、estimated、reserved 与 settled。streaming 和 non-streaming code path 常各自写总额。

**How to avoid:**
保持 `UsageAggregator` 只记录事实，`BudgetPolicy/Controller` 只根据 durable snapshot、reservation 和已观察 usage 决策。每个 provider call（executor、advisor、可能的重试）生成 stable call ID，usage record 标注 source、call ID、是否 final；对同一 call 的 provisional/final usage 做 replace 或 monotonic reconciliation，而不是盲加。reservation 以保守 max output/配置价格估计，final usage 才 settlement；usage 缺失时保留保守 charge 或明确标记 unknown，不能声称精确 hard limit。对 retry 设置总次数/总 reserved budget 上限，并在 ledger 写 retry reason。

**Warning signs:**
- 正常 advisor request 的 session spend 等于 executor spend。
- 一个 provider call 在 stream close 后 usage 翻倍。
- `usage is None` 被转换为 0 并释放全部 reservation。
- 在 timeout/provider 5xx 后客户端或 gateway 立刻无上限重试，日志没有 call/retry correlation ID。

**Phase to address:**
预算 policy/enforcement 阶段，且必须覆盖 executor、advisor、retry、partial/absent usage 的 fake-adapter matrix。

---

### Pitfall 5: 在 OpenAI-compatible adapter 中假设 DeepSeek、OpenRouter、GLM 具有同一能力

**What goes wrong:**
preset 宣称兼容而实际上忽略配置化 `base_url`/secret，或某 provider 的 reasoning content、usage 字段、tool-call stream/finish reason 与普通 OpenAI 不同。adapter 将未知事件降级为 text 或 `message_stop`，advisor tool interception 不触发，导致 stream order 损坏。OpenRouter 还可能按 routing policy 改变实际上游，打破成本预测和 fixture 可重放性。

**Why it happens:**
“OpenAI-compatible”常只意味着核心端点形状兼容，不是完整行为等价；通用 LiteLLM 调用隐藏了 provider-specific payload。为便利接受 ingress 中任意 base URL/model/header 又会绕过 v1 的安全门。

**How to avoid:**
provider preset 仅是版本化、验证后的配置：固定 adapter、config-owned endpoint、secret env var、model aliases、默认 headers、capability flags 和参数限制。让 `OpenAICompatibleAdapter.from_config()` 真正消费已验证配置；registry 的 enabled + allowed factory 双 gate 继续 fail-closed。为每个 preset 建立 fake-provider capability fixture：non-stream、text stream、usage、tool call/argument fragment、reasoning extension、error；能力不足应在 provider dispatch 前拒绝而非默默降级。OpenRouter routing/fallback/privacy/price controls 仅作为显式 opt-in，并记录实际 provider/model。

**Warning signs:**
- adapter 仍读取通用 `OPENAI_COMPATIBLE_API_KEY`，忽略 preset 的 `api_key_env`/`base_url`。
- ingress 接受 client 提供的 endpoint、authorization 或任意 provider/model string。
- fixture 只用 OpenAI 模拟响应，未覆盖每个 preset 的 declared capability。
- tool-call stream 被记录为文本，或 provider capability metadata 与实际 adapter 输出不匹配。

**Phase to address:**
provider preset correctness 与 adapter normalization 阶段，必须先于依赖其 tool stream 的 OpenAI-agent acceptance。

---

### Pitfall 6: 高保真 advisor schema mode 分叉 v1 的行为等价工作流

**What goes wrong:**
为 high-fidelity mode 复制 `orchestrate_stream()` 或以散落 boolean 修改 tool definition、validation 和 rendering。两条路径很快在 block index、malformed JSON terminal `tool_result`、hold/resume、usage/budget、transcript 写入上漂移；mode 标记还可能被写进 canonical transcript/golden fixture，污染跨入口重放。

**Why it happens:**
schema 字段看似是局部 request 变更，但注入工具的结构影响 provider 解析、interception 和 tool result correlation。v1 已有稳定行为路径，直接“升级默认 schema”会无意破坏其 golden contracts。

**How to avoid:**
建立 `AdvisorSchemaPolicy(mode="behavioral" | "high_fidelity")`，集中生成 injected tool descriptor 和严格模式的已验证字段；两种 mode 必须进入同一个 canonical event workflow。默认继续使用 behavioral mode；high-fidelity 只 opt-in，并为每种 mode、每种 ingress 建立版本化 fixture。protocol/transcript 保存语义数据和可审计配置版本，不保存临时 renderer flag；新增字段采用 allowlist/validation，未知 beta 字段不透传。

**Warning signs:**
- 有第二个 stream orchestrator、`if high_fidelity` 散落在 adapter/ledger/ingress。
- 开启新 mode 后 Anthropic v1 golden event 顺序或 tool_use_id 改变。
- fixture 必须因“协议渲染细节”而修改 canonical transcript。

**Phase to address:**
在两个 ingress 和 tool normalization 已稳定后，单独的 advisor schema policy 阶段。

---

### Pitfall 7: 打包后仍依赖源码树和未随 wheel 分发的数据

**What goes wrong:**
源码内 `uv run` 可运行，但 pip/uvx 安装后找不到 config template、fixtures 或 smoke launcher；console script 不存在或从 `scripts/` 用相对路径导入；Python 3.14 下未声明/锁定的依赖组合导致安装或运行失败。`init` 甚至覆盖用户现存配置或把 token 写入模板。

**Why it happens:**
v1 的离线 smoke 由独立脚本启动，`pyproject.toml` 尚无完整 console command；从 repository path 读取样例文件在开发机中不易暴露。

**How to avoid:**
把 CLI 收敛为 importable `llm_gateway_advisor.cli:main` 并声明 `[project.scripts]`：`serve`、`validate-config`、`smoke`、`init`。通过 package data 或 importlib resources 显式打包 template/fixture；禁止通过 `Path(__file__).parents[...]` 寻找 repo。规定 config precedence（显式 `--config` > documented env > documented default）。`init` 默认拒绝覆盖，模板只引用环境变量；CI 在干净临时目录执行 wheel/pip install 与 `uvx`，且 smoke 仅注入 fake adapter、保持无网络。将 Python 版本范围与全部 runtime dependency markers 在 metadata 中验证。

**Warning signs:**
- CLI test 从 repository root 执行或依赖 `scripts/smoke_offline.py` 的 cwd。
- 已安装 wheel 中缺少 config/fixture data，或 `importlib.resources` 测试失败。
- `uvx` 命令找不到 entrypoint、`validate-config` 发起网络访问、`init` 静默覆盖已有文件。

**Phase to address:**
package CLI 与 agent acceptance 收尾阶段；但在早期引入 smoke assets 时即应采用 package-relative resource strategy。

---

### Pitfall 8: 将 OpenCode 通过误认为 Codex 通过

**What goes wrong:**
团队以 OpenCode 的 Chat Completions fixture 成功为依据宣称 Codex 支持，却没有满足 Codex custom provider 的 Responses `wire_api` 要求。真实 Codex 配置无法加载 gateway，或者 endpoint/event contract 不匹配；为赶进度把 Responses API 伪装为 Chat Completions，形成不可维护的半兼容层。

**Why it happens:**
两者同属 OpenAI ecosystem，且都常被描述为“custom provider”；但当前公开配置文档对 Codex custom provider 的支持协议与 OpenCode `@ai-sdk/openai-compatible` 不同。

**How to avoid:**
将 OpenCode Chat Completions acceptance 与 Codex acceptance 作为两项独立验收。v2.0 必交付 OpenCode 的 offline non-stream/stream/tool/error/usage fixture smoke 和明确 model `limit.context`/`limit.output` 配置。Codex 先做 current-version config/wire spike，记录实际 endpoint、认证、用户级配置范围和事件要求；若仍需支持，规划独立、受控的 Responses adapter 与 fixtures。未完成 spike 前，文档只声称 OpenCode Chat Completions support。

**Warning signs:**
- 测试名称为 `codex`，却只向 `/v1/chat/completions` 发送 payload。
- README 未区分 client、wire API 与验证状态。
- Codex provider config 要求的 `wire_api` 被随意替换为 chat-completions，或 project config 看似设置成功但真实 client 忽略。

**Phase to address:**
package CLI 与 agent acceptance 阶段；Codex Responses compatibility 进入 v2.1/后续，除非 spike 证明范围可控。

---

### Pitfall 9: 为重构牺牲 v1 的 168 项离线 golden 回归保护

**What goes wrong:**
为共享内核、async ledger 或新 protocol 改写现有 fixture 以“适配新实现”，使原先的 event ordering、tool result correlation、redaction、registry gate、malformed JSON terminal handling 悄然回归。新 feature 测试看似全面，但 Anthropic + Claude Code 的已交付窄路径被破坏。

**Why it happens:**
跨切面改动大，开发者倾向一次性替换；测试变成新行为的快照而不是既有契约。持久化还会使测试留下数据库文件/跨测试污染，违反 v1 fixture-first、network-free 约束。

**How to avoid:**
先为当前 168-test suite 建立不可修改的 baseline gate，再做小步提取；每一步必须保持 Anthropic contract fixture 通过。MemorySessionStore 是默认测试 backend；SQLite tests 使用每测试临时文件、明确 close/cleanup、无网络 fake adapter。新增 OpenAI/preset/budget fixture 与旧 fixture 并列，golden 更新只能附带明确 protocol/spec rationale。CI 至少执行全套 pytest、离线 smoke、package install smoke，并断言测试目录没有遗留 DB/网络调用。

**Warning signs:**
- 旧 golden YAML/JSON 大面积因“重构”更新而非协议需求更新。
- `pytest` 顺序改变会影响 session/usage 结果，或临时目录中残留 `.db` 文件。
- 为让 OpenAI path 通过而放宽 header/model/provider allowlist，或 fake provider 被 YAML 选择。

**Phase to address:**
贯穿所有阶段；第一阶段显式建立 baseline，storage、budget、ingress、packaging 各 phase 均把旧 suite 作为 exit criterion。

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Chat route 复用 `MessagesRequest`/Messages SSE serializer | 很快得到文本 demo | tool/error/budget 语义交叉污染，最终需重写 ingress | 永不；仅可在隔离 spike 中证明字段差异 |
| 向现有 `SessionLedger` 加文件序列化 | 少建一层接口 | 无 migration、事务、并发 reservation 与安全 schema | 永不作为 persistent/budget backend |
| 将 usage 缺失视作零成本 | 简化结算 | 绕过 hard cutoff、产生虚假余额 | 仅 metadata-only telemetry，且显式标 unknown |
| 让 client 提供 base URL/model/header | 快速试用新 provider | 绕过 allowlist，导致 SSRF/secret routing 与不可重放行为 | 永不 |
| 为每个 schema mode 或 ingress fork orchestrator | 局部实现简单 | event ordering、tool injection、budget 修复必然漂移 | 永不 |
| 暂时只在源码树验证 CLI | 快速开发 | wheel/uvx 安装后失败，用户无法启动 | 仅首次内部 spike；不得作为 release gate |

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| OpenAI Chat Completions SSE | 把一整个 tool call 当单 chunk，忽略 `index` 和 fragments；在末帧遗漏 `finish_reason`/usage，或错误宣称成功 | 按 choice/tool-call index 累积；仅在 JSON 完整后生成 canonical tool call；固定 per-request id/model/created，fixture 覆盖 usage-only empty choices chunk 和 terminal `[DONE]` |
| OpenAI Chat Completions input | 静默丢弃 `role: tool`、`tool_call_id`、`content: null` 或工具名冲突 | 显式定义支持子集并验证；保留 correlation ID/顺序；拒绝 gateway-reserved advisor tool 名冲突 |
| OpenRouter streaming | 将中途错误改写为 HTTP 4xx | pre-stream 才用 JSON HTTP error；已开始时按已测试的 SSE error contract 终止并记录失败状态 |
| DeepSeek / OpenRouter / GLM presets | 只改 LiteLLM model string，忽略 endpoint、认证、capability/usage 差异 | 版本化 preset + config validation + fake provider capability matrix；所有 endpoint/secret 由配置拥有 |
| SQLite / aiosqlite | 在长 stream 持有 transaction，或以 async API 为由忽略并发写设计 | 短的 reserve/finalize transactions；lifespan 统一管理连接；并发/重启/rollback fixtures |
| FastAPI lifecycle | 混用 `lifespan` 与 startup/shutdown handlers，资源未 close | 使用一个 `asynccontextmanager` lifespan 建立/关闭 store；测试 lifespan 行为 |
| OpenCode | 未设置 custom model context/output limits | 配置 `@ai-sdk/openai-compatible` 的 `baseURL`，并为自定义模型提供 `limit.context`/`limit.output`；离线 smoke 覆盖其实际请求形状 |
| Codex | 以 Chat Completions endpoint 冒充已支持 custom provider | 先做 Responses `wire_api` spike；将 Chat Completions 的 OpenCode 验收与 Codex 证据隔离 |

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| 在每个 SSE delta 写 SQLite | token 输出出现停顿、writer queue 变长、客户端断流 | 仅记录必要 usage checkpoints；terminal 时批量写 canonical final turn；reservation/finalize 维持短事务 | 本地并发 streams 或长输出即会显现，不必等到大规模 |
| 在 provider await/stream 生命周期持有 DB transaction | `database is locked`、其他 session 无法 reserve、shutdown 卡住 | reserve 后立即 commit；provider 调用与 SSE 在事务外；finalize 独立事务 | 两个并发 session 或一个慢 provider 即可能触发 |
| 无界 session transcript 持久化 | DB 迅速膨胀、重启/inspection 变慢、敏感数据长期驻留 | 默认 redaction、大小/turn 数上限、retention/clear policy；大 payload 使用摘要 | 长期日常使用或 tool arguments/源码较大时 |
| 对断开 client 继续读取并计费上游 stream | spend 上升、连接泄漏、ledger 有 aborted client 却持续 tokens | 传播 cancellation，关闭上游 iterator，使用明确 reservation settlement | 任意网络波动；Coding Agent 频繁取消时更明显 |
| 多 uvicorn worker 共享同一 SQLite 文件而未测试 | 间歇性锁冲突/预算竞争 | v2.0 默认单进程；多进程须单独验证 WAL/busy timeout 或换共享事务 DB | 从本地单 daemon 转多 worker 时 |

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| 接受 ingress 的 endpoint、provider、认证 header override | 高：SSRF、凭证误路由、绕过 adapter registry | endpoint/auth/model 仅来自已验证 preset/config；保留 v1 allowlist 和 fail-closed 双 gate |
| 默认原样写 prompt、tool arguments、headers/upstream payload 到 SQLite | 高：本地 DB/备份泄露 API key、源码和用户数据 | 仅持久化 canonical safe records、usage/摘要；redaction 默认开启；完整 payload 需显式 opt-in 和 retention/clear |
| 用 client 提供的 session header 选择 ledger session | 高：session collision、跨用户 usage/budget 读取或消耗 | 延续 v1：只从已验证 request body metadata/user 派生 identity；显式 resume 需要 schema + ownership validation |
| 将 provider extension 任意透传 | 中：绕过参数约束、隐式 routing/数据策略变化 | capability-gated allowlist；`extra_body` 限定在命名 preset 的已验证字段 |
| 日志记录 raw tool-call argument fragments 或 reservation token | 中：日志成为敏感数据副本 | structured logs 记录 request/call ID、长度、状态和已脱敏摘要，不记录原文/secret |

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| 只说“OpenAI compatible”而不公布支持子集 | Agent 在 tool loop/stream 时失败，难以诊断 | 文档和 `validate-config` 输出 capability matrix，明确 stream/tools/usage/reasoning 支持情况 |
| 将保守 preflight reservation 说成精确 token cutoff | 用户意外被拒绝或发现少量 overshoot，失去信任 | 显示/记录 reserved、observed、settled 与未知 usage；说明单位、估计和 policy |
| 流中失败显示为成功 `[DONE]` | 用户认为 agent 自然结束，随后状态丢失 | protocol-valid terminal error + ledger inspection 可见的 terminal status/request ID |
| `init` 覆盖配置或把 secret 写进文件 | 用户丢配置或泄露 token | 已存在则拒绝/另写；模板使用环境变量且说明 config precedence |
| 把 OpenCode 验收标成 Codex 兼容 | 用户按错误配置投入时间 | 分别列出“已验证 OpenCode”和“Codex spike/不承诺”状态 |

## "Looks Done But Isn't" Checklist

- [ ] **OpenAI ingress:** 不只返回文本；验证 multi-tool-call、fragmented `arguments`、`role: tool` 回填、`content: null`、finish reasons、OpenAI-shaped errors 和 usage-only final chunk。
- [ ] **OpenAI SSE:** 不只看到 `[DONE]`；验证各终止路径的最终 chunk/error 顺序、固定 request metadata、无 Anthropic/internal marker 泄漏。
- [ ] **Persistent ledger:** 不只在同一进程读到历史；验证 close/reopen、migration、rollback、并发同 session reservation、一次性 finalize 与 filesystem cleanup。
- [ ] **Hard budget:** 不只在 response 后显示 exceeded；验证上游调用前拒绝、executor+advisor 均计费、retry、迟到/缺失 usage 和已开始 stream 的终止语义。
- [ ] **Provider preset:** 不只通过 OpenAI mock；验证 preset endpoint/secret 实际被 adapter 使用，且 capability failure 在 dispatch 前 fail-closed。
- [ ] **High-fidelity mode:** 不只新 fixture 通过；验证 default behavioral mode 的所有 v1 golden fixtures 未变，两个 mode 共用 orchestration。
- [ ] **pip/uvx:** 不只从 repo 工作；在空目录安装 wheel/执行 uvx，验证 entrypoint、resources、init 的非破坏性和 offline smoke。
- [ ] **Second agent:** 不只 OpenCode green；核实 Codex 当前 `wire_api`/配置 scope，未完成 Responses spike 不作兼容承诺。

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| 协议翻译污染 shared core | HIGH | 停止新增 protocol 分支；恢复 v1 golden baseline；抽取 `GatewayRequest`/normalized event seam；重建两侧 translator fixtures |
| 已开始 stream 被伪成功终止 | HIGH | 标记受影响 turns 为 indeterminate/failed；保留 request IDs 供 inspection；实现 protocol-specific terminal contract；通知用户重试前检查 tool side effects |
| SQLite reservation/settlement 不一致 | HIGH | 暂停 enforcement 或切至安全拒绝策略；审计 reservation/call records；以幂等 request ID 修复 reconciliation；补充 crash/concurrency tests |
| provider preset capability 静默降级 | MEDIUM | 下线该 preset capability flag；改为 dispatch 前明确拒绝；收集 fixture，锁定真实 payload 后重启启用 |
| schema mode 破坏 v1 path | MEDIUM | 将 default 固定回 behavioral；移除 orchestration fork；保留 high-fidelity opt-in 并用版本化 fixtures 逐字段恢复 |
| 发布包资源缺失 | MEDIUM | 撤回/修正发行工件；添加 wheel contents 和 clean-dir smoke CI；以 importlib resources 访问数据文件 |
| OpenCode/Codex acceptance 误报 | MEDIUM | 修正支持声明与配置样例；把 client acceptance 分开；完成 wire spike 前不启用 Codex claim |

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| OpenAI 薄包装造成协议污染 | 共享 internal gateway seam；OpenAI ingress | 168 项 v1 suite 不变；OpenAI non-stream/SSE/tool-loop golden fixtures 与 canonical equivalence tests |
| SSE 后仍试图 HTTP 4xx / 伪成功 | Budget policy；OpenAI ingress | pre-stream 429 不调用 fake provider；mid-stream fixture 验证 protocol terminal order、上游 close、single finalization |
| 非原子持久化 ledger | Async storage port；SQLite persistence | restart/migration/rollback 与并发同-session reserve tests；无长事务跨 provider await |
| executor/advisor/retry usage 误计 | Budget enforcement | 每 call ID 只结算一次；advisor 计入；missing/final usage reconciliation 和 retry cap fixtures |
| provider preset 配置漂移/能力假设 | Preset + adapter normalization | 每 preset endpoint/secret/capability fake matrix；registry/config 双 gate 负向测试 |
| 高保真 schema fork | Advisor schema policy | behavioral/high-fidelity 通过同一 stream workflow；v1 fixtures 和 mode isolation checks 通过 |
| 安装后 CLI/资源失效 | Packaging + acceptance | clean temporary directory wheel install/uvx tests；无 repo cwd、无网络 smoke、init 不覆盖 |
| OpenCode 当作 Codex 证据 | Agent acceptance | OpenCode offline profile 通过；Codex 仅在 Responses-wire spike + 独立 fixtures 后标为 supported |
| 新功能重构损害 v1 | 全阶段 baseline gate | 每 phase `uv run pytest -q`、offline smoke、filesystem-clean/network-free assertions 均通过 |

## Sources

### HIGH confidence

- [OpenAI Chat Completions API reference](https://developers.openai.com/api/docs/api-reference/chat/create) — stream `delta`、tool-call fragments (`index`/ID/name/arguments)、`finish_reason`，以及 `stream_options.include_usage` 的末 chunk 可为空 choices。
- [FastAPI lifespan events documentation](https://fastapi.tiangolo.com/advanced/events/) — 推荐以 `lifespan` + async context manager 管理启动/关闭资源；提供 lifespan 时不可混用 startup/shutdown handlers。
- [aiosqlite documentation / repository](https://aiosqlite.omnilib.dev/) — 每连接由一个 shared worker thread/request queue 串行执行操作；transaction 需显式 commit/rollback。
- [OpenRouter streaming documentation](https://openrouter.ai/docs/api-reference/streaming) — 流前 error 是正常 HTTP JSON response；流开始后保持 200 并以 SSE error/`finish_reason: error` 表达问题。
- [OpenCode providers documentation](https://opencode.ai/docs/providers/) — `@ai-sdk/openai-compatible` 使用 Chat Completions/baseURL；custom model 需要 context/output limits。
- [Codex configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference) — current custom provider `wire_api` 支持范围须以 Responses contract spike 验证。
- 仓库事实：`.planning/PROJECT.md`、`.planning/research/ARCHITECTURE.md`、`.planning/research/FEATURES.md`（读取于 2026-07-23）。

### MEDIUM confidence / implementation validation required

- LiteLLM 的 budget 资料支持“reservation + post-call reconciliation”的模式，但本项目必须在锁定版本上以 fake adapter 和 integration fixtures 验证其具体 usage/cost 行为：[LiteLLM documentation](https://docs.litellm.ai/)。
- DeepSeek/OpenRouter/GLM 的 reasoning、tool stream、usage 字段可随模型和 provider 更新；v2.0 仅应依据当前 preset fixture 的 capability matrix 宣称支持。

---
*Pitfalls research for: llm-gateway-advisor v2.0 Production-Ready Multi-Agent Gateway*
*Researched: 2026-07-23*
