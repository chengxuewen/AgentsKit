# ADR-0045: 带后端描述语义的默认 Memory MCP 服务器名

- 状态: 已接受（2026-12-28，owner 指示；修订 ADR-0027）
- 相关: [ADR-0026](0026-memory-architecture.md)、[ADR-0027](0027-minimal-memory-backend-integration.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[docs/zh-CN/10-memory-architecture.md](../10-memory-architecture.md)

## 背景

ADR-0027 通过 `memory.mcp_server` 允许配置派生 memory MCP 服务器名，但默认值是通用的 `memory`。宿主 MCP 面板只显示服务器名，因此通用默认值无法直接看出当前启用的后端（`basic-memory`、`reme` 或 `sqlite-fts5`）。owner 采纳 `local-memory-<backend>` 形式的默认命名，使面板具备自描述性，同时保持逻辑记忆角色与后端切换流程不变。

## 决策

1. **按后端派生的默认服务器名。** 对具备 MCP 能力的记忆后端，`memory.mcp_server` 默认值为 `local-memory-<backend>`：
   - `basic-memory` -> `local-memory-basic-memory`
   - `reme` -> `local-memory-reme`
   - `sqlite-fts5` -> `local-memory-sqlite-fts5`
   该默认值同时适用于字符串简写（`"memory": "<backend>"`）与省略 `mcp_server` 的对象形式。
2. **保留显式覆盖。** 显式 `memory.mcp_server` 仍然优先，并继续受既有的简单名称、`.agents/mcp.json` 冲突与内置 catalog 冲突规则约束。
3. **非 MCP 与旧版兼容。** `markdown`、`none` 及旧版省略 `memory` 的配置内部继续使用中性值 `memory`，因为它们不生成 MCP 服务器。
4. **派生输出与切换。** `sync` 将派生服务器名写入生成的 `.mcp.json` / `.opencode/opencode.json` 与 `AGENTS.md` memory router。通过编辑 `memory` 并运行 `sync` 切换后端时，派生服务器名也随之更新；上一后端（含旧版 `memory` 名）的陈旧生成条目由既有受托服务器清理路径移除。MCP 工具名（`memory_search`、`memory_get`、`memory_status`、`memory_propose`）由 sidecar 协议定义而非服务器名，因此保持不变。
5. **边界不变。** 不新增 CLI 命令、不引入核心记忆引擎，不改变冷规范 `.agents/memorys/*.md`、缓存或 workspace 晋升语义。

## 后果

- 宿主 MCP 面板无需查看 `targets.json` 或 `AGENTS.md` 即可直接看出当前记忆后端。
- 切换后端仍只需编辑既有 `memory` 字段并运行 `sync`；若宿主本地覆盖引用了默认服务器名，需要改用新的 `local-memory-<backend>` 名或显式设置 `mcp_server`。
- 未显式设置 `mcp_server` 的旧项目在下一次 `sync` 时会采用新默认名；在此之前 `check` 会报告 `MCP_DRIFT`。旧的生成 `memory` 条目会在 `sync` 时移除。
