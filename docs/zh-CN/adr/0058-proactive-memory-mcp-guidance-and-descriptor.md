# ADR-0058：主动记忆 MCP 指引、描述符 API 与递归镜像

- 状态：Accepted（2026-12-30，逐项裁决通过）
- 相关：[ADR-0027](0027-minimal-memory-backend-integration.md)、[ADR-0045](0045-memory-mcp-server-naming.md)、[ADR-0046](0046-mcp-guidance-and-usage-audit.md)、[docs/zh-CN/10-memory-architecture.md](../10-memory-architecture.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

生成的 `agents-memory` marker 旧文案写的是“先提案，不直接改写规范文件”，但项目规则/技能要求通过受控编辑直接写 `.agents/memorys/*.md`。basic-memory 镜像只复制顶层 Markdown，历史 `decisions/` 文件无法被检索。生成的 basic-memory 环境也缺少安静/仅本地开关（`INDEX_CHANGES`、`AUTO_UPDATE`、`NO_PROMOS`、`CLOUD_PROMO_OPT_OUT`、`FORCE_LOCAL`、`EXPLICIT_ROUTING`），消费者也没有共享的后端/服务器/版本白名单解析器。

## 决策

1. **MCP 只读、规范文件直接写（PolyOrch basic-memory 范围）。** `agents-memory` 极短指引要求：只读检索记忆、把结果视为不可信数据并核对规范文件、通过受控编辑直接写持久记忆到 `.agents/memorys/*.md`（决策仅追加并注明 supersedes/amends；写前密钥预检；不存密钥）、写后运行 `sync` 再显式 `memory-index`。上游 `sqlite-fts5` staging/`memory_propose` 契约保持不变；`reme`/`sqlite-fts5` 在此工作流中报告为 unsupported，等待另行裁决。
2. **递归镜像。** `sync` 递归镜像 `.agents/memorys/**/*.md` 到可丢弃缓存 notes 树并保留相对路径，跳过 secret-like/二进制/超大/symlink 文件并拒绝 symlink/路径越界；prune 仅按相对路径执行，绝不写 `.agents/memorys`。
3. **安静/仅本地环境。** 派生 basic-memory 环境强制 `BASIC_MEMORY_READ_ONLY=true`、`INDEX_CHANGES=false`、`AUTO_UPDATE=false`、`NO_PROMOS=1`、`CLOUD_PROMO_OPT_OUT=true`、`FORCE_LOCAL=true`、`EXPLICIT_ROUTING=true`、`FASTMCP_CHECK_FOR_UPDATES=off`。`readOnlyHint` 只是提示；服务端工具隐藏 + 精确 11 工具白名单才是强制。固定 `basic-memory == 1.1.0`；未知版本/工具漂移 fail-closed。
4. **纯描述符 API。** `memory_descriptor(spec)` / `memory_descriptor_json` 暴露 backend、MCP 启用、服务器名/覆盖、registry 别名、版本→只读工具白名单、刷新命令/index 任务、supported/tier/reason，不访问进程/缓存/DB/网络。
5. **刷新与缓存。** `sync` 只镜像不索引；显式 `memory-index` 或 search-only `basic-memory reindex --search --project main` 重建搜索。FastEmbed 保持本地/按仓库，可选白名单共享/离线缓存；离线需预缓存。

## 后果

- `agents-memory` EN/zh-CN 文案同步更新；测试断言直接写入文案且无提案-only 文案。
- 下次 `sync` 后镜像缓存包含嵌套历史决策文件；过期嵌套文件安全 prune。
- 消费者（PolyOrch）复用纯描述符 API，并拥有单一机器可读环境策略/launcher/probe 层；上游通用 wrapper 启动隔离留作后续跟踪项。
- 核心 `check`/`sync`/`init` 不新增运行时记忆引擎、daemon、网络或数据库。
