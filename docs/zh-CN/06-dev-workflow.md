# 06 · 开发迭代与覆盖已安装项目

[English](../06-dev-workflow.md) | 简体中文

## 解析优先级（runner 契约）

所有项目入口（shim / `tools/agents-kit` / CLI）按顺序解析：

1. `--kit-bin <path>` / `AGENTS_KIT_BIN`
2. `AGENTS_KIT_DEV=<checkout>`（若 `AGENTS_KIT_FORBID_DEV=1` 则拒绝，退出 2）
3. 项目固化/缓存：`tools/vendor/`、`~/.cache/agents-kit/<version>/`
4. 已安装的 `agents-kit` 包（pixi/venv/uvx/pip）
5. 缺失 → 报错并给出安装/缓存提示（pre-commit 不自动下载）

Dev 模式向 stderr 打印 `[agents-kit DEV] <version> (<path>) dirty=<bool>`；`status --json` 的 `tool.source="dev"`、`tool.dirty`。

## 本地开发循环

```bash
git clone https://gitee.com/chengxuewen/AgentsKit.git
cd AgentsKit
python3 -m agents_kit --version
python3 -m unittest discover -s tests   # 完整串行测试
python3 scripts/run_tests.py            # 相同测试模块，按模块并行（本地更快反馈）

# 源码 CLI 直接操作任意已接入项目（--repo 全局参数）
python3 -m agents_kit --repo /path/to/project check --json
python3 -m agents_kit --repo /path/to/project status
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project mcp list --json
python3 -m agents_kit mcp status --json --repo /path/to/project

# MCP 迭代闭环
python3 -m agents_kit --repo /path/to/project mcp disable local-playwright
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project sync
python3 -m agents_kit --repo /path/to/project check --json
```

`--repo PATH` 支持绝对/相对路径，必须是已存在目录，且可放在子命令前后；不合法退出 2。它选择要操作的项目，不同于 `sync`/`check` 的 `--source/--target-root/--targets`（P-mode 源/目标/配置路径覆盖）与 `AGENTS_KIT_DEV`（选择运行哪个 AgentsKit 实现）。`-h`/`--help`（以及 `mcp --help`、`mcp enable --help`）以英文和 zh-CN 说明。`mcp enable/disable` 只改 `<repo>/.agents/mcp.json`；生成层 `.mcp.json`/opencode `mcp` 仅通过 `sync` 更新。`.agents/mcp.local.json` 保持不跟踪，由 launcher 核心 `scripts/agents/mcp-launch.py`（经平台 `.sh`/`.cmd` 包装）运行期读取，`check` 可只读扫描泄漏（绝不回显）；`sync`/渲染器/`mcp list`/`status`/`doctor` 从不读取它；`local-mcap` 需要项目 provider 或显式 command。支持 Linux/macOS/Windows：Windows 使用 `py -3`/`python` 与 `scripts\agents-kit.cmd`；生成的 launcher 包装与平台相关，切换系统后请重新运行 `sync`。

## 覆盖已安装版本

- **不修改项目 lock、不替换项目安装包**：通过 `--repo` + `python3 -m agents_kit`（在 AgentsKit 仓库根目录运行），或 `AGENTS_KIT_DEV=<checkout>` 让 shim 走源码。
- 端到端测试项目 shim/pre-commit：

```bash
cd /path/to/project
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit check --json
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit check --staged --json   # 暂存区 Git 索引快照
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit sync --dry-run --diff
```

- 写入测试优先在临时副本/worktree：

```bash
git -C /path/to/project worktree add /tmp/proj-test HEAD
python3 -m agents_kit --repo /tmp/proj-test sync
git -C /tmp/proj-test diff
```

## 远端主机测试

```bash
rsync -a --delete --exclude .git --exclude __pycache__ \
  ./ 10.144.0.18-MSRTC-Ubuntu20-esxi:/tmp/AgentsKit-dev/
ssh 10.144.0.18-MSRTC-Ubuntu20-esxi \
  'cd /home/maxsense/Documents/ms_rtc && \
   PYTHONPATH=/tmp/AgentsKit-dev python3 -m agents_kit \
     --repo /home/maxsense/Documents/ms_rtc check --json'
```

或用分支/tag + `uvx --from git+...@<commit>`；后续可提供 `scripts/dev.py remote`。

## 发布前 RC 验证

```bash
python3 scripts/build_release.py --version 0.2.0rc1
cp -a /path/to/project /tmp/project-rc
# upgrade dry-run/写入/--write-rejects 已可用（写入需非 dev）；使用当前 checkout/RC CLI 验证：
# 中断写入恢复：python3 -m agents_kit --repo /tmp/project-rc recover --write
PYTHONPATH=$PWD python3 -m agents_kit --repo /tmp/project-rc sync
PYTHONPATH=$PWD python3 -m agents_kit --repo /tmp/project-rc check --json
# 可选：为 shim 测试安装到本地缓存：
python3 -m agents_kit dev install-cache dist/agents-kit-0.2.0rc1.pyz
```

## 提交检查与自治理

- Python 版本：`.python-version` 为 `pyenv`/`pyenv-win` 固定 `3.8.19`；可使用 `pyenv local 3.8.19` 或 venv/uv 环境。包装脚本/shim 优先使用 `AGENTS_KIT_PYTHON`（若设置），否则回退 `python3`/`python`（Windows `py -3`），并在 Python <3.8 时退出 2。`./scripts/verify.sh`（Windows `scripts\verify.cmd`）通过 `scripts/run_tests.py` 运行 check、文档链接与完整测试（按模块并行；`--jobs 1` 串行）；`scripts/build-release.sh|.cmd` 构建自包含 pyz。
- 每个 clone 安装一次本地 hooks：`./scripts/install-hooks.sh`（设置 `core.hooksPath=.githooks`）。`.githooks/commit-msg` 通过 `python3 scripts/commit-lint.py --message-file "$1"` 校验；`.githooks/pre-commit` 运行 `agents-kit check --staged`（暂存区 Git 索引快照）、相对 Markdown 链接检查与完整 unittest 套件。`.github/workflows/ci.yml` 在 Ubuntu/macOS/Windows × Python 3.8/3.12 上以 `AGENTS_KIT_FORBID_DEV=1` 运行相同检查以及提交范围 lint（`scripts/commit-lint.py --range`）。
- 规则与来源：[docs/zh-CN/commit-conventions.md](commit-conventions.md) / [English](../commit-conventions.md)。格式 `<type>(<scope>): <subject>`；type 枚举 `feat/fix/docs/refactor/test/chore/build/ci/perf/revert/style`；英文小写祈使句 subject <= 72 字符、无结尾句号；body 说明 what/why 与实际验证（按 `.commitlint.json` 默认必填）；footer 支持 `BREAKING CHANGE:`/`Refs:`/`Closes:` 等；一个逻辑变更一个提交；禁止 `--no-verify` 绕过 hooks。
- 本仓库 dogfooding `.agents/`（targets、MCP 配置、rules、skills、roles、memorys），以 `AGENTS.md` 为 Hub；MCP 生成文件、OpenCode v2 角色卡、根 AGENTS marker 区域（`agents-skills`/`agents-memory`/`agents-mcp`）与陈旧产物检测来自 `sync`/`check`（清理已删除源使用 `sync --prune`）。`packs install` 可把内置预设物化到项目 `.agents/`；本仓库在 `.agents/` 下单源编写并全量自举 pack 能力，跟踪 `.agents/kit.lock` 且零已记录覆盖：项目专属规则位于 `.agents/rules/agentskit/*`，内置内容为 `.agents/` 下的 17 个规则包/58 个技能（8 个工作流入口 + 50 个专项技能）/27 个角色/10 个专家团（记忆模板仍作为种子保留在 `packs/memorys/`），`packs/` 是无重复内容的薄目录/profiles/模板/元数据层。发布构建从 `.agents/` 组装逻辑嵌入 `packs/` 树；使用 `packs install --declared` 刷新账本/元数据；`status --json.lock.packs_health` 报告 clean/stale/modified/missing/overridden/override_source_updated/source_unavailable 健康度，自举测试强制健康度干净、全部能力可用且 `packs/` 下无重复内容（ADR-0024/ADR-0028/ADR-0029/ADR-0030）。显式多级工作区使用 `.agents/workspace.json` 与 `workspace init/adopt/lock/upgrade/promote-memory/list/validate/check/sync`（ADR-0020/ADR-0040/ADR-0041/ADR-0042）。带 guard 写入使用 `.cache/agents-kit/transaction/` 下的持久化事务日志；中断写入可用 `agents-kit recover [--write]` 检查/恢复（ADR-0043）。详见 [AGENTS.zh-CN.md](../../AGENTS.zh-CN.md)、[ADR-0006](adr/0006-commit-conventions-and-self-governance.md)、[ADR-0019](adr/0019-packs-install-and-multihost-adapters.md) 与 [ADR-0020](adr/0020-multi-workspace-manifest.md)。

## 外部生态扫描（定期自我完善）

使用确定性辅助脚本分析外部技能/Agent 仓库，再用 `ecosystem-scan` skill 分诊并实施经批准的改进：

```bash
./scripts/ecosystem-scan.sh                      # 一键扫描 watchlist（.agents/ecosystem-sources.json）
python3 scripts/ecosystem_scan.py --strict       # 定期告警模式：来源失败/高风险/license 待复核时退出 1
python3 scripts/ecosystem_scan.py --offline      # 仅缓存/本地离线扫描
python3 scripts/ecosystem_scan.py --source ../some-skills --offline
python3 scripts/ecosystem_scan.py --generated-at 2026-01-01T00:00:00Z  # 可复现时间戳与 LF 报告
```

报告默认写入 `<cache-dir>/latest.json` 与 `.md`（默认 `.cache/agents-kit/ecosystem-scan`，被 git 忽略）。脚本仅将 git URL clone/fetch 到 `.cache/agents-kit/ecosystem-scan/repos/`，绝不执行抓取代码，并盘点 revision/license/插件信号/技能、角色、专家团、规则、命令、脚本、文档、风险模式及相对本仓库目录与 router 别名的技能重叠。它是仓库工具而非 `agents_kit` CLI 子命令，不引入 daemon 或核心网络访问。由外部（cron/CI/宿主自动化）定期调度，并在 agent 会话中使用 `ecosystem-scan` 将报告转化为经过审核的 `.agents/`/profiles/targets/lock/docs/ADR/tests 改动；改动后仅用 `repo-audit`/`doc-audit` 做内部审计，深度或 owner 级决策使用 `research`/`adjudication-walkthrough`。见 ADR-0035。
## 护栏

1. Dev 永不写 `.agents/kit.lock`；非 dev `packs install` 写 `packs` 账本与匹配模板的 `lock.files` 基线，`upgrade` 可规划/写入 pack/版本变更与已映射 `lock.files` 模板目标（dev 模式仅 dry-run；写入需正式非 dev 产物）。
2. 生成文件不写具体版本号。
3. CI/生产 pre-commit 设 `AGENTS_KIT_FORBID_DEV=1`；dev/bin 覆盖直接退出 2。
4. `sync` 支持 `--dry-run --diff`；dirty worktree 的 `--force` 门禁为计划能力（尚未实现）。
5. guard 规则（canonical tree、symlink、forbidden_paths）在 dev 下同样生效。
6. 真实项目优先只读 `check/status`；写入先在 worktree/副本验证。
7. dev CLI schema 高于项目 lock 声明时提示迁移，不静默生成不兼容结构。

## 发布流程

- 分支开发 → 本地 fixture + 真实项目只读/副本验证 → 合并 main。
- 发布前门禁：`./scripts/verify.sh`（或 `verify.cmd`）、自仓 `agents-kit --repo . check --json`、文档链接/镜像/风格门禁、`upgrade --dry-run --json` clean。
- 发布说明由 `python3 scripts/release_notes.py --version X.Y.Z` 从 `CHANGELOG.md` 对应版本段落提取；发布 workflow 复用同一脚本，缺失段落即失败。
- 打 tag `vX.Y.Z`（必须匹配 `agents_kit.__version__`）→ CI 矩阵（Python 3.8/3.12）+ 打包产物 smoke job → `.github/workflows/release.yml` 构建 `.pyz` + wheel + 完整 `SHA256SUMS`，在 GitHub mirror 上运行时发布 GitHub Release；主仓 Gitee Release 需手动上传同一 `dist/` 产物或通过等价 Gitee 流水线发布。
- CI 托管说明：仓库镜像到 GitHub（或推送到 GitHub remote）时 `.github/workflows/*.yml` 才会运行；仅 Gitee remote 不会执行 GitHub Actions，需维护 mirror 或配置运行相同 `./scripts/verify.sh` 命令的 Gitee Go 流水线。
- 产物不可覆盖；修复发新 patch 版本。
- 更新 `CHANGELOG.md`、release notes 与协议（若变更契约）；未经所有者明确批准不要打 tag、push 或发布。
