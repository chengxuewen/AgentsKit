# AgentsKit 手册（速查）

[English](MANUAL.md) | 简体中文

本手册面向两类读者：

- **使用者**：在业务仓库里接入、同步、校验、升级 AgentsKit。
- **开发者**：迭代 AgentsKit 本身，并覆盖已接入项目做验证。

详细协议见 [PROTOCOL.zh-CN.md](PROTOCOL.zh-CN.md)，完整设计见 [docs/zh-CN/README.md](docs/zh-CN/README.md)。

---

## 1. 使用者手册

### 1.1 第一次接入新项目

推荐固定版本、不手工 clone 源码：

```bash
# 方式 A：一次性执行（发布到 PyPI/Release 后）
uvx --from "git+https://gitee.com/chengxuewen/AgentsKit.git@v0.1.0" agents-kit init \
  --languages rust,cpp --hosts opencode,project

# 方式 B：项目依赖固定版本
pip install "git+https://gitee.com/chengxuewen/AgentsKit.git@v0.1.0"
agents-kit init --languages rust --hosts opencode,project

# 方式 C：离线主机（先拷贝 wheel 到内网）
pip install --no-index --find-links /path/to/wheels agents-kit==0.1.0
agents-kit init --languages rust --hosts opencode,project
```

`init` 生成并提交到项目：

```text
.agents/  (targets.json, kit.lock, rules/, skills/, agents/, memorys/, mcp.json)
AGENTS.md  SKILL.md  CONSTRAINTS.md
.mcp.json  .opencode/opencode.json  .opencode/agents/ ...
scripts/agents/mcp-launch.py  （跨平台 MCP launcher 核心）
scripts/agents/mcp-launch.sh  （POSIX 包装）  scripts/agents/mcp-launch.cmd  （Windows 包装）
```

**跨平台**：CLI 支持 Linux、macOS 与 Windows（Python 3.8+）。Windows 上使用 `py -3 -m agents_kit`（或 `python -m agents_kit`）与 `scripts\agents-kit.cmd`；生成的 MCP launcher 包含共享 Python 核心（`mcp-launch.py`）及 POSIX `.sh` / Windows `.cmd` 包装脚本，Windows shim 模板见 `templates/agents-kit.shim.cmd.tmpl`。

`init` 默认生成显式 4 项的 schema 2 `.agents/mcp.json`（codegraph/serena 启用，playwright/mcap 禁用）并生成可执行 launcher。可在初始化时用 `--mcp` 选择：

```bash
agents-kit init --mcp all                       # 启用全部 4 个内置项
agents-kit init --mcp none                      # 显式 4 项全部禁用
agents-kit init --mcp local-playwright,local-mcap
```

建议同时把 `agents-kit check` 加入 pre-commit/CI，并固定同一版本。

### 1.2 日常命令

```bash
agents-kit packs install minimal        # 将精选预设安装到 .agents/（profile 或 pack id）
agents-kit packs install skills/repo-audit --dry-run --diff  # 预览源安装
agents-kit packs install --adopt rules/common               # 自举已有定制仓库（记录覆盖）
agents-kit sync                # 按 .agents/ 重新渲染全部启用宿主（MCP + OpenCode/CodeBuddy/Qoder 适配器）
agents-kit sync --dry-run --diff  # 预览生成层变化但不写入
agents-kit check              # 只读门禁（MCP + adapter 漂移 + 轻量治理门禁）
agents-kit check --json        # CI / 本地全量校验；findings 以 JSON 输出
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

`mcp enable`/`disable` 不直接修改生成文件；未知名称或未初始化仓库退出 2。`local-mcap` 需要项目自有 provider 实现（`scripts/agents/mcp-mcap.py`、MediaServo 路径）或显式 `command` 覆盖；AgentsKit 不复制 MediaServo 代码，也不自动安装工具。launcher 核心 `scripts/agents/mcp-launch.py`（POSIX 经 `.sh`、Windows 经 `.cmd` 调用）解析 catalog/项目/本地配置并 exec/spawn 目标（依赖/provider 缺失时明确报错）。

### 1.3 升级技能 / 规则模板

`agents-kit upgrade` 当前为占位命令（退出 2，已记入 backlog）。目前请用 `packs install` 管理技能/规则模板预设（对已有定制使用 `--adopt` 记录显式本地覆盖），再执行 `sync` 与 `check`：

```bash
agents-kit packs install <profile|pack-id...>            # 添加或更新预设文件
agents-kit packs install <profile|pack-id...> --adopt    # 自举已有定制仓库（记录覆盖）
agents-kit sync
agents-kit check
git add -A && git commit -m "chore(agents): update preset packs"
```

- 被本地修改/覆盖的 pack 文件会保留并记录/报告；symlink/目录与跨 pack 冲突 fail-closed 不写任何文件。`pack upgrade`/三方合并尚未实现。
- 提交 `.agents/kit.lock` 与生成层变更。

计划的 `upgrade` 流程（尚未实现；当前 `upgrade` 退出 2）：

```bash
agents-kit upgrade --to 1.2.0 --dry-run   # 计划：预览变更与冲突
agents-kit upgrade --to 1.2.0             # 计划：更新 kit 管理文件与 kit.lock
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
agents-kit check --nested      # 可选只读嵌套项目报告
```

### 1.6 常见问题

| 问题 | 处理 |
|---|---|
| `check` 报生成层漂移 | 运行 `agents-kit sync` 后重新 `check`；不要手改生成文件 |
| 缺锁定产物 | 从 Gitee Release 拷入 `~/.cache/agents-kit/<version>/` 或使用离线 wheel / vendor |
| 项目误把 dev 模式带进 CI | CI/pre-commit 设置 `AGENTS_KIT_FORBID_DEV=1` |
| 旧仓库 targets 路径不同 | 先 `adopt --check`，确认迁移计划再 `adopt --write` |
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

`--repo PATH` 选择目标项目/工作区根目录（默认当前目录；可为绝对或相对路径，必须是已存在目录；可放在子命令前后）。它不是 P-mode 路径覆盖（`--source`/`--target-root`/`--targets` 用于 `sync`/`check` 的单跳子模块布局），也不替代 `AGENTS_KIT_DEV`（选择运行哪个 AgentsKit 实现）。多级子模块/嵌套工作区使用 `<root>/.agents/workspace.json` 与 `agents-kit workspace list/validate/check/sync`：子成员只读，根拥有聚合生成层，祖先记忆只以只读摘要展示。`-h`/`--help` 以英文和 zh-CN 说明。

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
   PYTHONPATH=/tmp/AgentsKit-dev/src python3 -m agents_kit \
     --repo /home/maxsense/Documents/ms_rtc check --json'
```

### 2.4 发布前 RC 与发布

```bash
# .python-version 固定 3.8.19（pyenv/pyenv-win）；包装脚本遵循 AGENTS_KIT_PYTHON 并要求 >=3.8
./scripts/verify.sh                         # 或 Windows scripts\verify.cmd
./scripts/build-release.sh --version 0.2.0rc1   # 自包含 pyz + SHA256SUMS
python3 -m agents_kit dev install-cache dist/agents-kit-0.2.0rc1.pyz
# 在临时项目副本里测试 dev install-cache -> sync -> check（upgrade 仍为占位）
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
- Hooks：`.githooks/commit-msg` 强制执行 `scripts/commit-lint.py`；`.githooks/pre-commit` 运行 `agents-kit check`、相对 Markdown 链接检查与完整标准库单元测试套件。AI Agent 遵循同一规则，提交前必须运行验证。CI（`.github/workflows/ci.yml`）在 OS/Python 矩阵上以 `AGENTS_KIT_FORBID_DEV=1` 运行相同门禁。
- 自治理：本仓库 dogfooding `.agents/` —— `.agents/targets.json`、`.agents/mcp.json`（codegraph/serena 启用、playwright/mcap 禁用）、`.agents/rules/common/*`、`.agents/skills/{self-governance,repo-audit,doc-audit,adjudication-walkthrough,memory-curation}`、`.agents/agents/{code-reviewer,maintainer}.md`、`.agents/memorys/*`，以 `AGENTS.md` 为 Hub（markers `agents-skills`/`agents-memory`）。MCP 生成文件、OpenCode v2 角色卡与根 marker 区域来自 `sync`；`check` 校验其漂移，`sync --prune` 清理陈旧 kit 生成宿主产物（ADR-0021）。预设通过 `.agents/kit.lock` 自举（本仓库使用 `agents-kit packs install --adopt`，ADR-0024）；本地定制以显式覆盖记录。详见 [AGENTS.zh-CN.md](AGENTS.zh-CN.md)、[ADR-0006](docs/zh-CN/adr/0006-commit-conventions-and-self-governance.md)、[ADR-0019](docs/zh-CN/adr/0019-packs-install-and-multihost-adapters.md)、[ADR-0021](docs/zh-CN/adr/0021-post-review-hardening.md)、[ADR-0024](docs/zh-CN/adr/0024-self-hosting-pack-bootstrap.md) 与 [ADR-0026](docs/zh-CN/adr/0026-memory-architecture.md)。
- 2026-12-21 逐项裁决的决策记录在 [ADR-0007](docs/zh-CN/adr/0007-opencode-mcp-format-compatibility.md) 至 [ADR-0026](docs/zh-CN/adr/0026-memory-architecture.md)，并跟踪于 [.agents/memorys/backlog.md](.agents/memorys/backlog.md)；本手册描述当前 v0.1.0 行为并明确标注占位项。
- 记忆架构（ADR-0026）：冷 `.agents/memorys/*.md` 为规范源；可选独立 `scripts/agents/memory-cache.py` 在 git-ignored `.cache/agents-kit/memory/` 构建可丢弃 SQLite FTS5 缓存（`index`/`rebuild`/`search`/`context`/`status`/`propose`），核心不 import/不打包它；`propose` 只写 staging JSON，绝不写 `.agents/`；外部引擎为可选 MCP 配方（首选 ReMe；Basic Memory 作为可选外部只读 AGPL 工具，不捆绑/vendor/自动安装）。详见 [docs/zh-CN/10-memory-architecture.md](docs/zh-CN/10-memory-architecture.md)。
- 内置预设位于 [packs/](packs/README.md)：22 个通用规则 + 16 个语言/领域规则包、46 个技能、26 个带输出/停止契约的专家角色、10 个带停止/交接元数据的声明式专家团、记忆模板、`index.json`/profiles 与 optional 命名空间策略；通过 `agents-kit packs install <profile|pack-id...>` 安装（冲突 fail-closed 不写任何文件；`--adopt` 记录显式本地覆盖并安装缺失 pack 文件；`--force` 重置覆盖；symlink/目录与跨 pack 冲突不可强制；dev 模式不写 `kit.lock`）。调研见 [docs/zh-CN/09-preset-landscape.md](docs/zh-CN/09-preset-landscape.md)，评测见 [packs/EVALUATION.md](packs/EVALUATION.md)，来源署名见 [packs/NOTICE.md](packs/NOTICE.md)。pack `upgrade`/三方合并、远程共享 packs 与宿主扩展仍属路线图（ADR-0021）。
