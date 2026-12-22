# ADR-0013：未实现 CLI 参数显式报错退出 2

- 状态：Accepted (2026-12-21，用户逐项裁决通过)
- 相关：[docs/zh-CN/adr/0006-commit-conventions-and-self-governance.md](0006-commit-conventions-and-self-governance.md)、[CONSTRAINTS.zh-CN.md](../../../CONSTRAINTS.zh-CN.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

CLI 会解析 `check --staged/--worktrees/--nested`、`sync --worktrees`、`init --with-hooks` 与 `-v/--verbose`（`agents_kit/cli.py:32,72,82,86-88`），但目前对这些参数没有任何行为。静默 no-op 会让用户和 CI 误以为校验/渲染已经执行，违反仓库“不得冒充占位能力可用”的约束。

## 决策

采用 **实现前显式拒绝并返回退出码 2**：

1. 保留参数名解析/占位以维持前向兼容，但传入任何未实现参数时，在执行命令前打印本地化的明确“尚未实现”错误并返回退出码 2。
2. `--help`/文档将未实现参数标注为尚未实现；不把相关流程描述成当前已可用。
3. `-v/--verbose` 在同一批次获得最小真实实现，否则遵循同样显式拒绝规则；禁止静默 no-op。
4. 只有对应功能具备真实行为与测试后，才移除拒绝保护。

实现与测试纳入已接受的 v0.2 加固批次；落地前当前静默行为保持不变。

## 后果

- 脚本/CI 得到确定失败与可操作错误，而不是假成功。
- 依赖 no-op 的既有调用会失败一次；这是故意暴露问题，保证诚实与安全。
- 帮助输出暂时包含标注未实现的保留参数；测试逐个断言退出码/错误消息。

## 实现更新（2026-12-21）

上述保留参数现均在产生副作用前显式失败并退出 2（本地化消息）。`--nested` 已不再是保留参数：它运行只读嵌套项目报告门禁。`--staged` 也不再是保留参数：它将 Git 索引快照导出到临时目录并对其运行只读门禁（非 Git 或索引不可读退出 2）。`--worktrees`/`sync --worktrees`/`init --with-hooks`/`-v/--verbose` 在实现前仍显式拒绝。

## 实现更新（2026-12-22，其余参数）

此前所有保留参数现均具备真实行为与测试：`--staged`（Git 索引快照）、`check/sync --worktrees`（所有已注册 Git worktree）、`init --with-hooks`（写入可执行 `.githooks/pre-commit`，已存在则拒绝）与 `-v/--verbose`（stderr 诊断，与 `--json` 兼容）。CLI 不再有静默占位参数；未知参数仍按 argparse 正常退出 2。
