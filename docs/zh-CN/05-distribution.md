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
- `upgrade`（计划能力，尚未实现——当前 CLI 退出 2）将只更新 kit 管理且未被项目改过的文件（按 `kit.lock.files` 哈希）；冲突报告/`.rej`，不静默覆盖。
- 生成文件头不写版本号，避免 patch 升级噪音；版本只在 `kit.lock`/`status`。
- 个人全局技能与项目级配置分层：`~/.agents/skills`（或 agent home skills）是个人层，项目 `.agents/skills` 是项目层，互不替代。
- MCP pin 随 kit 分发（`packs/mcp/servers.json` schema 2：`local-codegraph`、`local-playwright`、`local-serena`、`local-mcap`）；`init` 生成 `.agents/mcp.json`、跨平台 launcher（`scripts/agents/mcp-launch.py` 核心及 POSIX `.sh`/Windows `.cmd` 包装）与 `.agents/mcp.local.json.example`；shim 模板提供 POSIX（`agents-kit.shim.tmpl`）与 Windows（`agents-kit.shim.cmd.tmpl`）版本。launcher 在 init 时嵌入 catalog 默认值（生成文件不含 kit 版本号），运行期读取 `.agents/mcp.local.json`（`check` 可只读扫描泄漏且不回显值），并默认允许固定版本 npm/pixi 拉取/安装、通过 `allow_fetch: false` / `AGENTS_KIT_MCP_OFFLINE=1` 显式关闭（ADR-0031）；`check`/`status`/`doctor`/`init`/`sync` 不下载。`local-mcap` 归项目所有：kit 不复制 MediaServo provider 代码，仓库需提供 `scripts/agents/mcp-mcap.py` / MediaServo 路径或显式 command。
- `--repo PATH`（全局，子命令前后均可）用于指向项目根目录，不改变已安装包/lock；它不同于 P-mode 的 `--source/--target-root/--targets` 与 `AGENTS_KIT_DEV`（选择 kit 实现）。中英文 `-h` 均有说明。
- **可选记忆 sidecar（ADR-0026/ADR-0027）**：`scripts/agents/memory-cache.py` 是独立仓库工具（Python 3.8+ stdlib `sqlite3`）；`agents_kit` 从不 import/执行它，其模板仅作为可选资产嵌入，由 `sync` 在 `targets.json.memory` 选择 `sqlite-fts5` 时物化到 git-ignored `.cache/agents-kit/memory/sqlite-fts5/`。缓存保持可丢弃（`--cache-dir`/`AGENTS_KIT_MEMORY_CACHE` 覆盖）；冷 `.agents/memorys/*.md` 为规范源。默认后端 `basic-memory`（AGPL-3.0）与备选 `reme`（Apache-2.0）均为用户自行安装的外部 MCP 工具，不捆绑/vendor/自动安装。
- **预设安装与宿主适配（ADR-0019/ADR-0021/ADR-0028/ADR-0029）**：内置规则/技能/角色/专家团内容在 `.agents/` 单源编写（`packs/` 不再重复内容）；发布构建组装完整逻辑嵌入 `packs/` 树；`agents-kit packs install <profile|pack-id...>`（或 `--declared` 选择 `targets.json.packs` 全部 id）将逻辑 pack 资产复制到 `.agents/`，维护 `kit.lock` 冲突安全 `packs` 账本并更新 `targets.json`（目标路径校验、账本漂移与源新鲜度 warning、`status` pack 健康度摘要、`--dry-run --diff` 覆盖上游差异、fail-closed 冲突、陈旧同 pack 清理）；`sync`/`check` 渲染并校验 OpenCode v2 agents、CodeBuddy `.md` rules（`paths:` frontmatter）/skills/agents、Qoder rules/skills/agents 与根 AGENTS marker 区域；陈旧生成产物需 `sync --prune`。
- **本地打包已实现（ADR-0012/ADR-0029/ADR-0030）**：`scripts/build_release.py` / `scripts/build-release.sh|.cmd` 生成内嵌组装后的完整逻辑 `packs/` 树与 `templates/`（`agents_kit/_assets`）的自包含 `.pyz`；`setup.py` 把同样组装资产嵌入 wheel；`MANIFEST.in` 包含 `.agents/{rules,skills,agents,teams}`/`packs/`/`templates/` 以保证 sdist→wheel 一致；资产组装对损坏索引/缺失源/symlink 资产 fail-closed 并保留可执行 mode；`agents_kit/resources.py` 按 `AGENTS_KIT_ASSETS` → 包内资源 → checkout 解析（编写 checkout 仅按索引将逻辑 pack 内容映射到 `.agents/`）。`agents-kit dev install-cache <artifact>` 校验文件名并要求同级 `SHA256SUMS` 条目（本地开发可用 `--allow-unverified`），随后原子填充 `~/.cache/agents-kit/<version>/`。公共发布 feed 上传、`upgrade` 与 `kit.lock` 三方合并仍为后续工作。
