# 12 · CLI 参考

[English](../12-cli-reference.md) | 简体中文

> 命令、参数、退出码与 JSON 输出参考。任务导向流程见 [MANUAL.zh-CN.md](../../MANUAL.zh-CN.md) 与 [14-recipes-and-troubleshooting.md](14-recipes-and-troubleshooting.md)；规范契约见 [PROTOCOL.zh-CN.md](../../PROTOCOL.zh-CN.md)。

## 全局参数与退出码

全局参数可放在子命令之前或之后：

```text
--repo PATH       目标项目根目录（默认当前目录；可为绝对或相对路径，必须是已存在目录）。
                  选择要操作的项目。不同于 sync/check 的 P-mode 覆盖 --source/--target-root/--targets
                  （相对 --repo 解析），也不同于 AGENTS_KIT_DEV（选择运行哪个 kit 实现）。
                  路径不合法退出 2。
--kit-bin PATH    指定 kit 可执行文件/路径（开发/排障身份覆盖）；AGENTS_KIT_FORBID_DEV=1 时拒绝
--lang LOCALE     界面语言：en（默认）| zh-CN；也支持 AGENTS_KIT_LANG，--lang 优先；
                  未知语言打印警告并回退 en（退出 0）
-v, --verbose     向 stderr 输出详细工具/仓库/命令诊断（与 --json 兼容）；按命令返回 0/2
-V, --version     打印 agents-kit 版本并退出 0
-h, --help        本地化帮助（英文或 zh-CN）；子命令/动作同样支持
```

当前实现/模板使用到的环境变量：

| 变量 | 作用 |
|---|---|
| `AGENTS_KIT_LANG` | CLI 语言（默认 `en`，支持 `zh-CN`）；被 `--lang` 覆盖 |
| `AGENTS_KIT_DEV` | AgentsKit checkout 路径；打印 dev banner，`status --json` 显示 `tool.source="dev"`；shim 用它运行 |
| `AGENTS_KIT_BIN` | shim/hook 可执行文件覆盖；CLI dev 身份同样报告（`source="dev"`、`path`），`AGENTS_KIT_FORBID_DEV=1` 时与 `AGENTS_KIT_DEV` 一样被拒绝 |
| `AGENTS_KIT_FORBID_DEV` | 为 `1` 时禁止 `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin`；退出 2 |
| `AGENTS_KIT_CACHE` | shim 模板使用的缓存目录（默认 `~/.cache/agents-kit`） |
| `AGENTS_KIT_PYTHON` | sh/cmd 包装脚本、项目 shim 与 MCP launcher 包装的解释器覆盖（必须是 Python >=3.8，运行前会校验） |
| `AGENTS_KIT_ASSETS` | 资产根目录覆盖（包含完整逻辑 `packs/` 树与 `templates/`；默认包内资源，再回退 checkout 将 `.agents/` 编写内容映射到 `packs/`） |
| `AGENTS_KIT_MCP_OFFLINE` | 设为 `1`（或 `true`/`yes`/`on`）强制 MCP launcher 离线模式（禁用 fetch/install；离线 npm 缓存预检 + `npx --offline`/`pixi --as-is`） |
| `AGENTS_KIT_MCP_CATALOG` | 可选内部覆盖 MCP catalog JSON 路径（默认从资源/checkout 读取 `packs/mcp/servers.json`） |

退出码：

| 退出码 | 含义 |
|---|---|
| `0` | 成功；`check` 无问题（或仅 warning） |
| `1` | `check` 至少发现一个 `error` finding |
| `2` | 用法/配置错误、非法 `--repo`、不支持的 schema、未初始化项目、未知 MCP 名称、guard 拒绝或被拒绝的 dev 覆盖 |

## init

```text
agents-kit init [--languages LANG[,LANG...]]... [--hosts opencode,project]
                [--with-hooks] [--with-root-docs] [--mcp [<逗号列表>|none|all]]
                [--memory [basic-memory|reme|sqlite-fts5|markdown|none]] [--repo PATH]
```

- 基于 `packs/targets/default.json` 创建 `.agents/targets.json` schema 3，只启用 `--hosts` 列出的标签（默认 `opencode,project`）。
- `--languages` 可重复并拆分逗号值；每项向 `targets.json.packs` 追加 `rules/<lang>` 并在 `.agents/rules/<lang>/` 物化对应规则文件（未知语言包在任何写入前退出 2）。
- `--mcp`：省略或只写 `--mcp` 时按 catalog `default_enabled` 生成显式 4 项（codegraph/serena 启用，playwright/mcap 禁用）；`all` 全启用；`none` 全禁用；逗号列表仅启用指定内置项。未知名称在写入前退出 2。
- `--memory`：省略 = 不写 memory 字段（保留旧行为）；只写 `--memory` = `basic-memory`；其他值 `reme`、`sqlite-fts5`、`markdown`、`none`。非 `none` 后端写入 `targets.json.memory`，并向初始 packs 追加五个 `memorys/*` 与 `skills/memory-curation`。未知后端在任何写入前退出 2；随后运行 `sync` 渲染派生 MCP 条目/router/缓存资产。记忆指引为只读检索 + 直接受控写规范文件（`.agents/memorys/*.md`；决策仅追加；写前密钥预检）+ 显式刷新；`sync` 递归镜像 `.agents/memorys/**/*.md` 但**不索引**：`sync` 后运行项目的 `memory-index`（如 PolyOrch `pixi run --manifest-path .agents/pixi.toml -e default memory-index`）。详见 docs/zh-CN/10-memory-architecture.md。
- 写入 `.agents/mcp.json` schema 2、`.agents/mcp.local.json.example`、`.agents/targets.json`、launcher 文件 `scripts/agents/mcp-launch.py`（共享核心）、`scripts/agents/mcp-launch.sh`（可执行 POSIX 包装）与 `scripts/agents/mcp-launch.cmd`（Windows 包装），并确保 `.gitignore` 忽略 `.cache/agents-kit/`。所有写入目标先过 guard 再统一落盘。
- `--with-hooks` 写入可执行 `.githooks/pre-commit`（POSIX shell hook，运行 `agents-kit --repo "$ROOT" check --staged`，或通过 `AGENTS_KIT_DEV` 回退到 `python3 -m agents_kit`）并打印 `git config core.hooksPath .githooks` 提示。若 `.githooks/pre-commit` 已存在则拒绝覆盖（写入任何文件前退出 2）。
- `--with-root-docs` 通过共享 `render_minimal_root_doc` 生成含三组生成标记区域（skills、memory、MCP）的最小根 `AGENTS.md`（随后运行 `sync` 填充）；若 `AGENTS.md` 已存在则拒绝覆盖（在任何写入前退出 2）。
- `.agents/targets.json` 或 `.agents/mcp.json` 已存在时拒绝并退出 2。

## adopt

```text
agents-kit adopt [--check|--write] [--from-opencode] [--from-mcp] [--repo PATH]
```

- 默认 / `--check`：只读报告 targets 路径/schema 与 MCP schema（`mcp: .agents/mcp.json [schema 2]` 或 `[legacy schema 1; migratable to schema 2]`）。
- `--write`：将旧 targets 位置（`scripts/agent-targets.json`、`.agents/agents/targets.json`、`scripts/agents/agent-targets.json`）/ `targets[]` 形态迁移为 `.agents/targets.json` schema 3；将旧 `.agents/mcp.json` schema 1（`mcpServers`）迁移为 schema 2（`servers`），保留显式启停选择（schema 1 中缺省的内置项写为禁用）。
- `--from-opencode` / `--from-mcp`：规划把现有生成层中未登记的 MCP 条目显式导入 `.agents/mcp.json` schema 2（`enabled`、`type`、`command`、`args`、`url`、`env`；支持 OpenCode V1/V2 形态）；catalog 内置项与已管理条目跳过，绝不导入 `.agents/mcp.local.json`。默认只读规划，`--write` 写入；JSON 增加 `imported` 与 `import_skipped`；源文件缺失退出 2。
- 仅在 `--write` 且不带 `--check` 时执行迁移/导入写入；写入过 guard 且原子替换。尚不清理旧脚本，也不重写非 MCP 文件。

## packs list

```text
agents-kit packs list [--kind KIND] [--json] [--repo PATH]
```

- 只读目录列表；无需初始化项目。`--kind` 按 `rules`、`skill`、`agent`、`team`、`memory` 或 `config` 过滤（接受复数别名；未知类别退出 2）。
- 人类输出打印 6 个 profiles 与目录条目；`--json` 返回 `schema`、`kind`（过滤值或 null）、`profiles[]`（`name/description/packs/pack_count`）、`entries[]`（存在时含 `id/kind/path/category/summary/tags/tier/requires`）、`total` 与 `counts`。

## packs info

```text
agents-kit packs info <profile|pack-id> [--json] [--repo PATH]
```

- 只读查看 profile 名称（不含 `/`）或 `packs/index.json` pack id 的详情。未知 selector、缺少 selector 或目录非法时返回本地化错误并退出 2。
- Profile 信息展示描述、`packs`、`resolved` 闭包 id 与按类别计数 `counts`；pack 信息展示目录元数据、`installable`（config 条目不可安装）、可安装类别的 `files[]`（`source` 资源路径与 `.agents/` `destination`）、依赖它的 workflow/pack id `required_by` 以及闭包包含它的 `profiles`。`--json` 以 `type: "profile"|"pack"` 返回相同字段。

## packs install

```text
agents-kit packs install <profile|pack-id...> [--only rules,skills,agents,teams,memorys] [--adopt]
                         [--dry-run] [--diff] [--force] [--repo PATH]
agents-kit packs install --declared [--only rules,skills,agents,teams,memorys] [--adopt]
                         [--dry-run] [--diff] [--force] [--repo PATH]
```

- 需要已初始化项目（存在 `.agents/targets.json`）；位置参数为内置 profile 名（`minimal`、`standard`、`product-delivery`、`frontend`、`backend-security`、`full`）或 `packs/index.json` id（`rules/<pack>`、`skills/<name>`、`agents/<role>`、`teams/<team>`、`memorys/<name>`）；`--only` 按类别过滤。`--declared` 选择 `.agents/targets.json.packs` 中已声明的 pack id（与位置 selector 互斥；未声明任何 pack 时退出 2）。
- 从逻辑 `packs/` 资产（编写 checkout 为 `.agents/`，发布产物为嵌入 `packs/` 树）复制所选文件到 `<repo>/.agents/`（`rules/<pack>/**`、`skills/<name>/**`、`agents/*.md`、`teams/*.md`、`memorys/*.md`），字节安全读取（文件系统资源保留二进制与可执行位），去重追加已安装 id 到 `targets.json.packs`，并记录 `.agents/kit.lock` 的 `packs`（`selected[]` 与逐文件 `{sha256, pack}`；本地覆盖额外记录 `"overridden": true` 与 pack 基线哈希）。非 dev 写 lock 时还会为已存在、受仓库 containment/forbidden 约束且内容匹配当前运行 kit 目标的已知模板输出（`.agents/mcp.local.json.example`、`.githooks/pre-commit`、`scripts/agents/mcp-launch.py`/`.sh`/`.cmd`）记录/刷新 `lock.files` 基线；自定义、symlink、缺失或被禁止文件保持不受管理，已有/未知 `lock.files` 条目保持不变。`--dry-run` 只规划这些 lock 变化不写入；dev 模式永不修改 `kit.lock`。
- `--adopt` 用于已有定制项目自举：内容不同的普通文件记录为显式本地覆盖并保留，同时安装缺失 pack 文件；`--force` 将覆盖重置为上游 pack 内容。优先把项目专属规则放到项目自有目录/文件（如 `.agents/rules/agentskit/`），避免整文件覆盖 pack 管理文件；本仓库保持零 pack 覆盖。本仓库自举为单源方式：内置内容只在 `.agents/`（规则/技能/角色/专家团）修改一次，`packs/` 仅保留目录/profiles/模板/元数据，嵌入逻辑 `packs/` 树在发布构建时组装（ADR-0029）。使用 `PYTHONPATH=. python3 -m agents_kit --repo . packs install --declared` 刷新账本/元数据（同路径单源下幂等）。
- 冲突策略：相同内容跳过；磁盘哈希等于上一版 lock 哈希且归属同一 pack 的已管理文件可安全更新；不同/来源不明/跨 pack 文件以及 symlink/目录目标报冲突（退出 1，fail-closed 不写任何文件；symlink/目录与跨 pack 冲突不可用 `--force` 覆盖），除非 `--adopt` 将差异普通文件记录为显式本地覆盖。已记录覆盖在后续安装中保留且不参与 pack 哈希漂移；`--force` 可重置为上游内容。`--dry-run`/`--diff` 只预览不写入；若已记录覆盖对应的上游 pack 相对基线变化，`--diff` 还会输出本地覆盖（`a/... (local override)`）到当前上游（`b/... (upstream <pack>)`）的只读 unified diff，不自动合并或覆盖。dev 模式永不修改 `kit.lock`（打印警告），仍安装文件与 targets。
- 未知选择器、未初始化项目、过滤后选择为空、`--declared` 与位置 selector 同时使用、`--declared` 时未声明任何 pack，均返回本地化错误并退出 2。
- `check` 在当前 pack 内容与未修改受管理文件或已记录覆盖基线不同时报告 `PACK_SOURCE_UPDATED` warning（不导致 `check` 失败）；用 `packs install --declared` 刷新。

## workspace

```text
agents-kit workspace init     [--id ROOT_ID] [--dry-run] [--json] [--repo PATH]
agents-kit workspace adopt    [--check|--write] [--id ROOT_ID] [--inherit SURFACES|all|none]
                              [--json] [--repo PATH]
agents-kit workspace lock      [--write] [--json] [--repo PATH]
agents-kit workspace upgrade   [--to VERSION] [--dry-run] [--write-rejects] [--json] [--repo PATH]
agents-kit workspace promote-memory --from MEMBER --to MEMBER --files LIST [--mode merge|copy]
                              [--force] [--write] [--diff] [--json] [--repo PATH]
agents-kit workspace list     [--node ID] [--json] [--repo PATH]
agents-kit workspace validate [--json] [--repo PATH]
agents-kit workspace check    [--node ID] [--json] [--repo PATH]
agents-kit workspace sync     [--node ID] [--dry-run] [--prune] [--diff] [--force] [--json] [--repo PATH]
```

- `workspace init` 创建仅含根成员的 schema 1 `.agents/workspace.json`（`path: "."`、`parent: null`、`inherit: []`），要求已存在的真实根 `.agents/` 目录（targets/MCP 仍由 `agents-kit init` 创建），拒绝覆盖已有 manifest，支持 `--id ROOT_ID`（默认取通过校验的仓库目录名或 `root`）与 `--dry-run`/`--json`。JSON：`repo`、`manifest`、`root_id`、`members`、`dry_run`、`written`。
- `workspace adopt` 默认只读（`--check`）；仅当 manifest 不存在时 `--write` 才创建 `.agents/workspace.json`。它发现包含真实 `.agents/` 目录的非隐藏/非构建嵌套目录（跳过 symlink 目录；symlink `.agents/` 记录到 `skipped`），parent 取最近已发现祖先（否则为根），从叶目录名派生唯一确定 id（冲突追加 `-2`、`-3`），拒绝大小写不敏感的重复路径或深度 > 16，非根成员 `inherit` 默认包含全部 surface（`mcp,rules,skills,agents,teams`）；`--inherit none` 写 `[]`，也可传逗号列表。已有 manifest 绝不覆盖：adopt 只校验并报告（`manifest_present: true`、`migratable: false`、`valid`、findings、`written: []`；校验错误退出 1，格式/配置错误退出 2）。JSON 含 `repo`、`manifest`、`manifest_present`、`migratable`、`valid`、`root_id`、`members`、`findings`、`skipped`、`would_write`、`written`；写入经 guard/事务且只触碰 `.agents/workspace.json`（遵循根 `forbidden_paths`）。`--check` 与 `--write` 互斥。
- `workspace lock` 是默认只读的根账本快照命令（ADR-0042）：校验 manifest 后生成 `.agents/workspace.lock` schema 1（`schema`、`kit_version`、`manifest_sha256`、有序 `members[]` `{id,path,lock_path,lock_present,lock_sha256,kit_version}`），仅 `--write` 通过带 guard 的事务计划写入并遵循根 `forbidden_paths`；纯源成员记录 `lock_present: false`、`lock_sha256: null`、`kit_version: ""`；成员锁非法退出 2。JSON：`repo`、`lock_path`、`write`、`kit_version`、`manifest_sha256`、`members`、`would_write`、`written`。
- `workspace upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json]` 是显式工作区升级路径（ADR-0042）：校验工作区（manifest + 聚合/MCP），沿用 `upgrade` 的 `--to` 断言与按成员的基于哈希三方规划；纯源成员（targets 与 lock 皆无）跳过；只有其一的成员阻塞（退出 1、零写入）。聚合 JSON：`schema`、`dry_run`、`repo`、`manifest`、`workspace_lock_path`、`tool_version`、`target_version`、`dev_mode`、`ok`、`members[]`（已规划成员保留单项目规划字段并加 `id`/`path`/`status`）、`skipped[]`、`blocked[]`、`actions[]`、`counts`、`conflicts[]`、`unavailable_packs[]`、`sync_after_apply`；聚合 actions/conflicts 增加 `member`、`member_path`、`member_relative_path` 与工作区相对 `path`。干净写入需非 dev（dev 退出 2），预检成员/根 `forbidden_paths`，在一个工作区根 `ApplyTransaction` 内写入/删除全部成员并刷新 `.agents/workspace.lock`（失败回滚）；写入 JSON 增加 `mode: "apply"`、`dry_run: false`、`applied`、`written`、`deleted`、`workspace_lock_updated` 以及成员级 `applied`/`written`/`deleted`/`lock_updated`/`targets_updated`。重复应用幂等且绝不自动 sync。`--write-rejects`（不能与 `--dry-run` 同用）写带工作区前缀的 `.rej` 候选，不触碰受管理文件/成员锁/targets/workspace.lock，报告 `rejects[]`/`rejects_skipped[]`。
- `workspace promote-memory` 是显式工作区记忆共享/promote 路径（ADR-0041）；默认只读规划，`--write` 通过带 guard 的事务仅写目标成员的 `.agents/memorys/<name>`。`--from`/`--to` 必须是不同的合法成员；`--files` 需要简单 `.md` basename（不带后缀会补 `.md`）；源文件必须是真实、非 symlink、非空 UTF-8 文件。`--mode merge`（默认）创建缺失目标；已包含相同源文本时保持不变（幂等）；否则以空行分隔追加源内容。`--mode copy` 创建/保留一致目标，不同目标仅在 `--force` 时覆盖，否则冲突。任何冲突阻止全部写入（退出 1）；配置/校验/参数/源文件/guard/forbidden 错误退出 2。JSON：`repo`、`from`、`to`、`mode`、`force`、`write`、`ok`、`applied`、`files[]`（动作 create/update/unchanged/conflict）、`counts`、`conflicts[]`、`diff`、`would_write[]`、`written[]`。`--diff` 输出规划变更的 unified diff。
- 显式多级 manifest：`<root>/.agents/workspace.json` schema 1，包含唯一根成员（`path: "."`、`parent: null`、`inherit: []`）与子/孙成员 `{id, path, parent, inherit}`；`inherit` 是 `mcp,rules,skills,agents,teams` 的显式子集（默认不继承，沿边传播）。
- 校验保证 id/路径唯一、路径不越界、成员 `.agents/` 存在（源节点 targets/mcp 可选）、父链到根、无循环、深度 <= 16、同深度聚合无冲突；失败 fail-closed（`validate`/`check` 退出 1，`sync` 退出 2 且不写入）。
- `workspace list` 展示成员、继承、解析来源与只读祖先记忆摘要（`--node` 过滤）；`workspace check` 运行成员级 skills/rules/memory 门禁并校验根生成层 adapter/MCP 漂移、非根成员 lock/pack 与 pack 声明检查（路径带工作区前缀）以及可选 `.agents/workspace.lock` 校验（`WORKSPACE_LOCK_INVALID`/`WORKSPACE_LOCK_STALE`/`WORKSPACE_LOCK_DRIFT`；`--node` 限定成员诊断）。
- `workspace sync` 将所有成员 rules/skills/agents/teams 聚合进根生成层（更深/更具体成员优先；同深度内容不同为 `WORKSPACE_CONFLICT`），MCP 按深度合并非根成员并由根 `.agents/mcp.json` 最后覆盖；不写子成员 `.agents/` 或子宿主生成层。聚合源不支持 symlink 投递。
- 记忆保持节点本地可写；祖先记忆仅在 JSON 摘要中只读展示，不自动复制/合并；显式共享/promote 使用默认规划、`--write` 写入且冲突 fail-closed 的 `workspace promote-memory`。现有单项目 `sync`/`check` 不自动探测 manifest。

## sync

```text
agents-kit sync [--dry-run] [--prune] [--diff] [--worktrees] [--force] [--launchers]
                [--source PATH] [--target-root PATH] [--targets PATH] [--repo PATH]
```

- 需要已初始化仓库（`.agents/targets.json` 与有效 `.agents/mcp.json`）；否则退出 2。
- `--launchers` 额外从内嵌模板把 kit 管理的 MCP launcher 文件（`scripts/agents/mcp-launch.py`/`.sh`/`.cmd`）物化到已初始化仓库而无需运行 `init`；`--dry-run`/`--diff` 可预览。已有 kit 生成 launcher 会更新；遇到既有非 kit 文件（如宿主自定义 launcher）以冲突错误 fail-closed（退出 2）且零写入，因此需先移除/迁移宿主 launcher。普通 `sync` 保持 launcher 中立。
- 为所有启用宿主渲染生成层：
  - `.mcp.json` 顶层 `$comment` + `mcpServers`；OpenCode 输出对无配置/新项目默认 V2 `mcp.servers`，`mcp_format: auto` 保留已有 V1，显式 `mcp_format: v1|v2` 生效；保留非 `mcp` 键、现有风格与宿主 `instructions[]`；可读 JSONC 注释/尾逗号，但 `.jsonc` 目标含注释/尾逗号时重写 fail-closed。`.mcp.json`/OpenCode 存在未登记 MCP 名称时 exit 2 fail-closed 并提示导入/`--force`；`--force` 显式覆盖。
  - OpenCode agents：`.agents/agents/*.md` → `.opencode/agents/*.md`，输出 v2 原生 frontmatter（只读角色用 `permissions` 数组；省略 `model: inherit`；不透传 v1 `permission`/`tools`）；skills 保持 `.agents/skills` 原生读取（不复制）。可选 `role_fields.policy` 控制源字段丢失诊断/保留（`ROLE_FIELD_DROPPED`；默认 `warn`/`preserve`/`strict`/`off`）。可选 `skill_lint` strict profile 增加 frontmatter/引用/路径与触发矩阵检查（ADR-0053）。
  - CodeBuddy：`.agents/rules/**/*.md` → `.codebuddy/rules/**/*.md`（带 `description`/`alwaysApply` 与块列表 `paths:` frontmatter），skills 复制到 `.codebuddy/skills/<name>/`（带 `.agents-kit-generated` 标记），agents 渲染到 `.codebuddy/agents/`。
  - Qoder：rules 复制到 `.qoder/rules/`，skills 复制到 `.qoder/skills/<name>/`，agents 渲染到 `.qoder/agents/`。
  - 根 AGENTS `agents-skills`/`agents-memory`/`agents-mcp` marker 区域从 `.agents/` 确定性渲染并做漂移校验（`DRIFT_MARKER_CONTENT`）；markers 外内容保留。可选 `root_docs` 配置可重命名/退出 marker、紧凑技能/摘要，或设置 `max_bytes`（`ROOT_DOC_BUDGET_EXCEEDED`）。可选 `rule_lint` strict profile 增加引用/路径与挂载规则/MCP 路由检查（ADR-0054）。可选 `governance_lint` 增加角色/团队结构与生成文件跟踪检查（ADR-0055）；可复制门禁/证据模式位于 `templates/governance-patterns.md`。
  - 宿主路径与 `delivery`（`native|copy|symlink`）可在 `targets.json` 配置（`agents_source`/`agents_target`、`skills_source`/`skills_target`、`rules_source`/`rules_target` 或 `constraints_target`）；默认 OpenCode skills native、其余 copy。配置类型严格校验；symlink 为显式 opt-in；agents 与规则 frontmatter 转换拒绝 symlink。
  - 只读角色（`read_only: true`）统一降级：OpenCode 输出 v2 `permissions`（`edit`/`shell` deny），CodeBuddy/Qoder 去除写/执行工具并添加 `permission` deny 映射（`edit`/`write`/`shell`/`bash`）。生成角色卡/规则在 frontmatter 后（或顶部）携带稳定头，不写 kit 版本；保留二进制/可执行技能资产。
  - 源树含 symlink 时拒绝（绝不跟随/复制）。未实现的 surface/投递产生 warning（`ADAPTER_SURFACE_UNSUPPORTED`、`ADAPTER_DELIVERY_UNSUPPORTED`）；OpenCode `instructions[]` 缺失字面路径产生 `ADAPTER_INSTRUCTIONS_MISSING`；未知启用宿主产生 `ADAPTER_UNKNOWN_HOST`；陈旧的 kit 生成宿主产物（带头部注释文件、带 marker 的复制技能目录、指向 `.agents` 的受管软链）在 `check` 报 `ADAPTER_STALE`，仅 `--prune` 清理；无标记的用户宿主技能/外部 symlink 会被保留。
- 禁用项不输出；输出确定且幂等，连续两次 sync 字节一致。
- 内置项默认通过当前平台 launcher 包装脚本分发；若显式配置 `command` 覆盖则直接渲染解析后的命令。POSIX 渲染 `scripts/agents/mcp-launch.sh <name>`；Windows 渲染 `cmd /c scripts\agents\mcp-launch.cmd <name>`；两者都调用共享的 `scripts/agents/mcp-launch.py` 核心。自定义 stdio/remote 条目直接渲染。
- `--dry-run` 只计算不写入；`--diff` 打印统一 diff，可同时使用。
- P-mode 参数（相对 `--repo` 解析）：
  - `--source PATH`：canonical source 目录（如子模块 `.agents`）；项目 MCP 配置取 `<source>/mcp.json`。
  - `--target-root PATH`：生成层根目录（默认 `--repo`）。
  - `--targets PATH`：targets 配置路径覆盖。
  - 当 `--source` 与 `<target-root>/.agents` 不同时，父仓 `.agents/mcp.json` 按字段覆盖项目配置（`env` 按 key 合并）。adapter 源相对 `--source` 解析、输出相对 `--target-root` 解析，子模块 `.agents/` 不被修改。
- Guard：落盘前校验全部目标；拒绝写 canonical `.agents/`、路径穿越、符号链接目标/父目录与 `forbidden_paths`，拒绝时退出 2。
- `--worktrees` 解析已关联 Git worktree（保留仓库子目录映射）并逐个顺序运行 sync，每个结果打印 `worktree:` 标题；仓库/worktree 列表不可读时退出 2。`--prune` 用 guard/`forbidden_paths` 预检陈旧路径并在主事务提交后清理（带 guard 的 best-effort 清理）。`--force` 允许覆盖现有未登记 MCP 条目；未指定时 sync fail-closed 并提示 `adopt --from-mcp/--from-opencode --write`。

## check

```text
agents-kit check [--staged] [--worktrees] [--nested] [--json]
                 [--source PATH] [--target-root PATH] [--targets PATH] [--repo PATH]
```

- 严格只读；需要 `.agents/targets.json`（或 `--targets`），未初始化/JSON 非法/不支持 schema 退出 2。
- 运行 `mcp`、`skills`、`rules`、`memory`、`drift` 门禁；`--nested` 额外运行只读嵌套项目报告（仅 warning）。`--staged` 临时导出 Git 索引快照校验且不触碰工作树（只读 git 导出；非 Git 或索引不可读退出 2；`--source`/`--target-root`/`--targets` 必须为仓库相对路径且不得越出快照；JSON 增加 `"staged": true` 并将结果路径映射回 `--repo`）。`--worktrees` 校验所有已注册 Git worktree（保留仓库子目录映射），返回 `worktrees[]` 逐 worktree 结果与带 `worktree` 的顶层扁平 `findings`；不能与 `--staged` 同时使用（退出 2），非 Git 或 worktree 列表不可读时退出 2。
- 校验内容：`.agents/mcp.json` schema/字段（旧 schema 1 给 warning）、内置/自定义选择合法、启用项 launcher 存在、`local-mcap` 有 provider 或显式 command、生成层 `.mcp.json` 与 opencode `mcp` 与选择一致、禁用项无残留、生成层无 `.agents/mcp.local.json`/secret 类泄漏，以及 adapter 输出/软链漂移（`ADAPTER_GENERATED_MISSING`、`ADAPTER_DRIFT`、`ADAPTER_CONFIG_INVALID` 与 `ADAPTER_SURFACE_UNSUPPORTED`/`ADAPTER_UNKNOWN_HOST` 警告）。drift 门禁还会只读报告待恢复/无效的持久化事务日志（`TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID`），不恢复任何文件。
- 人类输出打印 `check: ok`（中文 `check：通过`）或 finding 行；`--json` 输出结构化 findings。
- 退出 `0` 无问题或仅 warning；`1` 存在 error finding；`2` 用法/配置/guard 错误。

Finding 代码：

| 代码 | 级别 | 含义 |
|---|---|---|
| `MCP_CONFIG_MISSING` | error | 缺少 `.agents/mcp.json` |
| `MCP_LEGACY_SCHEMA` | warning | schema 1 `mcpServers`；请运行 `adopt --write` |
| `MCP_UNKNOWN_SERVER` | error | 未知条目且无 command/url，或自定义服务器配置非法 |
| `MCP_PROVIDER_MISSING` | error | `local-mcap` 已启用但无 provider 实现且无显式 `command` |
| `MCP_LAUNCHER_MISSING` | error | 有启用项依赖 launcher，但 launcher 文件不存在 |
| `MCP_GENERATED_MISSING` | error | 缺少 `.mcp.json` 或 `.opencode/opencode.json` |
| `MCP_DRIFT` | error | 生成 MCP 块与选择不一致（运行 `sync`）或生成 JSON 非法 |
| `MCP_DISABLED_RESIDUE` | error | 禁用服务器仍出现在生成层 |
| `MCP_LOCAL_SECRET_LEAK` | error | 生成文件含本地覆盖值/引用或 secret 类 env 值 |
| `ADAPTER_GENERATED_MISSING` | error | 缺少预期 adapter 输出文件/软链；运行 `sync` |
| `ADAPTER_DRIFT` | error | adapter 输出内容/软链与计划不一致；运行 `sync` |
| `ADAPTER_CONFIG_INVALID` | error | 宿主路径越出目标根或 `delivery` 配置非法/不支持 |
| `ADAPTER_SURFACE_UNSUPPORTED` | warning | 声明的宿主 surface 未实现，已跳过 |
| `ADAPTER_UNKNOWN_HOST` | warning | 启用的宿主 kind 未知，已跳过 |
| `TRANSACTION_JOURNAL_PENDING` | error | `.cache/agents-kit/transaction/` 存在 active 或残留 committed 事务日志；用 `recover` 检查后 `recover --write` 恢复/清理 |
| `TRANSACTION_JOURNAL_INVALID` | error | 事务日志清单、路径或备份损坏/不安全；检查修复后再恢复（`recover` 退出 2 fail-closed） |

## status

```text
agents-kit status [--json] [--repo PATH]
```

- 只读项目摘要。人类输出行：工具/版本/来源、仓库、是否已初始化、宿主启停、MCP 启用数量/名称（无 MCP 配置时为 `未配置`）、记忆后端/MCP 可用性、lock 版本；配置/lock 有错误时追加 `错误：...`。
- `--json` 键包括 `tool`（`name/version/source/path/dirty`）、`repo`、`initialized`、`config`（`schema/kit_version/source/locale/packs/hosts/forbidden_paths/memory/root_docs/role_fields/memory_lint/skill_lint/rule_lint/governance_lint`）、初始化时的 `config_path`/`legacy_targets_path`、`memory`（`backend`、`configured`、`mcp_enabled`、`mcp_server`、`digest`、`workspace`、`command`、`available`、`install_hint`、`description` 以及各后端的 `script`/`script_present`/`note`）、`mcp`（`config_path`、`config_present`、`schema`、`legacy_schema`、`migration_needed`、`launcher`、`total`、`enabled`、`disabled`、`custom`、`generated`）、`lock`（`schema`、`kit_version`、`artifact`、`sha256`、`file_count`、`packs_selected`、`packs_file_count`、`packs_overridden`、`packs_health`：`{total, clean, stale[], modified[], missing[], overridden[], override_source_updated[], source_unavailable[]}`）与 `errors`。未初始化项目仍退出 0，`initialized: false`。`packs_health` 为只读健康度：`stale` 是落后于当前 pack 源的未修改受管理文件，`modified` 是未记录的本地改动，`overridden` 是全部已记录覆盖，`override_source_updated` 是其中上游已变化的子集，`source_unavailable` 是未覆盖但无法解析 pack 源的文件。

## mcp

```text
agents-kit mcp list    [--json] [--source PATH] [--target-root PATH] [--targets PATH] [--repo PATH]
agents-kit mcp status  [--json] [--source PATH] [--target-root PATH] [--targets PATH] [--repo PATH]
agents-kit mcp usage   [--since 7d] [--now ISO8601] [--server NAME]... [--all-projects]
                       [--db PATH] [--json] [--watch] [--interval 5..86400]
                       [--source PATH] [--target-root PATH] [--targets PATH]
                       [--lang en|zh-CN] [--repo PATH]
agents-kit mcp pins    [--pins PATH] [--repo PATH]
agents-kit mcp setup   [--force] [--pins PATH] [--repo PATH]
agents-kit mcp sync    [--force] [--pins PATH] [--repo PATH]
agents-kit mcp index   [--pins PATH] [--repo PATH]
agents-kit mcp enable  <name> [--repo PATH]
agents-kit mcp disable <name> [--repo PATH]
```

- `mcp list`：显示内置 catalog + 自定义条目、当前选择、来源（`default`/`project`/`parent`/`custom`/`legacy`）、依赖、可用性与解析后的命令。即使 `.agents/mcp.json` 不存在也可运行（显示 catalog 默认）。`--json` 返回 `repo`、`catalog_schema`、`config_path`、`config_present`、`legacy_schema`、`launcher`、`servers[]`（name/builtin/kind/enabled/default_enabled/source/type/requires/dependencies/available/explicit_command/command/url/version/provider/env_keys/valid/error）。
- `mcp status [--json] [--pins PATH]`：增加已初始化标志、配置摘要、生成层 `.mcp.json` 与 `.opencode/opencode.json` 的存在/一致性、`findings`、`consistent`/`ok`。当默认 `scripts/agents/mcp-servers.json`（或显式 `--pins`）存在时响应还包含 `pins`（`registry`、`toolchain {npm,pixi}`、逐服务器固定版本/解析/浏览器或 pixi env 状态，以及规范 `.agents/mcp.json` 启用名称）；人类输出打印 `[mcp] registry/toolchain/<server>/canonical` 行。默认注册表缺失则省略 `pins`；显式 `--pins` 缺失退出 2。`--json` 输出完整结构；人类输出打印服务器行、生成层状态与 findings。
- `mcp pins`：只读逐字打印宿主维护的固定版本注册表（`--pins PATH`，默认 `<repo>/scripts/agents/mcp-servers.json`）；注册表缺失退出 1。注册表 schema 为扁平 JSON 对象（服务器名→固定规格）：`kind`（`npm` 需要 `pkg`/`bin`/精确 `version`，`pixi` 需要 `pixi_env`/`task`/精确 `version`），可选 `args`、`browser`、`probe_mode`、`headless`、`probe`、`index_task`、`description`；未知字段、`latest`/空版本、非法类型以及非 token 值（服务器名/`pkg`/`bin`/`version`/`pixi_env`/`task` 含空白、控制字符或以 `-` 开头）fail-closed（退出 2）。
- `mcp setup [--force]` / `mcp sync [--force]`（别名）：针对固定版本注册表的显式写入/联网准备命令。npm 服务器只安装到项目本地前缀 `<repo>/.cache/agents-kit/mcp/npm`（绝不 `-g`）；pixi 服务器按仓库 manifest 安装其 `pixi_env`；固定版本的 Playwright 浏览器通过本地 Playwright CLI 安装。子进程只接收最小 allowlist 环境（仅 PATH/HOME/TMPDIR/区域设置/XDG/pixi/Playwright 平台/Windows 系统变量；环境秘密被丢弃，`npm install` 在包规格前显式加 `--`）。安装状态为 JSON schema 1 `{"schema":1,"servers":{"<name>":{"kind":"npm","pkg":...,"version":...,"bin":...}}}`，原子写入 git-ignored 缓存 `<repo>/.cache/agents-kit/mcp/install-state.json`；损坏状态会被忽略并重新准备。已固定服务器幂等显示 present；`--force` 强制重装；缺少工具链为可见 SKIP（退出 3，含部分就绪的混合运行），失败非零退出。只有这些显式命令可联网；`list`/`status`/`usage`/`pins`/`check`/`sync` 绝不调用 npm/pixi 或隐式准备。
- `mcp index`：使用项目本地固定 `codegraph` 二进制（回退 `PATH`）构建项目索引；仅当 `<repo>/.codegraph` 不存在时运行 `codegraph init`，随后运行 `codegraph index`；缺少二进制为可见 SKIP（退出 3）。
- 宿主暴露：CLI 动作为 `list`、`status`、`usage`、`pins`、`setup`、`sync`、`index`、`enable`、`disable`；`enable`/`disable` 仅写 `.agents/mcp.json`（随后运行 `sync`），`setup`/`sync`/`index` 为显式准备/构建写入。`probe` 与 `launch` 属于辅助协议/门禁，不是 `mcp` CLI 动作。 离线探测辅助以模块 CLI 提供（`python3 -m agents_kit.mcp.probe --repo PATH [--memory-policy FILE] [--probe-mode --probe-root DIR] [server]`；退出 0/3/1/2 语义同为成功/SKIP/失败/用法），不是 `mcp` 动作。
- `mcp enable <name>` / `mcp disable <name>`：**只修改** `<repo>/.agents/mcp.json`，绝不修改生成文件。支持内置项（缺省时显式补写）与已声明的自定义条目。未知名称、未初始化仓库（缺 targets 或 mcp 配置）或旧 schema 1 退出 2；成功后提示 `sync`/`check` 下一步。
- 旧 schema 1 不能直接 `enable`/`disable`，请先运行 `adopt --write`。
- `mcp usage`：基于 `sync` 物化报告缓存的只读用量视图。默认窗口 `7d`；`--now` 仅一次性可用。只校验 `<target_root>/.cache/agents-kit/tools/mcp-usage-report.py`（无 symlink 组件、canonical containment、`O_NOFOLLOW` 同 fd 哈希对比忽略 `AGENTS_KIT_ASSETS` 的不可变内置模板字节、校验副本写入私有 0700 临时目录），以隔离子进程执行报告（`-I`、`shell=False`、精确环境 allowlist、stdout 16 MiB 上限、stderr 丢弃），并传入解析后的 `--repo`、`--target-root`、映射后的 `--source-dir`/`--targets`、`--db`、`--lang` 与 `--server`；P-mode 与相对路径相对解析后的仓库根解析。缓存缺失/篡改/stamp 越界退出 2 并提示 sync。`--json` 一次性输出 schema 1 JSON/错误信封（argparse/校验失败同样；人类错误 EN/zh-CN 本地化）。`--watch` 需要 POSIX TTY 与可用 `TERM`，拒绝非空 `CI` 与 `--json`/`--now`，使用原地 ANSI 清屏与光标隐藏/恢复，瞬时报告码保留最后一帧并显示 `STALE`，致命/未知/协议错误退出 2，Ctrl-C 退出 130、SIGTERM 143、SIGHUP 129，interval 为完成后休眠。Windows watch 以 `USAGE_WATCH_UNSUPPORTED_PLATFORM` 失败；Windows 一次性查询仍可用。有效超时为 `AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS`（默认 60s）+ 15s 硬宽限；无效超时在启动前失败。
- `mcp usage -h` 等帮助入口使用 raw-argv `-h/--help` 预扫描（在非法/互斥参数、非 TTY、缺少缓存/TERM 时仍可用）。该命令 `--lang` 严格仅接受 `en|zh-CN`；未知值退出 2 `USAGE_INVALID`。报告错误/警告码集从源码同步（`ReportError` AST 提取；警告码含 `AMBIGUOUS_TOOL_NAME`）；未知错误致命，未知警告安全透传。

## doctor

```text
agents-kit doctor [--json] [--repo PATH]
```

- 只读检查：`python>=3.8`、`repo_exists`、`git_repo`、`targets_present`、`targets_valid`、`kit_lock_present`、`lock_valid`、`mcp_config_valid`、`dev_override`、`forbid_dev`，以及可选工具可用性 `node`、`pixi`、`chromium`、`provider`（查找 `scripts/agents/mcp-mcap.py` / MediaServo 路径）、`mcp_fetch` 模式与可选 `memory` 后端可用性/安装提示/sidecar 脚本存在性（高级 ReMe 带 `note`）。绝不安装或下载。
- `targets_present` 以及缺少 `kit.lock`/`.agents/mcp.json` 属于信息/可选项；已存在但非法的 targets 配置、`kit.lock` 或 `.agents/mcp.json` 会使对应的非可选 `targets_valid`/`lock_valid`/`mcp_config_valid` 检查失败（`memory` 报告为未检查）。顶层 `ok` 忽略 `targets_present` 与可选项；每项包含 `ok` 与 `detail`。命令退出 0（诊断用途；缺失可选工具或缺失可选配置显示 `WARN`，不视为失败）。

## upgrade

```text
agents-kit upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json] [--repo PATH]
```

- `--dry-run` 是只读规划且可在 dev 模式运行（`dev_mode: true`）。普通 `upgrade` 是严格 fail-closed 写入：存在任何冲突/不可用 pack 时退出 1 且不写任何东西（包括 `.rej`）。`--write-rejects` 是显式 opt-in 模式，只为有目标内容的冲突写 `<path>.rej` 上游候选，绝不修改受管理文件、`targets.json` 或 `kit.lock`。
- 写入与 `--write-rejects` 需要非 dev 的正式发布 kit 产物；dev 模式退出 2。`--write-rejects` 不能与 `--dry-run` 同时使用。
- `--to VERSION` 可选（默认当前运行 kit 版本），且必须与运行 kit 产物的基础版本一致，因为目标内容来自其嵌入资产；不会联网拉取/下载。非法版本退出 2；不匹配时退出 2 并指出当前运行版本。需要已初始化的 `.agents/targets.json` 与 `.agents/kit.lock`；缺少/非法配置或 lock 退出 2。
- 对所选 pack 的 `lock.packs.files` 基线、当前本地文件与目标 pack 文件做比较，动作有 `unchanged`、`create`、`update`、`delete`、`preserve_override`、`conflict`（保留已记录覆盖；本地/上游分歧、文件缺失、未登记差异文件、symlink/目录/越界目标、不可用 pack、所有权/目标冲突以冲突 fail-closed）。
- 已有通用 `lock.files` 条目会映射到当前运行 kit 的确定性模板目标（`.agents/mcp.local.json.example`、`.githooks/pre-commit`、`scripts/agents/mcp-launch.py`/`.sh`/`.cmd`），使用 `unchanged`/`update`/`conflict` 动作并带 `source: "template"`：本地 == 目标为 unchanged；本地 == 基线且目标不同为 update；上游未变时保留本地修改并保持 unchanged；未知路径、本地缺失/不安全、本地与上游分歧以及与 pack 账本冲突以冲突 fail-closed。`packs install` 会为内容匹配的已知模板输出写入 `lock.files`；`init` 仍不写 `kit.lock`。
- 干净的写入先预检全部 guard、将原始目标快照到 `.cache/agents-kit/transaction/` 下的持久化仓库内日志（首次修改前 fsync 备份 + active 清单），再原子写入/更新创建与更新文件（pack 与已映射模板文件，保留可执行/模板 mode）、仅删除匹配基线的普通文件、保留覆盖并刷新其账本基线、更新 pack 账本记录、已映射 `lock.files` 基线及按需更新 `kit.lock`/`targets.json` 的 `kit_version`，且不自动 `sync`。写入与删除共享同一个持久化事务：任何被捕获的 IO/guard/中断失败都会按逆序回滚已替换/创建/删除的文件、symlink、mode 与新建空目录（内容已匹配时跳过）；回滚不完整会报告组合错误（退出 2）并保留日志供恢复。进程死亡留下 active 日志，`check` 报告该状态，`recover`/`recover --write` 检查恢复或清理（ADR-0043）。校验/冲突失败不写任何文件；guard 错误退出 2。
- reject 候选写入同样是事务性的，中途失败会回滚。人类输出按模式区分（plan/apply/rejects）；已映射模板的计划动作带 `[模板]` 标签。`--json` 返回计划字段，另外：apply 增加 `mode: "apply"`、`dry_run: false`、`applied`、`written`、`deleted`、`lock_updated`、`targets_updated`；rejects 增加 `mode: "write-rejects"`、`dry_run: false`、`applied: false`、`rejects[]`（`path`/`reject_path`）、`rejects_skipped[]`、`written[]`，并覆盖有目标内容的 pack 与已映射模板冲突。
- 退出码：dry-run `0` 无问题 / `1` 冲突或不可用 pack；apply `0` 已应用（含无变化）/ `1` 被阻止；write-rejects `0` 操作成功（查看 `rejects`/`conflicts` 了解剩余冲突）；`2` 用法/配置/版本/lock/guard 错误。写入完成（或解决 rejects）后运行 `sync` 再 `check`。

## recover

```text
agents-kit recover [--write] [--json] [--repo PATH]
```

- 检查或恢复 `.cache/agents-kit/transaction/` 下中断的持久化事务日志（ADR-0043）。默认只读规划；`--write` 恢复 active 条目并清理日志。可在任意已存在仓库目录运行，绝不由 `check`/`sync`/`upgrade` 隐式触发。
- 日志包含 `journal.json`（schema 1：`transaction_id`、`state: active|committed`、有序 `entries[]` 含 `path`/`kind` 以及 file 的 `backup`/`mode`/`sha256`/`size` 或 symlink 的 `link`，另含 `created_dirs[]`）与 `backup-N.bin`。`recover` 恢复前校验 schema、安全仓库相对路径（拒绝绝对/穿越/盘符/冒号/越界/日志冲突路径）、日志祖先非 symlink，以及 active 备份大小/SHA-256。
- 规划 JSON：`schema`、`repo`、`journal_path`、`present`、`write`、`ok`、`transaction_id`、`state`、`entries[]`（`path`、`kind`、`action: restore|remove|cleanup`）、`created_dirs[]`、`would_restore[]`、`would_remove_dirs[]`、`restored[]`、`removed_dirs[]`、`cleaned`、`orphan_cleaned`、`would_clean_orphan`；committed 日志额外暴露 `would_cleanup`。`--write` 按逆序恢复 active 条目、移除空的新建目录并清理日志（`restored[]`、`removed_dirs[]`、`cleaned: true`）。committed 日志仅清理（`cleaned: true`，不恢复文件）。无清单的日志目录报告为孤立目录，会阻塞新的写入事务直到清理，且仅 `--write` 时移除（`orphan_cleaned: true`）。清单损坏、路径不安全（含 `.git/**` 等 VCS 元数据与项目 `forbidden_paths`）、备份缺失/symlink 或哈希/大小不匹配退出 2，文件与日志保持不动。恢复幂等；残留日志会使新写入事务退出 2 并提示 `recover --write`。
- `check`（drift 门禁）与 `workspace check` 只读报告 `TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID`；出现这些 finding 时 `check` 退出 1。

## dev

```text
agents-kit dev install-cache [artifact] [--allow-unverified]
```

- 开发者辅助命名空间。`install-cache <artifact>` 校验 `agents-kit-<version>.pyz` 与必需的同目录 `SHA256SUMS`（除非 `--allow-unverified`），原子复制到 `AGENTS_KIT_CACHE`（默认 `~/.cache/agents-kit/<version>/`）且幂等。`scripts/build_release.py`/`scripts/dev.py` 仍可用；另见 `scripts/verify.sh|.cmd` 与 `scripts/build-release.sh|.cmd`。

## JSON 输出与 findings

- 支持 `--json` 的命令：`check`、`status`、`doctor`、`recover`、`upgrade`（dry-run/写入/rejects）、`workspace` 动作、`packs` list/info、`mcp list`、`mcp status`。JSON 键/标识符在各语言下保持稳定英文；输出缩进且按 key 排序。
- `check --json` 结构：`repo`、`target_root`、`targets_path`、`legacy_targets`、`findings[]`（`code`、`severity`、`path`、`message`）、`gates: {"mcp": [...], "skills": [...], "rules": [...], "memory": [...], "drift": [...]}`（`--nested` 时加 `nested`）、`errors`、`warnings`、`ok`。退出码仍按 findings（有 error 为 1）。
- `check` 的 warning（`MCP_LEGACY_SCHEMA`）不导致失败；error 导致退出 1。
- 统一 JSON 契约：所有 `--json` 输出中 `errors`/`warnings` 都是整数计数（不是列表）；明细位于 `findings[]`（`code`/`severity`/`path`/`message`）或按命令提供的 `error_messages[]`/`warning_findings[]`。`status --json` 提供 `errors`、`warnings` 与 `error_messages[]`；`workspace sync --json` 提供 `warnings`（计数）与 `warning_findings[]`。退出 2 的致命 JSON 信封为 `{"ok": false, "error": "<message>", "errors": 1, "warnings": 0, "error_messages": ["<message>"], "findings": []}`。契约 fixture 位于 `tests/fixtures/json_contracts/`，由 `tests/test_json_contracts.py` 校验。

---
