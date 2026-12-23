# 05 · 分发模型：开发者 vs 使用者

[English](../05-distribution.md) | 简体中文

## 核心原则

1. **只有开发仓库一个真源**：`gitee.com/chengxuewen/AgentsKit` 负责引擎、模板包、测试与发布。
2. **使用者按不可变版本消费**：项目提交 `.agents/kit.lock` 固定模板版本/哈希；工具版本在依赖/CI 或缓存中固定；升级显式执行。
3. **开发态可覆盖、发布态可复现**：`AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin` 覆盖已安装版本；CI/生产用 `AGENTS_KIT_FORBID_DEV=1` 禁止覆盖。

## 两类产物

| 产物 | 面向 | 形态 |
|---|---|---|
| `AgentsKit` 源码仓库 | 开发者 | Gitee 主仓，Python 源码 + `.agents/` 单源预设内容 + 薄 `packs/` 元数据/模板 + 测试 |
| 发布产物 | 使用者/CI | `agents-kit-<ver>.pyz`、`agents_kit-<ver>-py3-none-any.whl`、`SHA256SUMS`（Gitee Release） |
| 项目内锁与入口 | 使用者仓库 | `.agents/kit.lock` + 可选 `tools/agents-kit` shim；提交到项目 |

## 使用者怎么用（不手工 clone 源码）

| 方式 | 适用 | 命令示例 |
|---|---|---|
| 一次性执行 | 首次 `init` 或临时运行 | `uvx --from "git+https://gitee.com/chengxuewen/AgentsKit.git@v0.1.0" agents-kit init ...` |
| 项目依赖固定版本 | 长期项目（pixi/venv/requirements） | `pip install agents-kit==0.1.0`（内部源或 wheel URL） |
| 离线 wheel | 内网/无 Gitee 主机 | `pip install --no-index --find-links /wheels agents-kit==0.1.0` |
| Release 缓存 + shim | 多主机/需要锁版本执行 | 把 `.pyz` 放 `~/.cache/agents-kit/<ver>/`；`tools/agents-kit check` |
| vendor / submodule | 强离线、审计要求高 | 产物/wheel 或 pin tag 固化进仓库（fallback，不默认） |

> **可用性说明：** 上表的 `uvx`/`pip`/包索引方式在 v0.1.0 打 tag 并发布前属于计划能力；当前可用路径是下文记录的源码 checkout/submodule 或本地构建。

初始化后项目提交 `.agents/`、根文档、生成配置、hook/CI 接入；日常只调用 `agents-kit sync/check`。

## 与主流项目对比

| 项目 | 分发方式 | 与 AgentsKit 类比 |
|---|---|---|
| **rulesync** | `npx rulesync init` / 全局或 devDependency 安装 npm 包；项目内 `.rulesync/` + 生成配置 | 最接近；项目级配置生成 CLI |
| **ruler** | `npx @intellectronica/ruler init/apply` 或全局安装；项目内 `.ruler/` | 同上，rules/MCP/skills |
| **pre-commit** | `pipx`/`uvx` 安装工具；项目 `.pre-commit-config.yaml` 锁 `rev` | 工具不入库，项目锁版本，CI 复用 |
| **spec-kit** | `uvx --from git+... specify init` 向项目写入 `.specify/` 与 skills | 脚手架型 CLI |
| **Superpowers** | Claude/Cursor 插件市场安装；OpenCode/Codex 用安装脚本 clone 到 `~/.config/opencode/superpowers` 并软链插件/skills；可在 `opencode.json` 的 `plugin` 锁版本 | **个人/Agent 能力包**，装到用户环境、全局生效、插件管理器更新；不承担项目级规则/MCP 治理 |

结论：
- **不要要求使用者 `git clone AgentsKit` 作为项目接入方式**；源码 clone 是开发者路径。
- 可以参考 Superpowers 做可选的**个人全局技能安装**（`agents-kit user install`），但项目级 `.agents/` 必须随仓库提交，保证 CI/多主机/协作可复现。
- 参考 rulesync/ruler 的分发惯例：版本化 CLI + `init` 写项目内配置 + 生成命令 + check。

## 产物与升级

- 发布物不可变、按版本保存；项目回滚只需把 `kit.lock` 与依赖改回旧版本。
- `upgrade` 实现只读哈希三方规划（`--dry-run`）、干净计划的严格 fail-closed 写入（冲突/不可用 pack 零改动阻止）与显式 `--write-rejects` `.rej` 候选。写入只更新未修改的受管理文件、保留覆盖、更新 pack/模板基线与版本元数据，绝不静默覆盖，并使用仓库内持久化事务日志在可捕获的 IO/guard/中断失败时回滚已改文件/删除，并支持进程死亡后的 `recover --write` 恢复；已有 `lock.files` 条目映射到当前运行 kit 的已知模板目标；非 dev `packs install` 会为内容匹配的已知模板输出记录/刷新 `lock.files` 基线（自定义文件保持不受管理）。
- 生成文件头不写版本号，避免 patch 升级噪音；版本只在 `kit.lock`/`status`。
- **发布说明与签名评估：** `.github/workflows/release.yml` 校验 tag/版本、运行完整验证门禁、构建 `.pyz`/wheel 与 `SHA256SUMS`，通过 `scripts/release_notes.py` 从 `CHANGELOG.md` 提取发布说明并随产物发布。`SHA256SUMS` 是完整性校验（检测损坏），不等同发布者真实性认证；分离签名/attestation（如 minisign/GPG/Sigstore 或 SLSA provenance）作为 ADR-0044 下的 owner 决策评估——若采纳，只属于发布自动化/产物，绝不应成为运行时必需第三方依赖。远程/共享 packs、独立 pack 版本与 pack 来源签名仍是延后的 owner 决策，而非隐式范围。
- 个人全局技能与项目级配置分层：`~/.agents/skills`（或 agent home skills）是个人层，项目 `.agents/skills` 是项目层，互不替代。
- MCP pin 随 kit 分发（`packs/mcp/servers.json` schema 2：`local-codegraph`、`local-playwright`、`local-serena`、`local-mcap`）；`init` 生成 `.agents/mcp.json`、跨平台 launcher（`scripts/agents/mcp-launch.py` 核心及 POSIX `.sh`/Windows `.cmd` 包装）与 `.agents/mcp.local.json.example`；shim 模板提供 POSIX（`agents-kit.shim.tmpl`）与 Windows（`agents-kit.shim.cmd.tmpl`）版本。launcher 在 init 时嵌入 catalog 默认值（生成文件不含 kit 版本号），运行期读取 `.agents/mcp.local.json`（`check` 可只读扫描泄漏且不回显值），并默认允许固定版本 npm/pixi 拉取/安装、通过 `allow_fetch: false` / `AGENTS_KIT_MCP_OFFLINE=1` 显式关闭（ADR-0031）；`check`/`status`/`doctor`/`init`/`sync` 不下载。`local-mcap` 归项目所有：kit 不复制 MediaServo provider 代码，仓库需提供 `scripts/agents/mcp-mcap.py` / MediaServo 路径或显式 command。
- `--repo PATH`（全局，子命令前后均可）用于指向项目根目录，不改变已安装包/lock；它不同于 P-mode 的 `--source/--target-root/--targets` 与 `AGENTS_KIT_DEV`（选择 kit 实现）。中英文 `-h` 均有说明。
- **可选记忆 sidecar（ADR-0026/ADR-0027）**：`scripts/agents/memory-cache.py` 是独立仓库工具（Python 3.8+ stdlib `sqlite3`）；`agents_kit` 从不 import/执行它，其模板仅作为可选资产嵌入，由 `sync` 在 `targets.json.memory` 选择 `sqlite-fts5` 时物化到 git-ignored `.cache/agents-kit/memory/sqlite-fts5/`。缓存保持可丢弃（`--cache-dir`/`AGENTS_KIT_MEMORY_CACHE` 覆盖）；冷 `.agents/memorys/*.md` 为规范源。默认后端 `basic-memory`（AGPL-3.0）与备选 `reme`（Apache-2.0）均为用户自行安装的外部 MCP 工具，不捆绑/vendor/自动安装。
- **预设安装与宿主适配（ADR-0019/ADR-0021/ADR-0028/ADR-0029）**：内置规则/技能/角色/专家团内容在 `.agents/` 单源编写（`packs/` 不再重复内容）；发布构建组装完整逻辑嵌入 `packs/` 树；`agents-kit packs install <profile|pack-id...>`（或 `--declared` 选择 `targets.json.packs` 全部 id）将逻辑 pack 资产复制到 `.agents/`，维护 `kit.lock` 冲突安全 `packs` 账本并更新 `targets.json`（目标路径校验、账本漂移与源新鲜度 warning、`status` pack 健康度摘要、`--dry-run --diff` 覆盖上游差异、fail-closed 冲突、陈旧同 pack 清理）；`sync`/`check` 渲染并校验 OpenCode v2 agents、CodeBuddy `.md` rules（`paths:` frontmatter）/skills/agents、Qoder rules/skills/agents 与根 AGENTS marker 区域；陈旧生成产物需 `sync --prune`。
- **本地打包已实现（ADR-0012/ADR-0029/ADR-0030）**：`scripts/build_release.py` / `scripts/build-release.sh|.cmd` 生成内嵌组装后的完整逻辑 `packs/` 树与 `templates/`（`agents_kit/_assets`）的自包含 `.pyz`；`setup.py` 把同样组装资产嵌入 wheel；`MANIFEST.in` 包含 `.agents/{rules,skills,agents,teams}`/`packs/`/`templates/` 以保证 sdist→wheel 一致；资产组装对损坏索引/缺失源/symlink 资产 fail-closed 并保留可执行 mode；`agents_kit/resources.py` 按 `AGENTS_KIT_ASSETS` → 包内资源 → checkout 解析（编写 checkout 仅按索引将逻辑 pack 内容映射到 `.agents/`）。`agents-kit dev install-cache <artifact>` 校验文件名并要求同级 `SHA256SUMS` 条目（本地开发可用 `--allow-unverified`），随后原子填充 `~/.cache/agents-kit/<version>/`。发布产物准备已由 GitHub mirror 的 `.github/workflows/release.yml` 自动化（主仓 Gitee Release 上传保持手动/等价流水线）；公共 feed 发布需所有者授权，kit 未创建/未匹配模板的 `lock.files` 跟踪仍为后续工作（upgrade 规划/写入/显式 rejects 含已映射模板目标、持久化事务日志/崩溃恢复与 `packs install` 匹配模板记录已实现）。

## 环境要求与安装/获取指南

- **运行时**：仅需 Python 3.8+；无第三方运行时依赖。
- **Python 版本锚定（开发）**：`.python-version` 固定 `3.8.19`（pyenv/pyenv-win）；用 `pyenv local 3.8.19`（或 venv/uv）选择。包装脚本/shim 优先读取 `AGENTS_KIT_PYTHON`，若解释器低于 3.8 会明确报错并退出 2。另提供 `scripts/verify.sh`/`.cmd`、`scripts/build-release.sh`/`.cmd`、`scripts/install-hooks.cmd`。
- **支持平台**：Linux、macOS 与 Windows。CLI 核心为纯 Python；POSIX 使用 `.sh` 包装脚本，Windows 使用 `.cmd` 包装脚本（两者都调用共享的跨平台 Python launcher/核心）。Windows 上请用 `py -3` 或 `python` 替代示例中的 `python3`，用 `scripts\agents-kit.cmd` 替代 `scripts/agents-kit`。
- **可选 MCP 依赖**（仅在启用并启动对应服务器时需要）：npm 类服务器需要 `node`/`npx`；Serena 需要 `pixi`；`local-playwright` 需要 Chromium/Playwright 浏览器；`local-mcap` 需要 Python 3 与项目自有 provider。固定版本的内置 npm/pixi 服务器启动时默认允许拉取/安装；设置 `allow_fetch: false`（`.agents/mcp.json` 或 `.agents/mcp.local.json` 全局/每服务器）或 `AGENTS_KIT_MCP_OFFLINE=1` 可启用严格离线预检/`npx --offline`/`pixi --as-is`。`doctor`/`mcp list` 只读探测并报告 fetch 模式，自身绝不安装/下载。
- **目标仓库**：`--repo` 路径必须已经存在且是目录。

### 直接从仓库运行（当前可用）

`git clone` 只是把源码文件下载下来，并不会自动注册全局命令。当前要运行 AgentsKit，需要理清三件事：

1. **Python 如何找到代码**：`python3 -m agents_kit` 只有在当前目录是 checkout 根目录，或 checkout 根目录在 `PYTHONPATH` 中时才可用。checkout 必须保持完整：v0.1.0 会相对 checkout 根目录读取 `packs/`（薄目录/MCP catalog/模板）、`templates/`（launcher/shim 模板）以及 `.agents/{rules,skills,agents,teams}`（通过 `packs/index.json` 解析的内置 pack 单源内容），因此**不要只复制 `agents_kit/` 目录**。
2. **自定位包装脚本**：`scripts/agents-kit`（POSIX）与 `scripts\agents-kit.cmd`（Windows）会根据自身位置推算出 checkout 根目录，把它加入 `PYTHONPATH`，再执行 `python -m agents_kit "$@"`。它们可在任意工作目录按绝对路径调用，无需安装。`scripts/dev.py` 通过 `sys.executable` 做同样的事。
3. **要操作哪个项目**：`--repo PATH` 选择的是**目标项目**（默认当前目录），它不是用来定位 AgentsKit 实现的。“AgentsKit 装在哪里”和“修改哪个业务项目”是两件独立的事。

clone 后的自检：

```bash
git clone https://gitee.com/chengxuewen/AgentsKit.git ~/tools/AgentsKit
cd ~/tools/AgentsKit
python3 -m agents_kit --version
python3 -m agents_kit --help
python3 -m agents_kit --lang zh-CN --help
python3 -m unittest discover -s tests
```

等价入口：

```bash
# POSIX 自定位包装脚本（任意 cwd 可用，原样转发所有参数）
~/tools/AgentsKit/scripts/agents-kit --version

# Windows cmd/PowerShell
C:\tools\AgentsKit\scripts\agents-kit.cmd --version

# 开发辅助：把本 checkout 加入 PYTHONPATH 并运行 python -m agents_kit
python3 ~/tools/AgentsKit/scripts/dev.py --repo /path/to/project mcp status --json
# Windows：
py -3 C:\tools\AgentsKit\scripts\dev.py --repo C:\path\to\project mcp status --json
```

在其他目录/项目中使用时，要么按路径调用包装脚本，要么设置 `PYTHONPATH`：

```bash
# 在任意目录用包装脚本
~/tools/AgentsKit/scripts/agents-kit --repo /path/to/project check --json

# 或在目标项目内：把 PYTHONPATH 指向 checkout，并使用 cwd/--repo
cd /path/to/project
PYTHONPATH=~/tools/AgentsKit python3 -m agents_kit --repo . check --json
```

Windows 示例使用 `py -3`（已安装 Python Launcher 时）；若 PATH 中只有 `python`，替换为 `python` 即可（两者均为 Python 3.8+）。所有 CLI 子命令、参数、退出码与 JSON 输出在 Windows 上完全一致。

可选：从 checkout 做本地可编辑安装，暴露 `agents-kit` 命令（运行时仍读取该 checkout 的 `packs/`、`templates/` 与 `.agents/` 单源 pack 内容）：

```bash
python3 -m pip install -e ~/tools/AgentsKit
agents-kit --repo /path/to/project check --json
```

### AgentsKit 应该 clone 到哪里（推荐）

| 放置方式 | 适用场景 | 调用示例 | 优点 / 注意事项 |
|---|---|---|---|
| **共享的外部 checkout（默认推荐）** | 一个开发者在本地多个仓库共用 AgentsKit；或开发 AgentsKit 本身 | `~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project check --json` | 只需一个 clone，不污染业务仓库 git，`git pull` 升级方便；每台机器/CI 仍需自行 clone/检出；路径是机器本地的 |
| **目标仓库内的 Git submodule** | 团队项目 / CI 需要按项目固定 AgentsKit 版本 | `python3 tools/AgentsKit/scripts/dev.py --repo . check --json`（或 `tools/AgentsKit/scripts/agents-kit --repo . ...`） | 在项目历史中精确固定 AgentsKit commit，所有 clone/CI 一致；需要 `git submodule update --init --recursive` 并显式更新 submodule |
| **Vendored 快照拷贝** | 无法使用 submodule 的离线/审计环境 | 把**整个仓库**复制到 `tools/AgentsKit`（不带 `.git`），通过 `scripts/dev.py`/包装脚本调用 | 离线简单，但升级靠手工、容易漂移；能用 git 时优先 submodule |
| **Editable 安装** | 单机开发者便利 | `python3 -m pip install -e ~/tools/AgentsKit` 后使用 `agents-kit ...` | 提供稳定命令，但仍依赖 checkout 保留在原路径；不能替代正式发布打包 |
| **本地 wheel / pyz 产物** | 离线/CI 分发 | `scripts/build_release.py` 或 `python3 -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .`；放入缓存/安装 | 自包含：已把组装后的完整逻辑 `packs/` 树 + `templates/` 嵌入包内 `_assets`；公共包索引/uvx/Gitee release 上传仍为后续工作 |

应避免的放置方式：

- **不要把普通（非 submodule 的）AgentsKit clone 嵌套在目标仓库根目录**，例如 `my-project/AgentsKit`：会产生嵌套 `.git`，容易被误提交或被忽略。请放在兄弟目录，或使用规范的 submodule。
- **不要把 AgentsKit clone 到目标仓库的 `.agents/` 里**：`.agents/` 是目标项目自己的规范治理树，不是工具安装目录。放在 `tools/AgentsKit` 或 `3rdparty/AgentsKit` 的 submodule 没问题，目标 `.agents/` 仍在目标根目录。
- **不要只把 `agents_kit/` 复制到别处**：MCP catalog（`packs/mcp/servers.json`）、模板（`templates/`）与 `.agents/` 单源 pack 内容都必须与它保持相对位置。

### 从新 clone 到操作目标项目的完整步骤

**方式 A —— 共享外部 checkout（日常推荐）：**

```bash
# 1. 在业务仓库之外的工具目录 clone 一次
mkdir -p ~/tools
git clone https://gitee.com/chengxuewen/AgentsKit.git ~/tools/AgentsKit

# 2. 自检 checkout
cd ~/tools/AgentsKit
python3 -m agents_kit --version
python3 -m unittest discover -s tests

# 3. 准备目标项目目录（--repo 要求目录已存在）
mkdir -p ~/work/my-project

# 4. 在任意目录通过自定位包装脚本执行；不会全局安装任何东西
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project init --mcp
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project sync
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project check --json
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project mcp list --json

# 5. 后续日常使用 / 修改配置
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project mcp disable local-playwright
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project sync --dry-run --diff
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project sync
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project check --json
```

Windows 等价命令（cmd/PowerShell）：

```bat
git clone https://gitee.com/chengxuewen/AgentsKit.git C:\tools\AgentsKit
cd /d C:\tools\AgentsKit
py -3 -m agents_kit --version
mkdir C:\work\my-project
C:\tools\AgentsKit\scripts\agents-kit.cmd --repo C:\work\my-project init --mcp
C:\tools\AgentsKit\scripts\agents-kit.cmd --repo C:\work\my-project sync
C:\tools\AgentsKit\scripts\agents-kit.cmd --repo C:\work\my-project check --json
```

或者在目标项目内用 `PYTHONPATH` + `python3 -m agents_kit`：

```bash
cd ~/work/my-project
PYTHONPATH=~/tools/AgentsKit python3 -m agents_kit --repo . init --mcp
PYTHONPATH=~/tools/AgentsKit python3 -m agents_kit --repo . sync
PYTHONPATH=~/tools/AgentsKit python3 -m agents_kit --repo . check --json
```

**方式 B —— 目标仓库内的 Git submodule（团队/CI 可复现性推荐）：**

```bash
cd ~/work/my-project

# 把 AgentsKit 作为 submodule 放在 tools/（或 3rdparty/），不要放在 .agents/ 下
git submodule add https://gitee.com/chengxuewen/AgentsKit.git tools/AgentsKit
git submodule update --init --recursive

# scripts/dev.py 会定位自身所在的 checkout 根目录并加入 PYTHONPATH
python3 tools/AgentsKit/scripts/dev.py --repo . init --mcp
python3 tools/AgentsKit/scripts/dev.py --repo . sync
python3 tools/AgentsKit/scripts/dev.py --repo . check --json

# 日常使用（POSIX / Windows）
tools/AgentsKit/scripts/agents-kit --repo . check --json
tools\AgentsKit\scripts\agents-kit.cmd --repo . check --json
```

团队成员与 CI 使用 submodule 时需要初始化检出，并显式更新固定版本：

```bash
git clone <target-project-url>
cd <target-project>
git submodule update --init --recursive
python3 tools/AgentsKit/scripts/dev.py --repo . check --json

# 后续更新 AgentsKit 固定 commit：
git -C tools/AgentsKit pull
git add tools/AgentsKit
git commit -m "chore(agents): bump AgentsKit"
```

**放到目标项目 `tools/AgentsKit` 与环境变量配置：**

把 AgentsKit 放在目标仓库下的 `tools/AgentsKit` 是可行的。如果需要随项目提交并固定版本，优先使用上面的 **Git submodule**；离线快照可以复制完整仓库（不带 `.git`），但不要在目标仓库里留下一个未管理的嵌套 `.git` clone。

```bash
# 直接在目标仓库里调用包装脚本，不需要环境变量
tools/AgentsKit/scripts/agents-kit --repo . check --json
python3 tools/AgentsKit/scripts/dev.py --repo . sync

# 或者把 PYTHONPATH 指向仓内 checkout，再用 python -m agents_kit
PYTHONPATH="$PWD/tools/AgentsKit" python3 -m agents_kit --repo . check --json

# 自定义 shell/CI 变量（可选，方便书写）
export AGENTSKIT_DIR="$PWD/tools/AgentsKit"
"$AGENTSKIT_DIR/scripts/agents-kit" --repo . check --json
```

`AGENTS_KIT_DEV` 是项目 shim（`tools/agents-kit`）会读取的 AgentsKit 专用变量：

```bash
cp tools/AgentsKit/templates/agents-kit.shim.tmpl tools/agents-kit
chmod +x tools/agents-kit
export AGENTS_KIT_DEV="$PWD/tools/AgentsKit"   # shim 通过 PYTHONPATH 运行该 checkout
tools/agents-kit check --json                  # shim 会自动附加 --repo <项目根目录>
```

Windows PowerShell：

```powershell
$env:AGENTS_KIT_DEV = "$PWD\tools\AgentsKit"
.\tools\agents-kit.cmd check --json
```

注意：`AGENTS_KIT_DEV` 只决定 shim/CLI dev 身份使用哪个实现；它**不能替代**直接运行 `python3 -m agents_kit` 时的 `PYTHONPATH`，也不决定目标项目（目标项目由 `--repo` 或 cwd 决定）。如果 CI 设置了 `AGENTS_KIT_FORBID_DEV=1`，不要依赖 `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin`，而应直接调用 `tools/AgentsKit/scripts/dev.py --repo . ...` 或包装脚本。

无论采用哪种 clone 方式，执行 `init` + `sync` 后写入**目标项目**的内容相同：

```text
<target>/.agents/targets.json          # schema 3 项目声明
<target>/.agents/mcp.json              # schema 2 MCP 选择
<target>/.agents/mcp.local.json.example
<target>/scripts/agents/mcp-launch.py  # 跨平台 launcher 核心
<target>/scripts/agents/mcp-launch.sh  # POSIX 包装
<target>/scripts/agents/mcp-launch.cmd # Windows 包装
<target>/.mcp.json                    # sync 生成的 MCP 配置
<target>/.opencode/opencode.json      # sync 生成的 mcp 块
```

如果以后为目标项目添加 shim（当前 `init` 不会自动创建），把 `templates/agents-kit.shim.tmpl` 复制为 `<target>/tools/agents-kit`（Windows：把 `agents-kit.shim.cmd.tmpl` 复制为 `tools\agents-kit.cmd`），并指向 checkout：`AGENTS_KIT_DEV=~/tools/AgentsKit tools/agents-kit check --json`，或使用 submodule 时 `AGENTS_KIT_DEV="$PWD/tools/AgentsKit" tools/agents-kit check --json`。直接使用包装脚本（`scripts/agents-kit`、`scripts/dev.py`）**不需要** `AGENTS_KIT_DEV`；`AGENTS_KIT_FORBID_DEV=1` 仅用于拒绝 shim/环境变量方式的 dev 覆盖。

### wheel / pyz / 离线安装 / pip / uvx

**自包含本地产物构建（已实现）：**

```bash
# 生成 dist/agents-kit-0.1.0.pyz（内嵌 agents_kit/_assets/{packs,templates}）与 SHA256SUMS
python3 scripts/build_release.py --version 0.1.0 --out dist
# 跨平台包装（遵循 AGENTS_KIT_PYTHON）
./scripts/build-release.sh --version 0.1.0 --out dist
scripts\build-release.cmd --version 0.1.0 --out dist

# 把本地产物安装到缓存（~/.cache/agents-kit/<version>/，或 AGENTS_KIT_CACHE）
python3 -m agents_kit dev install-cache dist/agents-kit-0.1.0.pyz

# 构建自包含 wheel（setup.py 把 packs/ + templates/ 嵌入包数据）
python3 -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
```

行为：
- `.pyz` 与 wheel 把组装后的完整逻辑 `packs/` 树 + `templates/` 嵌入 `agents_kit/_assets/...`；`agents_kit/resources.py` 按 `AGENTS_KIT_ASSETS` 覆盖 → 包资源 → checkout 回退解析（checkout 将逻辑 `packs/{rules,skills,agents,teams}/...` 映射到 `.agents/`），因此脱离 checkout 后 **init/sync/check/mcp 均可工作**。
- `AGENTS_KIT_MCP_CATALOG` 仍是单文件 catalog 路径覆盖；`AGENTS_KIT_ASSETS` 覆盖整个资产根目录。
- `dev install-cache` 校验文件名/版本并要求同级 `SHA256SUMS` 条目（本地开发可用 `--allow-unverified`），原子写入且幂等。
- 尚无公共索引发布/Gitee 上传；upgrade dry-run/写入/显式 rejects 已可在本地使用；准备好后把本地 `.pyz`/wheel + `SHA256SUMS` 放到内部 feed/缓存即可。

### 项目内 shim、`kit.lock` 与缓存

分发协议见 [PROTOCOL.zh-CN.md](../../PROTOCOL.zh-CN.md)。当前状态：

- shim 模板位于 `templates/agents-kit.shim.tmpl`（POSIX）与 `templates/agents-kit.shim.cmd.tmpl`（Windows），解析顺序为：
  1. `AGENTS_KIT_DEV`（以 checkout 为 `PYTHONPATH` 运行 `-m agents_kit`）
  2. `AGENTS_KIT_BIN`（执行显式可执行文件/产物；`.py`/`.pyz` 通过 Python 运行）
  3. `AGENTS_KIT_CACHE`（默认 `~/.cache/agents-kit`；Windows 为 `%USERPROFILE%\.cache\agents-kit`）下由 `.agents/kit.lock` 版本定位的 `<version>/agents-kit-<version>.pyz`
  4. 已安装的 `agents-kit`
  5. 明确报错并给出安装/缓存提示（退出 2，不自动下载）
- `AGENTS_KIT_FORBID_DEV=1` 会让 shim 拒绝 `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`，退出 2。
- **当前 `init` 尚未完成**：不会复制 shim 到 `tools/agents-kit`，也不会写 `.agents/kit.lock`；开发测试时可手动复制模板。
- `.agents/kit.lock` 的 schema 已定义，`status`/`doctor` 会读取；`packs install`（非 dev 模式）会写入/更新其 `packs` 账本，并为内容匹配的已知 kit 模板输出记录/刷新 `lock.files` 基线；`upgrade` 可规划/写入 pack/版本变更与已映射 `lock.files` 模板目标，并显式写 reject 候选。`init` 不创建 `kit.lock`，dev 模式永不修改它。

### 目标项目如何依赖 AgentsKit

| 方式 | 当前可用？ | 做法 |
|---|---|---|
| 从 checkout 操作目标项目 | ✅ 可用 | `PYTHONPATH=/path/to/AgentsKit python3 -m agents_kit --repo /path/to/project ...` 或 `./scripts/agents-kit --repo ...` |
| CI 中固定 checkout | ✅ 可用 | 克隆/检出指定 commit 的 AgentsKit（或子模块）并通过 `PYTHONPATH`/`scripts/agents-kit` 调用；不使用 dev 覆盖时设置 `AGENTS_KIT_FORBID_DEV=1` |
| 项目内 shim | ⚠️ 仅模板 | POSIX：复制 `templates/agents-kit.shim.tmpl` → `tools/agents-kit` 并 `chmod +x`；Windows：复制 `templates/agents-kit.shim.cmd.tmpl` → `tools\agents-kit.cmd`；设置 `AGENTS_KIT_DEV=/path/to/AgentsKit` |
| 固定包依赖 | 🔜 计划 | 发布打包完成后从内部源/wheel 执行 `pip install agents-kit==<version>` |
| 一次性 `uvx` | 🔜 计划 | 打包/发布就绪后 `uvx --from "git+https://...#vX.Y.Z" agents-kit ...` |
| 缓存 + `kit.lock` | ⚠️ 部分 | `dev install-cache <artifact>` 安装到 `~/.cache/agents-kit/<version>/`（或 `AGENTS_KIT_CACHE`）；shim 在缓存 `.pyz` 存在时按 `kit.lock` 版本使用；`packs install` 会写入 `kit.lock` 的 `packs` 账本与匹配模板的 `files` 基线；upgrade 规划/写入/显式 rejects 已实现（packs + 已映射 `lock.files` 模板）；未匹配/自定义模板文件保持不受管理 |
