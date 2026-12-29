# 04 · 架构

[English](../04-architecture.md) | 简体中文

## 分层

```text
CLI 层          agents-kit 命令解析、--repo/--kit-bin/--json/--dry-run/diff、退出码
   │
服务层          init / adopt / sync / check / status / doctor / mcp（list/status/enable/disable）
   │
领域层          ProjectConfig(targets) / SourceTree(.agents) / LockFile / MCP catalog+selection
                RenderPlan / PlannedFile / Finding / KitInfo
   │
适配器层        Adapter: opencode / project_mcp / codebuddy / qoder（已实现）；claude/cursor/codex 禁用
门禁层          Gate: drift / skills / rules / memory / mcp / nested
   │
基础设施        filesystem guard、git wrapper、json/toml io、缓存/产物解析、dev runner
```

`--repo` 语义：目标项目根目录（默认当前目录；绝对/相对路径；必须是已存在目录；子命令前后均可）。它不同于 `--source/--target-root/--targets`（`sync`/`check` 的 P-mode 路径覆盖）与 `AGENTS_KIT_DEV`（kit 实现覆盖）。中英文 `-h` 均说明这些区别。

## 源码结构

```text
AgentsKit/
  PROTOCOL.md  MANUAL.md  README.md  AGENTS.md  CONSTRAINTS.md  CHANGELOG.md
  pyproject.toml  setup.py  .python-version
  agents_kit/
    __init__.py         版本与包元数据
    __main__.py         python -m agents_kit
    cli/
      __init__.py       main/build_parser 公开门面
      parser.py         命令与 argparse 构建
      emit.py           人类可读输出 emitter
      dispatch.py       命令分发与 JSON/致命错误信封
    runner.py           dev/已安装/缓存解析与环境护栏
    model.py            dataclass 领域模型
    layout.py           解析后的 PathContext dataclass 与路径包含判断
    fsutil.py           共享 sha256 与容错字节读取 helper
    config.py           targets.json / kit.lock 读取与校验
    pack_catalog.py     只读 pack 目录/来源解析与 pack 健康分类
    frontmatter.py      skills/roles/teams/rules 的 YAML 子集 frontmatter 解析
    desired.py          单项目与工作区 sync 共享的 DesiredState 构建/应用 helper
    mcp/
      __init__.py        重新导出公开 MCP API 的门面
      constants.py catalog.py config.py resolve.py render.py launcher.py migrate.py
    resources.py        资产解析：AGENTS_KIT_ASSETS -> 包内 _assets -> checkout
    memory.py           可选记忆后端选择/派生（无引擎；MCP 条目、极短 router、缓存资产）
    render_docs.py      根 AGENTS marker 确定性渲染（技能索引 + 记忆 router/摘要 + agents-mcp router）
    kit_templates.py     供 lock.files/upgrade 使用的确定性 kit 模板目标
    workspace.py        显式工作区 manifest 校验、聚合与记忆摘要
    plan.py             RenderPlan 生成与统一写入
    transaction.py      持久化预写事务日志、逆序回滚与崩溃恢复
    guard.py            写入路径/symlink/forbidden_paths 守卫
    gitutil.py          git 只读封装（is_git_repo/head_sha/worktrees/index_snapshot/worktree_project_roots）
    adapters/
      base.py           Adapter 抽象与能力集合
      common.py         共享 adapter 计划（路径、投递、角色降级、rules/skills/agents）
      render.py         汇总 adapter 计划与 warning，供 sync/check 使用
      opencode.py       OpenCode adapter（原生 skills、渲染 agents）
      project_mcp.py    project MCP 能力标记
      codebuddy.py      CodeBuddy adapter（rules .md + paths、skills、agents）
      qoder.py          Qoder adapter（rules、skills、agents）
    gates/
      base.py           Finding/Gate 基类
      drift.py skills.py rules.py memory.py mcp.py nested.py
    services/
      init.py adopt.py sync.py check.py status.py doctor.py mcp.py cache.py stub.py
      packs/
        __init__.py lock.py install.py
      workspace/
        __init__.py common.py check.py sync.py bootstrap.py upgrade.py memory.py
  packs/                              薄目录/分发元数据（不再重复内容）
    targets/default.json
    mcp/servers.json      schema 2 内置 MCP 目录（4 个固定版本服务器）
    memorys/*.md                      status/conventions/decisions/pitfalls/backlog 模板
    index.json profiles/ optional/    机器目录、选择 profiles、optional 命名空间
    rules|skills|agents|teams/README.md  目录/分层说明
    EVALUATION.md README.md NOTICE.md 评测指引、目录、来源署名
  templates/
    AGENTS.md.tmpl     旧版最小根 AGENTS.md 模板（sync/init --with-root-docs 共用 render_minimal_root_doc）
    agents-kit.shim.tmpl  agents-kit.shim.cmd.tmpl   POSIX / Windows shim 模板
    mcp-launch.py.tmpl    跨平台 MCP launcher 核心（init 时嵌入 catalog）
    mcp-launch.sh.tmpl  mcp-launch.cmd.tmpl   POSIX / Windows launcher 包装
    memory-cache.py.tmpl  可选独立 FTS5 sidecar（sqlite-fts5 后端由 sync 物化）
  .agents/                单源编写树 + 仓库自治理；`.agents/ecosystem-sources.json` 为外部扫描 watchlist（targets、mcp、`rules/agentskit/` 项目规则、全部内置规则/技能/角色/专家团内容、本地 maintainer 角色、memorys）。逻辑 `packs/{rules,skills,agents,teams}/...` 在 checkout 解析到此处；发布构建从此外加薄 `packs/` 元数据/模板组装完整逻辑 `packs/` 资产（ADR-0029）。
  .githooks/              commit-msg（commit-lint）与 pre-commit 本地门禁
  .commitlint.json        提交 lint 策略
  tests/
    test_cli.py test_model_guard.py test_mcp.py test_commit_lint.py test_presets.py test_governance_gates.py test_packaging.py test_packs_adapters.py test_workspace.py test_transaction_journal.py test_frontmatter.py test_memory_cache.py test_memory_integration.py test_ecosystem_scan.py test_boundaries.py test_json_contracts.py test_desired_parity.py test_security_hardening.py test_mcp_migration.py test_release_notes.py
  scripts/
    agents-kit(.sh)  agents-kit.cmd  verify.sh|.cmd  build-release.sh|.cmd
    build_release.py  release_notes.py  run_tests.py  dev.py  commit-lint.py  install-hooks.sh|.cmd  check-doc-links.py
    ecosystem_scan.py  ecosystem-scan.sh|.cmd   确定性标准库外部仓库扫描工具（薄入口 + 包装；仅报告；不执行抓取代码）
    ecosystem_scanner/                        标准库扫描模块：constants/common/scanner/report/cli
    agents/memory-cache.py            可选独立 FTS5 热缓存 sidecar（仓库工具；模板资产仅 sqlite-fts5 时物化）
  docs/
    ... 本目录  adr/
```

## 渲染数据流

```text
读取 .agents/targets.json + kit.lock
        │
        ▼
扫描 Canonical Source：rules/**、skills/*/SKILL.md、agents/*.md、memorys/*.md、mcp.json
        │
        ▼
按 hosts[]（enabled=true）逐个调用 Adapter.plan(ctx)
        │
        ▼
合并为 RenderPlan（PlannedFile 列表：path/content/source/policy）
        │
        ├─ check: 与磁盘/暂存快照比较 -> Finding[] -> 退出 0/1
        ├─ sync:  guard 校验 -> 预检拒绝目录目标 -> 原子写 -> 跳过未变文件/报告写入
        └─ diff:  输出统一 diff，不落盘
```

设计要点：

- `check` 与 `sync` 共用同一份 `RenderPlan`，避免“检查通过但同步写出别的内容”。
- 单项目 `sync` 与 `workspace sync` 共享 `desired.py` 的 DesiredState 构建/应用 helper（`build_desired_state`/`apply_desired_state`）；一致性由 `tests/test_desired_parity.py` 保障。
- 适配器纯函数化：只读上下文、返回计划，不直接写盘、不联网、不执行命令。
- 每个生成文件带 `policy`（`replace` / `markers` / `skip-if-exists`），由 core 统一处理后缀与原子写。
- 根文档只替换 markers 区域；其余文件完整生成。根技能 marker 先列 `tier: workflow` 入口技能，再列专项技能（ADR-0037；[11-workflow-layering.md](11-workflow-layering.md)）。
- 所有路径解析相对 `--repo`，支持 `--source/--target-root/--targets` 覆盖 P-mode；显式多工作区命令解析 `.agents/workspace.json` 成员，聚合全部成员 rules/skills/agents/teams（更深优先、同深度冲突失败）与根 MCP 覆盖，只渲染到根生成层，以只读方式提供祖先记忆摘要，通过默认规划的 `workspace lock` 把成员锁快照到根 `.agents/workspace.lock`，在 `workspace check` 校验成员 lock/pack 漂移，通过 `workspace upgrade` 原子升级已初始化成员（共享事务回滚、工作区前缀 `.rej`），并通过默认规划、带 guard 的 `workspace promote-memory` 支持显式记忆复制/合并。带 guard 的多文件写入使用 `transaction.py` 在 `.cache/agents-kit/transaction/` 下的持久化预写日志：修改前快照并 fsync 变更的写入/删除/账本路径与新建目录，已捕获失败回滚并移除日志，成功提交标记 committed 后清理，进程死亡留下 active 日志由默认只读的 `recover [--write]` 校验恢复或清理；`drift` 门禁与 `workspace check` 报告 `TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID`。
- MCP 解析：catalog 默认 < 项目 `.agents/mcp.json` < 父仓 P-mode 覆盖。`sync` 渲染 `.mcp.json`（`mcpServers`）与 `.opencode/opencode.json` 的 `mcp`（保留非 MCP 键及 local/stdio 风格），绝不读取 `.agents/mcp.local.json`（launcher 运行期读取，`check` 可只读扫描泄漏且绝不回显）。禁用项不输出；guard 写入前先校验全部目标再落盘。`drift` 门禁同时校验 OpenCode/CodeBuddy/Qoder adapter 输出与软链目标；`packs install` 位于 `services/packs/`（只读目录/健康分类在 `pack_catalog.py`），解析 `packs/index.json`/profiles（或 `--declared` 使用 `targets.json.packs`；工作流技能包会传递展开 `requires` 并安装必需专项包；编写 checkout 内容严格按索引解析到 `.agents/`，发布产物解析到组装嵌入的 `packs/` 资产，并遵循 `forbidden_paths`），执行冲突安全账本并经同一 `RenderPlan`/guard 写入；`--dry-run --diff` 额外输出上游与覆盖差异，共享 `pack_health` 为 `status --json.lock.packs_health` 分类 clean/stale/modified/missing/overridden/override_source_updated。
- `check` 运行 `mcp` 门禁：配置合法/旧 schema 告警、内置项存在、launcher 存在、生成层漂移/禁用残留、`local-mcap` provider/command 要求与本地 secret 泄漏；`drift` 门禁同时校验根 AGENTS marker（配对+内容）、lock/pack 账本哈希、adapter 输出与陈旧生成产物。`sync`/`workspace sync` 通过 `render_docs.py` 渲染根 AGENTS marker 并支持 `--prune`；`packs install` 校验目标前缀/保留文件并执行 fail-closed 冲突安全账本；`--declared` 选择 `targets.json.packs` 中声明的全部 pack id；`--adopt` 将已有差异普通文件记录为显式 `overridden: true`（pack 基线哈希）；存在账本时 `drift` 门禁对未入账本的 `targets.json.packs` 声明报 `PACK_DECLARATION_MISSING` warning，当前 pack 源与物化副本或覆盖基线不同时报 `PACK_SOURCE_UPDATED` warning，受管理文件无法解析 pack 源时报 `PACK_SOURCE_UNAVAILABLE` warning（ADR-0028/ADR-0029/ADR-0030）。项目专属规则使用本地目录 `.agents/rules/agentskit/`，pack 目录保持原样。

## 错误处理与退出码

- `Finding(severity=error)` → check 退出 1。
- 配置无法解析、schema 不支持、写保护触发、禁用 dev 覆盖 → 退出 2。
- 预期错误打印人类可读信息到 stderr；`--json` 模式同时在 stdout 输出结构化 JSON 错误对象。

## 运行环境

- Python 3.8+ 标准库；任意目录可运行 `python3 -m agents_kit`。
- 无网络依赖；产物解析只读本地缓存/仓库文件。
- 不 import 项目代码、不执行项目脚本（安全与可移植）。

## 现有实现复用映射（后续迁移参考）

| 现有实现 | 迁移到 AgentsKit |
|---|---|
| `MediaServo/scripts/agents/cli.py` | 双上下文 `--source/--target-root/--targets`、双模式渲染、guard 语义 |
| `MediaServo/.agents/targets.json` | `hosts[]` schema 基础 |
| `ModuKit/scripts/agents/agents-render.py` | 角色卡渲染（opencode/codebuddy/qoder 权限降级） |
| `ModuKit/scripts/agents/memory-aggregate.py` | memory digest 生成 |
| `ModuKit/scripts/agents/skills-index.py` / `rules-lint.py` | 技能/规则校验 |
| `OpenDIADS/scripts/agents/mcp-links.py` | `.agents/mcp.json` → `.mcp.json`/opencode 生成与漂移检查 |
| `OpenDIADS/scripts/agents/hubs-links.py` | AGENTS.md 生成区域与 SKILL/CONSTRAINTS 生成 |
| `MSRCS/scripts/mcp-cli.py`、`gate-mcp.py` | MCP pin/launcher/probe 门禁（后续按需） |
| `ms_rtc/.githooks/pre-commit` | `sync + check --staged` 接入模式 |
