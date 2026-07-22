# Phase 6: Durable Session Ledger - Context

**Gathered:** 2026-07-23
**Status:** Ready for planning
**Mode:** Auto-generated (autonomous flow — smart discuss condensed)

<domain>
## Phase Boundary

把 process-local session ledger 演化为可插拔、可恢复、redacted 的持久化 ledger：async `SessionStore` 协议 + `MemorySessionStore`（保持 v1 语义）+ 默认 `SQLiteSessionStore`（aiosqlite，FastAPI lifespan 管理）；重启恢复语义有 fixture 验证；schema 显式版本化 + 迁移策略；CLI 可 redacted 检视 session 列表与单 session usage 汇总。

Requirements: PERS-01, PERS-02, PERS-03, PERS-04.

不包含：budget enforcement（Phase 7）、多 worker 共享 SQLite（out of scope）。

</domain>

<decisions>
## Implementation Decisions

### Storage
- 唯一新依赖 `aiosqlite==0.22.1`（研究结论），无 ORM/Alembic；schema 用 in-repo 显式版本化 DDL，`PRAGMA foreign_keys=ON` + busy timeout。
- `SessionStore` 为 async protocol；`MemorySessionStore` 保持 v1 行为语义（现有测试不变）；`SQLiteSessionStore` 为默认 backend，DB 路径 config-owned。
- store 生命周期由 FastAPI lifespan 拥有；事务短小原子；provider await/SSE yield 不得在事务内。

### Redaction & Safety
- 落盘仅 redaction 后的 canonical 记录；绝不落盘 raw headers/secrets；复用中心化 redaction 工具。
- 测试必须保持网络无关且文件系统干净（per-test temp DB + 显式 cleanup）。

### CLI
- 复用现有 argparse CLI 模式新增 ledger 检视子命令（session 列表 / 单 session usage 汇总），输出 redacted。

### Claude's Discretion
其余实现细节（表结构、模块命名、CLI 子命令拼写）在遵循 `.planning/research/ARCHITECTURE.md` 与既有代码约定的前提下自行决定。

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/llm_gateway_advisor/ledger/session.py` — 现有 process-local ledger（转换起点）。
- `src/llm_gateway_advisor/services/gateway.py` — Phase 5 建立的 protocol-neutral seam（ledger 调用在其下）。
- `src/llm_gateway_advisor/config/settings.py` — pydantic-settings 配置模式。
- `src/llm_gateway_advisor/cli.py` — argparse CLI 入口。
- 中心化 redaction（observability/security 模块）。

### Established Patterns
- frozen slotted dataclass 契约、fixture-first 测试、tests/conftest.py 的 asyncio hook。

### Integration Points
- `app.py` lifespan；`services/gateway.py` 中 ledger/usage 写入点；`cli.py` 子命令注册。

</code_context>

<specifics>
## Specific Ideas

遵循 `.planning/research/ARCHITECTURE.md` "Async Storage Port + Memory Backend → SQLite Default Persistence + Recovery" 两步建议（本 phase 合并交付）与 `.planning/research/PITFALLS.md` 的持久化陷阱清单。

</specifics>

<deferred>
## Deferred Ideas

- Budget enforcement（Phase 7）。
- 多 uvicorn worker 共享 SQLite（OTH-02，v2.1+）。

</deferred>
