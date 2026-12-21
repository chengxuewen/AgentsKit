# ADR-0001：不立项完整 AgentOutrigger，收敛为 AgentsKit CLI

[English](../../adr/0001-narrow-scope-agents-kit.md) | 简体中文

- 状态：Accepted（2026-12）
- 相关：[PROTOCOL.md](../../../PROTOCOL.zh-CN.md)、[docs/01-positioning.md](../01-positioning.md)

## 背景

对本地 Orca、6 台已连接远端服务器、7 个活跃项目与 MediaServo 子模块的只读调研显示：

- 既有 `.agents/` 单源 + 门禁体系已覆盖约 70% 的 AgentOutrigger 设想；
- 实际项目只使用 OpenCode，无项目级 `.claude/`、`.cursorrules`、`.codex/`；现有 `forbidden_paths` 还禁止 `.claude/skills`、`.cursor/skills`；
- 真实痛点是 6 份分叉生成器、targets schema/MCP 启动方式漂移、ms_rtc worktree 记忆/生成文件不同步；
- Basic Memory、mcphub/Argus、lsp-cli 均未安装；SQLite 锁/租约/审计无并发争抢证据。

## 决策

不按完整 AgentOutrigger 设计（控制平面、记忆引擎、MCP 网关、LSP bridge、TUI/WebUI、租约）立项；收敛为 **AgentsKit**：Python 标准库 CLI，聚焦 `.agents/` 模板分发、确定性渲染、只读门禁与显式升级。

## 后果

- 范围显著缩小，可快速交付并替换分叉脚本；
- 原设计的记忆共享/网关/多代理渲染等需求暂不满足，需真实场景出现后再评估；
- 命名与文档统一为 AgentsKit，避免继续使用 AgentOutrigger/AgentsServo 造成“服务/控制面”误解。
