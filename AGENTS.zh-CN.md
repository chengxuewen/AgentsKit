# AgentsKit — Agent Working Guide

[English](AGENTS.md) | 简体中文

本仓库是 **AgentsKit** 自身：Python 3.8+ 标准库 CLI，用于生成和校验各业务仓库的 `.agents/` 治理配置。

## 开始前先读

- [PROTOCOL.zh-CN.md](PROTOCOL.zh-CN.md)：协议与数据契约（权威）
- [docs/zh-CN/04-architecture.md](docs/zh-CN/04-architecture.md)：模块边界
- [docs/zh-CN/06-dev-workflow.md](docs/zh-CN/06-dev-workflow.md)：开发、覆盖已安装项目与发布流程
- [CONSTRAINTS.zh-CN.md](CONSTRAINTS.zh-CN.md)：硬约束

## 开发约定

- 只改 `agents_kit/`、`packs/`、`templates/`、`scripts/`、`tests/`、文档；不要提交构建产物（`dist/`、`*.pyz`）。
- 运行：`python3 -m agents_kit ...`；测试：`python3 -m unittest discover -s tests`。
- 保持 Python 3.8 兼容：不使用 `match`、`X | Y` 运行时联合类型、`list[str]` 运行时注解；必要处用 `typing` 或 `from __future__ import annotations`。
- 仅使用标准库；新增第三方依赖需要所有者确认。
- 不引入 TUI/WebUI、SQLite、daemon、MCP 网关、LSP bridge 或记忆存储引擎。
- 不把 `.outrigger/` 或第二套配置体系引入消费仓库；`.agents/` 是唯一真源。
- 修改协议先改 `PROTOCOL.md` 与 ADR，再改实现和测试。

## 修改边界

- 不提交、不推送、不发布 Release，除非所有者明确要求。
- 不修改消费业务仓库；需要验证时用 `--repo` 只读 `check/status`，写入先在临时副本/worktree 进行。
- 不在仓库中保存真实密钥、内网令牌或 `.agents/mcp.local.json`。

## 验证清单

- `python3 -m agents_kit --version`
- `python3 -m agents_kit status --json`
- `python3 -m unittest discover -s tests`
- 文档内相对链接有效（可用 `grep`/脚本自查）
