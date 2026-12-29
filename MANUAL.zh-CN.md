# AgentsKit 手册（速查）

[English](MANUAL.md) | 简体中文

本手册面向两类读者：

- **使用者**：在业务仓库里接入、同步、校验、升级 AgentsKit。
- **开发者**：迭代 AgentsKit 本身，并覆盖已接入项目做验证。

详细协议见 [PROTOCOL.zh-CN.md](PROTOCOL.zh-CN.md)。CLI 参考见 [docs/zh-CN/12-cli-reference.md](docs/zh-CN/12-cli-reference.md)，配置参考见 [docs/zh-CN/13-configuration-reference.md](docs/zh-CN/13-configuration-reference.md)，流程排障见 [docs/zh-CN/14-recipes-and-troubleshooting.md](docs/zh-CN/14-recipes-and-troubleshooting.md)，完整设计见 [docs/zh-CN/README.md](docs/zh-CN/README.md)。

---

## 1. 使用者手册

### 1.1 第一次接入新项目

当前 v0.1.0 通过源码 checkout 或本地构建分发；公共包索引、固定 git 安装与 Gitee Release 上传均为计划能力（尚未发布）。请使用共享外部 checkout 或固定 git submodule（参见 [docs/zh-CN/05-distribution.md](docs/zh-CN/05-distribution.md)）：

```bash
# 方式 A：共享外部 checkout（日常推荐）
git clone https://gitee.com/chengxuewen/AgentsKit.git ~/tools/AgentsKit
python3 ~/tools/AgentsKit/scripts/dev.py --repo /path/to/project init --hosts opencode,project
python3 ~/tools/AgentsKit/scripts/dev.py --repo /path/to/project sync
python3 ~/tools/AgentsKit/scripts/dev.py --repo /path/to/project check --json

# 方式 B：在目标项目固定 git submodule
git -C /path/to/project submodule add https://gitee.com/chengxuewen/AgentsKit.git tools/AgentsKit
python3 /path/to/project/tools/AgentsKit/scripts/dev.py --repo /path/to/project init \
  --languages rust,cpp --hosts opencode,project
```

计划中的分发方式（当前尚不可用）：`uvx --from "git+https://gitee.com/chengxuewen/AgentsKit.git@v0.1.0" agents-kit ...`、`pip install "git+..."` 或离线 PyPI wheel。本地测试可用 `scripts/build_release.py` 或 `pip wheel` 构建 `.pyz`/`.whl`。

写入项目的文件：

```text
init 后:   .agents/targets.json、.agents/mcp.json、.agents/mcp.local.json.example、
           .agents/rules/**（已声明初始规则包）、
           scripts/agents/mcp-launch.py + mcp-launch.sh + mcp-launch.cmd
sync 后:   .mcp.json、.opencode/opencode.json、.opencode/agents/*、
           生成的 AGENTS.md / AGENTS.zh-CN.md marker 区域
packs 后:  .agents/kit.lock 的 `packs` 账本 + 匹配模板的 `files` 基线（init 不创建 kit.lock）
```

**跨平台**：CLI 支持 Linux、macOS 与 Windows（Python 3.8+）。Windows 上使用 `py -3 -m agents_kit`（或 `python -m agents_kit`）与 `scripts\agents-kit.cmd`；生成的 MCP launcher 包含共享 Python 核心（`mcp-launch.py`）及 POSIX `.sh` / Windows `.cmd` 包装脚本，Windows shim 模板见 `templates/agents-kit.shim.cmd.tmpl`。

`init` 默认生成显式 4 项的 schema 2 `.agents/mcp.json`（codegraph/serena 启用，playwright/mcap 禁用）并生成可执行 launcher。固定版本 npm/pixi launcher 启动时默认允许拉取/安装以实现开箱可用；设置 `allow_fetch: false`（`.agents/mcp.json`/`.agents/mcp.local.json` 全局/每服务器）或 `AGENTS_KIT_MCP_OFFLINE=1` 可启用严格离线模式（`npx --offline` 预检 / `pixi --as-is`）。可在初始化时用 `--mcp` 选择：

```bash
agents-kit init --mcp all                       # 启用全部 4 个内置项
agents-kit init --mcp none                      # 显式 4 项全部禁用
agents-kit init --mcp local-playwright,local-mcap
agents-kit init --memory                        # 默认记忆后端（basic-memory）
agents-kit init --memory sqlite-fts5            # 离线 stdlib 兜底后端
```

建议同时把 `agents-kit check` 加入 pre-commit/CI，并固定同一版本。

### 1.2 日常命令

```bash
agents-kit packs list                   # 列出内置 profiles 与 pack 目录条目
agents-kit packs info standard          # 查看 profile（packs/闭包）或 pack id（元数据/文件）
agents-kit packs install minimal        # 将精选预设安装到 .agents/（profile 或 pack id）
agents-kit packs install skills/review-change  # 工作流包会自动安装必需专项技能包
agents-kit packs install skills/repo-audit --dry-run --diff  # 预览源安装
agents-kit packs install --adopt rules/common               # 自举已有定制仓库（记录覆盖）
agents-kit packs install --declared                          # 刷新 targets.json 中声明的全部 packs
agents-kit sync                # 按 .agents/ 重新渲染全部启用宿主（MCP + OpenCode/CodeBuddy/Qoder 适配器）
agents-kit sync --dry-run --diff  # 预览生成层变化但不写入
agents-kit check              # 只读门禁（MCP + adapter 漂移 + 轻量治理门禁）
agents-kit check --json        # CI / 本地全量校验；findings 以 JSON 输出
agents-kit workspace init      # 创建仅含根成员的 .agents/workspace.json 清单
agents-kit workspace adopt --write  # 发现嵌套真实 .agents/ 成员并写入清单
agents-kit workspace lock --write  # 记录根 .agents/workspace.lock 成员锁快照
agents-kit workspace upgrade --dry-run  # 规划工作区成员升级与账本刷新
agents-kit workspace promote-memory --from root --to child --files status --write  # 显式记忆 promote
agents-kit workspace list      # 显式多工作区成员/继承/记忆摘要
agents-kit workspace check --json  # 工作区成员门禁 + 根生成层漂移
agents-kit workspace sync      # 按聚合后的工作区源渲染根生成层
agents-kit status --json       # 只读状态（含 MCP 摘要），供人或 Orca 面板读取
agents-kit doctor              # 环境、Python、git、锁文件、node/pixi/provider 诊断（只读不安装）
agents-kit --lang zh-CN status # 中文 CLI 输出（或 AGENTS_KIT_LANG=zh-CN）
```

### 1.2.1 MCP 服务器（schema 2）

内置目录 `packs/mcp/servers.json`（schema 2）：`local-codegraph`（npm 1.6.7，node）、`local-playwright`（npm 0.0.82，node+chromium）、`local-serena`（pixi env serena / task mcp-serena 2.1.0，pixi）、`local-mcap`（项目 provider MediaServo；python3 + provider，如 `scripts/agents/mcp-mcap.py`）。

`.agents/mcp.json` schema 2：

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-codegraph": {"enabled": true},
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true},
    "local-mcap": {"enabled": false},
    "custom-stdio": {"enabled": true, "type": "stdio", "command": "my-mcp", "args": ["--serve"]}
  }
}
```

- 缺省内置项按 catalog `default_enabled`；项目覆盖字段（`command`/`args`/`version`/`env`）覆盖 catalog 默认；父仓 P-mode 覆盖优先于项目配置（如适用）。
- 兼容读取旧 schema 1（`mcpServers`）；`status`/`adopt --check` 报告，`adopt --write` 迁移到 schema 2。
- `.agents/mcp.local.json` 供 launcher 运行期读取（本地 env/密钥覆盖）；`check` 可只读扫描泄漏且绝不回显值；绝不渲染进跟踪文件。

```bash
agents-kit mcp list --json                  # catalog + 当前选择 + 依赖可用性
agents-kit mcp status --json                # 启用/来源/依赖 + 生成层一致性
agents-kit mcp disable local-playwright     # 只修改 <repo>/.agents/mcp.json
agents-kit sync && agents-kit check         # 应用选择到生成层并校验
agents-kit mcp enable local-mcap            # 在补充 provider 或显式 command 前，check 会报错
```

`mcp enable`/`disable` 不直接修改生成文件；未知名称或未初始化仓库退出 2。`local-mcap` 需要项目自有 provider 实现（`scripts/agents/mcp-mcap.py`、MediaServo 路径）或显式 `command` 覆盖；AgentsKit 不复制 MediaServo 代码。launcher 核心 `scripts/agents/mcp-launch.py`（POSIX 经 `.sh`、Windows 经 `.cmd` 调用）解析 catalog/项目/本地配置并 exec/spawn 目标（依赖/provider 缺失时明确报错）；内置 npm/pixi fetch 策略默认允许并提供离线关闭（ADR-0031）。

### 1.3 升级技能 / 规则模板

`agents-kit upgrade --to <version> --dry-run [--json]` 提供只读规划；非 dev `upgrade --to <version>` 严格写入干净计划（冲突/不可用 pack 阻止且零写入），`--write-rejects` 只为冲突写 `.rej` 候选（ADR-0039）。多文件写入使用 `.cache/agents-kit/transaction/` 下的持久化仓库内事务日志；若中断，`agents-kit recover` 只读检查，`agents-kit recover --write` 恢复 active 文件/清理；`check` 报告 `TRANSACTION_JOURNAL_PENDING`/`INVALID`（ADR-0043）。也可直接用 `packs install` 管理技能/规则模板预设（对已有定制使用 `--adopt` 记录显式本地覆盖），再执行 `sync` 与 `check`：

```bash
agents-kit packs install <profile|pack-id...>            # 添加或更新预设文件
agents-kit packs install <profile|pack-id...> --adopt    # 自举已有定制仓库（记录覆盖）
agents-kit packs install --declared [--adopt]            # 按声明刷新 packs（组合 --adopt 时用于自举）
agents-kit sync
agents-kit check
git add -A && git commit -m "chore(agents): update preset packs"
```

- 被本地修改/覆盖的 pack 文件会保留并记录/报告；symlink/目录与跨 pack 冲突 fail-closed 不写任何文件。`upgrade --dry-run` 对 packs 报告 update/create/delete/preserve_override/conflict，对已映射的 `lock.files` 模板目标报告 update/unchanged/conflict（未知路径 fail-closed）；非 dev `upgrade` 仅写入干净计划；被阻止写入零改动（如需 `.rej` 候选须显式 `--write-rejects`）。
- 提交 `.agents/kit.lock` 与生成层变更。

当前 `upgrade` 流程：

```bash
agents-kit upgrade --to 0.1.0 --dry-run   # 只读预览动作/冲突/版本更新
agents-kit upgrade --to 0.1.0 --dry-run --json
agents-kit upgrade --to 0.1.0             # 写入干净计划；冲突/不可用 pack 零改动阻止
agents-kit upgrade --to 0.1.0 --write-rejects  # 仅为冲突写 .rej 候选（不改受管理文件或 lock）
agents-kit recover                             # 只读检查待恢复的持久化事务日志
agents-kit recover --write                     # 恢复 active 日志文件并清理日志
```

### 1.4 老项目迁移

```bash
agents-kit adopt --check        # 只读识别旧 targets 路径/schema 与可迁移项
agents-kit adopt --write        # 迁移到 .agents/targets.json schema 3（保留业务文件）
agents-kit sync
agents-kit check
```

### 1.5 子模块 / worktree

```bash
# 子模块父子仓（如 ms_rtc + 3rdparty/MediaServo）
agents-kit sync --source 3rdparty/MediaServo/.agents \
  --target-root . --targets .agents/targets.json

# 多 worktree 生成层一致性
agents-kit check --worktrees   # 校验所有已注册 Git worktree
```

### 1.6 常见问题

| 问题 | 处理 |
|---|---|
| `check` 报生成层漂移 | 运行 `agents-kit sync` 后重新 `check`；不要手改生成文件 |
| 缺锁定产物 | 公共 Gitee Release feed 尚未发布；使用 checkout/submodule、用 `scripts/build_release.py` 本地构建，或用 `dev install-cache` 安装本地产物 |
| 项目误把 dev 模式带进 CI | CI/pre-commit 设置 `AGENTS_KIT_FORBID_DEV=1` |
| 旧仓库 targets 路径不同 | 先 `adopt --check`，确认迁移计划再 `adopt --write` |
| 需要中文输出/文档 | CLI：`--lang zh-CN` / `AGENTS_KIT_LANG=zh-CN`；文档：`*.zh-CN.md`、`docs/zh-CN/` |
| `mcp enable local-mcap` 后 `check` 失败 | 增加项目 provider（`scripts/agents/mcp-mcap.py` / MediaServo 路径）或在 `.agents/mcp.json` 写显式 `command`；kit 不内置 MediaServo |
| `check` 报 MCP 漂移/禁用残留 | 运行 `agents-kit sync`；生成 `.mcp.json`/opencode `mcp` 必须与 `.agents/mcp.json` 一致 |
| 想操作另一个仓库 | 用 `--repo PATH`（子命令前后均可）；它不同于 `--source/--target-root/--targets` 与 `AGENTS_KIT_DEV` |

---

## 2. 开发者手册

### 2.1 本地开发

```bash
git clone https://gitee.com/chengxuewen/AgentsKit.git
cd AgentsKit
python3 -m agents_kit --version
python3 -m agents_kit status --json
python3 -m unittest discover -s tests
```

无第三方依赖；代码需兼容 Python 3.8+。

### 2.2 覆盖已安装项目测试（不改 lock、不动安装包）

`--repo PATH` 选择目标项目/工作区根目录（默认当前目录；可为绝对或相对路径，必须是已存在目录；可放在子命令前后）。它不是 P-mode 路径覆盖（`--source`/`--target-root`/`--targets` 用于 `sync`/`check` 的单跳子模块布局），也不替代 `AGENTS_KIT_DEV`（选择运行哪个 AgentsKit 实现）。多级子模块/嵌套工作区使用 `<root>/.agents/workspace.json` 与 `agents-kit workspace init/adopt/lock/upgrade/promote-memory/list/validate/check/sync`：`init` 创建仅含根成员的清单，默认只读的 `adopt --write` 发现嵌套真实 `.agents/` 成员（绝不覆盖已有 manifest），默认规划的 `lock --write` 记录根 `.agents/workspace.lock`，显式 `workspace upgrade` 原子升级已初始化成员并刷新账本（非 dev 写入；纯源跳过；不完整成员阻塞；可选 `.rej` 候选），显式 `promote-memory --write` 可把所选记忆文件合并/复制到目标成员（默认只读规划；copy 覆盖需 `--force`；冲突 fail-closed），默认 workspace sync 下子成员保持只读，根拥有聚合生成层，`workspace check` 校验成员 lock/pack 漂移与账本一致性，祖先记忆默认仅以只读摘要展示，除非显式 promote。`-h`/`--help` 以英文和 zh-CN 说明。

```bash
# 直接以源码 CLI 操作任意已接入项目（全局 --repo）
python3 -m agents_kit --repo /path/to/project check --json
python3 -m agents_kit --repo /path/to/project status
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project mcp list --json
python3 -m agents_kit mcp status --json --repo /path/to/project

# 端到端测试项目 shim / hooks
cd /path/to/project
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit check --nested
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit sync --dry-run --diff
```

写入类测试优先在临时副本/worktree 进行：

```bash
git -C /path/to/project worktree add /tmp/proj-test HEAD
python3 -m agents_kit --repo /tmp/proj-test sync
git -C /tmp/proj-test diff
```

### 2.3 远端项目（ms_rtc / ModuKit / MSRCS 等）

```bash
rsync -a --delete --exclude .git --exclude __pycache__ \
  ./ 10.144.0.18-MSRTC-Ubuntu20-esxi:/tmp/AgentsKit-dev/
ssh 10.144.0.18-MSRTC-Ubuntu20-esxi \
  'cd /home/maxsense/Documents/ms_rtc && \
   PYTHONPATH=/tmp/AgentsKit-dev python3 -m agents_kit \
     --repo /home/maxsense/Documents/ms_rtc check --json'
```

### 2.4 发布前 RC 与发布

```bash
# .python-version 固定 3.8.19（pyenv/pyenv-win）；包装脚本遵循 AGENTS_KIT_PYTHON 并要求 >=3.8
./scripts/verify.sh                         # 或 Windows scripts\verify.cmd
./scripts/build-release.sh --version 0.2.0rc1   # 自包含 pyz + SHA256SUMS
python3 -m agents_kit dev install-cache dist/agents-kit-0.2.0rc1.pyz
# 在临时项目副本里测试 dev install-cache -> sync -> check（upgrade dry-run/写入/rejects 可用；dev 模式仅 dry-run）
```

正式发布（部分手工；发布上传自动化仍待后续）：合并 main → 打 tag `vX.Y.Z` → CI 当前运行测试/校验/链接/commit-lint → 本地构建 `.pyz`/`.whl`/`SHA256SUMS` 并手动附加到 Gitee Release → 更新 CHANGELOG。

### 2.5 安全护栏

- `AGENTS_KIT_FORBID_DEV=1` 在 CI 与生产 hook 中必须生效。
- dev 模式禁止写 `kit.lock`；禁止写 canonical tree 与符号链接目标。
- `check`/`status`/`doctor` 永远只读；`sync` 不执行项目脚本、不联网。
- 不把 `.agents/mcp.local.json` 等本地配置或 secret 渲染到跟踪文件。
- 提交信息遵循 [docs/zh-CN/commit-conventions.md](docs/zh-CN/commit-conventions.md)；不得用 `--no-verify` 绕过 `.githooks`。

### 2.6 提交规范、Hooks 与仓库自治理

- 规范：[docs/zh-CN/commit-conventions.md](docs/zh-CN/commit-conventions.md) / [English](docs/commit-conventions.md)，调研来源包括 Conventional Commits 1.0.0、Angular 规范、commitlint、gitlint、Kubernetes 指南与 Pro Git。格式 `<type>(<scope>): <subject>`；type 枚举 `feat/fix/docs/refactor/test/chore/build/ci/perf/revert/style`；英文小写祈使句 subject <= 72 字符、无结尾句号；body 说明 what/why 与实际验证（默认必填，可通过 `.commitlint.json` 配置）；footer 支持 `BREAKING CHANGE:`/`Refs:`/`Closes:` 等；一个逻辑变更一个提交；默认不加 AI/工具署名。
- 命令：
  ```bash
  ./scripts/install-hooks.sh                              # 设置 core.hooksPath=.githooks（每 clone 一次）
  python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG
  python3 -m unittest discover -s tests
  ```
- Hooks：`.githooks/commit-msg` 强制执行 `scripts/commit-lint.py`；`.githooks/pre-commit` 运行 `agents-kit check --staged`、相对 Markdown 链接检查与完整标准库单元测试套件。AI Agent 遵循同一规则，提交前必须运行验证。CI（`.github/workflows/ci.yml`）在 OS/Python 矩阵上以 `AGENTS_KIT_FORBID_DEV=1` 运行相同门禁。
- 自治理：本仓库 dogfooding `.agents/` —— `.agents/targets.json`、`.agents/mcp.json`（codegraph/serena/playwright 启用、mcap 禁用）、项目专属规则位于 `.agents/rules/agentskit/*`、全部内置能力内容单源编写于 `.agents/`（17 个规则包/105 个规则文件、58 个技能 = 8 个工作流入口 + 50 个专项技能、27 个角色、10 个专家团）、本地角色 `.agents/agents/maintainer.md`、`.agents/memorys/*`，以 `AGENTS.md` 为 Hub（markers `agents-skills`/`agents-memory`/`agents-mcp`；生成的技能索引先列工作流入口技能再列全部专项技能，`sync` 将全部角色渲染到 `.opencode/agents/`）。`packs/` 是薄目录/profiles/模板/元数据层；发布构建从 `.agents/` 组装逻辑嵌入 `packs/` 树（ADR-0029/ADR-0030）。MCP 生成文件、OpenCode v2 角色卡与根 marker 区域来自 `sync`；`check` 校验其漂移，`sync --prune` 清理陈旧 kit 生成宿主产物（ADR-0021）。全部能力预设单源位于 `.agents/` 并通过 `.agents/kit.lock` 自举且零已记录覆盖（用 `packs install --declared` 刷新账本，ADR-0024/ADR-0028/ADR-0029）；消费方项目会收到 `PACK_SOURCE_UPDATED` / `PACK_SOURCE_UNAVAILABLE` warning，`status --json.lock.packs_health` 报告 clean/stale/modified/missing/overridden/override_source_updated/source_unavailable 健康度，自举测试强制健康度干净、全部能力可用且 `packs/` 下无重复内容。详见 [AGENTS.zh-CN.md](AGENTS.zh-CN.md)、[ADR-0006](docs/zh-CN/adr/0006-commit-conventions-and-self-governance.md)、[ADR-0019](docs/zh-CN/adr/0019-packs-install-and-multihost-adapters.md)、[ADR-0021](docs/zh-CN/adr/0021-post-review-hardening.md)、[ADR-0024](docs/zh-CN/adr/0024-self-hosting-pack-bootstrap.md)、[ADR-0026](docs/zh-CN/adr/0026-memory-architecture.md)、[ADR-0027](docs/zh-CN/adr/0027-minimal-memory-backend-integration.md)、[ADR-0028](docs/zh-CN/adr/0028-self-hosted-pack-freshness-and-declared-refresh.md)、[ADR-0029](docs/zh-CN/adr/0029-single-source-preset-authoring-under-dot-agents.md) 、[ADR-0030](docs/zh-CN/adr/0030-audit-remediation-asset-and-path-hardening.md)、[ADR-0031](docs/zh-CN/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md)、[ADR-0032](docs/zh-CN/adr/0032-solo-product-delivery-workflow-presets.md) 、[ADR-0033](docs/zh-CN/adr/0033-anti-ai-template-visual-design-workflow.md)、[ADR-0034](docs/zh-CN/adr/0034-mattpocock-skills-engineering-disciplines-port.md)、[ADR-0035](docs/zh-CN/adr/0035-external-ecosystem-scan-workflow.md)、[ADR-0036](docs/zh-CN/adr/0036-ecosystem-scan-adoption-batch-1.md)、[ADR-0037](docs/zh-CN/adr/0037-layered-workflow-entry-skills.md)、[ADR-0038](docs/zh-CN/adr/0038-docs-and-cli-help-ia.md)、[ADR-0039](docs/zh-CN/adr/0039-upgrade-plan-and-3way-contract.md)、[ADR-0040](docs/zh-CN/adr/0040-workspace-init-and-adopt.md)、[ADR-0041](docs/zh-CN/adr/0041-workspace-memory-promotion.md)、[ADR-0042](docs/zh-CN/adr/0042-workspace-upgrade-and-lock-ledger.md) 与 [ADR-0043](docs/zh-CN/adr/0043-durable-transaction-journal.md)。
- 2026-12-21 逐项裁决及后续决策记录在 [ADR-0007](docs/zh-CN/adr/0007-opencode-mcp-format-compatibility.md) 至 [ADR-0043](docs/zh-CN/adr/0043-durable-transaction-journal.md)，并跟踪于 [.agents/memorys/backlog.md](.agents/memorys/backlog.md)；本手册描述当前 v0.1.0 行为并明确标注占位项。
- 记忆后端（ADR-0027）：冷 `.agents/memorys/*.md` 保持规范源。通过 `agents-kit init --memory [basic-memory|reme|sqlite-fts5|markdown|none]`（非 `none` 同时物化记忆模板/技能；`init` 会确保 `.gitignore` 包含 `.cache/agents-kit/`），或在 `.agents/targets.json` 添加 `"memory": "<backend>"`（已有项目若缺模板先运行 `packs install memorys/status ... skills/memory-curation`）后运行 `sync` 启用；切换后端只需修改该字段并重跑 `sync`（无 `memory` 子命令树）。活跃后端默认生成极短 `AGENTS.md` memory router（不含摘要），将带后端名的 MCP 服务器（`local-memory-<backend>`，如 `local-memory-basic-memory`）派生到 `.mcp.json`/`.opencode/opencode.json`，缓存资产置于 git-ignored `.cache/agents-kit/memory/<backend>/`。默认 `basic-memory` 为外部 AGPL-3.0 MCP 工具（安装提示 `uv tool install basic-memory`；`sync` 将冷记忆镜像到其缓存工作区并使用只读 MCP 工具）；`reme` 为外部 Apache-2.0 MCP 服务（`pip install "reme-ai[core]"`）；`sqlite-fts5` 物化离线 stdlib sidecar 并提供 stdio MCP `serve`（`memory_search`/`memory_get`/`memory_status`/`memory_propose`）；`markdown`/`none` 不启用 MCP。外部框架不捆绑/vendor/自动安装；`check` 只读且不依赖缓存。详见 [docs/zh-CN/10-memory-architecture.md](docs/zh-CN/10-memory-architecture.md)。
- 内置预设内容（22 个通用规则 + 16 个语言/领域规则包、58 个技能 = 8 个薄工作流入口技能 + 50 个专项技能、27 个带输出/停止契约的专家角色、10 个带停止/交接元数据的声明式专家团）在本仓库单源位于 `.agents/`；[packs/](packs/README.md) 是薄目录/分发层（`index.json`、profiles、optional 策略、分类文档、记忆模板）。分层工作流模型（ADR-0037，[docs/zh-CN/11-workflow-layering.md](docs/zh-CN/11-workflow-layering.md)）：优先使用 8 个工作流入口技能（`deliver-feature`、`review-change`、`debug-fix`、`refactor-architecture`、`ui-delivery`、`security-release`、`research-decide`、`docs-governance`），按阶段加载必需专项技能；直接调用专项技能仍有效。`agents-kit -h`/`--lang zh-CN -h` 解释该模型。消费方项目通过 `agents-kit packs install <profile|pack-id...>` 安装（工作流包会传递安装必需专项包）或用 `--declared` 刷新已声明 packs（冲突 fail-closed 不写任何文件；`--adopt` 记录显式本地覆盖并安装缺失 pack 文件；`--force` 重置覆盖；symlink/目录与跨 pack 冲突不可强制；dev 模式不写 `kit.lock`；`--dry-run --diff` 显示已记录覆盖与上游变化的差异且不自动合并；遵循 `targets.forbidden_paths`）。调研见 [docs/zh-CN/09-preset-landscape.md](docs/zh-CN/09-preset-landscape.md)，分层工作流见 [docs/zh-CN/11-workflow-layering.md](docs/zh-CN/11-workflow-layering.md)，评测见 [packs/EVALUATION.md](packs/EVALUATION.md)，来源署名见 [packs/NOTICE.md](packs/NOTICE.md)。`upgrade` 规划/写入/显式 rejects 已可用于 packs 与已映射的 `lock.files` 模板目标，并在可捕获失败时使用持久化事务日志/回滚且支持进程死亡后的 `recover --write`（`packs install` 会记录内容匹配的 kit 模板输出；自定义文件保持不受管理）；远程共享 packs 与宿主扩展仍属路线图（ADR-0021/ADR-0039/ADR-0043）。
