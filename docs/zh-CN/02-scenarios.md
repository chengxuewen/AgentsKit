# 02 · 使用场景

[English](../02-scenarios.md) | 简体中文

## 场景 1：新项目初始化

**现状痛点**：新建仓库时要从 ModuKit / OpenDIADS / PolyOrch 等复制 `.agents/`、targets、生成脚本、pre-commit，容易漏文件或复制到过期脚本。

**目标流程**：

```bash
agents-kit init --languages rust,shell --hosts opencode,project
# 也可显式选择 MCP：--mcp all | --mcp none | --mcp local-playwright,local-mcap
agents-kit mcp list --json
agents-kit sync
agents-kit check
```

结果：
- `init` 之后：`.agents/targets.json` schema 3、`.agents/mcp.json` schema 2（显式包含 4 个内置项：`local-codegraph`、`local-playwright`、`local-serena`、`local-mcap`；默认 codegraph/serena 启用）、`.agents/mcp.local.json.example`、`.agents/rules/` 下已声明的初始规则包，以及 `scripts/agents/mcp-launch.py` 与 `mcp-launch.sh`/`mcp-launch.cmd` 包装脚本。`init` 不写根文档、宿主生成配置或 `kit.lock`；`packs install` 写入 pack 账本，并为内容匹配的已知 kit 模板输出记录/刷新 `lock.files` 基线（自定义/无关文件保持不受管理）。
- `sync` 之后：`.mcp.json` 与 `.opencode/opencode.json` MCP 生成配置、启用的宿主 adapter 输出，以及已有根文档中的生成 marker 区域。活跃记忆或 eligible MCP 会创建含三组 marker 配对的最小 `AGENTS.md`；已有无 marker 文档在 MCP 活跃时只追加缺失的 `agents-mcp` 配对。`init` 仅在 `--with-root-docs` 时写根文档；其他根项目文档（`SKILL.md`、`CONSTRAINTS.md`）仍归项目所有；hooks/CI 仍由项目显式接入。

### 场景 1.1：管理 MCP 选择

```bash
agents-kit mcp status --json                         # 启用/来源/依赖与生成层一致性
agents-kit mcp disable local-playwright              # 只修改 <repo>/.agents/mcp.json
agents-kit sync --dry-run --diff                     # 预览生成的 .mcp.json + opencode mcp
agents-kit sync && agents-kit check --json           # 渲染并运行 mcp 门禁
agents-kit mcp enable local-mcap                     # 需 provider 或显式 command；否则 check 报错
```

规则：内置 pin 在 `packs/mcp/servers.json` schema 2；项目覆盖在 `.agents/mcp.json`（catalog 默认 < 项目 < 父仓 P-mode 覆盖）；`.agents/mcp.local.json` 由 launcher 运行期读取、`check` 可只读扫描泄漏（绝不回显）且绝不渲染；`sync`/渲染器/`mcp list`/`status`/`doctor` 从不读取它；旧 schema 1 `mcpServers` 由 `status`/`adopt --check` 报告并由 `adopt --write` 迁移。`local-mcap` 需要项目自有 provider（如 `scripts/agents/mcp-mcap.py` 或 MediaServo 路径）或显式 `command`；kit 不复制 MediaServo 代码，也不自动安装工具。

---

## 场景 2：技能 / 规则 / 角色更新分发

**现状痛点**：一个规则修复要在 6 个仓库重复改，或复制旧项目脚本；各仓技能数量和内容渐行渐远。

**目标流程**：

1. 开发者在 AgentsKit 的 `.agents/` 单源更新内置技能/规则/角色/专家团（ADR-0029），测试后发布新版本 `vX.Y.Z`；发布构建组装逻辑嵌入的 `packs/` 树。
2. 新项目用 `agents-kit packs install minimal`（或指定 pack id / `--only`）选择预设；已有项目用 `agents-kit packs install --declared` 刷新已声明 pack（保留已记录覆盖）后在项目执行：

```bash
agents-kit packs install --declared
agents-kit sync
agents-kit check
```

- `upgrade` 对 packs 与已映射 `lock.files` 模板目标提供只读哈希三方计划（`--dry-run`）、干净计划的严格 fail-closed 写入（冲突/不可用 pack 零改动阻止）与显式 `--write-rejects` `.rej` 候选（ADR-0039）；未知 `lock.files` 路径 fail-closed。`packs install --declared` 仍是当前 kit 的直接刷新路径。
- 中断的多文件写入会在 `.cache/agents-kit/transaction/` 留下持久化日志；`check` 报告 `TRANSACTION_JOURNAL_PENDING`，`agents-kit recover`（默认规划，`--write` 恢复）负责崩溃恢复（ADR-0043）。
- 生成层同步变化与 `kit.lock` 一起提交，可 review、可回滚。

---

## 场景 3：已有仓库接入（adopt）

**现状痛点**：ModuKit 的 targets 在 `scripts/agents/agent-targets.json`；OpenDIADS/PolyOrch 在 `.agents/agents/targets.json`；MSRCS/OmniLet 在 `scripts/agent-targets.json`；MediaServo/ms_rtc 在 `.agents/targets.json`，schema 有 `targets[]` 与 `hosts[]` 两种。

**目标流程**：

```bash
agents-kit adopt --check
# 只读报告：旧 targets 路径、schema 差异、可迁移文件、需要人工确认项
agents-kit adopt --write
agents-kit sync
agents-kit check
```

原则：先只读对照、不改业务文件；一次迁移一个仓库；旧位置可读但目标统一为 `.agents/targets.json` + `hosts[]`。

---

## 场景 4：日常开发与 CI 门禁

```bash
# 开发者本地
agents-kit sync
agents-kit check              # 校验当前工作树
agents-kit check --staged     # pre-commit：校验暂存区 Git 索引快照

# CI（固定 kit 版本）
agents-kit check --json
```

门禁覆盖：生成层漂移、技能 frontmatter/触发、规则引用、记忆模板存在/非空、MCP 配置一致与 pin、嵌套治理只读报告。

---

## 场景 5：子模块父子仓（ms_rtc + MediaServo）

**现有实现**：`ms_rtc` 通过 `./msrtc.sh agents sync` 调 `3rdparty/MediaServo/scripts/agents/cli.py`，传 `--source`/`--target-root`/`--targets`，在父壳生成宿主层；`skills` 软链到子模块。AgentsKit 现已在 P-mode 渲染 MCP 与 OpenCode/CodeBuddy/Qoder adapter（`--source` 解析子模块内 adapter 源，`--target-root` 拥有生成输出；skills 默认复制，可显式配置 `delivery.skills=symlink`）。

**AgentsKit 支持**：

```bash
agents-kit sync --source 3rdparty/MediaServo/.agents \
  --target-root . --targets .agents/targets.json
agents-kit check --source 3rdparty/MediaServo/.agents \
  --target-root . --targets .agents/targets.json
```

约束：子模块是源，父壳拥有自己的宿主声明与生成层；不复制子模块规则正文，不写子模块 `.agents/`。

---

## 场景 6：多 worktree 与嵌套项目

- **worktree**：`agents-kit check --worktrees` 校验同仓库所有已注册 Git worktree 的生成层（JSON 返回逐 worktree 结果与扁平 findings），捕获 `ms_rtc` 中 `deck` 漏 `.mcp.json` 一类问题；`sync --worktrees` 逐个 worktree 顺序同步（可用 `--dry-run --diff` 预览）。记忆仍按现有方式提交，不引入锁服务。
- **嵌套项目（MSRCS）**：`agents-kit check --nested` 保留轻量只读报告；显式多级协作使用 `.agents/workspace.json` 与 `agents-kit workspace init` / `workspace adopt --check/--write` / `lock --write` / `upgrade` / `promote-memory --from --to --files --write` / `validate/check/sync`（adopt 发现嵌套真实 `.agents/` 成员且不覆盖已有 manifest；lock 把成员锁状态快照到根 `.agents/workspace.lock`；upgrade 原子升级已初始化成员并刷新账本，不完整成员 fail-closed，可选 `.rej` 候选；promote-memory 是唯一显式记忆复制/合并路径，默认规划且冲突 fail-closed；根拥有聚合生成层，默认 sync 下子节点只读）。

---

## 场景 7：离线 / 内网主机

- 使用 Gitee Release 的 wheel/`.pyz` + `SHA256SUMS`，同步到内网共享目录或目标机 `~/.cache/agents-kit/<version>/`。
- 无法连 Gitee 的仓库可 `vendor` 产物或使用 wheel 离线安装；pre-commit 不自动联网下载，缺失时给出明确安装提示。

---

## 场景 8：开发者边迭代边覆盖已安装项目

```bash
# 用源码 CLI 直接操作任意已接入项目，不替换已安装包
python3 -m agents_kit --repo /path/to/project check --json
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit mcp list --json --repo /path/to/project
python3 -m agents_kit --repo /path/to/project mcp status --json

# 端到端测试项目 shim / hooks
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit check --json
```

`--repo PATH` 选择目标项目根目录（默认当前目录；必须是已存在目录；子命令前后均可）。它不同于 `--source/--target-root/--targets`（P-mode 源/目标/配置路径覆盖）与 `AGENTS_KIT_DEV`（选择运行哪个 kit 实现）；`-h` 以英文和 zh-CN 说明。

CI/生产设置 `AGENTS_KIT_FORBID_DEV=1`，任何 dev 覆盖直接失败；dev 模式不修改 `kit.lock`。


---

## 场景 9：语言切换

```bash
agents-kit status --lang zh-CN
AGENTS_KIT_LANG=zh-CN agents-kit doctor
```

默认为英文；文档提供英文主文档与 `zh-CN` 镜像；生成/JSON 键保持稳定标识符。
