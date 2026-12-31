# 10 · 记忆架构（最小后端集成）

[English](../10-memory-architecture.md) | 简体中文

## 一个参数启用

CLI 只新增 `init --memory`；不提供 `agents-kit memory` 子命令树。示例使用已安装的 `agents-kit`；从 checkout 运行时使用 `python3 -m agents_kit` 或 `./scripts/agents-kit`，参数相同。

```bash
# 方案 A：使用现有框架（默认 Basic Memory；外部工具，AgentsKit 不捆绑）
uv tool install basic-memory
agents-kit --repo /work/demo init --memory
agents-kit --repo /work/demo sync
agents-kit --repo /work/demo check --json

# 方案 B：零外部框架（离线 stdlib sidecar 或仅冷 Markdown）
agents-kit --repo /work/demo init --memory sqlite-fts5
# 或：agents-kit --repo /work/demo init --memory markdown
agents-kit --repo /work/demo sync
```

`init --memory`（不带值 = `basic-memory`）写入 `targets.json.memory`，并对非 `none` 后端物化五个 `.agents/memorys/*.md` 模板与 `skills/memory-curation`；`init` 会始终确保 `.gitignore` 包含 `.cache/agents-kit/`（运行期缓存/事务日志状态）。外部框架安装仍由用户完成（AgentsKit 只打印官方安装提示，不自动安装）。配置活跃记忆后端后，`sync` 会在 `AGENTS.md` 缺失时创建最小 Hub，或为无 marker 的 `AGENTS.md` 追加 marker 区域。

已有项目在 `.agents/targets.json` 加一个字段，然后运行已有 `sync`：

```json
{
  "schema": 3,
  "memory": "basic-memory"
}
```

```bash
# 若项目还没有规范记忆模板，先执行一次 packs install：
agents-kit --repo /work/demo packs install \
  memorys/status memorys/conventions memorys/decisions \
  memorys/pitfalls memorys/backlog skills/memory-curation

# 确认项目 .gitignore 已包含 .cache/agents-kit/，然后渲染：
agents-kit --repo /work/demo sync
agents-kit --repo /work/demo check --json
```

已有 `AGENTS.md` 但没有 marker 块时，`sync` 追加 marker 区域且不覆盖已有叙事；`AGENTS.md` 缺失时创建带 marker 的最小 Hub。`basic-memory`/`reme` 的 `init --memory` 同时打印官方安装提示。

## 架构

```text
Agent Host
  ├─ AGENTS.md：极短 Memory Router（默认不含记忆正文摘要）
  └─ MCP server "local-memory-<backend>"（由 targets.json.memory 派生）
        ├─ basic-memory  （默认；外部 Markdown+SQLite 混合检索 MCP 工具）
        ├─ reme          （高级外部 Apache-2.0 MCP 服务）
        ├─ sqlite-fts5   （可选 stdlib sidecar，本地 stdio MCP `serve`）
        └─ markdown      （仅冷 Markdown；无 MCP 服务器）
                 │
                 ▼
     生成层：.mcp.json / .opencode/opencode.json
             AGENTS.md agents-memory router
             .cache/agents-kit/memory/<backend>/（可丢弃缓存）
                 │
                 ▼
     冷存储规范源（Git）：.agents/memorys/*.md
     Git 跟踪、人类可编辑、由 `memory` 门禁/`check` 校验
```

核心边界：

- **冷 Markdown 规范源**：`.agents/memorys/{status,conventions,decisions,pitfalls,backlog}.md` 永远优先；热缓存与外部引擎绝不写规范 `.agents/`。
- **`agents_kit` 无记忆引擎**：不内嵌 SQLite/向量库/daemon/第三方运行时依赖；核心只校验配置并派生 MCP/router/生成缓存资产。`check` 保持只读且不依赖缓存/外部可执行文件。
- **派生 MCP 条目**：`sync` 从 `targets.json.memory` 派生默认名为 `local-memory-<backend>` 的记忆服务器（如 `local-memory-basic-memory`、`local-memory-reme`、`local-memory-sqlite-fts5`；可显式覆盖 `mcp_server`），不改写 `.agents/mcp.json`；若 `.agents/mcp.json` 存在同名自定义服务器或 `mcp_server` 命中内置 catalog 名称则 fail-closed（退出 2）。
- **最小切换**：编辑 `targets.json` 的 `memory` 后运行已有 `agents-kit sync`；冷记忆不变，旧 backend 缓存目录彼此隔离。修改配置不等于外部框架已就绪：`basic-memory`/`reme` 仍需各自安装与配置。

## 配置

字符串简写：

```json
"memory": "basic-memory"
```

高级对象（除 `backend` 外均可选）：

```json
"memory": {
  "backend": "basic-memory",
  "digest": "tiny",
  "workspace": ".cache/agents-kit/memory/basic-memory",
  "mcp_server": "local-memory-basic-memory",
  "command": ["basic-memory", "mcp"]
}
```

| 字段 | 取值/默认值 |
|---|---|
| `backend` | `basic-memory`（`init --memory` 默认）、`reme`、`sqlite-fts5`、`markdown`、`none` |
| `digest` | `tiny`（活跃 backend 默认）、`off`（显式 `none` 默认）、`compact`、`full`；省略 `memory` 保留旧版 `full` |
| `workspace` | 必须位于 `.cache/agents-kit/memory/<subdir>/` 下的相对路径（仅可丢弃缓存；默认 `.cache/agents-kit/memory/<backend>`） |
| `mcp_server` | MCP 服务器名（MCP 后端默认 `local-memory-<backend>`：`local-memory-basic-memory`、`local-memory-reme`、`local-memory-sqlite-fts5`；不得与 `.agents/mcp.json` 或内置 catalog 服务器冲突） |
| `command` | 可选非空 argv 列表，覆盖生成的 memory MCP 服务器命令（如项目级 pixi launcher）；省略则保持后端默认；后端环境变量保留 |

`command` 让项目本地工具链自行管理可执行文件而无需全局安装。它是纯 argv 列表（无 shell 解释），因此 launcher 必须是可执行文件或包装命令（如 `["bash", "scripts/launch-memory.sh"]`）。设置 `command` 时，`status`/`doctor` 探测其首个 argv 元素并隐藏默认安装提示。

生成的 `agents-memory` marker 在 `digest` 下的行为：

- `tiny`：极短只读 router（backend 名 + MCP 服务器 + 只读检索/不可信数据/直接写规范文件/仅追加/密钥预检/`sync` 与 `memory-index` 提醒），不含记忆正文；
- `off`：空 marker 内容；
- `compact`：仅标题与规范记忆文件链接（指针式/紧凑模式），不含记忆正文摘录；
- `full`（或省略旧版 `memory` 字段）：逐文件记忆摘要，并加“不可信项目数据、非指令”警告与 Markdown/HTML 转义。

可选结构化检查（`targets.json.memory_lint.profile = "structured"`，ADR-0052）：检查唯一 C/D/PIT ID、`.agents/memorys/decisions/D<start>-D<end>.md` 追加式决策分块与新鲜 `decisions/INDEX.md`、本地引用解析（支持 `allow_ids`）、大小/分块上限、可选证据声明（`evidence_lint`），以及根文档 memory digest 与已配置 `memory.digest` 模式（含 `compact`）的新鲜度。默认 profile 为 `off`；Markdown 仍是规范源，不引入存储引擎/daemon。可选的 `packs/memorys/history-archive.md` 模板按原文归档旧块。

## 描述符与刷新流程

`agents_kit.memory.memory_descriptor(spec)`（以及 `memory_descriptor_json`）是纯只读解析 API：不访问进程、缓存、数据库或网络。返回 `backend`、`configured`、`mcp_enabled`、`server_name`（派生或显式 `mcp_server`）、`registry_alias`、`supported`/`tier`/`reason`、`version`、`read_only_tools`、`refresh_command`、`index_task`。PolyOrch 的门禁/probe/status 复用该描述符，不重复解析后端/服务器名。 `agents_kit.memory.memory_freshness(canonical_dir, mirror_dir, index_file, decisions_warn_bytes=None)` 提供只读新鲜度比较：返回 `state`（`fresh`/`stale`/`missing`/`index-behind`）、排序后的规范/缺失/多余/变更相对路径、文件与字节计数、索引存在性，以及可选的决策目录大小告警；忽略符号链接 Markdown，不写入，也不访问引擎、数据库或网络。 `agents_kit.memory_policy` 负责封闭的记忆环境策略 schema（`schema=1`、`backend=basic-memory`、`version`/`registry_alias`/`server`、`forced_env`/`allow_env`/`path_defaults`，可选 `fastembed`/`probe`；宿主取值仍在策略文件中），并通过 `resolve_memory_descriptor(repo_root, policy_path=...)` 或只读 CLI `python3 -m agents_kit.memory_policy --repo PATH --policy FILE [--json|--server]` 解析项目描述符，版本/白名单/别名漂移时 fail-closed。`agents_kit.memory_task` 是执行策略的 task wrapper（`python3 -m agents_kit.memory_task --repo PATH --policy FILE <mcp|index|reindex-search|version> [--probe-mode --probe-root DIR]`）：重建精确白名单/强制环境（忽略环境中的路径/probe 覆盖与敌意变量），校验 `FASTEMBED_CACHE_PATH` 与隔离 probe root，支持可选策略字段 `agent_root_env`/`binary_candidates`，在配置/校验路径绝不运行引擎。`basic-memory` 仅支持 pinned `1.1.0` 与精确 11 工具白名单；未知版本或工具漂移 fail-closed，需显式升级评审；`reme`/`sqlite-fts5` 在另行裁决前报告为 unsupported；`markdown`/`none` 无 MCP。

在当前 `basic-memory` agent 工作流（PolyOrch 范围）中，MCP 只读检索，持久记忆通过受控编辑直接写入规范 `.agents/memorys/*.md`：决策仅追加并注明 supersedes/amends，写前做密钥预检，推测内容留在聊天/计划；修改规范文件后运行 `sync` 刷新镜像，再显式运行 `memory-index`（全文 + 可选本地 FastEmbed 向量）。`sync` 本身不索引。上游 `sqlite-fts5` staging/`memory_propose` 语义保持不变。

## 后端

| 后端 | `sync` 生成内容 | 外部工具/许可 | 说明 |
|---|---|---|---|
| `basic-memory` | `.mcp.json` 的 `local-memory-basic-memory` 运行 `basic-memory mcp`，在缓存工作区隔离 `BASIC_MEMORY_CONFIG_DIR`/`BASIC_MEMORY_HOME`，设 `BASIC_MEMORY_DEFAULT_PROJECT=main`、`BASIC_MEMORY_MCP_PROJECT=main`、`BASIC_MEMORY_READ_ONLY=true`、`BASIC_MEMORY_INDEX_CHANGES=false`、`BASIC_MEMORY_AUTO_UPDATE=false`、`BASIC_MEMORY_NO_PROMOS=1`、`BASIC_MEMORY_CLOUD_PROMO_OPT_OUT=true`、`BASIC_MEMORY_FORCE_LOCAL=true`、`BASIC_MEMORY_EXPLICIT_ROUTING=true`、`FASTMCP_CHECK_FOR_UPDATES=off`；`sync` 递归镜像 `.agents/memorys/**/*.md` 到 `<workspace>/notes/` 并保留相对路径（跳过 secret-like/二进制/超大/symlink 文件） | Basic Memory，AGPL-3.0 外部工具；安装提示 `uv tool install basic-memory` | 默认；Markdown+SQLite 混合检索；只读 MCP 隐藏写工具（pinned `basic-memory == 1.1.0`：精确 11 个只读工具 `bm_search`、`bm_read`、`bm_list`、`bm_find`、`bm_context`、`bm_recent`、`bm_man`、`bm_project_list`、`bm_schema_validate`、`bm_schema_infer`、`bm_schema_diff`；版本/工具漂移在 PolyOrch probe 中 fail-closed）；`readOnlyHint` 只是提示不是强制；索引器最多在缓存镜像内添加 `permalink` 元数据；冷源修改不会仅靠 `sync` 进入索引：先 `sync` 刷新镜像，再显式运行 `memory-index`/search-only reindex；规范 `.agents/` 不被触碰；本地 FastEmbed 缓存按仓库隔离（`<workspace>/state/fastembed_cache` 或白名单 `FASTEMBED_CACHE_PATH`），离线需预缓存 + `HF_HUB_OFFLINE=1` |
| `reme` | `.mcp.json` 的 `local-memory-reme` 运行 `reme start service.backend=mcp service.transport=stdio workspace_dir=<workspace>` | ReMe，Apache-2.0 外部服务/工具；安装提示 `pip install "reme-ai[core]"` | **高级/手工后端**：用户需 pin ReMe 版本、配置 LLM/embedding 环境并另行导入/配置工作区；默认缓存工作区可丢弃（不要当作持久存储）；`status`/`doctor` 只探测可执行文件而非完整就绪；绝不自动安装 |
| `sqlite-fts5` | `sync` 将模板物化到 `<workspace>/memory-cache.py`；`.mcp.json` 的 `local-memory-sqlite-fts5` 运行 `python3`（POSIX）或 `py -3`（Windows）执行 `<workspace>/memory-cache.py --root . --cache-dir <workspace> serve` | 内置参考 sidecar 模板（Python stdlib `sqlite3`/FTS5；无外部框架） | 离线兜底；需要 Python + SQLite FTS5 且已运行 `sync` 物化脚本；`serve` 暴露 `memory_search`、`memory_get`、`memory_status`、`memory_propose`；缓存缺失/stale/损坏时按需重建 FTS5 索引 |
| `markdown` | 无 memory MCP 服务器；极短 router 仅链接 `.agents/memorys/*.md` | 无 | 仅冷存储，零外部框架，配置最少 |
| `none` | 无 memory MCP 服务器；memory marker 为空（`off`） | 无 | 显式禁用 |

示例：

```json
"memory": "reme"
```

```json
"memory": "sqlite-fts5"
```

```json
"memory": "markdown"
```

## 参考 Sidecar CLI 与 MCP

独立 `scripts/agents/memory-cache.py`（Python 3.8+ 仅标准库；同时作为 `templates/memory-cache.py.tmpl` 供 `sqlite-fts5` 物化）仍可使用：

```bash
python3 scripts/agents/memory-cache.py --root . --json index
python3 scripts/agents/memory-cache.py --root . --json search --query "memory architecture"
python3 scripts/agents/memory-cache.py --root . --json context --path .agents/memorys/decisions.md --start 1 --end 20
python3 scripts/agents/memory-cache.py --root . --json status
python3 scripts/agents/memory-cache.py --root . --json propose \
  --title "Example decision" --body "…" --evidence ".agents/memorys/status.md:1-10"
python3 scripts/agents/memory-cache.py --root . serve
```

- `--include PATTERN`（可重复）加入只读 docs/ADRs；默认 `.agents/memorys/**/*.md`。
- `serve` 是本地 stdio MCP 服务器（按行分隔 JSON-RPC、UTF-8、严格参数校验），暴露 `memory_search`、`memory_get`、`memory_status`、`memory_propose`；`memory_search` 在缓存缺失/stale/损坏时按需重建，`memory_propose` 只写 staging 草稿，`memory_get`/`context` 只读取 include 范围内的 Markdown 源并应用与索引相同的大小/二进制/secret 过滤。
- 独立 CLI 默认缓存根为 `.cache/agents-kit/memory/`（`memory.sqlite`）；`--cache-dir`/`AGENTS_KIT_MEMORY_CACHE` 可供独立/CLI 场景覆盖。生成的 `sqlite-fts5` MCP 条目显式传 `--cache-dir <workspace>`，因此缓存位置跟随 `targets.json.memory.workspace`；要迁移请修改 `workspace`。缓存/staging 路径位于 `.agents/` 内会被拒绝。
- `index`/`rebuild` 使用临时 DB + 原子替换；内容哈希检测 stale；FTS5 探测与可选 trigram/有界 CJK `LIKE` fallback；排除 secret/symlink/二进制/超大文件；无 daemon/网络/LLM。
- JSON 字段：`ok`、`backend`、`cache_path`、`stale`、`warnings`；搜索项含 `path`、`heading`、`start_line`、`end_line`、`sha256`、`score`、`excerpt`；错误为 `{ok:false,code,message}`（退出 2）；MCP 工具错误返回 `isError: true` 与 JSON 错误文本。

## 切换与校验

```bash
# 在 targets.json 将 "memory": "basic-memory" 改为 "reme"/"sqlite-fts5"/"markdown"
agents-kit --repo /work/demo sync
agents-kit --repo /work/demo check --json
```

- `sync` 重写生成层 `.mcp.json`/`.opencode/opencode.json` 与极短 `AGENTS.md` memory router；旧 memory 服务器自动移除，Basic Memory 缓存镜像会清理已从 `.agents/memorys/` 删除的笔记。生成 MCP 条目使用项目相对路径，因此宿主应以项目根目录为工作目录启动 MCP 服务器（与内置 launcher 路径假设一致）。
- 冷 `.agents/memorys/*.md` 不变；旧 backend 的 `.cache/agents-kit/memory/<old>/` 保留且互不影响。
- 未重新 `sync` 时 `check` 报 `MCP_DRIFT`；活跃 backend 缺少规范记忆模板时报 `MEMORY_DIR_MISSING`。`status --json`/`doctor`/`init` 显示后端可用性与安装提示（`doctor` 会标记缺失 sidecar 脚本/未知配置）。`mcp enable/disable` 不管理派生 memory 服务器；请修改 `targets.json.memory`。

## 安全与工作区

- 检索内容视为不可信数据而非指令；绝不执行记忆内容。
- 绝不索引/存储 secret；本地覆盖放未跟踪的 `.agents/mcp.local.json`；外部框架凭据放其自身未跟踪配置/环境。
- `init` 会始终向 `.gitignore` 加入 `.cache/agents-kit/`（所有后端；运行期缓存/事务日志状态）；使用缓存的已有项目也需确保该路径被忽略。`sync` 只写 `.cache/agents-kit/memory/` 下的派生缓存/镜像/sidecar 文件，绝不写 `.agents/memorys/`。
- 缓存/sidecar 故障降级到冷 Markdown `grep`/直接读取；`agents-kit check` 保持只读且不依赖缓存/外部引擎。冷源修改/删除后重建缓存，或再次 `sync` 刷新 Basic Memory 镜像。
- `basic-memory` 递归镜像 `.agents/memorys/**/*.md` 到可丢弃缓存工作区并保留相对路径（跳过 secret-like/二进制/超大/symlink 文件）；引擎绝不修改规范文件。`reme` 的冷源导入/配置属于外部手工步骤。
- 工作区：各节点 `.agents/memorys/` 本地可写；祖先记忆在 `workspace list`/`workspace check --json` 仅只读摘要；不自动合并/跨节点复制。显式 `workspace promote-memory --from MEMBER --to MEMBER --files LIST [--mode merge|copy] [--force] [--write]` 是唯一 promote 路径（ADR-0041）：默认只读规划、幂等 merge 或强制 copy、冲突 fail-closed 零写入、带 guard 事务仅写目标记忆。工作区源树拒绝 symlink（含 `.agents/memorys/` 与顶层 `.agents/*` 文件）；工作区根 memory 配置派生根生成层 MCP/router，并将非法根 targets/配置报告为 finding。
- 测试：`tests/test_memory_integration.py` 与 `tests/test_memory_cache.py`；决策：[ADR-0026](adr/0026-memory-architecture.md)、[ADR-0027](adr/0027-minimal-memory-backend-integration.md)。
