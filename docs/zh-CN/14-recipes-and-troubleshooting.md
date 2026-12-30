# 14 · 典型流程与故障排查

[English](../14-recipes-and-troubleshooting.md) | 简体中文

> 目标导向流程与常见故障修复。命令/参数速查见 [12-cli-reference.md](12-cli-reference.md)；配置细节见 [13-configuration-reference.md](13-configuration-reference.md)。

### 新项目初始化

```bash
mkdir -p /path/to/new-project
cd /path/to/AgentsKit

python3 -m agents_kit --repo /path/to/new-project init --mcp
python3 -m agents_kit --repo /path/to/new-project sync
python3 -m agents_kit --repo /path/to/new-project check --json
```

指定 MCP 集合与语言元数据：

```bash
python3 -m agents_kit --repo /path/to/new-project init \
  --languages rust,cpp --hosts opencode,project --mcp local-codegraph,local-serena
```

### 已有项目接入 / 迁移

```bash
# 1. 只读识别（旧 targets 路径/schema 与 MCP schema 1/2）
python3 -m agents_kit --repo /path/to/existing adopt --check

# 2. 需要时写入迁移（规范 targets schema 3 + MCP schema 2）
python3 -m agents_kit --repo /path/to/existing adopt --write

# 3. 预览并渲染 MCP 生成层，然后校验
python3 -m agents_kit --repo /path/to/existing sync --dry-run --diff
python3 -m agents_kit --repo /path/to/existing sync
python3 -m agents_kit --repo /path/to/existing check --json
```

若 `status` 显示 `mcp.legacy_schema: true` / `migration_needed: true`，说明文件使用旧 `mcpServers`；`adopt --write` 会转为 schema 2 并保留显式服务器集合。

### 启用 / 禁用 MCP（含 `local-mcap` provider）

```bash
python3 -m agents_kit --repo /path/to/project mcp list --json
python3 -m agents_kit --repo /path/to/project mcp disable local-playwright
python3 -m agents_kit --repo /path/to/project mcp enable local-serena
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project sync
python3 -m agents_kit --repo /path/to/project check --json
```

`local-mcap` 需要项目自有 provider 或显式 command：

```bash
# 方式 A：在默认候选路径提供项目自有 provider
# 如 scripts/agents/mcp-mcap.py 或 3rdparty/MediaServo/scripts/agents/mcp-mcap.py

# 方式 B：在 .agents/mcp.json 指向已有 provider 路径
# "local-mcap": {"enabled": true, "provider_path": "3rdparty/MediaServo/scripts/agents/mcp-mcap.py"}

# 方式 C：显式 command 覆盖（直接渲染，无需 launcher）
# "local-mcap": {"enabled": true, "command": "python3", "args": ["scripts/agents/mcp-mcap.py"]}

python3 -m agents_kit --repo /path/to/project mcp enable local-mcap
python3 -m agents_kit --repo /path/to/project sync
python3 -m agents_kit --repo /path/to/project check --json
```

在 provider/command 就绪前，`check` 会退出 1 并报 `MCP_PROVIDER_MISSING`；补充 provider 后重新运行 `check`（若使用默认路径则无需改配置，否则更新 `.agents/mcp.json`）。`enable` 本身只修改 `.agents/mcp.json` 并成功返回，finding 在下一次 `check` 出现。

```bash
# Launcher 行为示例（在目标仓库根目录执行）
./scripts/agents/mcp-launch.sh local-codegraph
./scripts/agents/mcp-launch.sh local-mcap
# Windows cmd/PowerShell：scripts\agents\mcp-launch.cmd local-codegraph
# 缺 provider/command 时以非零退出并打印明确错误
```

### 自定义 MCP（remote/stdio，例如 qt-docs）

在 `.agents/mcp.json` 的 `servers` 下添加条目，然后 `sync`/`check`：

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-codegraph": {"enabled": true},
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true},
    "local-mcap": {"enabled": false},
    "my-tools": {
      "enabled": true,
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "some-mcp-server@1.2.3", "--stdio"],
      "env": {"LOG_LEVEL": "info"}
    },
    "qt-docs": {
      "enabled": true,
      "type": "remote",
      "url": "https://qt-docs-mcp.qt.io/mcp"
    }
  }
}
```

生成 `.mcp.json` 中 `my-tools` 为 `{type: "stdio", command: "npx", args: [...], env: {...}}`，`qt-docs` 为 `{type: "remote", url: "..."}`；opencode 生成等价 `mcp` 条目。不要把密钥写进跟踪配置：本地 env 值放到 `.agents/mcp.local.json`（launcher 运行期合并）；`check` 会对生成层中的 secret 类 env 报错。

### 日常开发、pre-commit 与 CI

当前可用的只读校验（MCP 门禁），在 AgentsKit checkout 中针对目标项目运行：

```bash
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project check --json
```

如果已经在目标项目内且 `PYTHONPATH` 指向 checkout（或已安装 `agents-kit`），改用 `--repo .` 即可：

```bash
PYTHONPATH=/path/to/AgentsKit python3 -m agents_kit --repo . check --json
```

- 退出 1 表示存在 findings（漂移运行 `sync`，其他按配置/provider 修复）；退出 2 表示调用/配置/guard 错误。
- `check` 运行 MCP 门禁 + 轻量 `skills`/`rules`/`memory`/`drift` 门禁（含根 marker 内容、lock/pack 账本、adapter 输出漂移/陈旧），`--nested` 启用嵌套报告；`--staged` 校验暂存区 Git 索引快照且不触碰工作树（非 Git/索引非法退出 2）；`--worktrees` 校验/同步所有已注册 Git worktree（逐 worktree 结果；`--staged` 与 `--worktrees` 不能同时使用）。`upgrade` 对 packs 与已映射 `lock.files` 模板目标支持 dry-run、可捕获失败时持久化事务日志/回滚的 fail-closed 写入与显式 `--write-rejects`（写入需非 dev；未知 `lock.files` 路径 fail-closed；内容匹配的已知模板由 `packs install` 记录）；中断写入通过 `agents-kit recover [--write]` 检查/恢复；`claude`/`cursor`/`codex` adapter 仍属路线图。
- CI 中请固定 AgentsKit checkout/commit，通过 `PYTHONPATH`/`scripts/agents-kit` 调用（或未来固定包）；不希望允许 dev 覆盖时设置 `AGENTS_KIT_FORBID_DEV=1`。不要手改生成的 `.mcp.json`/`.opencode/opencode.json`，改 `.agents/mcp.json` 后运行 `sync`。

### P-mode：子模块父子仓布局

例如 ms_rtc + `3rdparty/MediaServo`：

```bash
# 源在子模块中；生成层与 targets 属于父仓
python3 -m agents_kit --repo /path/to/parent sync \
  --source 3rdparty/MediaServo/.agents \
  --target-root . \
  --targets .agents/targets.json

python3 -m agents_kit --repo /path/to/parent check --json \
  --source 3rdparty/MediaServo/.agents \
  --target-root . \
  --targets .agents/targets.json
```

- P-mode 路径相对 `--repo` 解析（或绝对路径）。
- MCP 合并顺序：catalog 默认 < 项目 `<source>/mcp.json` < 父仓 `<target-root>/.agents/mcp.json` 覆盖。
- 父仓拥有 `--target-root` 下的生成产物；绝不写入子模块源 `.agents/`。
- P-mode 渲染 MCP 与启用宿主 adapter 到目标根；子模块源 `.agents/` 保持只读。显式多级子模块/嵌套工作区请使用 `agents-kit workspace init`（仅根）、`workspace adopt --check/--write`（发现嵌套真实 `.agents/` 成员）、`workspace lock --write`（根成员锁账本）、`workspace upgrade`（原子成员升级/账本刷新）或 `workspace promote-memory`（显式记忆合并/复制）配合 `.agents/workspace.json`，无需串联 P-mode 参数。若写入被中断，先运行 `agents-kit recover` 再 `agents-kit recover --write` 恢复后继续。

### 开发态覆盖已安装 / 项目入口

```bash
# 直接以 checkout 代码操作项目，不改 lock、不替换已安装包
PYTHONPATH=/path/to/AgentsKit python3 -m agents_kit --repo /path/to/project check --json

# 测试项目 shim（POSIX：把 templates/agents-kit.shim.tmpl 复制为 tools/agents-kit；
# Windows：把 templates/agents-kit.shim.cmd.tmpl 复制为 tools\agents-kit.cmd）
cd /path/to/project
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit mcp status --json

# 显式可执行文件/产物覆盖（shim 或 CLI dev 身份）
AGENTS_KIT_BIN=/path/to/agents-kit.pyz tools/agents-kit status

# CI/生产 hook 禁止所有 dev 覆盖
AGENTS_KIT_FORBID_DEV=1 tools/agents-kit check --json
AGENTS_KIT_FORBID_DEV=1 AGENTS_KIT_DEV=/path/to/AgentsKit python3 -m agents_kit --repo . status
```

Dev 模式向 stderr 打印 `[agents-kit DEV] <version> (<path>) dirty=<bool>`，并在 `status --json` 中报告 `tool.source="dev"`/`dirty`。`--repo` 选择项目；`--source/--target-root/--targets` 选择 P-mode 路径；`AGENTS_KIT_DEV` 选择运行实现——三者语义不同。`AGENTS_KIT_FORBID_DEV=1` 会拦截 `AGENTS_KIT_DEV`、`AGENTS_KIT_BIN` 与 `--kit-bin`。

### 语言切换

```bash
python3 -m agents_kit --lang zh-CN status --repo /path/to/project
AGENTS_KIT_LANG=zh-CN python3 -m agents_kit mcp list --repo /path/to/project
python3 -m agents_kit --lang zh-CN --help
```

默认英文；解析顺序 `--lang` > `AGENTS_KIT_LANG` > `en`。JSON 键/标识符保持英文；人类可读消息/帮助本地化。文档：根目录英文主文档与 `*.zh-CN.md` 镜像；`docs/` 英文与 `docs/zh-CN/` 镜像。

---

### 与 rulesync、Ruler 及其他宿主协作

AgentsKit 保持 `.agents/` 为唯一真源，并有意识地不追求通用原生宿主覆盖（ADR-0044）。推荐协作方式：

1. **其他工具输出中已有 MCP 条目：** 用 `agents-kit adopt --from-mcp --write`（根 `.mcp.json`）或 `agents-kit adopt --from-opencode --write`（OpenCode 配置）显式导入并检查生成的 `.agents/mcp.json`；仅当你确实要覆盖未登记条目时才用 `sync --force`。导入绝不读取 `.agents/mcp.local.json`。
2. **仓库已在使用 rulesync / Ruler：** 选定唯一真源。推荐保留 `.agents/`（与 AgentsKit `targets.json`）为真源，把 rulesync/Ruler 输出视为下游消费者（例如导出 `.agents/rules/`、`.agents/skills/`、`.opencode/agents/`），或者一次性迁移后只提交一个真源。不要让两个工具同时声称拥有同一批生成文件。
3. **尚未支持的宿主：** 不要临时硬加原生 adapter。使用现有适配器（OpenCode/project MCP/CodeBuddy/Qoder）、在 `agents-kit sync` 之外运行的项目自有小导出脚本，或提交 owner 批准的 adapter ADR。kit 未管理的生成文件保持非托管；不要创建第二套隐藏配置树。
4. **切换工具后的清理：** 主动移除旧工具文件，并运行 `agents-kit sync --prune`/`check --json` 验证陈旧 kit 产物已清理且规范树保持一致。

### 使用 init 生成根文档

`agents-kit init --with-root-docs` 通过共享最小文档 renderer 创建含三组标记区域（skills、memory、MCP）的最小根 `AGENTS.md`；已存在则拒绝覆盖。`init` 也会确保 `.gitignore` 忽略 `.cache/agents-kit/`。随后运行 `agents-kit sync` 填充标记。不带该参数时，根文档仅在已含标记配对（或启用记忆后端/eligible MCP）时才会更新。

### 记忆刷新（basic-memory）

规范记忆保持为 `.agents/memorys/**/*.md`（决策仅追加并注明 supersedes/amends；写前密钥预检；推测内容留在聊天/计划）。MCP 只读检索；持久事实用正常受控编辑写入，然后运行 `agents-kit sync` 刷新递归缓存镜像，再运行配置的 `memory-index` 任务重建搜索（仅文本 probe 用 search-only 预索引：`basic-memory reindex --search --project main`）。`sync` 绝不运行索引器。本地 FastEmbed 缓存按仓库隔离；离线/运维混合检索先预热缓存并设 `HF_HUB_OFFLINE=1`。缓存或 MCP 不可用时直接读/grep `.agents/memorys/*.md`。固定 `basic-memory == 1.1.0`（11 个只读工具）；未知版本/工具漂移 fail-closed。

### MCP 使用报告（只读咨询性）

至少启用一个 MCP server 时，`sync` 会把 `templates/mcp-usage-report.py.tmpl` 物化到 git-ignored `.cache/agents-kit/tools/mcp-usage-report.py` 并写入 `.cache/agents-kit/mcp-sync.json`。该报告为独立 Python 3.8+ 标准库脚本，绝不在 `check`/CI 中运行，也不修改宿主数据。默认通过 SQLite 在线备份生成私有快照；可传 `--db PATH`（或 `OPENCODE_DB`/`--discover-db-via-opencode`）及边界参数如 `--max-db-bytes 12G --max-wal-bytes 1G --max-rows 5000000 --timeout-seconds 600`。P-mode 使用 `--source-dir`/`--targets`（与 sync 的 `--source`/`--targets` 对应）解析 freshness stamp；仅在数据库已静止时使用 `--snapshot-mode quiesced-copy`（或显式 `--quiesce-confirm`）。人类输出支持 `--lang en|zh-CN`；JSON 键保持英文。报告输出 schema 1 JSON，绝不输出 prompt/args/秘密/session ID，对畸形/超大行跳过并给清洗后的 warning，对过期/缺失 stamp 或不支持 schema fail-closed。Windows 使用 `py -3` 调用。

需要受支持的缓存 CLI 视图时，运行 `agents-kit mcp usage [--since 7d] [--json]`（一次性）或 `agents-kit mcp usage --watch --interval 30`（仅 POSIX TTY）。CLI 会用不可变内置模板校验缓存，并以隔离的子进程/环境参数执行私有校验副本；`--db`、`--server`、`--all-projects`、`--now`（仅一次性）、P-mode 参数与严格 `--lang en|zh-CN` 映射到报告。缓存缺失/篡改会以 exit 2 和 `agents-kit sync` 提示 fail-closed。watch 对瞬时报告错误保留最后一帧并显示 `STALE`，所有退出路径恢复光标（Ctrl-C 130、SIGTERM 143、SIGHUP 129），并在 Windows watch 上 fail-closed；参见 CLI 参考与 ADR-0057。

### MCP 使用 Rollout Runbook

1. 在同步触发词/router 前采集 pre-rollout 基线：在 `docs/plans/2026-12-28-mcp-usage-assurance-rollout-record.md` 固定 `rollout_start`，并对历史窗口运行 `--now <rollout_start-UTC-ISO>`（`--since 14d`）；不要把 rollout 后会话当基线。
2. trial 至少运行 14 天且范围内至少 10 个项目会话；低于该下限结果为 `inconclusive`，不得禁用任何 server。
3. 达到下限后，对 eligible 非派生且 calls 为零的 server 记录 per-server calls/failures、会话分母、决策、owner/date 与报告 evidence hash，再执行 `agents-kit mcp disable <name>` + `agents-kit sync`。
4. 用 `agents-kit mcp enable <name>` + `sync` 重新启用后，启用集非空时会重新生成缓存报告；派生 memory server 永不给出禁用建议。Windows 使用 `py -3` 及上述报告参数。

## 故障排查

| 现象 | 原因 / 处理 |
|---|---|
| `repo path is not a directory`（退出 2） | 先创建目标目录；`--repo` 必须是已存在目录（绝对或相对 cwd） |
| `sync: no .agents/targets.json found ...`（退出 2） | 先运行 `init`，或用 `--repo`/`--targets` 指向已初始化项目 |
| `missing .agents/mcp.json` / `MCP_CONFIG_MISSING` | 先 `init` 或创建 schema 2 `.agents/mcp.json`；`mcp enable` 需要已初始化 targets 与配置 |
| `mcp enable/disable` 退出 2 | 未知服务器名、未初始化仓库，或旧 schema 1（先 `adopt --write`） |
| `sync` 因未登记 MCP 条目退出 2 | 现有 `.mcp.json`/OpenCode 含未在 `.agents/mcp.json` 声明的服务器；用 `agents-kit adopt --from-mcp`/`--from-opencode --write` 导入，或显式 `agents-kit sync --force` 覆盖 |
| `sync` 因 `.jsonc` OpenCode 配置退出 2 | JSONC 注释/尾逗号无法在重写时保留；改用纯 JSON 配置或先移除注释再 sync |
| `check` 退出 1 且 `MCP_DRIFT` | 生成 `.mcp.json`/opencode `mcp` 与 `.agents/mcp.json` 不一致；运行 `sync`（不要手改生成文件） |
| `MCP_DISABLED_RESIDUE` | 禁用服务器仍残留在生成层；运行 `sync` 清除 |
| `MCP_LAUNCHER_MISSING` | 恢复当前平台 launcher 包装（POSIX 为 `scripts/agents/mcp-launch.sh`，Windows 为 `scripts/agents/mcp-launch.cmd`）及 `mcp-launch.py` 核心（例如在临时副本重新 `init`），或配置显式 `command` |
| `MCP_PROVIDER_MISSING` | 启用 `local-mcap` 前先在 `scripts/agents/mcp-mcap.py` / `3rdparty/MediaServo/scripts/agents/mcp-mcap.py` 提供项目 provider（或设置 `provider_path` / 显式 `command`） |
| Launcher 报缺 provider/node/pixi | 在环境中安装/配置对应工具；launcher 有意不自动安装。npm 离线主机请预填充缓存或使用 `command`/`args` 覆盖 |
| `local-serena` 报 pixi `found pyproject.toml without tool.pixi section` | 仓库有 `pixi` 但缺少项目 pixi manifest。新增项目自有 `pixi.toml`（或 `[tool.pixi]` 段），定义 `serena` 环境（Python >=3.11、`serena-agent==2.1.0`）与 task `mcp-serena = "serena start-mcp-server --context=ide --project-from-cwd"`；随后运行 `sync`/重载 MCP 宿主。仅有 `pixi` 可执行文件不代表已就绪 |
| MCP 面板缺少 `local-playwright` | Catalog 默认禁用，但本仓库在 `.agents/mcp.json` 中显式启用 `local-playwright`；其他项目需执行 `agents-kit mcp enable local-playwright` 再 `sync`，用 `doctor` 确认 node/Chromium，并重载宿主会话 |
| 宿主 MCP 面板出现仓库配置里没有的 `remote-desktop` | 它是宿主/会话注入的服务器（例如 Orca Remote Desktop），不在 `.agents/mcp.json`、内置 catalog 或生成文件中；`agents-kit check`/`sync` 不管理它 |
| `MCP_LOCAL_SECRET_LEAK` | 从跟踪配置/生成文件移除密钥；把本地 env 覆盖移到不跟踪的 `.agents/mcp.local.json` 并运行 `sync` |
| `MCP_LEGACY_SCHEMA` warning | `.agents/mcp.json` 使用 schema 1 `mcpServers`；运行 `adopt --write` 后 `sync` |
| `MCP_UNKNOWN_SERVER` | 自定义条目缺少 command/url、启用的 stdio 缺少 command，或 remote 缺少 url；检查 `.agents/mcp.json` |
| Guard 报 forbidden path / symlink / traversal（退出 2） | 移除生成路径上的符号链接，不要让 `sync` 写 canonical `.agents/`，并检查 targets 的 `forbidden_paths` |
| `check` 报治理 finding | 按 finding 的 code/path 修复；门禁覆盖 MCP 与轻量 skills/rules/memory/drift（含 adapter 漂移/陈旧、根 marker 内容与 pack 账本），`--nested` 仅报告嵌套项目；`upgrade` 可规划/写入升级与显式 rejects（packs + 已映射 `lock.files` 模板；未知 `lock.files` fail-closed） |
| `packs install` 冲突（退出 1） | 已有文件与预设内容不同、由其他 pack 管理，或目标是 symlink/目录；冲突 fail-closed 不写任何文件；先检查报告路径（symlink/目录与跨 pack 冲突不可强制） |
| `ADAPTER_STALE` | kit 生成宿主产物不再有 `.agents/` 源对应；确认后运行 `sync --prune` 或 `workspace sync --prune` |
| `TRANSACTION_JOURNAL_PENDING` / `TRANSACTION_JOURNAL_INVALID` | 带 guard 写入被中断或 `.cache/agents-kit/transaction/` 留有日志；先用 `agents-kit recover` 只读检查，再运行 `agents-kit recover --write` 恢复 active 文件并清理日志。若为 `INVALID`，先按报告的清单/备份路径或哈希错误检查修复再重试；不要盲目删除可疑日志 |
| 写入命令退出 2 且提示 `unfinished transaction journal` | 上一次事务需要恢复；先 `agents-kit recover` 查看、`agents-kit recover --write` 恢复/清理后再重试写入 |
| `WORKSPACE_*` 错误 | 修复 `.agents/workspace.json` 成员/路径/父级/循环/深度或报告的聚合冲突；可用 `workspace init` 或 `workspace adopt --check`/`--write` 引导（绝不覆盖已有 manifest）；通过 `workspace lock --write` 或 `workspace upgrade` 刷新根 `.agents/workspace.lock`；共享记忆仅通过显式 `workspace promote-memory`（默认规划、`--write` 应用、copy 覆盖需 `--force`）；`workspace validate` 给出准确 code/path；校验通过前 `workspace sync` 拒绝写入 |
| `ADAPTER_DRIFT` / `ADAPTER_GENERATED_MISSING` | 宿主 adapter 生成物不一致或缺失；修改 `.agents/` 源（或 `targets.json` 的路径/投递方式）后运行 `sync` |
| `sync`/`check` 在 checkout 可用，复制独立 pyz/wheel 后失败 | 使用当前 `scripts/build_release.py`/`pip wheel` 重新构建（已内嵌资产）；检查 `AGENTS_KIT_ASSETS` 是否指向了过期/不完整目录 |
| `AGENTS_KIT_FORBID_DEV=1` 报错（退出 2） | 取消 `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin`；CI/生产策略禁止覆盖 |
| `--lang fr` 警告并回退英文 | 仅支持 `en` 与 `zh-CN` |
| Windows 上使用 launcher/shim | 使用 `scripts\agents-kit.cmd` / `tools\agents-kit.cmd` 与 `py -3 -m agents_kit`（或 `python`）；生成的 `sync` 使用 `cmd /c scripts\agents\mcp-launch.cmd <name>`。安装 Python 3.8+；`.cmd` 包装脚本无需 POSIX shell |
| 共享 checkout 切换系统后出现 `MCP_DRIFT` / `MCP_LAUNCHER_MISSING` | 生成的 launcher 包装脚本因平台而异（`.sh` vs `.cmd`）；在当前系统重新运行 `sync`，并确保两个包装脚本存在（必要时在临时副本重新 `init`） |

---
