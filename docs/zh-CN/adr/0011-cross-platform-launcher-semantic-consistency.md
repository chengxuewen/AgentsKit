# ADR-0011：跨平台 Launcher 语义一致性与平台提示

- 状态：Accepted (2026-12-21，用户逐项裁决通过)
- 相关：[docs/zh-CN/adr/0010-launcher-catalog-snapshot-separation.md](0010-launcher-catalog-snapshot-separation.md)、[docs/zh-CN/adr/0007-opencode-mcp-format-compatibility.md](0007-opencode-mcp-format-compatibility.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

当前生成的 MCP 配置按当前系统写 launcher 包装：POSIX 为 `scripts/agents/mcp-launch.sh`，Windows 为 `cmd /c scripts\agents\mcp-launch.cmd`。由于生成文件会提交，共享仓库切换系统或跑跨平台 CI 矩阵时，`check` 会把仅因 OS 不同的包装形式报成 `MCP_DRIFT`；但如果默默接受异平台包装，又会掩盖当前机器实际无法执行的问题。

## 决策

采用 **语义等价 + 明确的平台 warning**：

1. `check`/drift 对同一配置 launcher/服务器的已识别 POSIX/Windows 包装形态做归一化，等价形态不报 `MCP_DRIFT`。
2. 当已提交包装形式与当前 OS 不匹配时，`check` 与 `mcp status`/`status` 输出明确但不失败（non-failing）的 warning（如 `MCP_WRAPPER_PLATFORM`），提示本机启动前先运行 `sync`。
3. `sync` 仍按当前 OS 渲染原生包装形式；`.sh`/`.cmd` 包装继续作为生成/等价资产。
4. 测试覆盖两个方向（POSIX 配置在 Windows 检查 -> warning 且不报 drift；Windows 配置在 POSIX 检查同理；原生形态 -> 无警告）以及自定义 command 覆盖不受影响。

实现与测试纳入已接受的 v0.2 加固批次；落地前当前代码仍保持“按当前平台严格匹配”。

## 后果

- 跨 OS 仓库与 CI 矩阵不再因假漂移失败，同时保留运行时准备状态的可见性。
- 用户仍可能忽略 warning；文档必须明确 warning 表示“本机启动前请先 `sync`”。
- 归一化规则要严谨，真正的命令漂移（服务器不对、launcher 路径不对、wrapper 缺失）仍必须报 `MCP_DRIFT`。

## 实现状态（2026-12-22）

延后/尚未实现：生成配置仍渲染当前 OS 的包装形态，`check` 尚未归一化 POSIX/Windows 包装形态或发出 `MCP_WRAPPER_PLATFORM` warning。仍记录在 `.agents/memorys/backlog.md`。
