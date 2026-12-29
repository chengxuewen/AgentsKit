# ADR-0027：最小记忆后端集成（targets.json、init --memory、sync/check）

- 状态：Accepted（2026-12-21，owner 指示；修订 ADR-0026；已由 [ADR-0045](0045-memory-mcp-server-naming.md) 修订）
- 关联：[ADR-0001](0001-narrow-scope-agents-kit.md)、[ADR-0002](0002-python-stdlib-cli.md)、[ADR-0003](0003-keep-dot-agents-source-of-truth.md)、[ADR-0026](0026-memory-architecture.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

ADR-0026 确立了冷 Markdown 为规范源、sidecar/外部 MCP 配方可选的分层记忆架构，但集成仍主要靠手工：消费方需要复制 sidecar 脚本、手动编辑 `.agents/mcp.json` 并手写提示词；同时 `sync` 会把多段记忆摘要渲染进 `AGENTS.md`，较大的 `memorys/*.md` 仍会在每次会话消耗上下文。owner 要求更简单、检索优先的结果：

- 直接使用现有记忆框架（默认 Basic Memory；ReMe/sqlite-fts5/markdown 可切换）；
- 其他项目接入只用已有命令，不新增 `memory` 子命令树；
- 冷 Markdown 保持规范源，避免预加载记忆正文。

## 决策

1. **一个可选配置字段。** `.agents/targets.json` 支持可选 `memory`：
   - 字符串 backend：`basic-memory`（`--memory` 不带值时默认）、`reme`、`sqlite-fts5`、`markdown`、`none`；
   - 可选对象：`{"backend": "...", "digest": "tiny|off|full", "workspace": "relative/path", "mcp_server": "memory"}`，严格校验并限制路径在项目内。
   - 省略 `memory` 保留旧版完整摘要行为。活跃 backend 默认 `digest: "tiny"`；显式 `none` 默认 `digest: "off"`；workspace 默认 `.cache/agents-kit/memory/<backend>`。
2. **最小 CLI 面。** 仅新增 `agents-kit init --memory [BACKEND]`。不提供 `agents-kit memory ...` 子命令族。切换 backend 只需编辑 `memory` 字段并运行已有 `agents-kit sync`；`check` 校验，`status`/`doctor` 报告 backend 可用性。`init --memory` 同时通过初始 packs 物化五个记忆模板与 `skills/memory-curation`。
3. **派生 MCP 条目 + 极短路由。** `sync` 从 `targets.json` 派生 `memory` MCP 服务器到生成层 `.mcp.json` / `.opencode/opencode.json`，无需也不改写 `.agents/mcp.json`；若冲突 `.agents/mcp.json` 自定义服务器或命中内置 catalog 服务器名则 fail-closed。配置活跃记忆后端时，`sync` 在 `AGENTS.md` 缺失时创建最小 Hub 或为无 marker 文件追加 marker 块（不覆盖已有叙事），再将 `agents-memory` 区域渲染为：活跃 backend 极短 router（不含记忆正文）、`markdown` 冷文件链接或 `off`/`none` 空内容。`digest: "full"` 或省略 `memory` 仍可得到完整摘要，但带不可信数据警告与转义。`init --memory` 对 MCP 后端（`basic-memory`、`reme`、`sqlite-fts5`）在缺少时向 `.gitignore` 加入 `.cache/agents-kit/`（`markdown`/`none` 不修改 `.gitignore`）。`workspace` 必须位于 `.cache/agents-kit/memory/<subdir>/`；缓存/staging 路径位于 `.agents/` 内会被拒绝。
4. **后端行为。**
   - `basic-memory`（默认，AGPL-3.0 外部工具）：生成命令 `basic-memory mcp`，在 git-ignored 缓存工作区内隔离 `BASIC_MEMORY_CONFIG_DIR`/`BASIC_MEMORY_HOME`，设 `BASIC_MEMORY_DEFAULT_PROJECT=main`、`BASIC_MEMORY_MCP_PROJECT=main`、`BASIC_MEMORY_READ_ONLY=true`；`sync` 将 `.agents/memorys/*.md` 镜像到 `<workspace>/notes/`（跳过 secret-like/二进制/超大文件并清理陈旧镜像），使外部索引器读取冷记忆而不写规范 `.agents/`；索引器元数据只可能写入缓存镜像。安装提示：`uv tool install basic-memory`。
   - `reme`（Apache-2.0，**高级/手工**外部服务/工具）：生成命令 `reme start service.backend=mcp service.transport=stdio workspace_dir=<workspace>`；用户需 pin 版本并单独配置 LLM/embedding 与工作区导入；默认缓存工作区可丢弃，仅改配置不会让 ReMe 就绪。安装提示：`pip install "reme-ai[core]"`。
   - `sqlite-fts5`：`sync` 将独立 stdlib sidecar 从 `templates/memory-cache.py.tmpl` 物化到 `<workspace>/memory-cache.py`（模板缺失则 sync 失败）；生成命令 POSIX 用 `python3`、Windows 用 `py -3`；sidecar 提供本地 stdio MCP server（`serve`），严格 UTF-8 JSON-RPC 参数校验与 `memory_search`/`memory_get`/`memory_status`/`memory_propose`，并按需重建缺失/stale/损坏的 FTS5 缓存。`memory_get`/`context` 只读取 include 范围内的 Markdown 源并应用与索引相同的大小/二进制/secret 过滤。
   - `markdown`：仅冷 Markdown，无 MCP；`none`：不启用记忆集成。
5. **边界保持。** 外部框架不捆绑、不 vendor、不修改、不自动安装；AgentsKit 仅打印官方安装提示。`agents_kit` 不内嵌记忆数据库/向量库/引擎，也不 import/执行 sidecar。sidecar 模板仅在选择 `sqlite-fts5` 时作为可选生成资产物化，不是核心 import 的运行时代码。`check` 保持只读且不依赖缓存/外部可执行文件。冷 `.agents/memorys/*.md` 保持规范源；缓存镜像与索引均可丢弃且 git-ignored。staging 提案仍为非规范草稿。
6. **文档/测试。** PROTOCOL、docs/10、README/MANUAL 及中文镜像说明一步初始化与一行切换；测试覆盖配置校验、init/sync/check/status/doctor、backend 切换、缓存独立性、冲突/错误处理与 MCP sidecar 工具。

## 后果

- 其他项目用一个 init 参数（或一个字段 + `sync`）启用记忆，切换框架无需新增命令或改写冷记忆。
- 选择活跃 backend 或 `markdown` 后，常驻记忆上下文从数 KB 摘要降至极短路由。
- 用户需自行安装/承担外部框架许可：Basic Memory（AGPL-3.0 外部工具）或 ReMe（Apache-2.0 服务）；`sqlite-fts5` 继续作为离线 stdlib 兜底。
- 既有 `.agents/mcp.json` 自定义 MCP 服务器仍然有效；仅对保留的派生 memory 服务器名做冲突校验。
