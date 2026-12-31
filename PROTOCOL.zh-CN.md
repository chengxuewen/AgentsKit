# AgentsKit Protocol

[English](PROTOCOL.md) | 简体中文

本文件定义 AgentsKit 与仓库、宿主适配器、开发者/CI 之间的稳定协议。实现可以演进，但以下契约变更需要升 **MAJOR** 版本并写入 CHANGELOG。

- 协议版本：`schema 3`（目标声明）
- 工具版本：SemVer `MAJOR.MINOR.PATCH`
- 最低运行环境：Python 3.8+，仅标准库（离线可用）

---

## 1. 术语

| 术语 | 定义 |
|---|---|
| Kit | AgentsKit 工具本体（`agents-kit` 包/CLI/产物） |
| Consumer Project | 使用 AgentsKit 的业务仓库（如 ModuKit、ms_rtc、PolyOrch） |
| Canonical Source | 项目内 `.agents/` 单源树（rules/skills/agents/memorys/mcp.json/targets.json） |
| Generated Layer | 由 `.agents/` 确定性渲染出的宿主配置和根文档（AGENTS.md、SKILL.md、CONSTRAINTS.md、.mcp.json、.opencode/* 等） |
| Host / Adapter | 渲染目标（`opencode`、`project`、`codebuddy`、`qoder`；其余禁用/未来接入） |
| Gate | 只读校验器，发现漂移/违规返回非零 |
| Lockfile | `.agents/kit.lock`，记录模板版本、产物哈希、kit 管理文件哈希，用于升级与复现 |
| Workflow Entry Skill | 可选的 `tier: workflow` 技能，按阶段薄编排具名专项技能（ADR-0037） |
| Specialist Skill | 承载详细流程的原子技能；默认层级；可直接调用 |
| Dev Override | 开发时显式覆盖已安装版本的机制（`AGENTS_KIT_DEV` / `AGENTS_KIT_BIN` / `--kit-bin`） |

---

## 2. 项目内目录协议

```text
<project>/
  .agents/
    targets.json          # 宿主声明 + 语言包 + kit 版本需求（schema 3）
    kit.lock              # 安装/升级记录（由 kit 写入，不手改）
    rules/                # 项目/本地规则目录（如 agentskit/）+ 已安装 pack 规则（common/、<lang>/），Markdown
    skills/<name>/SKILL.md
    agents/<role>.md      # 角色卡（frontmatter: name/description/mode/read_only/tools/skills/model）
    teams/<team>.md       # 可选专家团编排（name/description/mode/lead/members/skills/model）
    memorys/              # status/conventions/decisions/pitfalls/backlog 等 Markdown
    mcp.json              # canonical MCP server 集合（可含 local override 模板）
    mcp.local.json.example
  tools/agents-kit        # 可选薄 shim；解析并执行锁定版本（见 §7）
  AGENTS.md               # 手写叙事 + 生成区域（markers）
  SKILL.md / CONSTRAINTS.md
  .mcp.json / .opencode/opencode.json / .opencode/agents/ ...
```

项目专属规则可放在 `.agents/rules/` 下未列入 `packs/index.json` 的本地规则目录（例如 `.agents/rules/agentskit/`）。消费项目中 `.agents/rules/common/` 等已安装 pack 目录应保持原样上游副本并通过 `packs install --declared` 刷新（ADR-0028）。在 AgentsKit 编写仓库中，`.agents/` 是内置规则/技能/角色/专家团内容的唯一源；`packs/` 是薄目录/profiles/模板/元数据层，checkout 资源解析将逻辑 `packs/{rules,skills,agents,teams}/...` 路径映射到 `.agents/...`，发布构建从 `.agents/` 加元数据/模板组装完整逻辑嵌入 `packs/` 树（ADR-0029）。可选的 `.agents/teams/<team>.md` 声明把角色卡组合成编排工作流。团队 frontmatter 使用 `name`、`description`、`mode: primary`、`lead`、`members`（角色名）与 `skills`（既有技能名），并可含编排元数据 `when_not_to_use`、`max_rounds`、`stop_conditions`、`handoff`、`deliverables`。专家团是声明式编排元数据：adapter 支持后宿主可渲染，kit 本身绝不把它们作为服务或 Agent 启动。技能可选声明 `tier: workflow` 与 `requires: [专项技能名]`（ADR-0037）：工作流入口技能是薄且用户可见的编排入口（阶段流程 + 加载契约），专项技能默认 `tier: specialist` 且不得声明 `requires`，工作流只依赖专项技能（最多两层）。`packs/index.json` 将工作流 `tier`/`requires` 镜像为 pack id（`skills/<name>`）；`packs install` 会递归展开工作流依赖，profiles 必须对其引用闭合。生成的 `agents-skills` marker 先列工作流入口技能，再列专项技能。详见 [docs/zh-CN/11-workflow-layering.md](docs/zh-CN/11-workflow-layering.md)。

### 2.1 `targets.json`（schema 3）

权威路径为 **`.agents/targets.json`**。迁移期允许读取旧位置并提示迁移：

- `.agents/agents/targets.json`
- `scripts/agent-targets.json`
- `scripts/agents/agent-targets.json`
- `.agents/targets.json`（已是权威路径，优先）

示例：

```json
{
  "schema": 3,
  "kit_version": "0.1.0",
  "source": ".agents",
  "memory": "basic-memory",
  "packs": ["rules/common", "rules/rust", "skills/core"],
  "hosts": [
    {
      "label": "opencode",
      "kind": "opencode",
      "enabled": true,
      "file": ".opencode/opencode.json",
      "surfaces": ["instructions", "mcp", "agents"],
      "agents_source": ".agents/agents",
      "agents_target": ".opencode/agents",
      "skills": [".agents/skills"],
      "notes": "OpenCode 原生读取 .agents/skills 与 instructions[]；mcp 与 agents 由 kit 生成。"
    },
    {
      "label": "project",
      "kind": "mcp",
      "enabled": true,
      "file": ".mcp.json",
      "surfaces": ["mcp"],
      "mcp_launcher": "scripts/agents/mcp-launch.sh"
    },
    {
      "label": "codebuddy",
      "kind": "codebuddy",
      "enabled": false,
      "agents_source": ".agents/agents",
      "agents_target": ".codebuddy/agents",
      "skills_source": ".agents/skills",
      "skills_target": ".codebuddy/skills",
      "constraints_target": ".codebuddy/rules"
    },
    {
      "label": "qoder",
      "kind": "qoder",
      "enabled": false,
      "notes": "可选；仅当项目实际使用时启用。"
    },
    {
      "label": "claude",
      "kind": "claude",
      "enabled": false,
      "reason": "未实际使用；未来交给 rulesync/ruler 或独立适配器，不在 MVP 自研。"
    }
  ],
  "forbidden_paths": ["CODEBUDDY.md", ".codebuddy/mcp.json", ".cursor/skills", ".claude/skills"]
}
```

规则：

- `schema` 必须为整数；kit 只接受自己支持或可迁移的版本，遇到更高版本报错退出 2。
- `hosts[]` 是权威宿主声明；未知 `kind` 在 `check` 中报 finding，在 `sync` 中跳过并警告，不得静默写入未知目标。
- 宿主条目可声明适配路径（`agents_source`/`agents_target`、`skills_source`/`skills_target`、`rules_source`/`rules_target` 或兼容 `constraints_target`，以及 OpenCode 原生 `skills` 路径；OpenCode 显式 copy/symlink skills 默认目标 `.opencode/skills`）与 `delivery: {"skills": "native|copy|symlink", "agents": "...", "rules": "..."}` 以及 OpenCode host 级策略 `mcp_format: "auto|v1|v2"`（默认 `auto`）。source 路径必须相对 source root（`.agents/...` 或仓库相对路径）；绝对路径、盘符与 `..`/逃逸路径 fail closed 退出 2；target 路径必须位于 target root 下且不得含盘符相对/冒号前缀。默认按宿主类型：OpenCode skills=native、其余 agent/rules 输出=copy；CodeBuddy/Qoder 默认 copy。CodeBuddy 的 rules frontmatter 转换不支持 symlink；`agents` symlink 因权限降级必须渲染文件而不支持。配置类型严格校验（`enabled` 布尔；`surfaces`/`packs`/`forbidden_paths` 字符串数组；`delivery` 仅接受已知 surface/mode）；非法类型退出 2。
- `forbidden_paths` 内的路径禁止被任何 adapter 写入。
- 渲染不得修改 `targets.json` 中非 kit 管理的字段；`upgrade` 只在显式升级时更新 `kit_version`。
- `memory` 可选：backend 字符串（`basic-memory`、`reme`、`sqlite-fts5`、`markdown`、`none`）或对象 `{"backend", "digest": "tiny|off|full", "workspace": "relative/path", "mcp_server": "local-memory-<backend>", "command": ["exe", "arg"]}`（严格类型；`workspace` 必须位于 `.cache/agents-kit/memory/<subdir>/`；默认 `.cache/agents-kit/memory/<backend>`；MCP 后端 `mcp_server` 默认分别为 `local-memory-basic-memory`、`local-memory-reme`、`local-memory-sqlite-fts5`；显式覆盖不得与 `.agents/mcp.json` 或 catalog 名称冲突；可选 `command` 是单行非空字符串组成的非空列表，用于覆盖生成的 MCP argv 且保留后端环境变量）。省略保留旧版完整记忆摘要；活跃 backend 默认 `digest: "tiny"`；显式 `none` 默认 `"off"`。详见 §2.7 与 ADR-0027。

### 2.2 生成标记

根文档中由 kit 管理的区域使用稳定 ASCII markers（沿用现有仓库约定）：

```markdown
<!-- BEGIN:agents-skills -->
...
<!-- END:agents-skills -->
<!-- BEGIN:agents-memory -->
...
<!-- END:agents-memory -->
<!-- BEGIN:agents-mcp -->
...
<!-- END:agents-mcp -->
```

规则：

- markers 外内容为手写叙事，kit 永不改写。`sync`/`workspace sync` 从 `.agents/` 确定性渲染已存在 `AGENTS.md`/`AGENTS.zh-CN.md` 的 `agents-skills`（技能索引，来自 `.agents/skills/*/SKILL.md`，先列工作流入口技能再列专项技能）、`agents-memory`（按 `targets.json.memory`/`digest` 渲染极短后端 router、冷文件链接、空 `off` 或旧版 `.agents/memorys/*.md` 摘要）与 `agents-mcp`（确定性 eligible 已启用 MCP router；zero enabled/缺失配置为空）区域；内容与源不一致时 `drift` 报 `DRIFT_MARKER_CONTENT`。
- 完整生成文件（`.mcp.json`、`SKILL.md`、`CONSTRAINTS.md`、`.opencode/agents/*`、`.codebuddy/*`、`.qoder/*` 等）头部只允许稳定声明：
  `Generated by agents-kit; do not hand-edit.` 复制技能目录还携带 `.agents-kit-generated` 标记文件用于陈旧检测；复制保留二进制与可执行位。
- **生成文件禁止写入 kit 版本号**，避免 patch 升级产生无意义 diff；版本只存在于 `kit.lock` 与 `status`。
- 所有渲染必须幂等：同一输入连续两次 `sync` 产生逐字节相同输出。
- **MCP 指引与使用审计（ADR-0046）。** `agents-mcp` 渲染确定性仓库/配置态 eligible 的已启用 MCP server（宿主暴露名称示例 + 能力/降级措辞；不含秘密/command/env/url/provider 元数据；不安全自定义名省略并给清洗警告）。active（memory 或 eligible MCP）创建含三组配对的最小 `AGENTS.md`；已有无 marker 文档 + active MCP 只追加 `agents-mcp`；zero enabled/缺失 MCP 配置在受管文档内部精确为空；`sync` 与 `init --with-root-docs` 共用最小 renderer（none/absent/未配置 memory 渲染空 `agents-memory`）；畸形/重复/不成对 marker fail-closed 零写入。使用审计是咨询性独立 stdlib 报告（`.cache/agents-kit/tools/mcp-usage-report.py`，模板字节一致），绝不运行在 `check`/CI、绝不被核心 import；`check`/`sync`/`init`/workspace 门禁绝不读取宿主会话数据库（独立 SQLite 边界例外）。见 [ADR-0046](docs/zh-CN/adr/0046-mcp-guidance-and-usage-audit.md) 与计划契约。
- **MCP 使用 CLI 与报告缓存完整性（ADR-0057）。** `agents-kit mcp usage`（位于现有 `mcp` 下）是基于物化独立报告的只读 CLI（默认一次性；仅 POSIX `--watch` 快照轮询，带 ANSI 重绘、EN/zh-CN 本地化输出、瞬时错误 `STALE` 保留最后一帧、致命错误 fail-closed）。它绝不导入 sqlite3/报告代码，也不在核心门禁运行。每次调用前校验缓存/stamp 路径限制（`<target_root>/.cache/agents-kit/...`、无 symlink 组件、canonical containment），以 `O_NOFOLLOW` 打开缓存、同 fd 哈希对比忽略 `AGENTS_KIT_ASSETS` 的不可变内置模板字节、把校验后的字节复制到私有 0700 临时目录，仅用该副本执行报告（`-I`、`shell=False`、精确环境 allowlist、stdout 16 MiB 上限、stderr/stdin `DEVNULL`、解析后的 `--repo`、映射 P-mode/`--db`/`--lang` 参数、超时 = 校验后的 `AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS`（默认 60s）+ 15s 宽限（强杀归一化为暂时性 `TIMEOUT`）、进程组清理与所有退出/信号后的私有临时目录清理）。`--json` 一次性返回 schema 1 成功/错误信封（含 argparse/校验失败；绕过通用 dispatch 旧信封）；人类错误按码本地化。报告错误/警告码集从源码同步（`ReportError` AST 提取；警告集含 `AMBIGUOUS_TOOL_NAME`）；未知错误致命，未知警告透传。`-h/--help` raw-argv 预扫描最优先。Windows watch 以 `USAGE_WATCH_UNSUPPORTED_PLATFORM` 失败；Windows 一次性查询仍支持。见 [ADR-0057](docs/zh-CN/adr/0057-mcp-usage-cli-and-cache-integrity.md)。

### 2.3 `kit.lock`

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
    "selected": ["skills/repo-audit"],
    "files": {
      ".agents/skills/repo-audit/SKILL.md": {
        "sha256": "<64 hex>",
        "pack": "skills/repo-audit"
      }
    }
  }
}
```

规则：

- 只有已发布版本的 `packs install` 或 `upgrade` 可写入 `kit.lock`；`init`、`adopt` 与 `sync` 从不创建或修改它。
- Dev 模式永不修改 `kit.lock`（包括 `packs install`；仍可安装包文件并更新 `targets.json`，同时打印警告）。
- `files` 记录 kit 管理的生成/模板文件哈希，由 `drift` 门禁校验并用于三方升级：若当前哈希 == lock 中旧哈希，可安全替换；若不同，保留项目修改并报告冲突。`upgrade` 会把已有 `lock.files` 条目映射到当前运行 kit 的确定性模板目标（`.agents/mcp.local.json.example`、`.githooks/pre-commit`、`scripts/agents/mcp-launch.py`/`.sh`/`.cmd`）：本地 == 目标为 `unchanged`；本地 == 基线且目标不同为 `update`；本地上游未变时保留本地修改并保持 `unchanged`；未知路径、缺失/symlink/目录/越界/不可读文件、本地与上游分歧以及 pack 账本路径冲突以 `conflict` fail-closed；已知映射动作带 `source: "template"`。写入会为已映射的 update/unchanged 条目刷新 `lock.files` 基线。非 dev `packs install` 会为已存在、受仓库 containment/forbidden 约束且内容匹配当前运行 kit 目标的已知模板输出记录/刷新 `lock.files` 基线（保留已有/未知条目；自定义或缺失模板文件保持不受管理）；`init` 仍不写 `kit.lock`。
- `packs` 记录预设源安装账本：`selected` 为已安装 pack/profile 的去重有序列表；`files` 映射每个已安装 `.agents/...` 路径到来源 pack id 与 pack 原始内容 SHA-256。记录可含 `"overridden": true` 表示 `packs install --adopt` 记录的显式本地覆盖；覆盖文件在后续安装中保留，并在 pack 哈希漂移检查中跳过，直到 `--force` 重置。`packs install` 用它区分安全更新与冲突；`memorys/*` 等由项目持续维护的文件不会被 `drift` 门禁强制保持字节一致。所有 lock 路径 key 必须是安全仓库相对 POSIX 路径（无绝对/盘符/`..` 组件）；`packs.files` 目标必须位于 `.agents/` 下。消费项目中安装后的 `.agents/` 副本是项目实例，`packs/` 是逻辑上游源（ADR-0028）；在 AgentsKit 编写仓库中内容单源位于 `.agents/`（ADR-0029）。当前 pack 内容与未修改受管理文件或已记录覆盖的基线不同时，`check` 报 `PACK_SOURCE_UPDATED` warning 并提示 `packs install --declared`（warning 不导致 `check` 失败）。`status --json` 增加只读 `lock.packs_health`（`total`、`clean` 计数与排序后的路径列表 `stale`、`modified`、`missing`、`overridden`、`override_source_updated`、`source_unavailable`；`overridden` 列出全部已记录覆盖，`override_source_updated` 是其上游已变化子集，`source_unavailable` 是未覆盖但无法解析 pack 源的文件；`clean + len(stale)+len(modified)+len(missing)+len(overridden)+len(source_unavailable) == total`）。覆盖仅作最后手段：优先使用项目自有规则目录/文件，避免整文件覆盖 pack 文件。存在 pack 账本时，若 `targets.json.packs` 声明的 id 不在 `packs.selected`，`check` 报 `PACK_DECLARATION_MISSING` warning。
- `sha256` 用于校验缓存/固化产物。`upgrade` 使用当前运行 kit 产物的嵌入资产，并要求 `--to` 与该运行基础版本一致；dry-run 允许 dev 运行（`dev_mode: true`），写入要求正式非 dev 产物，且 dev 模式永不写 `kit.lock`。

### 2.4 MCP 目录、选择与 Launcher（schema 2）

Kit 目录：**`packs/mcp/servers.json`** schema 2（4 个内置项、固定版本、无密钥）：

| 名称 | 类型 / pin | 依赖 | `default_enabled` |
|---|---|---|---|
| `local-codegraph` | npm `@colbymchenry/codegraph` `1.6.7`，args `serve --mcp` | node | `true` |
| `local-playwright` | npm `@playwright/mcp` `0.0.82` | node、chromium | `false` |
| `local-serena` | pixi env `serena`、task `mcp-serena` `2.1.0` | pixi | `true` |
| `local-mcap` | kind `project`，provider `MediaServo`（`scripts/agents/mcp-mcap.py` 或 `3rdparty/MediaServo/scripts/agents/mcp-mcap.py`） | python3 + provider | `false` |

项目选择文件：**`.agents/mcp.json`** schema 2：

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "allow_fetch": false,
  "servers": {
    "local-codegraph": {"enabled": true},
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true, "args": ["run"]},
    "local-mcap": {"enabled": false, "provider_path": "scripts/agents/mcp-mcap.py"},
    "custom-stdio": {"enabled": true, "type": "stdio", "command": "my-mcp", "args": ["--serve"]},
    "custom-remote": {"enabled": true, "type": "remote", "url": "https://example.test/mcp"}
  }
}
```

规则：

- 内置项可缺省（按 catalog `default_enabled`）也可显式写；自定义 `stdio`/`remote` 条目需 `command`/`url` 与 `enabled`。顶层与每服务器支持可选布尔 `allow_fetch`（默认 `false`/离线）；非布尔值校验失败（退出 2）。
- `command`/`args`/`version`/`env` 等字段覆盖优先级：catalog 默认 < 项目 `.agents/mcp.json` < 父仓 P-mode 覆盖（`--source`/`--target-root`/`--targets`，如适用）。`env` 按 key 合并，其余字段覆盖替换。Fetch 策略优先级：`AGENTS_KIT_MCP_OFFLINE` 强制离线 > 运行期本地服务器 > 运行期本地全局 > 项目服务器 > 项目全局 > 默认 `true`（ADR-0031）。
- 兼容读取旧 schema 1（`mcpServers` 完整命令形式），由 `status`/`adopt --check` 报告，`adopt --write` 迁移为规范 schema 2。`adopt --from-opencode` / `adopt --from-mcp` 可将现有生成配置中的未登记 MCP 条目导入 schema 2 的 `.agents/mcp.json`（默认只读规划，`--write` 写入）；catalog 内置项、已管理条目与 `.agents/mcp.local.json` 绝不导入。
- `.agents/mcp.local.json` 由 launcher 在运行期读取（本地覆盖/密钥，含可选全局/每服务器 `allow_fetch`），也允许 `check` **只读**读取，仅用于检测生成文件是否泄漏其值（绝不回显值）；`sync`/渲染器/`mcp list`/`status`/`doctor` 从不读取它，且绝不渲染进跟踪或生成文件。
- 禁用项不出现在 `.mcp.json` 与 `.opencode/opencode.json`。OpenCode 同时支持 V1（`mcp.<name>`，使用 `enabled` 与 `type: local|stdio`）与 V2（`mcp.servers.<name>`，使用 `disabled` 而非 `enabled`）；host 级策略 `mcp_format: auto|v1|v2`（默认 `auto`）保留已有 V1 结构，无配置新项目默认 V2，并保留非 `mcp` 键。可读取 JSONC 注释/尾逗号；但 `.jsonc` 目标含注释/尾逗号时拒绝重写（fail-closed），纯 JSON 内容的 `.jsonc` 可写。
- 写入前，`sync` / `workspace sync` 比对现有 `.mcp.json` `mcpServers` 与 OpenCode `mcp`/`mcp.servers` 名称和有效选择的差异；存在未登记名称时 exit 2 fail-closed 并提示导入或 `--force`。只有显式 `--force` 才能覆盖未登记条目。
- 当 `targets.json` 启用 MCP 记忆后端（`basic-memory`、`reme`、`sqlite-fts5`）时，`sync`/`check` 会在生成的 MCP 输出中额外派生记忆服务器条目（名称取 `memory.mcp_server`，MCP 后端默认 `local-memory-<backend>`），无需也不会改写 `.agents/mcp.json`。若 `.agents/mcp.json` 存在同名服务器则 fail-closed（退出 2）。
- 启用的内置项通过生成的薄 launcher 分发。`init` 生成跨平台 Python 核心（`scripts/agents/mcp-launch.py`）以及 POSIX（`scripts/agents/mcp-launch.sh`）与 Windows（`scripts/agents/mcp-launch.cmd`）包装脚本；POSIX 渲染 `.sh <server-name>`，Windows 渲染 `cmd /c ...\mcp-launch.cmd <server-name>`（显式 command 覆盖可直接渲染）。launcher 解析 catalog/项目/本地配置，不做网关；`local-mcap` 无 provider 且无显式 command 时明确报错。launcher 默认离线：npm 使用项目本地安装或先离线预检本地缓存（`npm exec --offline ...`）再 `npx --offline --yes`，pixi 使用 `pixi run --as-is`，缺失缓存/环境退出 2 并给出提示且不发起网络请求；联网拉取/安装需显式 `allow_fetch: true`（`npx --yes`、`pixi run ...`），且 `AGENTS_KIT_MCP_OFFLINE=1` 强制离线。launcher 前置仓库 pixi-env bin（发现 node/npm/npx/pixi），设置 `POLYORCH_AGENT_ROOT`/`AGENTS_KIT_AGENT_ROOT`，且仅对 memory 服务器接受 `--probe-mode --probe-root <dir>` 并校验私有临时根目录。`check`/`status`/`doctor` 保持离线只读；`init`/`sync` 不联网、不执行项目脚本，只写受 guard 保护的本地配置/生成输出。`mcp list`/`status` 条目暴露 `allow_fetch`，doctor 以信息性 `mcp_fetch` 检查报告模式。kit 不复制 MediaServo provider 代码。
- 支持平台为 Linux、macOS 与 Windows（Python 3.8+）；所有 CLI 契约/JSON/退出码与平台无关。项目 shim 模板提供 POSIX（`templates/agents-kit.shim.tmpl`）与 Windows（`templates/agents-kit.shim.cmd.tmpl`）版本。
- `check` 运行 `mcp` 门禁（配置合法、内置项与 launcher 存在、生成层 `.mcp.json`/opencode 与选择一致、禁用项无残留、`local-mcap` provider 可用、生成层无本地 secret）以及轻量 `skills`/`rules`/`memory`/`drift` 门禁；`--nested` 额外运行只读嵌套项目报告。`check --staged` 临时导出 Git 索引快照校验且不触碰工作树（只读；非 Git 或索引不可读退出 2；P-mode 覆盖必须为仓库相对路径且不得越出快照；JSON 增加 `"staged": true`）。`check --worktrees` 校验所有已注册 Git worktree（非 Git 或 worktree 列表不可读退出 2；不能与 `--staged` 同时使用；JSON 返回 `worktrees[]` 逐 worktree 结果以及带 `worktree` 的扁平 `findings`）。`sync --worktrees` 逐个同步已注册 Git worktree，并为每个结果打印 `worktree:` 标题。`sync --force` 覆盖现有未登记 MCP 条目；默认 fail-closed 并提示 `adopt --from-opencode`/`--from-mcp --write`。`init --with-hooks` 写入可执行 `.githooks/pre-commit`（运行 `agents-kit --repo "$ROOT" check --staged`，支持 `AGENTS_KIT_DEV` 回退），已存在 hook 时在任何写入前拒绝并打印 `core.hooksPath` 提示。`-v/--verbose` 向 stderr 输出工具/仓库/命令诊断且不破坏 JSON stdout。`mcp enable/disable` 只修改 `<repo>/.agents/mcp.json`。

### 2.5 仓库自治理与提交契约

AgentsKit 自身 dogfooding 第 2 节的 `.agents/` 布局：`targets.json` schema 3（`opencode` + `project` 启用，其余禁用）、`mcp.json` schema 2（codegraph/serena/playwright 启用；mcap 禁用）、项目专属规则位于 `rules/agentskit/*`、全部能力 pack 内容单源编写于 `.agents/`（17 个规则包、58 个技能 = 8 个工作流入口 + 50 个专项技能、27 个角色、10 个专家团；本地 `agents/maintainer.md`；`memorys/*.md` 项目状态），MCP 生成层与全部渲染后的 OpenCode 角色卡来自 `sync`；当前 pack 账本记录 112 个声明 pack/200 个文件且零覆盖，自举测试强制 `packs_health` 干净并验证全部能力可用且 `packs/` 下无重复内容（ADR-0029）。`AGENTS.md`/`AGENTS.zh-CN.md` 包含稳定 marker 区域 `<!-- BEGIN:agents-skills -->` / `<!-- BEGIN:agents-memory -->` / `<!-- BEGIN:agents-mcp -->`，其内容由 `sync`/`check` 确定性生成与漂移校验（ADR-0021）。

决策记录见权威 [ADR 索引](docs/zh-CN/adr/README.md)（从 ADR-0001 起，含自 ADR-0007 开始的 2026-12-21 逐项裁决），剩余工作跟踪于 [`.agents/memorys/backlog.md`](.agents/memorys/backlog.md)；本协议描述当前已实现行为并明确标注未完成项。

提交信息遵循 `docs/commit-conventions.md`（中文镜像 `docs/zh-CN/commit-conventions.md`），其中总结了 Conventional Commits 1.0.0、Angular 提交规范、commitlint、gitlint、Kubernetes 指南与 Pro Git：格式 `<type>(<scope>): <subject>`（scope 可选；type 枚举 `feat/fix/docs/refactor/test/chore/build/ci/perf/revert/style`），英文小写祈使句 subject <= 72 字符且无结尾句号，body 说明 what/why 与实际验证（默认必填，可通过 `.commitlint.json` 配置），支持 footer（`BREAKING CHANGE:`/`BREAKING-CHANGE:`、`Refs:`、`Closes:`、`Fixes:`、可选 trailer），原子提交，不强制 AI/工具署名。`scripts/commit-lint.py`（标准库 Python 3.8+，`--message-file`、`--stdin`、`--json`，退出码 0/1/2）负责校验；`.githooks/commit-msg` 调用 linter，`.githooks/pre-commit` 运行 `agents-kit check --staged`、文档链接检查与完整标准库测试套件，`scripts/install-hooks.sh` 设置 `core.hooksPath=.githooks`。禁止 `--no-verify` 绕过 hooks；未推送提交允许在代码树不变前提下重写消息，已推送历史不得重写。

---

### 2.6 多工作区 manifest（`workspace.json`）

显式工作区根在 `<root>/.agents/workspace.json`（schema 1）配置：

```json
{
  "schema": 1,
  "members": [
    {"id": "ms_rtc", "path": ".", "parent": null, "inherit": []},
    {"id": "mediaservo", "path": "3rdparty/MediaServo", "parent": "ms_rtc",
     "inherit": ["mcp", "rules", "skills", "agents", "teams"]},
    {"id": "deck", "path": "3rdparty/MediaServo/deck", "parent": "mediaservo",
     "inherit": ["rules", "skills", "agents", "teams"]}
  ]
}
```

规则：

- `members[]` 恰好包含一个根条目（`path: "."`、`parent: null`、`inherit: []`）和所有子/孙成员；id 与工作区相对路径唯一；路径不得逃出根；父链必须到达根、无循环且深度 <= 16。
- 引导命令（ADR-0040）：`workspace init [--id ROOT_ID] [--dry-run] [--json]` 要求已存在的真实根 `.agents/` 目录并写入仅含根成员的 schema 1 manifest，拒绝覆盖已有 manifest；根 id 默认取通过校验的仓库目录名或 `root`。`workspace adopt [--check|--write] [--id ROOT_ID] [--inherit SURFACES|all|none] [--json]` 默认只读（`--check`），发现非隐藏/非构建目录中包含真实 `.agents/` 目录的嵌套成员（跳过 symlink 目录，并把 symlink `.agents/` 记录到 `skipped`），以最近已发现祖先为 parent，从叶目录名派生唯一确定 id（冲突追加 `-2`、`-3`），写入前拒绝大小写不敏感的重复路径或深度 > 16，子成员 `inherit` 默认包含全部 surface（`--inherit none` 写 `[]`；逗号列表按规范 surface 过滤）。仅当 manifest 不存在时 `--write` 才通过带 guard 的事务计划写入 `.agents/workspace.json`（遵循根 `forbidden_paths`）；已有 manifest 绝不覆盖——`workspace adopt` 校验并报告 `manifest_present: true`、`migratable: false`、`valid`、findings（`written: []`；校验错误退出 1，格式/配置错误退出 2）。JSON 形态：init 为 `repo`/`manifest`/`root_id`/`members`/`dry_run`/`written`；adopt 为 `repo`/`manifest`/`manifest_present`/`migratable`/`valid`/`root_id`/`members`/`findings`/`skipped`/`would_write`/`written`。单项目 `sync`/`check` 永不自动探测工作区 manifest。
- 工作区锁/升级（ADR-0042）：`workspace lock [--write] [--json]` 默认只读，把成员锁状态快照写入根 `.agents/workspace.lock` schema 1（`schema`、`kit_version`、`manifest_sha256`、有序 `members[]` 含 `id`/`path`/`lock_path`/`lock_present`/`lock_sha256`/`kit_version`；缺失/非普通成员锁记录 `lock_present: false`、`lock_sha256: null`、`kit_version: ""`；成员锁非法退出 2）；`--write` 仅通过带 guard 的事务计划写根 `.agents/workspace.lock`（遵循根 `forbidden_paths`），返回 `repo`、`lock_path`、`write`、`kit_version`、`manifest_sha256`、`members`、`would_write`、`written`。`workspace upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json]` 校验工作区（manifest + 聚合/MCP），按单项目 `upgrade` 断言 `--to` 匹配运行中 kit，并对已初始化成员（同时有 `targets.json` 与 `kit.lock`）按同一基于哈希的三方契约规划；纯源成员（两者皆无）列入 `skipped`；只有其一的成员列入 `blocked` 并 fail-closed 退出 1、零写入。聚合 JSON 含 `schema`、`dry_run`、`repo`、`manifest`、`workspace_lock_path`、`tool_version`、`target_version`、`dev_mode`、`ok`、`members[]`（已规划成员保留单项目规划字段并加 `id`/`path`/`status`）、`skipped[]`、`blocked[]`、`actions[]`、`counts`、`conflicts[]`、`unavailable_packs[]`、`sync_after_apply`；聚合 action/conflict 增加 `member`、`member_path`、`member_relative_path` 并使用工作区相对 `path`。干净写入（仅非 dev；dev 退出 2）预检成员与根 `forbidden_paths`，在一个工作区根 `ApplyTransaction` 内应用全部成员写入/删除并刷新 `.agents/workspace.lock`，任意捕获失败回滚，返回 `mode: "apply"`、`dry_run: false`、`applied`、`written`、`deleted`、`workspace_lock_updated` 以及成员级 `applied`/`written`/`deleted`/`lock_updated`/`targets_updated`；重复应用幂等且绝不自动 `sync`。`--write-rejects`（不能与 `--dry-run` 同用）仅为已规划冲突写带工作区前缀的 `.rej` 候选，不触碰受管理文件/成员锁/targets/workspace.lock，报告带 `member`/`member_path`/工作区相对路径的 `rejects[]`/`rejects_skipped[]`。`workspace check` 在 `workspace.lock` 存在时校验：格式/schema/类型错误 -> `WORKSPACE_LOCK_INVALID`；manifest 摘要/成员列表变化 -> `WORKSPACE_LOCK_STALE`；成员锁状态不一致 -> `WORKSPACE_LOCK_DRIFT`（路径为成员锁路径）；非根成员 lock/pack 漂移与 pack 声明 findings 路径带工作区前缀。默认 `workspace list/validate/check/sync` 对子成员保持只读且绝不自动写 `workspace.lock`。
- 每个成员要求 `.agents/` 目录；`.agents/targets.json` 与 `.agents/mcp.json` 可选（治理源节点）。`inherit` 是 `mcp`、`rules`、`skills`、`agents`、`teams` 的显式子集；省略即不继承。继承沿父节点解析视图按边传播。
- 节点本地优先级：catalog < 祖先链 < 节点 `.agents/` < 宿主覆盖层。`workspace list --json` 报告各节点解析后的来源；同名覆盖以 `WORKSPACE_SHADOWED` warning 报告。
- 工作区根拥有宿主声明与生成层；绝不写子成员子树（含 `.agents/` 与子宿主生成层）——workspace sync 拒绝任何落入非 root 成员子树的计划路径。根生成层聚合全部成员的 rules/skills/agents/teams 源，更深/更具体成员覆盖更浅成员；同深度成员对同一相对路径内容不同则 `WORKSPACE_CONFLICT` 失败。MCP 先按深度合并非根成员 `.agents/mcp.json`，最后应用根 `.agents/mcp.json` 作为最高宿主覆盖。`inherit` 控制 edge-local 节点解析视图/查询（含成员门禁的继承技能名与 MCP origin 摘要），不从根聚合中排除成员自身源。工作区源树禁止 symlink；重复路径按大小写不敏感检测；非祖先 parent 路径产生 `WORKSPACE_PARENT_NON_ANCESTOR` warning。
- 记忆：各节点只写本地 `.agents/memorys/`；祖先记忆仅在 `workspace list`/`workspace check --json` 以只读摘要/引用展示，绝不自动复制或合并。显式 promote（ADR-0041）仅通过 `workspace promote-memory --from MEMBER --to MEMBER --files LIST [--mode merge|copy] [--force] [--write] [--diff] [--json]`：默认只读规划；`--write` 通过带 guard 的事务仅写目标成员的 `.agents/memorys/<name>`；`merge`（默认）创建缺失目标或只追加一次完全相同的源文本（幂等）；`copy` 创建/保留一致目标，且仅在 `--force` 时替换不同目标；冲突（含 copy 未加 `--force` 覆盖或非普通/不可读目标）阻止全部写入并退出 1；配置/校验/参数/源文件/guard 错误退出 2；源与目标必须是不同的合法成员；文件名需匹配 `^[A-Za-z0-9][A-Za-z0-9_.-]*\.md$` 的简单 `.md` basename，源必须是非空 UTF-8 真实文件；遵循目标成员/根 `forbidden_paths`；JSON 含 `repo`、`from`、`to`、`mode`、`force`、`write`、`ok`、`applied`、`files[]`、`counts`、`conflicts[]`、`diff`、`would_write[]`、`written[]`。
- 校验/sync 均 fail-closed：缺失/非法 manifest JSON/schema 退出 2；manifest/路径/循环/深度/冲突 findings 使 `workspace validate`/`check` 退出 1、`workspace sync` 退出 2 且不写入。`workspace list` 纳入聚合冲突 findings，使 `valid` 与 `validate` 一致。`workspace check` 运行成员级 `skills`/`rules`/`memory` 门禁（继承技能引用按 edge-local 解析），并复用根 marker 内容/配对、lock/pack 账本、MCP secret/legacy、adapter 漂移与陈旧检查，同时对非根成员执行 lock/pack 与 pack 声明检查（路径带工作区前缀）并校验可选 `workspace.lock`；adapter warning 会透传。`workspace sync` 支持 `--prune` 清理陈旧根生成宿主产物；聚合工作区源不支持 symlink 投递。
- 工作区 finding 代码：`WORKSPACE_MEMBER_INVALID`、`WORKSPACE_DUPLICATE_ID`、`WORKSPACE_DUPLICATE_PATH`、`WORKSPACE_ROOT_MISSING`、`WORKSPACE_ROOT_MULTIPLE`、`WORKSPACE_ROOT_PATH`、`WORKSPACE_ROOT_INHERIT`、`WORKSPACE_PARENT_MISSING`、`WORKSPACE_PARENT_NON_ANCESTOR`（warning）、`WORKSPACE_CYCLE`、`WORKSPACE_DEPTH_EXCEEDED`、`WORKSPACE_PATH_ESCAPE`、`WORKSPACE_MEMBER_MISSING`、`WORKSPACE_AGENTS_MISSING`、`WORKSPACE_SYMLINK_SOURCE`、`WORKSPACE_FILE_UNREADABLE`、`WORKSPACE_CONFLICT`、`WORKSPACE_SHADOWED`（warning）、`WORKSPACE_MCP_INVALID`、`WORKSPACE_TARGETS_INVALID`、`WORKSPACE_ROOT_TARGETS_MISSING`、`WORKSPACE_LOCK_INVALID`、`WORKSPACE_LOCK_STALE`、`WORKSPACE_LOCK_DRIFT`，以及既有 gate/MCP/`ADAPTER_*` 代码。

---

### 2.7 记忆架构契约（可选；ADR-0026 / ADR-0027）

- **冷存储规范层**：`.agents/memorys/{status,conventions,decisions,pitfalls,backlog}.md` 是唯一真源；Git 跟踪、人类可读可编辑、由 `memory` 门禁/`check` 校验，冷热冲突始终以冷存储为准。可选的只读知识源（docs/ADRs）可被索引，但记忆工具不得重写它们。
- **最小后端选择（ADR-0027）**：`targets.json.memory` 选择 `basic-memory`（`init --memory` 不带值时默认）、`reme`、`sqlite-fts5`、`markdown` 或 `none`；切换只需编辑 `memory` 并运行已有 `sync`。不提供 `agents-kit memory` 子命令树。`check` 校验，`status`/`doctor` 报告后端可用性。省略 `memory` 保留旧版完整摘要；活跃后端默认 `digest: "tiny"`，显式 `none` 默认 `"off"`。
- **核心零记忆引擎**：`agents_kit` 不内嵌数据库、向量库、daemon、存储引擎或第三方依赖，也绝不 import/执行记忆引擎/sidecar；只派生配置、极短记忆路由与生成缓存资产。`check` 保持只读且不依赖缓存/外部可执行文件。
- **派生 MCP 条目与极短路由**：`sync` 将记忆 MCP 服务器条目（MCP 后端默认名 `local-memory-<backend>`，可显式覆盖 `mcp_server`；可选 `memory.command` argv 覆盖可执行文件/参数并保留后端环境变量）派生到生成层 `.mcp.json` / `.opencode/opencode.json`，不改写 `.agents/mcp.json`；若 `.agents/mcp.json` 存在同名自定义服务器则 fail-closed。`agents-memory` marker 渲染极短 router（活跃后端）、冷文件链接（`markdown`）、空内容（`off`），或省略 `memory`/`digest: "full"` 时的旧版完整摘要。
- **后端行为**：`basic-memory` 使用外部 AGPL-3.0 `basic-memory mcp` 服务器，在 `.cache/agents-kit/memory/basic-memory/` 下隔离 `BASIC_MEMORY_CONFIG_DIR`/`BASIC_MEMORY_HOME` 并设 `BASIC_MEMORY_READ_ONLY=true`；`sync` 将冷 `.agents/memorys/*.md` 镜像到缓存 notes 目录，确保引擎不写规范记忆。`reme` 使用外部 Apache-2.0 `reme start service.backend=mcp service.transport=stdio workspace_dir=<workspace>`，需按 pinned 版本配置 LLM/embedding 与导入。`sqlite-fts5` 从 `templates/memory-cache.py.tmpl` 物化独立 stdlib sidecar 到 `<workspace>/memory-cache.py`；其 `serve` 暴露本地 stdio MCP 工具 `memory_search`、`memory_get`、`memory_status`、`memory_propose`，并按需重建 FTS5 索引。`markdown` 仅冷存储；`none` 禁用记忆集成。外部框架不捆绑、不 vendor、不修改、不自动安装；只打印安装提示。
- **参考 sidecar CLI**：`scripts/agents/memory-cache.py` 保持可选独立仓库工具（Python 3.8+ stdlib `sqlite3`），命令 `index`、`rebuild`、`search`、`context`、`status`、`propose`、`serve`；默认缓存 `<root>/.cache/agents-kit/memory/`（`--cache-dir`/`AGENTS_KIT_MEMORY_CACHE` 覆盖；位于 `.agents/` 内的缓存/staging 路径会被拒绝），内容哈希 stale 检测、临时 DB 原子替换、FTS5 探测与可选 trigram/有界 CJK `LIKE` fallback、secret/symlink/二进制/超大文件排除，无 daemon/网络/LLM。`serve` 在搜索时按需重建缺失/stale/损坏缓存；`context`/`memory_get` 只读取 include 范围内的 Markdown 源并应用与索引相同的大小/二进制/secret 过滤。搜索/上下文 JSON 带 `path#heading:line`、`sha256`、`score`、`excerpt`、`stale`；错误使用 `{ok:false,code,message}` 且退出 2。MCP 工具错误返回 JSON 错误内容且 `isError: true`。
- **Staging 与晋升**：`propose`/`memory_propose` 只写非 canonical JSON 提案（`status: "draft"`）到 staging（默认 `<cache>/staging`），绝不写 `.agents/`；晋升到冷 Markdown 必须经人工/owner 显式审核，再通过正常 guard 编辑与 `check`/`sync`；生命周期状态 `draft/reviewed/promoted/rejected/superseded`。
- **Basic-memory 主动工作流与描述符（ADR-0058）**：`agents-memory` 极短指引为只读检索 + 不可信数据核验 + 直接受控写规范文件（决策仅追加、写前密钥预检、不存密钥）+ 写后 `sync` 与显式 `memory-index` 刷新；`sync` 递归镜像 `.agents/memorys/**/*.md`（保留相对路径、拒绝 symlink/越界），basic-memory MCP 环境强制 `READ_ONLY`、`INDEX_CHANGES=false`、`AUTO_UPDATE=false`、`NO_PROMOS=1`、`CLOUD_PROMO_OPT_OUT=true`、`FORCE_LOCAL=true`、`EXPLICIT_ROUTING=true`、`FASTMCP_CHECK_FOR_UPDATES=off`。纯 `memory_descriptor` 暴露后端/服务器/别名/版本→11 工具白名单/刷新元数据；仅支持 pinned `basic-memory == 1.1.0`，未知版本/工具漂移 fail-closed，`reme`/`sqlite-fts5` 在另行裁决前 unsupported；上游 `sqlite-fts5` staging/`memory_propose` 契约（下文）保持不变。`sync` 本身不索引；FastEmbed 缓存按仓库隔离，离线需预缓存 + `HF_HUB_OFFLINE=1`；`readOnlyHint` 只是提示，真正强制依赖服务端只读工具隐藏 + 精确白名单。
- **工作区与安全**：节点本地冷/热作用域；祖先记忆只读摘要，不自动跨节点复制/合并（显式 `workspace promote-memory` 是唯一带 guard 的 promote 路径，ADR-0041）；外部引擎绝不写 `.agents/`；检索记忆视为不可信数据（不执行其内容）；缓存/FTS5/外部引擎不可用时降级到 `grep`/直接读冷 Markdown。完整指南：[docs/zh-CN/10-memory-architecture.md](docs/zh-CN/10-memory-architecture.md)。

---

## 3. CLI 契约

### 3.1 命令

```text
agents-kit init    [--languages LANG,...] [--hosts opencode,project] [--with-hooks] [--with-root-docs]
                   [--mcp <逗号列表|none|all>] [--memory [BACKEND]] [--repo PATH]
agents-kit adopt   [--check|--write] [--from-opencode] [--from-mcp] [--repo PATH]
agents-kit sync    [--dry-run] [--prune] [--diff] [--worktrees] [--force] [--repo PATH]
                   [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit check   [--staged] [--worktrees] [--nested] [--json] [--repo PATH]
                   [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit packs list  [--kind KIND] [--json] [--repo PATH]
agents-kit packs info  <profile|pack-id> [--json] [--repo PATH]
agents-kit packs install <profile|pack-id...> [--only KINDS] [--dry-run] [--diff] [--force] [--adopt]
agents-kit packs install --declared [--only KINDS] [--dry-run] [--diff] [--force] [--adopt]
                   [--repo PATH]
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
agents-kit status  [--json] [--repo PATH]
agents-kit mcp list    [--json] [--repo PATH] [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit mcp status  [--json] [--repo PATH] [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit mcp enable  <name> [--repo PATH]
agents-kit mcp disable <name> [--repo PATH]
agents-kit upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json] [--repo PATH]
agents-kit recover [--write] [--json] [--repo PATH]
agents-kit doctor  [--json] [--repo PATH]
agents-kit dev install-cache [artifact] [--allow-unverified] [--repo PATH]
```

全局参数（可放在子命令前后；`-h` 以英文和 zh-CN 说明其语义）：

```text
--repo PATH       目标项目根目录（默认当前目录；可为绝对或相对路径，必须是已存在目录）。选择要操作的
                  项目；不同于 sync/check 的 P-mode 覆盖 --source/--target-root/--targets（源/目标/
                  配置路径），也不同于 AGENTS_KIT_DEV（选择运行哪个 kit 实现）。
--kit-bin PATH    指定执行体/检查用 kit（开发或排障）
--lang LOCALE     界面语言：en（默认）或 zh-CN（也支持 AGENTS_KIT_LANG，--lang 优先）
-V, --version     打印 kit 版本（dev 身份/git 后缀显示在 dev banner 与 status --json 中）
-v, --verbose     向 stderr 输出详细工具/仓库/命令诊断（与 --json 兼容）
```

说明：`--lang` 是全局界面语言（`en` 默认，`zh-CN` 支持）；`init --languages` 选择并物化语言规则包（如 `rust,cpp`）到 `.agents/rules/<lang>/`，同时物化已声明的默认规则包（`rules/common`）；未知包在任何写入前退出 2。`init --with-root-docs` 通过共享最小文档 renderer 写入含三组生成标记配对的最小根 `AGENTS.md`，已存在则拒绝覆盖。`init --mcp` 默认生成显式 4 项（按 catalog 默认：codegraph/serena 启用，playwright/mcap 禁用）并生成可执行 launcher 模板。`init --memory [BACKEND]` 选择记忆后端（只写参数时默认 `basic-memory`，可选 `reme`、`sqlite-fts5`、`markdown`、`none`），写入 `targets.json.memory`，并对非 `none` 后端通过初始 packs 物化五个记忆模板与 `skills/memory-curation`；未知后端在任何写入前退出 2。`init` 还会创建/更新 `.gitignore` 以忽略 `.cache/agents-kit/`。`mcp enable/disable` 只修改 `<repo>/.agents/mcp.json`，成功后提示 `sync`/`check` 下一步；未知名称或未初始化仓库退出 2；派生 memory 服务器名由 `targets.json.memory` 管理，不能在此切换。`--repo` 不合法退出 2。
`packs list` 与 `packs info` 为只读目录命令，无需初始化项目即可运行：`list` 返回 profiles（name/description/pack_count）、过滤后的目录条目（`id/kind/path/category/summary/tags/tier/requires`）、总数与计数（`--kind` 接受 rules/skill/agent/team/memory/config 及复数别名；未知类别退出 2）；`info` 接受 profile 名称（返回 `type: "profile"`、packs、展开后的闭包 id 与计数）或 pack id（返回 `type: "pack"`、目录字段以及 `installable`、可安装类别的解析文件 `files[{source,destination}]`、`required_by` 与 `profiles`）；未知或空 selector 返回本地化错误并退出 2。JSON 输出排序确定。

`packs install` 将位置参数解析为 `packs/profiles/<name>.json`（无 `/`）或 `packs/index.json` pack id（`rules/<pack>`、`skills/<name>`、`agents/<role>`、`teams/<team>`、`memorys/<name>`）；选择工作流技能包会传递展开其声明的 `requires` 专项技能包（ADR-0037）；编写 checkout 中内容解析自 `.agents/`，发布产物解析自组装嵌入的 `packs/` 资产（ADR-0029），可用 `--only`（`rules,skills,agents,teams,memorys`）过滤；`--declared` 改为选择 `.agents/targets.json.packs` 声明的 pack id（与位置 selector 互斥；未声明任何 pack 时退出 2）。它把所选文件复制到 `<repo>/.agents/`，向 `targets.json.packs` 去重追加已安装 pack id，并写入 `.agents/kit.lock` 的 `packs` 账本（dev 模式不写）。内容相同的已有文件跳过；磁盘哈希等于 lock 旧哈希的已管理文件可安全更新；不同或来源不明的文件默认保留并报冲突（退出 1，且本次不写入任何文件），除非 `--force` 或 `--adopt`。`--adopt` 将内容不同的普通文件记录为显式本地覆盖（`overridden: true` + pack 基线哈希）并安装缺失 pack 文件；symlink/目录与跨 pack 冲突仍不可强制。`--force` 覆盖差异文件并清除覆盖状态。`--dry-run`/`--diff` 可预览。`packs install` 需要已初始化项目，只写 `.agents/` 与 targets 文件。修改 pack 源后，自举/声明项目使用 `packs install --declared` 刷新（已有定制的仓库首次自举加 `--adopt`）；`PACK_SOURCE_UPDATED` warning 指出过期物化副本或覆盖基线。使用 `--dry-run --diff` 时，若已记录覆盖对应的上游 pack 内容相对基线变化，额外输出本地覆盖（`a/... (local override)`）到当前上游内容（`b/... (upstream <pack>)`）的只读 unified diff，绝不自动合并或覆盖。

`upgrade`（ADR-0039）支持 `--dry-run [--json]`、严格 fail-closed 写入（不带 `--dry-run`）与显式 `--write-rejects [--json]`。`--to VERSION` 默认当前运行 kit 基础版本且必须一致（目标资产来自当前运行产物；不联网拉取/下载）。规划需要 `.agents/targets.json` 与 `.agents/kit.lock`，对所选 pack 的 `lock.packs.files` 基线哈希、本地文件与目标 pack 内容比较，动作包括 `unchanged`/`create`/`update`/`delete`/`preserve_override`/`conflict`（保留已记录覆盖；本地/上游分歧、缺失/未登记/symlink/目录/越界、不可用 pack、所有权/目标冲突以冲突 fail-closed）。已有通用 `lock.files` 条目还会映射到当前运行 kit 的已知模板目标（`.agents/mcp.local.json.example`、`.githooks/pre-commit`、`scripts/agents/mcp-launch.py`/`.sh`/`.cmd`），使用 `unchanged`/`update`/`conflict` 动作并带 `source: "template"`；未知路径、本地缺失/不安全、本地与上游分歧及与 pack 账本冲突均以冲突 fail-closed。计划 JSON 含 `schema`、`dry_run`、`repo`、`targets_path`、`lock_path`、`tool_version`、`current_version`、`targets_version`、`target_version`、`version_updates: {lock, targets}`、`dev_mode`、`actions[]`、`counts`、`conflicts[]`、`unavailable_packs[]`、`ok`、`sync_after_apply`；dry-run 无问题退出 0、冲突/不可用 pack 退出 1、用法/配置/版本/lock 错误退出 2，且允许 dev 运行（`dev_mode: true`）。写入与 `--write-rejects` 需要非 dev 的正式发布产物（dev 退出 2；`--write-rejects` 不能与 `--dry-run` 同时使用）。写入在存在任何冲突/不可用 pack 时退出 1 且零写入（包括不写 `.rej`）；否则先预检全部 guard，再原子写入/更新创建与更新文件（pack 与已映射模板文件，保留可执行 mode）、仅删除匹配基线的普通文件、保留覆盖并刷新基线、更新 pack 账本记录、已映射 `lock.files` 基线以及 lock/targets 的 `kit_version`、不自动 `sync`，返回 `mode: "apply"`、`dry_run: false`、`applied`、`written`、`deleted`、`lock_updated`、`targets_updated`（已应用退出 0）。写入与删除共享同一个持久化事务日志，在任何被捕获的 IO/guard/中断失败时恢复原文件（包括回滚 lock/targets 与新建文件）；回滚不完整会以组合错误 fail-closed 并保留日志供恢复。`--write-rejects` 只为有目标内容的冲突（含已映射模板冲突）通过带 guard 的原子写入（同样在失败时事务回滚）写 `<path>.rej` 候选，不修改受管理文件或 lock，返回 `mode: "write-rejects"`、`rejects[]`、`rejects_skipped[]`、`written[]`（操作成功退出 0）。非 dev `packs install` 会为内容匹配的已知模板输出写入/刷新 `lock.files` 基线（自定义文件保持不受管理）；`init` 仍不写 lock，被阻止写入自动生成 `.rej` 仍为后续/fail-closed。写入/删除使用下述持久化事务日志，因此进程死亡会留下可恢复的 active 日志而非半写状态。

`recover`（ADR-0043）默认只读规划，支持 `--write [--json]`。持久化事务日志位于仓库内 `.cache/agents-kit/transaction/journal.json` 及 `backup-N.bin` 文件；`schema: 1`、`transaction_id`、`state: active|committed`、有序 `entries[]`（`path`、`kind: missing|file|symlink|directory`；file 附加 `backup`/`mode`/`sha256`/`size`；symlink 附加 `link`）与 `created_dirs[]`。全部带 guard 多文件写入（`apply_plan`、sync、packs install、workspace lock/adopt/promote-memory、单项目/工作区 upgrade 写入与 rejects）在首次修改前把变更的写入/删除/账本路径快照进日志并 fsync 备份与清单；新建父目录在创建前记录。已捕获失败立即回滚；成功提交先持久化标记 `committed` 再移除日志；回滚不完整保留 active 日志/备份供恢复。存在日志时新写入事务退出 2 并提示 `agents-kit recover --write`；`check`（drift 门禁）与 `workspace check` 只读报告 active/残留 committed 日志为 `TRANSACTION_JOURNAL_PENDING`（error，`.cache/agents-kit/transaction/journal.json`，成员根带工作区前缀），损坏/不安全日志为 `TRANSACTION_JOURNAL_INVALID`，不修改文件。`recover` 在恢复前校验 schema、安全相对路径（拒绝绝对/穿越/盘符/冒号/越界/日志冲突路径、`.git/**` 等 VCS 元数据、`.agents/mcp.local.json` 等本地专用保护路径，以及项目 `forbidden_paths`）、日志祖先 symlink 以及 active 备份大小/SHA-256；只读 JSON 含 `schema`、`repo`、`journal_path`、`present`、`write`、`ok`、`transaction_id`、`state`、`entries[]`（`path`/`kind`/`action`）、`created_dirs[]`、`would_restore[]`、`would_remove_dirs[]`、`restored[]`、`removed_dirs[]`、`cleaned`、`orphan_cleaned`（committed 增加 `would_cleanup`）。`--write` 按逆序恢复 active 条目、移除空的新建目录并清理日志；committed 日志仅清理（`cleaned: true`，不恢复）；无清单的孤立日志目录会阻塞新的写入事务（退出 2 并提示 recover），且仅在 `--write` 时移除（`orphan_cleaned: true`）。清单损坏/非法、路径不安全、备份缺失/symlink 或备份哈希/大小不匹配退出 2，文件与日志保持不动；恢复幂等且绝不隐式触发。`.cache/agents-kit/` 为可丢弃运行期状态（非配置源）；不新增 daemon/锁/租约或并发写入协调。

### 3.2 退出码

| 退出码 | 含义 |
|---|---|
| `0` | 成功/校验通过/无漂移 |
| `1` | `check` 发现 findings（漂移、违规、缺失等）、`packs install` 存在未解决冲突，或 `workspace validate`/`workspace check` 存在 error |
| `2` | 用法错误、guard 违规、schema 不支持、禁止的 dev 覆盖、写入被拒 |

- JSON 输出契约：所有 `--json` 响应中 `errors`/`warnings` 均为整数计数；明细位于 `findings[]` 或按命令提供的 `error_messages[]`/`warning_findings[]`（`status --json` 含 `errors`/`warnings`/`error_messages[]`；`workspace sync --json` 含 `warnings` 计数与 `warning_findings[]`）。退出 2 的致命 JSON 信封为 `{ok: false, error, errors: 1, warnings: 0, error_messages: [message], findings: []}`。

### 3.3 写入规则

- `check` / `status` / `doctor` 永远只读。
- `sync` 只写 Generated Layer（含根 AGENTS marker 区域及 `.cache/agents-kit/memory/` 下的派生记忆缓存/sidecar 文件），不写 Canonical Source 或 `.agents/memorys/`。`sync`/`workspace sync` 检测陈旧 kit 生成宿主产物（`ADAPTER_STALE`），仅显式 `--prune` 才清理：带头部注释文件、带 marker 的复制技能目录、指向 `.agents` 的受管软链；无标记的用户宿主技能与外部 symlink 会被保留。
- `packs install` 是显式 Canonical Source 物化命令：可写入所选 `.agents/` 文件、更新 `.agents/targets.json` 的 `packs` 并写入 `kit.lock`（dev 模式除外）；目标必须匹配 kind 的 `.agents/` 前缀、不得指向保留配置/lock 文件，并遵循 `targets.forbidden_paths`；资源字节安全物化（文件系统资源保留二进制与可执行位）；不同内容文件冲突；`--force` 永不覆盖 symlink/目录冲突，存在任何冲突即 fail-closed 不写任何文件；pack 账本哈希由 check 漂移校验，重装同 pack 清理陈旧记录。
- 任何写入必须经过 filesystem guard：不穿过符号链接写入，不写 canonical tree（kit 模板管理范围或显式 `packs install` 除外），不写 `forbidden_paths`；拒绝绝对路径、盘符相对/冒号前缀与逃逸路径（`..`、`commonpath` 超出 root）。Source 路径以及 `check` 的 lock/规则链接查找同样限制在仓库/source root 内。
- 符号链接投递为显式 opt-in（`delivery.* = "symlink"`）：父级目录不得为符号链接；只允许在最终生成路径替换已有文件/链接，不得替换目录；`agents` symlink 因安全原因拒绝。
- `sync --diff` 输出统一 diff；`--dry-run` 不落盘。生成 diff 时绝不跟随 symlink 目标（symlink 只显示占位符，不读取目标内容）。
- `sync --prune` / `workspace sync --prune` 在应用主计划前用与写入相同的 guard 与 `forbidden_paths` 预检陈旧删除路径；陈旧宿主条目在主事务提交后删除（带 guard 的 best-effort 清理，不进入持久化事务日志），可丢弃的 `.cache/agents-kit/memory` 缓存清理同样为 best-effort。
- 失败不得留下半写文件：写临时文件 + 原子替换或先完整计算 RenderPlan。非 dry-run 写入会在首次修改前建立 `.cache/agents-kit/transaction/` 下的持久化预写日志（fsync 备份 + active 清单），再原子写入或删除；任何被捕获的 IO/guard/中断失败都会按逆序回滚已替换/创建/删除的文件、symlink、mode 与新建空目录（内容已匹配时跳过）并移除日志；回滚不完整会作为错误报告并保留 active 日志/备份以 fail-closed。进程死亡留下 active 日志，可用 `agents-kit recover --write` 恢复（失败关闭校验；`check` 报告 `TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID`）；残留 committed 日志只需清理。日志路径必须是安全仓库相对路径且祖先无 symlink，`.agents/` 永不保存运行期日志状态，并发写入需要外部协调（不提供隐式锁/租约）；journal 目录使用独占 mkdir 创建，使并发写入者 fail-closed，而不会共享或删除另一个写入者的 journal。

---

## 4. Adapter 协议

每个 Host adapter 实现声明式接口：

```python
class Adapter:
    kind: str                       # opencode / project / codebuddy / qoder
    capabilities: frozenset[str]    # {"rules","skills","agents","mcp","instructions"}

    def plan(self, ctx: ProjectContext) -> list[PlannedFile]: ...
    def validate(self, ctx: ProjectContext) -> list[Finding]: ...
```

规则：

- adapter 只负责把 Canonical Source 映射为 `PlannedFile(path, content, source, policy)`；`policy="symlink"` 时 `content` 为相对链接目标。
- adapter 不得自行执行外部命令、不得联网、不得写文件（写入由 core 统一执行并过 guard）。
- 不支持的 surface/投递必须显式跳过并给 warning（`ADAPTER_SURFACE_UNSUPPORTED`、`ADAPTER_DELIVERY_UNSUPPORTED`），不做隐式“能力协商”框架。CodeBuddy/Qoder 的 `mcp` surface 会以 unsupported warning 跳过（MCP 服务仅渲染 opencode/project/mcp 宿主）；缺失的 OpenCode `instructions[]` 字面路径给 `ADAPTER_INSTRUCTIONS_MISSING` warning。
- 已实现 adapter：`opencode`（agents 以 v2 原生 frontmatter 渲染到 `.opencode/agents`，只读角色输出有序 `permissions` 数组；skills 通过 `.agents/skills` 原生读取；OpenCode `instructions[]` 保留并校验字面路径；声明 rules 时渲染）、`project`/`mcp`（`.mcp.json` + opencode `mcp`）、`codebuddy`（rules 渲染为 `.codebuddy/rules/**/*.md`，带 `description`/`alwaysApply` 与块列表 `paths` frontmatter；skills 复制到 `.codebuddy/skills`；agents 渲染到 `.codebuddy/agents`）、`qoder`（rules 复制到 `.qoder/rules`、skills 复制到 `.qoder/skills`、agents 渲染到 `.qoder/agents`）。源树含 symlink 时拒绝（绝不跟随/复制）。默认值可按宿主在 `targets.json` 配置；`claude`/`cursor`/`codex` 仍禁用未实现。
- 可报告生成文件在 frontmatter 之后（纯规则在顶部）携带稳定头 `Generated by agents-kit; do not hand-edit.`。所有 adapter 确定且幂等；`sync` 默认渲染所有启用宿主/已声明 surface，`check`（`drift` 门禁）对缺失或被改动输出报 `ADAPTER_GENERATED_MISSING`/`ADAPTER_DRIFT`。
- 角色卡渲染执行统一权限降级：`read_only: true` 时去除写/执行工具并附加宿主 deny 规则。`opencode` 输出 v2 `permissions: [{action: edit, resource: "*", effect: deny}, {action: shell, ...}]`（不再透传 v1 `permission`/`tools`；省略 `model: inherit`）；`codebuddy`/`qoder` 输出过滤后的 `tools` 与 `permission` deny map（edit/write/shell/bash）。只读角色绝不能获得写/执行工具。
- P-mode 下 adapter 源相对 `--source` 解析、输出相对 `--target-root` 解析；子模块/源 `.agents/` 永不被修改。

---

## 5. Gate 协议

Gate 是纯只读函数，返回 `Finding(code, severity, path, message)` 列表：

| Gate | 检查内容 |
|---|---|
| `drift` | Generated Layer 与 `.agents/` 源不一致、markers 缺失/未配对/内容陈旧（`DRIFT_MARKER_CONTENT`）、lock 与实际 kit 文件及 pack 账本漂移（`DRIFT_PACK_*`）、adapter 输出缺失/漂移/陈旧（`.opencode/agents`、CodeBuddy/Qoder rules/skills/agents、软链目标、`ADAPTER_STALE`） |
| `skills` | `SKILL.md` frontmatter（`name`/`description`）、可选规范字段（`license`/`compatibility`/`metadata`/`allowed-tools`）、风险 allowed-tools 与正文长度 warning、重复/失效技能 |
| `rules` | 规则/技能引用的 memory 编号存在、无空引用、无禁止生成路径；相对 Markdown 链接必须留在仓库内 |
| `memory` | 五个冷记忆文件存在/非空、非 symlink，且活跃记忆后端要求 `.agents/memorys/` 存在；仅校验，不提供存储 |
| `mcp` | `.agents/mcp.json` schema 2 合法（旧 schema 1 告警）、选中内置项存在、`.mcp.json`/opencode `mcp` 与选择一致、禁用项无残留、启用项 launcher 存在、`local-mcap` 有 provider 或显式 command、生成层无 `.agents/mcp.local.json`/本地 secret 泄漏 |

内置预设内容使用稳定逻辑树：`packs/rules/`（common + 语言/领域包）、`packs/skills/<name>/SKILL.md`、`packs/agents/<role>.md`（含输出/停止/不适用契约）、`packs/teams/<team>.md`、`packs/memorys/`、`packs/targets/default.json` 与 `packs/mcp/servers.json`。在 AgentsKit 编写仓库中，规则/技能/角色/专家团内容的唯一源是 `.agents/`；`packs/` 只保存目录/元数据/记忆模板，checkout 查找将逻辑内容路径映射到 `.agents/`；发布产物嵌入完整组装的逻辑 `packs/` 树（ADR-0029）。`packs/index.json` 是机器可读目录（工作流技能条目镜像 `tier`/`requires` 元数据；ADR-0037）；`packs/profiles/*.json` 定义选择 profile，并对工作流 requires 引用闭合；`packs/optional/` 保留给经审核的非默认包（不进入默认 index/profiles）。目录、评测指引与署名见 `packs/README.md`、`packs/EVALUATION.md`、`packs/NOTICE.md` 与 `packs/optional/README.md`。
| `nested` | 嵌套子项目的 `.agents/`、`.opencode/opencode.json` 只读健康报告（独立治理，不合并） |

adapter 相关 finding 代码：`ADAPTER_GENERATED_MISSING`（缺少预期生成文件/软链）、`ADAPTER_DRIFT`（内容/链接不一致）、`ADAPTER_STALE`（不再有源对应的 kit 生成产物；用 `sync --prune`）、`ADAPTER_CONFIG_INVALID`（宿主路径/投递配置非法或源 symlink）、`ADAPTER_SURFACE_UNSUPPORTED`（声明了未实现 surface 的 warning）、`ADAPTER_DELIVERY_UNSUPPORTED`（不支持的 native 投递 warning）、`ADAPTER_INSTRUCTIONS_MISSING`（缺失 OpenCode instructions 字面路径 warning）、`ADAPTER_UNKNOWN_HOST`（启用未知宿主 kind 的 warning）。drift lock 代码：`DRIFT_MARKER_CONTENT`、`DRIFT_MARKER_UNREADABLE`、`DRIFT_ROOT_DOC_MISSING`、`DRIFT_LOCK_FILE_UNREADABLE`、`DRIFT_PACK_FILE_MISSING`、`DRIFT_PACK_MISMATCH`、`PACK_SOURCE_UPDATED`（当前 pack 源与未修改受管理文件/覆盖基线不同的 warning；用 `packs install --declared` 刷新）、`PACK_SOURCE_UNAVAILABLE`（未修改受管理文件无法解析当前 pack 源的 warning）、`PACK_DECLARATION_MISSING`（已声明 pack 不在既有账本中的 warning）。skill 代码：`SKILL_BODY_TOO_LONG`、`SKILL_COMPATIBILITY_INVALID`、`SKILL_LICENSE_INVALID`、`SKILL_METADATA_INVALID`、`SKILL_ALLOWED_TOOLS_INVALID`、`SKILL_ALLOWED_TOOLS_RISKY`。

严重级别：`error` 导致退出 1；`warning` 打印但不失败（`--strict` 可后续加入）。

---

## 6. 版本与兼容协议

SemVer：

- **MAJOR**：本协议 schema、目录布局、CLI 参数/退出码、生成文件位置的破坏性变更。
- **MINOR**：新增 adapter/gate/命令/内置 packs、向后兼容的迁移能力。
- **PATCH**：bug 修复、模板文字修正、规则/技能小更新（不改变生成结构）。

兼容承诺：

- 读取旧 target 位置与 `targets[]` 旧 schema，但 `adopt --write` 迁移到 `targets.json` schema 3。
- 兼容读取旧 `.agents/mcp.json` schema 1（`mcpServers`）；`adopt --write` 迁移到 schema 2（`servers`），并保留显式启用/禁用选择。
- 支持子模块父子仓 P-mode：`--source <submodule>/.agents --target-root <shell> --targets <shell>/.agents/targets.json`。
- 目标 Python 3.8 与 3.12 双版本测试通过；不要求 pip 第三方依赖。

---

## 7. 分发与覆盖协议

### 7.1 使用者解析顺序（shim / launcher）

1. `--kit-bin <path>` / `AGENTS_KIT_BIN`（显式覆盖）
2. `AGENTS_KIT_DEV=<checkout>`（开发覆盖；若 `AGENTS_KIT_FORBID_DEV=1` 则拒绝退出 2）
3. 项目固化/缓存产物：`tools/vendor/`、`~/.cache/agents-kit/<version>/`
4. 已安装的 `agents-kit` 包（pixi/venv/uvx/pip）
5. 没有可用版本 → 退出 2 并打印安装/缓存提示（pre-commit 不自动联网下载）

### 7.2 环境变量

| 变量 | 作用 |
|---|---|
| `AGENTS_KIT_DEV` | 指向 AgentsKit 源码 checkout，强制用该 checkout 的 `agents_kit/` 运行 |
| `AGENTS_KIT_BIN` | 指定可执行文件/`.pyz` 路径 |
| `AGENTS_KIT_FORBID_DEV` | 为 `1` 时禁止任何 dev/bin 覆盖（CI/生产 pre-commit 必设） |
| `AGENTS_KIT_CACHE` | 覆盖缓存目录（默认 `~/.cache/agents-kit`） |
| `AGENTS_KIT_PYTHON` | sh/cmd 包装、shim 与 launcher 包装的解释器覆盖（运行前校验 Python >=3.8） |
| `AGENTS_KIT_ASSETS` | 资产根目录覆盖（包含 `packs/` 与 `templates/`；默认包内嵌入资源，再回退 checkout） |
| `AGENTS_KIT_MCP_CATALOG` | MCP catalog JSON 路径覆盖（默认来自 resources/checkout 的 `packs/mcp/servers.json`） |
| `AGENTS_KIT_MEMORY_CACHE` | 独立 memory sidecar 缓存目录覆盖（默认 `.cache/agents-kit/memory/`） |
| `AGENTS_KIT_LANG` | 界面语言：`en`（默认）或 `zh-CN`；`--lang` 优先 |
| `AGENTS_KIT_MCP_OFFLINE` | 设为 `1`（或 `true`/`yes`/`on`）强制 MCP launcher 离线模式：对所有内置 npm/pixi 服务器禁用 fetch/install，使用离线预检/`npx --offline`/`pixi --as-is`（ADR-0031） |

### 7.3 发布产物（不可变）

- `agents-kit-<version>.pyz`（单文件 zipapp）
- `agents_kit-<version>-py3-none-any.whl`（可选）
- `SHA256SUMS`
- 挂在 Gitee Release tag `v<version>`；产物不可覆盖，回滚即改回 lock 版本。

### 7.4 开发态标识

Dev 运行必须向 stderr 输出：

```text
[agents-kit DEV] <version> (<checkout path>) dirty=<true|false>
```

`status --json` 增加 `tool.source = "dev" | "locked" | "installed"`、`tool.dirty`，以及存在 pack 账本时的 `lock.packs_health`（`total`、`clean`、`stale`、`modified`、`missing`、`overridden`、`override_source_updated`）。

---

## 8. 本地化协议

- 默认语言：**英文（en）**（CLI 帮助/消息与主文档）。
- 支持语言：**简体中文（zh-CN）**。
- CLI 解析顺序：`--lang LOCALE` > `AGENTS_KIT_LANG` > `en`；未知 locale 回退英文并警告（严格模式后续可报错）。
- JSON 输出键名/标识符保持英文稳定；人类可读消息与 CLI 文本按 locale 本地化。
- 文档：根目录与 `docs/` 主文件为英文；中文镜像位于 `*.zh-CN.md` 与 `docs/zh-CN/`；每篇文档顶部带语言切换链接。
- `.agents/targets.json` 可声明可选 `locale` 字段（默认 `en`），用于生成文档模板/种子包语言。

## 9. 变更控制

- 协议变更需同步更新本文件、`docs/` 对应说明（英文 + zh-CN）、测试，并在 PR/CHANGELOG 标注。
- 任何对 `forbidden_paths` 或生成布局的修改视为潜在 MAJOR 变更。
- 实现与协议不一致时以本文件为准；若本文件错误，先修协议再改实现。
