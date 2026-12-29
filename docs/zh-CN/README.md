# AgentsKit 文档索引

[English](../README.md) | 简体中文

从 [../../README.zh-CN.md](../../README.zh-CN.md) 开始了解项目与快速开始，或查看 [../../MANUAL.zh-CN.md](../../MANUAL.zh-CN.md) 使用者速查手册。规范契约见 [../../PROTOCOL.zh-CN.md](../../PROTOCOL.zh-CN.md)。

## 从这里开始（教程）

- [README 快速开始](../../README.zh-CN.md#3-快速开始)
- [MANUAL 新项目接入](../../MANUAL.zh-CN.md)
- [02-scenarios](02-scenarios.md) — 端到端使用场景

## 操作指南（How-to）

- [14-recipes-and-troubleshooting](14-recipes-and-troubleshooting.md) — 典型流程与故障修复
- [07-migration](07-migration.md) — 现有仓库迁移
- [06-dev-workflow](06-dev-workflow.md) — 开发循环、覆盖、远端测试与 RC
- [CONTRIBUTING.zh-CN.md](../../CONTRIBUTING.zh-CN.md) — 贡献流程

## 参考（Reference）

- [12-cli-reference](12-cli-reference.md) — 命令、参数、退出码与 JSON 输出
- [13-configuration-reference](13-configuration-reference.md) — MCP、targets 与 lock 配置
- [PROTOCOL.zh-CN.md](../../PROTOCOL.zh-CN.md) — 规范协议与数据契约
- [03-features](03-features.md) — 功能模块与范围
- [04-architecture](04-architecture.md) — 分层、源码结构与数据流
- [10-memory-architecture](10-memory-architecture.md) — 记忆后端契约
- [11-workflow-layering](11-workflow-layering.md) — 工作流入口与专项技能模型
- [commit-conventions](commit-conventions.md) — 提交格式与 hooks
- [adr/](adr/) — 架构决策记录
- [CHANGELOG.md](../../CHANGELOG.md) — 变更记录

## 解释（Explanation）

- [01-positioning](01-positioning.md) — 定义、目标与非目标
- [03-features](03-features.md) — 功能范围与路线图
- [04-architecture](04-architecture.md) — 架构与边界
- [05-distribution](05-distribution.md) — 分发模型与对比
- [08-risks-decisions](08-risks-decisions.md) — 风险、开放问题与 ADR 索引
- [09-preset-landscape](09-preset-landscape.md) — 预设调研与精选
- [10-memory-architecture](10-memory-architecture.md) — 记忆架构
- [11-workflow-layering](11-workflow-layering.md) — 分层工作流模型

## 计划与记录

| 记录 | 状态 | 说明 |
|---|---|---|
| [MCP 使用保障计划](plans/2026-12-28-mcp-usage-assurance.md) | 已实现；host e2e 已接受；trial 待完成 | `agents-mcp` router、usage report 与验证 helper；rollout trial 至 `2027-01-12T02:00:00Z` |
| [MCP 使用保障 Rollout 记录](plans/2026-12-28-mcp-usage-assurance-rollout-record.md) | 进行中 | 基线已采集；trial 窗口待完成 |
| [MCP 使用保障 host e2e 证据](../plans/2026-12-28-mcp-usage-assurance-host-e2e-evidence.json) | Accepted | 脱敏的 exit-0 host e2e 签核证据 |
| [MCP 使用保障 rollout 基线](../plans/2026-12-28-mcp-usage-assurance-rollout-baseline.json) | 已记录 | 上线前 usage report 证据 |
| [Memory switch CLI 计划](plans/2026-12-28-memory-switch-cli.md) | 计划中（未实现） | 兄弟计划中的交互式 `memory switch`；当前尚无 `memory` 子命令树 |
| [专家团审查修复计划](plans/2026-12-29-expert-panel-remediation.md) | 进行中（2026-12-29 已开工） | 9 项 owner 裁决已完成；覆盖正确性/安全、发布/证据、架构/标准批次 |
| [长程任务计划](plans/2026-12-29-long-range-plan.md) | 计划中（2026-12-29 已裁决） | 私人使用 0.2 -> 0.3 -> 1.0 地平线；契约冻结、hooks 分层、文档对齐与 1.0 就绪门槛 |

## 治理与风格

- [15-docs-and-cli-style](15-docs-and-cli-style.md) — 文档与 CLI 帮助风格契约
- [adr/README.md](adr/README.md) — 决策记录索引
- [06-dev-workflow](06-dev-workflow.md) — 本地验证与发布流程
- [CONTRIBUTING.zh-CN.md](../../CONTRIBUTING.zh-CN.md) — 贡献清单
