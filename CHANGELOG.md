# Changelog

所有显著变更记录于此，格式参考 Keep a Changelog，版本遵循 SemVer。

## [Unreleased]

### Changed
- 按新提交规范重写未推送初始提交信息（仅修改消息，验证原 tree hash 不变）；新增变更以符合规范的原子提交记录，不推送远端。
- `tests/test_cli.py` 的未初始化/未实现相关用例改用临时目录 fixture，避免本仓库初始化 `.agents/` 后影响测试语义。
- 澄清 `README.md` / `README.zh-CN.md` 的“从仓库运行”说明：补充 `git clone` 后代码定位原理（`python3 -m agents_kit` vs 自定位 `scripts/agents-kit` / `scripts/dev.py` 与 `--repo` 的区别）、推荐 clone 位置对比（共享外部 checkout 默认推荐 / 目标仓 Git submodule / vendored 快照 / editable 安装 / 未来发布包，及应避免的嵌套普通 clone 与 `.agents/` 放置）、共享 checkout 与 submodule 从零到 `init/sync/check` 的完整步骤和 CI 更新流程。
- 全面完善英文 `README.md` 与中文镜像 `README.zh-CN.md`：补充定位/非目标与当前实现状态表、环境要求与当前/未来安装获取方式（含 pyz/wheel 打包限制与 shim/kit.lock/缓存现状）、快速开始、按实际实现逐条列出的完整 CLI 参考（全局参数、子命令、退出码、`--json`/findings）、配置参考（catalog 4 项、`.agents/mcp.json` schema 2 示例、生成层示例、`mcp.local.json`、targets/kit.lock）、工作流（init/adopt/MCP 启停与 local-mcap provider/自定义 MCP/pre-commit/CI/P-mode/dev 覆盖/语言切换）、故障排查与文档地图/开发入口。

### Added
- 显式多工作区 manifest（ADR-0020，2026-12-21 逐项裁决）：
  - 新增 `.agents/workspace.json` schema 1：`members[]` 显式包含根条目与各级子/孙成员（`id/path/parent/inherit`），成员至少 `.agents/`（`targets.json`/`mcp.json` 可选）；校验重复 id/路径、缺成员/缺 `.agents`、父链、循环、路径逃逸与深度 > 16。
  - 新增 `agents-kit workspace list|validate|check|sync`：`list` 展示成员/继承/解析来源与只读祖先记忆摘要（`--node` 过滤）；`validate`/`check` 输出 `WORKSPACE_*` findings（`check` 还运行成员 skills/rules/memory 门禁与根生成层 adapter/MCP 漂移）；`sync` 将全部成员 rules/skills/agents/teams 聚合到根生成层（更深成员优先、同深度冲突失败），MCP 按深度合并非根成员并由根 `.agents/mcp.json` 最高覆盖；子成员 `.agents/` 与宿主生成层只读；验证/同步全局 fail-closed；聚合源拒绝 symlink 投递。
  - 记忆保持节点本地可写，祖先仅以只读摘要/引用出现在 JSON 输出；新增 `tests/test_workspace.py`（4 项，覆盖 list/validate/check/sync、shadow/conflict、cycle/path/depth、root MCP override、node 范围与 symlink 拒绝）；更新 PROTOCOL/README/MANUAL/docs/ADR-0020/AGENTS/memory。
- 预设安装与多宿主适配（ADR-0019，2026-12-21 逐项裁决）：
  - 新增 `agents-kit packs install <profile|pack-id...>`：从内嵌 `packs/index.json`/profiles 物化 rules/skills/agents/teams/memory 到 `.agents/`，支持 `--only`/`--dry-run`/`--diff`/`--force`；相同文件幂等，lock 记录的未修改文件可安全更新，冲突/来源不明文件默认保留并报错（退出 1，fail-closed 不写入）；更新 `targets.json.packs` 与 `.agents/kit.lock` 的 `packs` 账本（`selected` + `{sha256, pack}`）；dev 模式不改 `kit.lock`。
  - `resources.list_files` 支持 checkout/安装/zip(pyz) 资源枚举；内置 `minimal`/`frontend`/`backend-security` profiles 补齐角色/团队/技能传递引用闭合。
  - `sync` 默认渲染启用宿主的全部已声明 surface：OpenCode agents（`.opencode/agents`，skills 原生）、CodeBuddy rules `.mdc`/skills/agents（`.codebuddy/*`）、Qoder rules/skills/agents（`.qoder/*`）；支持按宿主配置路径与 `delivery`（`native|copy|symlink`，默认 copy；OpenCode skills native；agents/CodeBuddy `.mdc` 拒绝 symlink）；角色卡统一 `read_only` 权限降级 + 宿主 `permission` deny 映射；`check` 的 `drift` 门禁校验 adapter 输出/软链漂移（`ADAPTER_*` findings）；P-mode 下源从 `--source`、输出到 `--target-root`，不写子模块 `.agents/`。
  - 新增 `tests/test_packs_adapters.py`（6 项）并扩展 pyz/wheel 冒烟测试覆盖 `packs install`；更新 README/README.zh-CN/MANUAL/PROTOCOL/docs 02-06/09/packs README/ADR-0019/AGENTS/memory。
- Python 锚定、便捷脚本与自包含打包/缓存安装（2026-12-21 裁决 5 项）：
  - 新增 `.python-version`（`3.8.19`，适配 pyenv/pyenv-win）；所有 sh/cmd 启动器、项目 shim 与 MCP launcher 包装支持 `AGENTS_KIT_PYTHON` 优先选择并强制校验 Python >=3.8（失败清晰退出 2）。
  - 新增跨平台辅助脚本：`scripts/verify.sh|.cmd`（check + 文档链接 + 完整 unittest）、`scripts/build-release.sh|.cmd`（调用 build_release.py）、`scripts/install-hooks.cmd`（Windows 设置 core.hooksPath）。
  - ADR-0012 落地：新增 `agents_kit/resources.py`（`AGENTS_KIT_ASSETS` -> 包内 `_assets` -> checkout 回退），`mcp.py`/`init.py` 改用资源层；`scripts/build_release.py` 与 `setup.py` 把 `packs/` + `templates/` 嵌入 `agents_kit/_assets`，pyz/wheel 脱离 checkout 可完整 init/sync/check；新增 `tests/test_packaging.py`。
  - 实现 `agents-kit dev install-cache <artifact>`：校验 `agents-kit-<version>.pyz` 名称与可选同目录 `SHA256SUMS`，原子幂等安装到 `AGENTS_KIT_CACHE` 或 `~/.cache/agents-kit/<version>/`；`upgrade` 仍为占位。
  - 文档同步：README/README.zh-CN/MANUAL/PROTOCOL/docs 04/05/06/ADR-0012 更新，测试套件增至 84 个。
- 测试、门禁与验收补齐：
  - 按 ADR-0013 对未实现参数（`init --with-hooks`、`sync --worktrees`、`check --staged/--worktrees`、`-v/--verbose`）在副作用前显式本地化退出 2；`check --nested` 落地为只读嵌套项目报告。
  - `check` 新增轻量 `skills`（frontmatter/名称/描述/重复/角色与团队技能引用）、`rules`（`.agents` Markdown 链接与非空）、`memory`（必填文件/非空）、`drift`（AGENTS markers 配对与 kit.lock 哈希）门禁，并支持 `--nested`（warning 报告）。
  - 配置/迁移/写入加固：拒绝 `targets schema > 3`；`adopt --check --write` 互斥退出 2；`adopt --write` 保留未知字段并报告迁移后状态；`apply_plan` 使用同目录临时文件 + `os.replace` 并保留权限，异常清理临时文件。
  - 新增 `.github/workflows/ci.yml`（Ubuntu/macOS/Windows × Python 3.8/3.12 运行完整测试、`check --json`、文档链接与 commit-lint，设置 `AGENTS_KIT_FORBID_DEV=1`）；`.githooks/pre-commit` 改跑完整测试套件。
  - 新增 `tests/test_governance_gates.py`、flags/占位命令/冲突/未知字段/临时文件/`targets schema > 3`/i18n key 对齐测试；当前 79 个测试通过。
- 预设第二阶段扩充（ADR-0018，2026-12-21 逐项裁决）：
  - 技能：新增 12 个核心技能（`spec-driven-development`、`domain-modeling`、`doubt-driven-development`、`accessibility-engineering`、`observability-and-instrumentation`、`documentation-and-adrs`、`deprecation-and-migration`、`shipping-and-launch`、`mcp-server-builder`、`handoff`、`session-diagnosis`、`research`），共 44 个。
  - 规则：新增 7 个通用规则（communication、tool-routing、platform-compatibility、containers、observability、accessibility、database-migrations）、`web/accessibility.md` 与 C/Shell/SQL 三个语言/领域包，共 22 个通用规则、16 个语言/领域包、105 个规则文件。
  - 角色：全部 26 个角色补充 `Output format`、`Stop conditions and obstacles`、`When not to use`；新增 `test-engineer`、`sre-reviewer`。
  - 专家团：全部 10 个团队补充 `when_not_to_use`、`max_rounds`、`stop_conditions`、`handoff`、`deliverables`；新增 `architecture-review-team`、`migration-team`、`incident-postmortem-team`；文档化 skill/subagent/team 选择原则。
  - 元数据/质量：新增 `packs/index.json`、`packs/profiles/{minimal,standard,frontend,backend-security,full}.json`、`packs/optional/` 规范与模板、`packs/EVALUATION.md`；`tests/test_presets.py` 扩展至 11 项（description 预算、相似度、角色/团队契约、index/profile 一致性、optional 隔离、禁止默认脚本/密钥文件）；新增 ADR-0018 与中英文档同步。
- 内置预设库扩充（ADR-0017）：`packs/` 新增 15 个通用规则 + 13 个语言/领域规则包（67 个语言规则文件，含 `paths:` 元数据）、32 个精选流程/质量/工程/运维/设计/治理技能、24 个专家角色卡（含只读权限边界）、7 个声明式专家团（功能交付/调试响应/代码评审委员会/安全审计/发布就绪/文档治理/UI 设计）、5 个记忆模板与 `packs/NOTICE.md` 来源署名；新增调研文档 `docs/09-preset-landscape.md`（含中文镜像）记录对约 20 个本工作区/WorkBuddy `.agents/` 树（16 个含 skills、287 个技能目录/118 个唯一技能名、14 个规则语言/领域包）、16 个 WorkBuddy 专家插件及 Superpowers/Anthropic skills/agency-agents/wshobson/VoltAgent 的调研；新增 `PROTOCOL` 可选 `.agents/teams/<team>.md` 契约、`tests/test_presets.py` 预设校验（frontmatter/唯一性/引用/只读工具/记忆/目录）与 ADR-0017；`init`/`sync` 的 MCP 骨架行为保持不变，非 MCP 预设物化/渲染仍按 ADR-0016 跟踪。
- 逐项裁决决定记录（2026-12-21，user-adjudicated one by one）：新增 ADR-0007 至 ADR-0016（英文主文档 + 中文镜像）记录 OpenCode MCP V1/V2 + JSONC 兼容、首次 sync 未登记条目保护与显式导入、launcher 默认离线 fail-closed preflight、通用 launcher + catalog 快照分离、跨平台 launcher 包装语义等价与平台提示、顶层 pack/template + 构建时嵌入资源、未实现 CLI 参数显式退出 2、`mcp.local.json` launcher 运行期 + `check` 只读泄漏扫描边界、CI 权威质量门禁与可选本地 hooks、自治理非 MCP 过渡策略；同步更新 ADR 索引、`docs/08-risks-decisions.md` 中英、`.agents/memorys/{decisions,status,backlog}.md`、`AGENTS.md`/`AGENTS.zh-CN.md` 摘要；并在 README/MANUAL/PROTOCOL 中增加“已裁决但尚未实现”的指针、修正 `mcp.local.json` 读取边界文案。
- 提交规范与本地强制约束：新增英文 `docs/commit-conventions.md` 与中文镜像 `docs/zh-CN/commit-conventions.md`（调研并引用 Conventional Commits 1.0.0、Angular、commitlint、gitlint、Kubernetes、Pro Git；定义 type/scope/subject/body/footer、原子提交与 AI 提交规则）；仅标准库的 `scripts/commit-lint.py`（`--message-file`/`--stdin`/`--json`，退出码 0/1/2，支持 `.commitlint.json` 配置）与 `tests/test_commit_lint.py`；`.githooks/commit-msg`、`.githooks/pre-commit`、`scripts/install-hooks.sh`、`scripts/check-doc-links.py`；`README`/`MANUAL`/`PROTOCOL`/`AGENTS`/`CONSTRAINTS` 中英文补充说明与 ADR-0006。
- 本仓库自治理（dogfooding）：初始化 `.agents/targets.json`（schema 3，opencode/project 启用，其余禁用）、`.agents/mcp.json`（schema 2，codegraph/serena 启用，playwright/mcap 禁用）、`.agents/rules/common/*`、`.agents/skills/{self-governance,repo-audit}/SKILL.md`、`.agents/agents/{code-reviewer,maintainer}.md`、真实 `.agents/memorys/*.md`；通过 `agents-kit sync` 生成 `.mcp.json`/`.opencode/opencode.json` 与跨平台 launcher；`AGENTS.md`/`AGENTS.zh-CN.md` 升级为 Agent Hub 并加入 `agents-skills`/`agents-memory` markers（非 MCP 区域在 v0.1.0 明确标注为手工维护）；`.gitignore` 忽略 `.agents/mcp.local.json`；`check` 通过。
- 跨平台支持（Linux / macOS / Windows）：MCP launcher 拆分为跨平台 Python 核心 `scripts/agents/mcp-launch.py`（init 时内嵌 catalog）+ POSIX `mcp-launch.sh` / Windows `mcp-launch.cmd` 包装脚本，`sync`/`check` 按平台渲染与校验（Windows 使用 `cmd /c ...mcp-launch.cmd`）；新增 Windows shim 模板 `templates/agents-kit.shim.cmd.tmpl` 与 `scripts/agents-kit.cmd`；POSIX 启动器/ shim 兼容 `python3`/`python` 回退与 `.py`/`.pyz` `AGENTS_KIT_BIN`；测试移除 `/bin/...` 与硬编码 POSIX 假设（符号链接不可用环境自动跳过），新增平台解析测试；README/MANUAL/PROTOCOL 中英文文档补充跨平台说明。
- MCP 目录升级到 schema 2，内置 4 项固定 pin：`local-codegraph`（npm `@colbymchenry/codegraph` 1.6.7，args `serve --mcp`，requires node，默认启用）、`local-playwright`（npm `@playwright/mcp` 0.0.82，requires node+chromium，默认禁用）、`local-serena`（pixi env `serena` / task `mcp-serena` 2.1.0，requires pixi，默认启用）、`local-mcap`（`kind: project`，provider MediaServo，requires python3+provider，默认禁用；不复制 MediaServo 代码）。
- `.agents/mcp.json` schema 2：支持 `launcher`、`servers` 显式/缺省内置项（按 catalog `default_enabled`）、项目覆盖字段（`command`/`args`/`version`/`env` 等）与父仓 P-mode 覆盖合并、自定义 `stdio`/`remote` 条目；兼容读取旧 schema 1（`mcpServers`），`status`/`adopt --check` 报告并可由 `adopt --write` 迁移；`.agents/mcp.local.json` 仅 launcher 运行期读取，绝不渲染。
- CLI：全局 `--repo PATH` 校验（默认 cwd、绝对/相对路径、必须是目录，不合法退出 2），中英文 `-h` 及子命令帮助说明 `--repo` 与 `--source/--target-root/--targets`、`AGENTS_KIT_DEV` 的区别。
- 新增 `agents-kit mcp` 子命令：`list`（catalog/选择/依赖可用性，`--json`）、`status`（启用/来源/依赖/生成层一致性，`--json`）、`enable <name>`、`disable <name>`（仅修改 `<repo>/.agents/mcp.json`，提示 `sync`/`check`，未知名称/未初始化退出 2）。
- `init` 支持 `--mcp <comma-list|none|all>`（默认显式 4 项、codegraph/serena 启用、playwright/mcap 禁用），生成 `.agents/targets.json`、`.agents/mcp.json`、可执行薄 launcher `scripts/agents/mcp-launch.sh` 与 `mcp.local.json.example`；新增 `templates/mcp-launch.sh.tmpl`。
- `sync` 实现 MCP 渲染：按 catalog + `.agents/mcp.json` + 覆盖生成根 `.mcp.json`（`mcpServers`）与 `.opencode/opencode.json` 的 `mcp`（保留非 mcp 键与 local/stdio 风格，创建基础结构，禁用项不输出，幂等），支持 `--dry-run`/`--diff` 与 `--source/--target-root/--targets` P-mode 与 guard（先校验全部目标再写，拒绝符号链接/越界/forbidden_paths）。
- `check` 实现只读 `mcp` 门禁（`--json` findings）：配置合法、内置项存在、生成层一致、禁用残留、launcher 存在、`local-mcap` 缺 provider/显式 command 报错、生成层无本地 secret；退出码保持 0/1/2。
- `status` 增加 MCP 配置摘要（并保留 locale），`doctor` 增加 node/pixi/chromium/provider 只读检查。
- 中英文文档（README/PROTOCOL/MANUAL/docs 02-06 及 zh-CN 镜像）补充 MCP schema 2、命令示例、`--repo` 语义、本地 override 不泄漏与 `local-mcap` provider 要求；新增 `tests/test_mcp.py` 覆盖 catalog/schema/CLI/sync/check/guard/help/launcher/P-mode。
- 多语言支持：主文档默认英文（`README.md`、`PROTOCOL.md`、`MANUAL.md`、`docs/`、`docs/adr/`），中文镜像位于 `*.zh-CN.md` 与 `docs/zh-CN/`；CLI 默认英文，支持 `--lang zh-CN` / `AGENTS_KIT_LANG=zh-CN`（消息目录 `agents_kit/i18n.py`，JSON 键名保持英文）。
- 初始仓库骨架：定位、协议、手册、架构与 ADR 文档。
- Python 3.8+ 标准库 CLI 入口 `agents-kit`（`--version`、`--lang`、`status --json`、`doctor`）。
- 领域模型：`ProjectConfig`、`TargetSpec`、`LockFile`、`KitInfo`、`Finding`、`PlannedFile`、`RenderPlan`。
- 适配器接口骨架：`opencode`、`project_mcp`、`codebuddy`、`qoder`。
- Gate 接口骨架：`drift`、`skills`、`rules`、`memory`、`mcp`、`nested`。
- 模板包骨架：`packs/targets/default.json`、`packs/mcp/servers.json`、`packs/rules/common/*`、`packs/skills/repo-audit/SKILL.md`、`packs/agents/README.md`、`packs/memorys/*`。
- `templates/`：`AGENTS.md`、`SKILL.md`、`CONSTRAINTS.md`、`tools/agents-kit` shim 模板。
- 标准库 `unittest` 基础冒烟测试。

### Not yet implemented
- 非 MCP 渲染面（OpenCode instructions/agents、根文档 markers 等完整渲染）、`upgrade` 与其余 gate 的完整实现。
- 缓存/产物解析器与 `scripts/build_release.py` 正式发布流程。
