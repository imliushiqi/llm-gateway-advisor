# Advisor Mode

本项目旨在以第三方实现 Advisor Mode（顾问模式），为 Agent 提供一种多模型协作的编排机制，并支持接入多种第三方模型，例如 GLM、DeepSeek、MiniMax、Kimi、Qwen、Anthropic、ChatGPT 等。

## 什么是 Advisor Mode

Advisor Mode 是一种多模型 Agent 编排模式：由一个成本更低、响应更快的 executor model 负责主循环、工具调用和任务执行；当任务进入高不确定性、高风险决策、复杂规划、失败诊断或最终验收阶段时，executor 会自动咨询能力更强的 advisor model。

advisor model 负责提供架构判断、风险评估、方案审查和验证建议；executor model 则根据 advisor 的意见决定是否采纳，并继续执行任务。

它的核心不是人工手动切换模型，而是让 Agent 自主判断何时升级推理资源，从而在成本、速度与质量之间取得平衡。

## 相关思想

Advisor Mode 的思想可追溯到多类 Agent 研究与系统设计：

- [Anthropic Advisor Tool](https://claude.com/blog/the-advisor-strategy)：将按需咨询强模型的模式产品化为 server-side tool。
- ReAct：提出推理与行动交替的 Agent 框架，为 executor 主循环提供基础范式。
- Toolformer：研究模型如何自主决定何时调用工具，以及如何整合工具结果。
- Reflexion：强调 Agent 通过反馈与反思改进后续决策。

这些工作共同支撑了 Advisor Mode 的核心思想：让 Agent 在执行过程中具备自我监控、按需求助和反馈修正的能力。

## 参考文档

- [Claude Code smoke acceptance path](docs/claude-code-smoke.md)：Phase 4 本地 gateway 配置、`/v1/messages` non-stream/streaming/advisor smoke、safe failure check，以及 Claude Code endpoint syntax verification checkpoint。
- [The advisor strategy: Give agents an intelligence boost](https://claude.com/blog/the-advisor-strategy)
- [Advisor tool | Claude API Docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/advisor-tool)
