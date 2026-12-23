# ADR-0008：首次 sync 的安全 MCP 迁移

- 状态：Accepted (2026-12-21，用户逐项裁决通过)
- 相关：[docs/zh-CN/adr/0007-opencode-mcp-format-compatibility.md](0007-opencode-mcp-format-compatibility.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

`sync` 目前会用 `.agents/mcp.json` 整体替换生成的 `mcp`/`mcpServers` 块（`agents_kit/mcp.py:670-699`）。已有仓库可能只在 `.opencode/opencode.json` 或根 `.mcp.json` 中有自定义未登记 MCP 条目（如 `qt-docs`），首次 `sync` 可能静默删除它们。Ruler 默认 MCP merge 是因为它把生成文件放进 `.gitignore`；AgentsKit 把生成层纳入仓库并坚持 `.agents/` 单一真源，如果把未登记条目合并进生成层，就会制造隐藏的第二真源。

## 决策

采用 **fail-closed 生成 + 显式导入**：

1. 写入前，`sync` 比对现有 `.opencode/opencode.json` 的 `mcp` 条目和 `.mcp.json` 的 `mcpServers` 条目与有效 `.agents/mcp.json` 选择。若发现未登记服务器名，`sync` 退出 2，列出名字并给出导入/`--force` 处理提示，不覆盖。
2. 提供显式导入路径（如 `adopt --from-opencode` / `adopt --from-mcp` 或等价 `adopt` 导入参数），按 schema 2 字段（`enabled`、`type`、`command`、`args`、`url`、`env` 等）把已有条目登记进 `.agents/mcp.json`，保留自定义服务器。
3. 只有显式 `sync --force` 才能覆盖已有未登记条目；默认始终 fail-closed。
4. opencode 配置中的非 MCP 键继续保留；`.agents/mcp.local.json` 绝不导入或渲染。

实现与测试纳入已接受的 v0.2 加固批次；本 ADR 记录有约束力的决策，当前代码在落地前仍保持旧行为。

## 后果

- 不再静默删除已有自定义 MCP 服务器；迁移需要刻意、可评审的步骤。
- 已有仓库首次 `sync` 可能失败一次，但提示清晰；过期条目需删除或显式 `--force` 覆盖。
- 导入映射与 `--force` 行为需要覆盖 V1/V2 opencode 形态、remote 条目、env 处理及旧 schema 输入的测试。

## 实现状态（2026-12-23）

已实现：`sync` / `workspace sync` 检测现有 `.mcp.json` `mcpServers` 与 OpenCode `mcp`/`mcp.servers` 中未登记服务器名，默认 exit 2 fail-closed 并列出文件/名称，仅显式 `--force` 覆盖；`adopt --from-mcp` / `adopt --from-opencode`（默认只读规划，`--write` 写入）把未登记条目按 schema 2 字段（`enabled`/`type`/`command`/`args`/`url`/`env`）导入 `.agents/mcp.json`，跳过 catalog 内置项与已管理配置，保留已有单源配置，绝不导入 `.agents/mcp.local.json`。非 MCP 键保持保留。测试覆盖默认 fail-closed、force 覆盖、V1/V2 导入、remote/env/disabled 映射、来源冲突、缺失文件及导入后的 `sync`/`check`（`tests/test_mcp_migration.py`）。
