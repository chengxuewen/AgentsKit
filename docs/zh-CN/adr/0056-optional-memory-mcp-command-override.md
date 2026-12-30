# ADR-0056：可选记忆 MCP 命令覆盖

- 状态：已接受（2026-12-30；PolyOrch 上游反馈试点的实现进行中）
- 相关：[ADR-0027](0027-minimal-memory-backend-integration.md)、[ADR-0045](0045-memory-mcp-server-naming.md)

## 背景

通过项目级环境（例如 pixi）管理外部记忆工具的项目，不能假设 `basic-memory` 或 `reme` 在宿主 PATH 中。当前生成的 memory MCP 条目固定了命令与参数（`basic-memory mcp`、`reme start ...` 或 Python sidecar 命令），项目无法在不手改生成文件或全局安装工具的情况下把它接到现有 launcher。

## 决策

1. 在 `targets.json` 的 `memory` 对象增加可选 `command` 字段：非空、单行、非空字符串列表（`[executable, arg...]`）。字符串简写与省略 `command` 保持既有行为。
2. 设置 `command` 时，`memory_mcp_entry` 将其作为生成 memory MCP 服务器的完整 argv；后端环境变量保持不变（如 `BASIC_MEMORY_*`），`requires` 为空（可用性由显式命令自行负责）。`basic-memory` 环境还设置 `FASTMCP_CHECK_FOR_UPDATES=off`，避免离线/受限代理宿主在启动更新检查时失败。
3. `status --json` 暴露 `config.memory.command`；`memory_mcp_entry` 保持相同服务器名与只读镜像行为。校验拒绝非列表、空列表、非字符串、空白或多行参数（退出 2）。

## 后果

- 项目可通过仓库本地 launcher（pixi 任务、包装脚本）启动记忆后端，无需全局安装或手改生成文件。
- 既有项目与默认 `init --memory` 输出不变；切换后端仍是修改一个配置字段并运行 `sync`。
- `command` 是纯 argv 列表（无 shell 解释）；项目自行负责自定义命令的启动、版本与密钥管理。
