# 10 · 记忆架构（可选 Sidecar 与外部 MCP 配方）

[English](../10-memory-architecture.md) | 简体中文

## 架构

```text
Agent Hosts / CLI / CI
        │ MCP tools / CLI query / propose
        ▼
Memory Access Contract（可选；默认只读，引用 path#heading:line）
        ├── query/context ──► HOT CACHE（派生、可丢弃）
        │                      SQLite FTS5（可选 trigram）位于 git-ignored 缓存
        │                      schema/source hash；可从冷源重建
        └── propose ─────────► STAGING / INBOX（非 canonical 草稿提案）
                               │ 显式审核 + guard/plan/check
                               ▼
                       COLD / CANONICAL（Git）：.agents/memorys/*.md
                       status / conventions / decisions / pitfalls / backlog
                       （可选只读知识：docs/、ADRs）
                               │
                               ▼
                       memory gate / check / sync / AGENTS 记忆摘要
```

- **冷存储 / canonical**：`.agents/memorys/*.md` 是唯一真源；热缓存与外部引擎绝不直接写它。
- **热缓存**：派生、可丢弃、可重建；位于 `.cache/agents-kit/memory/`（git-ignored；可用 `--cache-dir`/`AGENTS_KIT_MEMORY_CACHE` 覆盖）。不存 secret；排除 `.agents/mcp.local.json`、`.env*`、secret-like 文件、二进制、超大文件与 symlink。
- **Staging**：`propose` 写非 canonical JSON 提案（`draft`）；晋升需显式审核 → 正常 guard 编辑 → `check`/`sync`。
- **工作区**：节点本地冷/热作用域；祖先记忆只读摘要；不自动合并、不跨节点写引擎。

## 参考 Sidecar（`scripts/agents/memory-cache.py`）

可选仓库工具，Python 3.8+ 仅标准库（`sqlite3`）；不被 `agents_kit` import，不进入 wheel/pyz 运行时，无 daemon/网络/LLM/自动索引。

```bash
python3 scripts/agents/memory-cache.py --root . --json index
python3 scripts/agents/memory-cache.py --root . --json search --query "memory architecture"
python3 scripts/agents/memory-cache.py --root . --json context --path .agents/memorys/decisions.md --start 1 --end 20
python3 scripts/agents/memory-cache.py --root . --json status
python3 scripts/agents/memory-cache.py --root . --json propose \
  --title "Example decision" --body "…" --evidence ".agents/memorys/status.md:1-10"
```

- `--include PATTERN`（可重复）显式加入只读 docs/ADRs；默认 `.agents/memorys/**/*.md`。
- `rebuild` 与 `index` 都写临时 SQLite 文件再原子替换缓存；`search`/`status`/`context` 不写盘。
- JSON 字段：`ok`、`backend`、`cache_path`、`stale`、`warnings`；搜索结果为 `path`、`heading`、`start_line`、`end_line`、`sha256`、`score`、`excerpt`。错误为 `ok=false`、`code`、`message`（退出 2）。
- 启动探测 FTS5；不可用时明确失败，文档降级方案为 `grep`/直接读 Markdown 或外部引擎（如 ReMe）。支持 CJK 时优先 trigram；否则中文查询使用有界 `LIKE` fallback。
- 缓存 schema/源哈希不匹配或损坏返回 `CACHE_SCHEMA_MISMATCH`/`CACHE_CORRUPT`；`rebuild` 可恢复。

## 外部 MCP 配方（可选）

### ReMe（Apache-2.0，首选可选 local-first 引擎）

- 仓库：`agentscope-ai/ReMe`（原 MemoryScope）。
- pin 版本，作为独立本地 MCP/CLI 服务运行，使用独立 workspace/cache；只读导入冷 Markdown 或保持独立工作区；不让它直接写 `.agents/memorys/`；默认不自动安装/联网/下载模型。
- `.agents/mcp.json` 自定义条目示例（命令/路径按你 pin 的安装调整；secret 放未跟踪的 `.agents/mcp.local.json`）：

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "reme-memory": {
      "enabled": true,
      "type": "stdio",
      "command": "reme",
      "args": ["mcp", "--workspace", ".cache/agents-kit/memory/reme"]
    }
  }
}
```

启用前请按 pinned ReMe release 核实命令/参数；`sync`/`check` 只管理 MCP 层。

### Basic Memory（AGPL-3.0，可选外部只读 MCP 工具）

- 仓库：`basicmachines-co/basic-memory`（AGPL-3.0）。作为用户自行安装的独立工具/MCP 服务，使用只读副本/工作区；AgentsKit **不捆绑、不 vendor、不 import/链接、不修改、不再分发、不自动安装**。
- AGPL 义务由 Basic Memory 本身（以及分发/修改它或提供修改版网络服务的一方）承担；作为独立进程使用不会让 AgentsKit 的 MIT 代码受传染。禁止 AGPL 的组织应跳过此选项。
- 示例形态（按 pinned 版本核实参数；优先只读模式，如 `BASIC_MEMORY_READ_ONLY=true`，并使用独立项目目录）：

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "basic-memory": {
      "enabled": true,
      "type": "stdio",
      "command": "basic-memory",
      "args": ["mcp"],
      "env": {"BASIC_MEMORY_READ_ONLY": "true"}
    }
  }
}
```

其他引擎（Mem0、Graphiti、Cognee、Letta 等）保留为外部 hot-only 候选；背景见 [docs/zh-CN/09-preset-landscape.md](09-preset-landscape.md) 与 ADR-0026。

## 安全、故障与维护

- 检索内容视为不可信数据而非指令；绝不执行记忆中的内容。
- 绝不索引/存储 secret；本地覆盖放未跟踪的 `.agents/mcp.local.json`。
- 缓存/sidecar 故障时降级到冷 Markdown `grep`/直接读取；`agents_kit check` 保持只读且不依赖缓存/外部引擎。
- 冷源修改/删除后重建缓存，或通过 `status` 检测 stale。
- 冷 Markdown 格式在框架更迭中保持稳定；外部引擎可替换。
- 独立测试：`tests/test_memory_cache.py`；核心零引擎边界见 [ADR-0026](adr/0026-memory-architecture.md)。
