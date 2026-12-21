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
适配器层        Adapter: opencode / project_mcp / codebuddy / qoder（未来禁用位）
门禁层          Gate: drift / skills / rules / memory / mcp / nested
   │
基础设施        filesystem guard、git wrapper、json/toml io、缓存/产物解析、dev runner
```

`--repo` 语义：目标项目根目录（默认当前目录；绝对/相对路径；必须是已存在目录；子命令前后均可）。它不同于 `--source/--target-root/--targets`（`sync`/`check` 的 P-mode 路径覆盖）与 `AGENTS_KIT_DEV`（kit 实现覆盖）。中英文 `-h` 均说明这些区别。

## 源码结构

```text
AgentsKit/
  PROTOCOL.md  MANUAL.md  README.md  AGENTS.md  CONSTRAINTS.md  CHANGELOG.md
  pyproject.toml
  agents_kit/
    __init__.py         版本与包元数据
    __main__.py         python -m agents_kit
    cli.py              argparse 入口，命令分发
    runner.py           dev/已安装/缓存解析与环境护栏
    model.py            dataclass 领域模型
    config.py           targets.json / kit.lock 读取与校验
    mcp.py              MCP catalog/选择/覆盖解析、渲染、launcher 模板物化
    plan.py             RenderPlan 生成与统一写入
    guard.py            写入路径/symlink/forbidden_paths 守卫
    gitutil.py          git 只读封装（staged/worktrees/paths）
    adapters/
      base.py           Adapter 抽象与能力集合
      opencode.py       OpenCode 配置渲染（骨架）
      project_mcp.py    .mcp.json 渲染（骨架）
      codebuddy.py      可选（骨架）
      qoder.py          可选（骨架）
    gates/
      base.py           Finding/Gate 基类
      drift.py skills.py rules.py memory.py mcp.py nested.py
    services/
      init.py adopt.py sync.py check.py upgrade.py status.py doctor.py mcp.py
  packs/
    targets/default.json
    mcp/servers.json      schema 2 内置 MCP 目录（4 个固定版本服务器）
    rules/common/*.md + <lang>/*.md   通用基线 + 13 个语言/领域规则包
    skills/<name>/SKILL.md            精选流程/工程/治理技能
    agents/<role>.md                  专家角色卡（只读/可写权限边界）
    teams/<team>.md                   声明式专家团编排
    memorys/*.md                      status/conventions/decisions/pitfalls/backlog 模板
    README.md NOTICE.md               目录/选择规则与来源署名
  templates/
    AGENTS.md.tmpl  SKILL.md.tmpl  CONSTRAINTS.md.tmpl
    agents-kit.shim.tmpl  agents-kit.shim.cmd.tmpl   POSIX / Windows shim 模板
    mcp-launch.py.tmpl    跨平台 MCP launcher 核心（init 时嵌入 catalog）
    mcp-launch.sh.tmpl  mcp-launch.cmd.tmpl   POSIX / Windows launcher 包装
  .agents/                仓库自治理树（targets、mcp、rules、skills、agents、memorys）
  .githooks/              commit-msg（commit-lint）与 pre-commit 本地门禁
  .commitlint.json        提交 lint 策略
  tests/
    test_cli.py test_model_guard.py test_mcp.py test_commit_lint.py test_presets.py
  scripts/
    agents-kit  agents-kit.cmd  build_release.py  dev.py
    commit-lint.py  install-hooks.sh  check-doc-links.py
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
        ├─ sync:  guard 校验 -> 原子写 -> 报告写入/跳过
        └─ diff:  输出统一 diff，不落盘
```

设计要点：

- `check` 与 `sync` 共用同一份 `RenderPlan`，避免“检查通过但同步写出别的内容”。
- 适配器纯函数化：只读上下文、返回计划，不直接写盘、不联网、不执行命令。
- 每个生成文件带 `policy`（`replace` / `markers` / `skip-if-exists`），由 core 统一处理后缀与原子写。
- 根文档只替换 markers 区域；其余文件完整生成。
- 所有路径解析相对 `--repo`，支持 `--source/--target-root/--targets` 覆盖 P-mode。
- MCP 解析：catalog 默认 < 项目 `.agents/mcp.json` < 父仓 P-mode 覆盖。`sync` 渲染 `.mcp.json`（`mcpServers`）与 `.opencode/opencode.json` 的 `mcp`（保留非 MCP 键及 local/stdio 风格），绝不读取 `.agents/mcp.local.json`（launcher 运行期读取，`check` 可只读扫描泄漏且绝不回显）。禁用项不输出；guard 写入前先校验全部目标再落盘。
- `check` 运行 `mcp` 门禁：配置合法/旧 schema 告警、内置项存在、launcher 存在、生成层漂移/禁用残留、`local-mcap` provider/command 要求与本地 secret 泄漏。

## 错误处理与退出码

- `Finding(severity=error)` → check 退出 1。
- 配置无法解析、schema 不支持、写保护触发、禁用 dev 覆盖 → 退出 2。
- 预期错误打印人类可读信息到 stderr；`--json` 模式输出结构化错误对象。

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
