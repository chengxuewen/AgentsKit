# 13 · 配置参考

[English](../13-configuration-reference.md) | 简体中文

> MCP 目录/配置、生成输出、targets 与 lock 文件参考。CLI 行为见 [12-cli-reference.md](12-cli-reference.md)；规范契约见 [PROTOCOL.zh-CN.md](../../PROTOCOL.zh-CN.md)。

## 内置 MCP 目录

目录文件：[`packs/mcp/servers.json`](../../packs/mcp/servers.json) schema 2（不含密钥和机器路径）。4 个内置项：

| 名称 | 类型 / pin | 依赖 | 默认（`default_enabled`） | 启动行为 |
|---|---|---|---|---|
| `local-codegraph` | npm `@colbymchenry/codegraph` `1.6.7`，args `serve --mcp` | `node`（及 `npx`） | 启用 | launcher 优先运行项目本地 `.cache/agents-kit/mcp/npm/node_modules/.bin/codegraph`，否则离线预检（`npm exec --offline` + `npx --offline --yes`）；联网拉取需显式 `allow_fetch: true` |
| `local-playwright` | npm `@playwright/mcp` `0.0.82` | `node`、`chromium`（Playwright 浏览器） | 禁用 | launcher 优先运行项目本地已安装 bin，否则离线预检（`npm exec --offline` + `npx --offline --yes`）；联网拉取需显式 `allow_fetch: true` |
| `local-serena` | pixi env `serena`、task `mcp-serena` `2.1.0` | `pixi` + 项目 pixi manifest（`serena` 环境与 `mcp-serena` task） | 启用 | launcher 默认离线运行 `pixi run --as-is -e serena [--manifest-path <repo>/.agents/pixi.toml] mcp-serena`（联网需显式 `allow_fetch: true`）；目标仓库必须提供 pixi manifest（例如 `.agents/pixi.toml` 或 `pixi.toml`），包含 `serena` 环境与 task |
| `local-mcap` | kind `project`，provider `MediaServo` | `python3` + 项目 provider（或显式 `command`） | 禁用 | launcher 运行 `python3 <provider>`；默认候选 `scripts/agents/mcp-mcap.py` 与 `3rdparty/MediaServo/scripts/agents/mcp-mcap.py` |

说明：

- launcher 是薄分发器（不做网关）且**默认离线**：npm 服务器优先运行 `agents-kit mcp setup` 的项目本地安装（`.cache/agents-kit/mcp/npm/node_modules/.bin/<bin>`），否则离线预检本地 npm 缓存（`npm exec --offline` + `npx --offline --yes`）；pixi 服务器使用 `pixi run --as-is`；缺失包时明确失败且不发起网络请求。联网拉取/安装需在 `.agents/mcp.json`/`.agents/mcp.local.json` 顶层或每服务器显式 `allow_fetch: true`，且 `AGENTS_KIT_MCP_OFFLINE=1` 始终强制离线。`mcp list`/`mcp status`/doctor 显示 fetch 模式（`fetch=allowed|disabled`/`mcp_fetch`）但不下载；显式 `command`/`args` 覆盖仍归用户所有。launcher 会前置仓库 pixi-env 的 `bin` 目录（发现 node/npm/npx/pixi），设置 `POLYORCH_AGENT_ROOT`/`AGENTS_KIT_AGENT_ROOT`，且仅对派生 memory 服务器接受 `--probe-mode --probe-root <dir>` 并校验私有临时根目录。
- launcher 使用跨平台 Python 核心（`mcp-launch.py`）加薄 POSIX `.sh` 与 Windows `.cmd` 包装脚本。POSIX 使用 `exec`（继承 stdio）；Windows 使用 `subprocess` 继承 stdio，并对 `.cmd`/`.bat` 命令走 `cmd /c`。`mcp list`/`doctor` 在 Windows 上接受本地 Python 可执行文件。已初始化仓库可通过 `agents-kit sync --launchers` 显式物化 kit 管理的 launcher 文件而无需运行 `init`；遇到既有非 kit 文件冲突时 fail-closed（退出 2），绝不覆盖。
- `local-mcap` provider 代码归项目所有；AgentsKit 不内置/复制 MediaServo 代码。若启用了 `local-mcap` 但既无 provider 文件又无显式 `command`，`check` 报 `MCP_PROVIDER_MISSING`（退出 1），launcher 会明确报错并退出 2。
- `mcp list`/`doctor` 只探测不安装/不下载：node 可执行文件、`pixi`、Chromium/Playwright 浏览器位置、`python3`、provider 文件；输出包含 fetch 模式（`allow_fetch`/`mcp_fetch`）。当前探测只检查工具可执行文件与浏览器缓存，不检查项目 pixi manifest/env/task 就绪状态；缺少 pixi manifest 的项目启动 `local-serena` 时仍会失败，直至补齐 manifest（见 [14-recipes-and-troubleshooting.md](14-recipes-and-troubleshooting.md) 排障）。

## `.agents/mcp.json`（schema 2）

`init --mcp` 默认输出（显式 4 项，按 catalog 默认）：

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-codegraph": {"enabled": true},
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true},
    "local-mcap": {"enabled": false}
  }
}
```

内置项可缺省，缺省项按 catalog `default_enabled` 生效。例如下面只写 `local-playwright` 会启用它，而 codegraph/serena 仍默认启用、mcap 默认禁用：

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-playwright": {"enabled": true}
  }
}
```

项目覆盖（合并优先级：catalog 默认 < 项目 `.agents/mcp.json` < 父仓 P-mode 覆盖（如适用）；`env` 按 key 合并，其余字段替换）：

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-codegraph": {
      "enabled": true,
      "version": "1.6.7",
      "args": ["serve", "--mcp"],
      "env": {"LOG_LEVEL": "info"}
    },
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true},
    "local-mcap": {
      "enabled": false,
      "provider_path": "scripts/agents/mcp-mcap.py"
    },
    "custom-stdio": {
      "enabled": true,
      "type": "stdio",
      "command": "my-mcp",
      "args": ["--serve"]
    },
    "qt-docs": {
      "enabled": true,
      "type": "remote",
      "url": "https://qt-docs-mcp.qt.io/mcp"
    }
  }
}
```

支持字段：

- 内置项：`enabled`、`command`、`args`、`version`（npm 包版本）、`env`；`local-mcap` 额外支持 `provider_path`/`provider_script`/`script`/`provider`（路径）或 `provider_paths`；可用 `type: "remote"` + `url` 转为远程条目。
- 自定义条目（名称不在 catalog）：`enabled`（默认 `true`）、`type`（`stdio`/`local`/`remote`/`http`）、`command`（字符串或列表）、`args`、`env`、远程的 `url`。启用的自定义 stdio 必须有 `command`；启用的 remote 必须有 `url`；既不在 catalog 又无 command/url 的条目报错。
- 显式 `command` 覆盖会直接渲染解析后的命令，不再通过 launcher 分发（同时满足 `local-mcap` 的 provider 要求）。
- 禁用项绝不渲染。
- 仍兼容读取旧 schema 1：`{"schema": 1, "mcpServers": {"name": {"command": "...", "args": [...], "env": {...}}}}`。`check` 以 warning `MCP_LEGACY_SCHEMA` 报告，`status` 显示 `legacy_schema: true`/`migration_needed: true`，`adopt --write` 迁移为 schema 2。schema 1 按显式集合生效（不自动注入 catalog 默认项）。

## 生成的 `.mcp.json` 与 `.opencode/opencode.json`

`sync` 在目标根（默认 `--repo`）写入两个文件：

`.mcp.json`（显式 4 项默认选择，playwright/mcap 禁用）：

```json
{
  "$comment": "Generated by agents-kit; do not hand-edit.",
  "mcpServers": {
    "local-codegraph": {
      "type": "stdio",
      "command": "scripts/agents/mcp-launch.sh",
      "args": ["local-codegraph"]
    },
    "local-serena": {
      "type": "stdio",
      "command": "scripts/agents/mcp-launch.sh",
      "args": ["local-serena"]
    }
  }
}
```

`.opencode/opencode.json` 在文件不存在时默认创建 OpenCode V2 基础结构（更新时保留已有非 `mcp` 键；除非 host 策略覆盖，否则保留已有 V1/V2 结构与 `stdio` 风格；V2 使用 `mcp.servers`，V1 使用 `mcp.<name>`）：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "$comment": "Generated by agents-kit; do not hand-edit.",
  "mcp": {
    "servers": {
      "local-codegraph": {
        "type": "local",
        "command": ["scripts/agents/mcp-launch.sh", "local-codegraph"]
      },
      "local-serena": {
        "type": "local",
        "command": ["scripts/agents/mcp-launch.sh", "local-serena"]
      }
    }
  }
}
```

`targets.json` 的 host 策略支持 `mcp_format: "auto" | "v1" | "v2"`（默认 `auto`）：已有 V1 配置保持 V1，无配置/新项目默认 V2，显式 `v1`/`v2` 强制转换。OpenCode `file` 可指向 `.opencode/opencode.jsonc`（或当 `.json` 不存在时自动检测同目录 `.jsonc`）；可读取 JSONC 注释/尾逗号，但 `.jsonc` 目标含注释/尾逗号时重写会 fail-closed（`sync` 退出 2）并保持文件不变。若 `.mcp.json` 或 OpenCode `mcp`/`mcp.servers` 中已有未登记服务器名，`sync` 默认退出 2 fail-closed（用 `adopt --from-mcp`/`--from-opencode --write` 导入，或 `sync --force` 覆盖）。

自定义/覆盖后的生成示例：

```json
{
  "mcpServers": {
    "custom-stdio": {"type": "stdio", "command": "my-mcp", "args": ["--serve"], "env": {"LOG_LEVEL": "info"}},
    "qt-docs": {"type": "remote", "url": "https://qt-docs-mcp.qt.io/mcp"}
  }
}
```

OpenCode 对应条目：stdio/local 使用 `command` 数组，环境变量键名为 `environment`（不是 `env`）；remote 使用 `{"type": "remote", "url": "..."}`（V2 省略 `enabled`，V1 包含 `"enabled": true`）。Windows 上默认生成条目在 `.mcp.json` 与 opencode `mcp` 中使用 `cmd /c scripts\agents\mcp-launch.cmd <name>` 而非 `.sh` 包装；`sync`/`check` 按当前操作系统解析包装脚本（因此在共享 checkout 切换平台后请重新运行 `sync`）。

## `.agents/mcp.local.json`（仅运行期）

- 用于本地 env/密钥覆盖；复制 `.agents/mcp.local.json.example` → `.agents/mcp.local.json` 并保持不跟踪。
- launcher 核心（`scripts/agents/mcp-launch.py`，由 `.sh`/`.cmd` 包装调用）在运行期读取，按 `servers.<name>` 覆盖合并到项目配置之上（`env` 按 key 合并）。`check` 也可**只读**读取它，仅用于检测生成文件是否泄漏其值（绝不回显值）；`sync`/渲染器/`mcp list`/`status`/`doctor` 从不读取它，它不会出现在 `.mcp.json` 或 `.opencode/opencode.json`。
- `check` 会扫描生成文件是否包含 `mcp.local.json` 引用、本地文件中的值或 secret 类 env key（如名称含 `token`/`secret`/`password`/`api_key`），命中报 `MCP_LOCAL_SECRET_LEAK`。
- 示例（与 init 示例一致）：

```json
{
  "schema": 2,
  "servers": {
    "local-codegraph": {
      "env": {"EXAMPLE_TOKEN": "replace-locally"}
    }
  }
}
```

## `.agents/targets.json`（schema 3）

规范项目声明文件。`init` 基于 [`packs/targets/default.json`](../../packs/targets/default.json) 生成：

```json
{
  "schema": 3,
  "kit_version": "0.1.0",
  "source": ".agents",
  "locale": "en",
  "packs": ["rules/common", "rules/rust"],
  "hosts": [
    {"label": "opencode", "kind": "opencode", "enabled": true, "file": ".opencode/opencode.json"},
    {"label": "project", "kind": "mcp", "enabled": true, "file": ".mcp.json"},
    {"label": "codebuddy", "kind": "codebuddy", "enabled": false}
  ],
  "forbidden_paths": ["CODEBUDDY.md", ".codebuddy/mcp.json", ".cursor/skills", ".claude/skills"]
}
```

- 兼容读取旧位置用于迁移：`.agents/agents/targets.json`、`scripts/agent-targets.json`、`scripts/agents/agent-targets.json`；旧 `targets[]` 形态被接受，`adopt --write` 迁移到规范 `.agents/targets.json` schema 3。
- `locale`（默认 `en`，支持 `zh-CN`）为项目元数据；`forbidden_paths` 由写入 guard 强制执行。
- `hosts` 声明确实驱动 MCP + adapter 渲染：`surfaces`、源/目标路径与 `delivery`（`native|copy|symlink`）对 OpenCode、CodeBuddy、Qoder 生效；未知 kind 给 warning。`claude`/`cursor`/`codex` 仍禁用。`packs install` 会把所选预设 id 追加到 `packs`。
- 可选 `governance_lint` 对象启用角色/团队结构与生成文件跟踪检查（ADR-0055；默认 `profile: "off"`）：
  - `profile`：`off` 或 `strict`。
  - `require_acceptance`：要求每个角色正文含非空 `My acceptance:` 行（默认 `false`）。
  - `generated_tracked`：启用本地只读 git 跟踪/忽略检查（默认 `false`）；git/worktree 不可用时报 `GENERATED_TRACKED_UNAVAILABLE`。
  - `generated_paths`：待校验的安全相对生成路径（默认 `["AGENTS.md", ".mcp.json", ".opencode/opencode.json"]`）。
- 可选 `rule_lint` 对象启用规则引用/路径与 MCP/挂载检查（ADR-0054；默认 `profile: "off"`）：
  - `profile`：`off` 或 `strict`。
  - `allow_ids`：引用解析接受的外部 C/D/PIT ID。
  - `allow_paths`：允许缺失的反引号仓库路径 token。
  - `mcp_router_rule`：源目录下可选安全的 MCP 路由规则相对路径；设置后已启用 MCP 服务器必须在其中点名，且必须挂载到 OpenCode `instructions[]`。
- 可选 `skill_lint` 对象启用更强技能检查（ADR-0053；默认 `profile: "off"`）：
  - `profile`：`off` 或 `strict`（strict 启用 frontmatter/引用/路径检查）。
  - `triggers_file`：`.agents/skills/` 下可选安全相对矩阵路径（如 `TRIGGERS.md`）；`null`/空禁用矩阵检查。
  - `triggers_severity`：触发归属 findings 的 `warning`（默认）或 `error`。
  - `allow_commands`：无需本地技能目录即可接受的 `/skill` 外部命令名。
  - `allow_paths`：本地不存在也接受的相对路径 token。
- 可选 `memory_lint` 对象启用结构化记忆检查（ADR-0052；默认 `profile: "off"`）：
  - `profile`：`off`（默认）或 `structured`。
  - `allow_ids`：本地引用解析接受的外部 ID 可选列表（默认 `[]`）。
  - `evidence_lint`：可选布尔值（默认 `false`），要求声明句写明命令/测试证据。
  - `max_status_bytes`（默认 8000）、`max_file_bytes`（默认 262144）、`max_chunk_entries`（默认 64）：正整数值/分块上限。
- 可选 `role_fields` 对象控制源角色字段丢失策略（ADR-0051；省略默认 `warn`）：
  - `policy`：`warn`（报告 `ROLE_FIELD_DROPPED` warning，不改变输出）、`preserve`（把保留的丢弃字段确定性追加到生成角色正文）、`strict`（提升为 error 使 `check` 失败）或 `off`（不诊断不保留）。
- 可选 `repo_templates` 对象将安全相对目标路径映射到模板驱动文档（默认 `{}`；需 `template` 或 `markers`）：
  - `template`：可选安全相对模板路径（渲染到目标；省略时对现有目标文件原地更新 marker）。
  - `markers`：marker 名到渲染器的映射，写入 `<!-- BEGIN:<name> -->` 与 `<!-- END:<name> -->` 之间：
    - `kind: "lines"`：`file` 安全相对行来源，可选 `join`（默认 `", "`）与正整数 `width` 换行。
    - `kind: "skills"`：从 `.agents/skills/*/SKILL.md` 渲染行，可选 `template`（`{{rows}}`、`{{count}}` 占位符）、`limit`、`links`、`first_sentence`、`strip_cjk`。
    - `kind: "decisions"`：活动账本 `active` + 分块归档 `archive` 路径与必需 `template`（`{{latest}}`、`{{count}}`、`{{first}}`、`{{last}}`、`{{chunks_label}}`、`{{active_label}}`、`{{active_link}}`、`{{index_link}}` 占位符）。
  - `check` 只读报告 `TEMPLATE_DOC_DRIFT`/`TEMPLATE_DOC_MISSING`/`TEMPLATE_DOC_INVALID`；`sync` 通过正常 guard/transaction 计划并写入渲染结果。
- 可选 `inventory_lint` 对象启用严格的手工维护文档清单检查（默认 `profile: "off"`）：
  - `structure`：`{file, section}` — `git ls-files` 的受跟踪顶层路径必须出现在该章节的代码块树中（`INVENTORY_STRUCTURE_MISSING`/`INVENTORY_STRUCTURE_OMITS`）。
  - `directories`：`{readme, root, flat_sections, placeholders}` 列表 — README 必须列出 `flat_sections` 下每个规则文件及其它所有子目录，且代码块树不得列出不存在的文件（`INVENTORY_README_MISSING`/`INVENTORY_OMITS_FILE`/`INVENTORY_OMITS_DIR`/`INVENTORY_ABSENT_FILE`）。
  - 非 git/不可读 worktree 报告 `INVENTORY_UNAVAILABLE`。
- 可选 `quota_lint` 对象启用从 Markdown 表格解析上限的严格配额检查（默认 `profile: "off"`）：
  - `caps_file`/`caps_section` 指定 Markdown 表格；标签含 `role`、`mcp`、`team` 的行作为上限。
  - `roles_dir`、`mcp_file`（schema 2）、`teams_dir` + `teams_ignore` 指定计数来源。
  - Findings：`QUOTA_CONFIG_MISSING`/`QUOTA_CONFIG_INVALID`/`QUOTA_ROLES_EXCEEDED`/`QUOTA_MCP_EXCEEDED`/`QUOTA_TEAM_MEMBERS_EXCEEDED`。
- 可选 `budget_lint` 对象启用严格的常驻上下文/文档预算与生成清单（默认 `profile: "off"`）：
  - `instructions`：`{file, max_total_bytes}` — 校验 JSON `instructions[]` 条目存在且总字节不超上限（`BUDGET_INSTRUCTIONS_INVALID`/`MISSING`/`EXCEEDED`）。
  - `files`：`{path, max_bytes}` 文件上限列表（`BUDGET_FILE_MISSING`/`EXCEEDED`）。
  - `docs`：`{root, default_max_bytes, file_caps, prefix_caps}` Markdown 文档上限（`BUDGET_DOC_EXCEEDED`）。
  - `decisions`：`{active_max_bytes, chunk_max_bytes, chunk_max_entries}` 权威决策账本/分块归档上限、连续性、索引新鲜度与活动尾部顺序（`BUDGET_ACTIVE_DECISIONS_EXCEEDED`/`BUDGET_CHUNK_*`/`BUDGET_DECISIONS_INDEX_*`/`BUDGET_ACTIVE_TAIL_ORDER`）。
  - `inventory`：`{path, template, rules_dir, skills_dir}` 在 `sync` 时按模板占位符（`{{instructions_total}}`、`{{instruction_rows}}`、`{{rule_rows}}`、`{{skill_rows}}` 及大小/上限字段）渲染生成清单，`check` 报告 `BUDGET_INVENTORY_MISSING`/`STALE`/`INVALID`。
- 可选 `root_docs` 对象控制根文档所有权与大小（ADR-0050；省略保持当前行为）：
  - `markers`：把逻辑角色 `skills`/`memory`/`mcp` 映射到 marker 名称（默认 `agents-skills`/`agents-memory`/`agents-mcp`）；名称匹配 `[A-Za-z0-9][A-Za-z0-9_.-]*` 且跨角色唯一。
  - `managed`：`["skills","memory","mcp"]` 的有序唯一子集（默认全部）；未管理的 marker 不渲染、不追加、不替换、不做配对检查或漂移检查；`[]` 关闭根文档管理。
  - `skills_summary`：`full`（默认）或 `compact`（技能表描述截断为 80 字符加 `...`）。
  - `max_bytes`：每个 kit 受管根文档的可选正整数字节预算；超出时 `check` 报告 `ROOT_DOC_BUDGET_EXCEEDED`。

## `.agents/kit.lock`（schema 1）

固定 kit 版本与已安装文件哈希的协议记录（完整契约见 [PROTOCOL.zh-CN.md](../../PROTOCOL.zh-CN.md)）：

```json
{
  "schema": 1,
  "kit_version": "0.1.0",
  "artifact": "agents-kit-0.1.0.pyz",
  "sha256": "<64 hex>",
  "files": {
    ".agents/rules/common/security.md": "<sha256>"
  },
  "packs": {
    "selected": ["rules/common", "skills/repo-audit"],
    "files": {
      ".agents/rules/common/coding-style.md": {
        "sha256": "<pack 基线 sha256>",
        "pack": "rules/common",
        "overridden": true
      },
      ".agents/skills/repo-audit/SKILL.md": {
        "sha256": "<64 hex>",
        "pack": "skills/repo-audit"
      }
    }
  }
}
```

当前行为：存在时由 `status`/`doctor` 读取（`lock` 摘要/文件数、`kit_lock_present`）；`packs install`（非 dev 模式）写入/更新 `packs` 账本（`selected`、逐文件 `{sha256, pack}`，本地覆盖记录 `"overridden": true`），并为内容匹配的已知 kit 模板输出记录/刷新 `files` 基线（自定义/不安全/被禁止文件保持不受管理，已有/未知条目保留）；`init`、`adopt`、`sync` 不写入；`upgrade --dry-run` 只读并报告 `version_updates`/pack 基线动作；非 dev `upgrade` 写入使用持久化事务日志更新 pack 账本基线、已映射 `lock.files` 模板基线与 `kit_version`（被捕获的 IO/guard/中断失败会回滚，进程死亡可用 `recover --write` 恢复）（`--write-rejects` 只写 `.rej` 候选，绝不写 lock）；通用 `lock.files` 条目映射到当前运行 kit 的已知模板目标，未知路径 fail-closed；dev 模式永不修改；多文件写入在 `.cache/agents-kit/transaction/` 记录事务日志（见下节）。

## `.cache/agents-kit/transaction/`（持久化事务日志）

`ApplyTransaction` 用于崩溃恢复的可丢弃仓库内运行期状态（ADR-0043；规范契约见 [PROTOCOL.zh-CN.md](../../PROTOCOL.zh-CN.md)）。绝不放在 `.agents/`，应被 git 忽略（本仓库已忽略 `.cache/agents-kit/`；`init` 会确保项目 `.gitignore` 包含该忽略行）。

- `journal.json`（`schema: 1`）：`transaction_id`、`state`（`active` 或 `committed`）、有序 `entries[]`（`path`、`kind: missing|file|symlink|directory`；file 条目附加 `backup`、`mode`、`sha256`、`size`；symlink 条目附加 `link`）与 `created_dirs[]`。
- `backup-N.bin`：file 条目的原始文件字节，在发布清单及首次修改前 fsync。
- active 日志必须用 `agents-kit recover` 检查后 `agents-kit recover --write` 恢复；损坏的清单/备份退出 2 fail-closed。committed 残留只需清理；无清单的孤立目录会阻塞新的写入事务，直到通过 `recover --write` 移除。恢复会拒绝 VCS 元数据路径（`.git/**`）、本地专用保护路径与项目有效的 `forbidden_paths`。`check` 与 `workspace check` 报告 `TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID` 且绝不修改文件。

---
