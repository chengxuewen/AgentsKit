# Memory Switch CLI 实施计划

状态：计划中（尚未实现）——`memory switch` 命令尚未落地；Task 8 为提议项，需要单独批准。

目标：新增 `agents-kit memory switch [BACKEND]` 交互式且 fail-closed 的命令，让用户无需手写 JSON 即可切换记忆后端，同时保留显式非交互参数供自动化使用。

架构：CLI 收集经过校验的后端选择并委托给新 service，复用 `parse_memory_config`、MCP 冲突检查、受 guard 保护的事务性 `RenderPlan` 写入和既有 `sync` 管线。冷 `.agents/memorys/*.md` 内容永不重写；交互提示只是同一 flags 路径上的 TTY 薄封装。

技术栈 / 约束：Python 3.8+ 仅标准库、无新运行时依赖、CLI 文案同时支持 `en` 与 `zh-CN`、英文与 zh-CN 文档镜像、先更新协议/ADR 再实现、仅在 owner 明确要求时提交。

## 决策台账

| ID | 决策 | 权限 | 裁决 | 状态 |
|---|---|---|---|---|
| D-01 | CLI 表面 | owner 已批准方向 | 新增顶层 `memory` 命令且仅含 `switch [BACKEND]` 动作；不增加记忆存储/查询子命令，也不走 `mcp` 开关路径。 | 已接受 |
| D-02 | 交互触发条件 | 委派默认 | 仅当省略 `BACKEND`、stdin 为 TTY 且未传 `--json` 时进入固定列表菜单；显式 `BACKEND` 绝不提示；非 TTY 无 `BACKEND` 退出 2 并给出用法。 | 已接受 |
| D-03 | 菜单与取消语义 | 委派默认 | 按固定顺序展示五个后端（`basic-memory`、`reme`、`sqlite-fts5`、`markdown`、`none`），标注当前项、说明、默认 MCP 服务器名和安装提示；接受编号或精确 backend id；`q` 或 EOF 取消；确认默认否；取消或拒绝退出 0 且零写入。 | 已接受 |
| D-04 | 配置写入形态 | 委派默认 | 写入字符串简写 `"memory": "<backend>"` 并保留 `targets.json` 其他字段；对象形式自定义字段仍属高级手改配置；`--dry-run` 显示计划 diff 而不写入。 | 已接受 |
| D-05 | 应用与同步行为 | 委派默认 | 写入前预检 backend 解析、MCP 名称冲突、必需模板、guard 与 `.gitignore` 检查；原子应用配置变更后运行既有 `sync`；若 `sync` 失败则恢复原配置并返回退出 2。 | 已接受 |
| D-06 | 缺少记忆模板 | 委派默认 | 活跃的非 `none` 后端要求五个 `.agents/memorys/*.md` 文件存在；缺失时在写入前 fail-closed 并给出精确的 `packs install memorys/status memorys/conventions memorys/decisions memorys/pitfalls memorys/backlog skills/memory-curation` 提示；绝不自动写规范记忆。 | 已接受 |
| D-07 | `.gitignore` 处理 | 委派默认 | 切换到 MCP 后端且缺少 `.cache/agents-kit/` 时追加与 `init` 相同的块；`markdown`/`none` 不修改 `.gitignore`；不可读或 symlink `.gitignore` 在写入前 fail-closed。 | 已接受 |
| D-08 | JSON 与输出契约 | 委派默认 | `--json` 必须显式传 `BACKEND`；JSON 包含 `repo`、`ok`、`dry_run`、`interactive`、`from`、`to`、`mcp_server`、`changed`、`written`、`would_write`、`config_path`、`sync`、`available`、`install_hint`、`errors`、`warnings`；人类输出本地化，相关时打印后端可用性与安装提示。 | 已接受 |
| D-09 | 帮助与文档覆盖 | 委派默认 | 在根、`memory` 与 `memory switch` 层补齐 `-h` 覆盖（含示例与退出码行为）；更新中英文 CLI/配置/记忆参考、README/MANUAL 镜像、CHANGELOG 与项目记忆。 | 已接受 |
| D-10 | 治理与范围 | owner 已批准方向 | 落地时认领下一个空闲 ADR 编号（mcp-usage-assurance 已认领 ADR-0046；本计划使用下一个空闲编号 ADR-0047，并在同一变更中同步引用）修订 ADR-0027 以允许这一单一切换命令；不涉及引擎、daemon、网络、自动安装、工作区修改、后端自定义对象编辑或宿主会话重载自动化。 | 已接受 |
| D-11 | 当前 `local-serena` 失败 | owner 裁决：修复（方案 A） | 已新增项目自有 `pixi.toml`（workspace、`serena` 环境、Python 3.12、`serena-agent == 2.1.0`、task `mcp-serena = "serena start-mcp-server --context=ide --project-from-cwd"`），忽略 `.pixi/`，并验证真实 launcher 初始化握手返回 Serena 2.1.0；就绪探测与文档加固留在任务 8。 | 2026-12-28 已实施 |
| D-12 | `remote-desktop` MCP 归属 | 调查事实 | 不在 `.agents/mcp.json`、`packs/mcp/servers.json`、`.mcp.json`、`.opencode/opencode.json` 或 AgentsKit 生成层中定义；它由当前 Orca/OpenCode 宿主会话注入，不属于 `memory switch`、`mcp enable/disable` 或 drift 检查。 | 已接受（记录） |
| D-13 | 缺失 `local-playwright` MCP | owner 要求存在；catalog 默认不变 | 已在本仓库通过 `agents-kit mcp enable local-playwright` + `sync` 启用，并验证 launcher 初始化握手返回 Playwright MCP 服务器。新项目仍保持 catalog 默认 `enabled: false`；`memory switch` 绝不自动启用它。 | 2026-12-28 已在仓库实施 |

## 假设与开放问题

- 假设：owner 接受 `memory` 作为新的顶层命令族且目前只有 `switch`；这修订 ADR-0027 中“无 memory 子命令树”的措辞。
- 假设：切换会把对象形式的 `memory` 配置重置为简写默认值；需要自定义 `workspace`、`digest` 或 `mcp_server` 的用户继续手改对象配置。
- 开放问题：无阻塞项；若以后需要 flags 支持非默认对象字段，留待新的 owner 批准 ADR。

## 任务 1：先写协议与 ADR

阻塞于：无
文件：创建 `docs/adr/0047-memory-switch-cli.md` 与 `docs/zh-CN/adr/0047-memory-switch-cli.md`（mcp-usage-assurance 已认领 ADR-0046；本计划使用 ADR-0047；同一变更中更新兄弟计划引用）；修改 `PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`docs/adr/README.md`、`docs/zh-CN/adr/README.md`、`.agents/memorys/decisions.md`

1. 编写下一个空闲编号 ADR（见 D-10；与兄弟 mcp-usage-assurance 计划协调），记录 D-01 到 D-10、对 ADR-0027 的修订与非目标。
2. 同步更新 PROTOCOL §2.7 最小 CLI 表面与命令清单，加入 `memory switch [BACKEND]`。
3. 增加 ADR 索引行与 decisions 摘要条目。
4. 校验：`python3 scripts/check-doc-links.py`（期望 `RELATIVE_LINKS_OK`、`DOC_PARITY_OK`、`DOC_STYLE_OK`）。

## 任务 2：帮助契约与 i18n 文案

阻塞于：任务 1
文件：修改 `agents_kit/i18n.py`、`agents_kit/cli/parser.py`；测试 `tests/test_cli.py` 或新增 `tests/test_memory_switch.py`

1. 先写失败的帮助测试，断言 `-h` 列出 `memory`、`memory -h` 列出 `switch`、`memory switch -h` 在 `en` 与 `zh-CN` 下包含后端参数、TTY/非 TTY 行为、`--dry-run`、`--json`、示例与文档链接。
2. 运行：`python3 -m unittest tests.test_memory_switch`（期望失败）。
3. 在双语目录中补齐命令/动作帮助、epilog、提示文本、摘要、错误与提示的 i18n key。
4. 在 parser 中加入 `memory` 命令和 `switch` 动作，支持可选位置参数 `BACKEND`、`--dry-run`、`--json` 与 `_add_common`。
5. 运行：`python3 -m unittest tests.test_memory_switch tests.test_cli`（期望通过）。

## 任务 3：非交互切换核心

阻塞于：任务 2
文件：创建 `agents_kit/services/memory.py`；必要时修改 `agents_kit/services/__init__.py` 与 `agents_kit/cli/dispatch.py`；测试 `tests/test_memory_switch.py`

1. 先写失败的 service/CLI 测试：显式后端（`basic-memory`、`reme`、`sqlite-fts5`、`markdown`、`none`）、非法后端退出 2 且零写入、dry-run 零写入、同后端幂等 no-op、D-08 JSON 字段。
2. 运行：`python3 -m unittest tests.test_memory_switch`（期望失败）。
3. 实现配置加载、`parse_memory_config` 校验、保留其他字段的字符串简写更新、受 guard 保护的 `RenderPlan` 原子应用与人类/JSON 输出。
4. 实现 MCP 服务器冲突、必需记忆模板、forbidden paths 与 MCP 后端 `.gitignore` 更新等预检。
5. 实现配置写入后自动调用 `run_sync`，并在 `sync` 失败时补偿恢复原配置文件。
6. 运行：`python3 -m unittest tests.test_memory_switch`（期望通过）。

## 任务 4：交互式 TTY 向导

阻塞于：任务 3
文件：修改 `agents_kit/services/memory.py`、`agents_kit/cli/dispatch.py`；测试 `tests/test_memory_switch.py`

1. 使用注入流与 `is_tty` 标志编写失败测试：带当前标记的固定列表渲染、编号与 backend id 选择、非法输入重试、`q` 取消零写入、EOF 取消、确认拒绝零写入、确认接受后应用并 sync。
2. 编写失败 CLI 测试：非 TTY 无参数调用退出 2、本地化用法提示、零写入；`--json` 缺少 backend 时退出 2 并输出 JSON 错误信封。
3. 运行：`python3 -m unittest tests.test_memory_switch`（期望失败）。
4. 实现 TTY 专用菜单、确认与取消流程并统一汇入同一核心函数；所有提示文本本地化。
5. 运行：`python3 -m unittest tests.test_memory_switch`（期望通过）。

## 任务 5：验收集成测试

阻塞于：任务 4
文件：修改 `tests/test_memory_switch.py`；如项目契约测试要求，为新 JSON 命令新增或调整 `tests/fixtures/json_contracts/` golden fixture

1. 增加临时仓库端到端测试：从 `sqlite-fts5` 切到 `basic-memory` 后 `.mcp.json` 与 OpenCode 生成 `local-memory-basic-memory`、移除旧服务器且冷记忆字节不变；切到 `markdown` 移除派生 MCP 服务器；切到 `none` 清除记忆路由/`agents-memory` marker；其他由各自计划拥有的 kit marker（例如某计划实现后的 `agents-mcp` marker）交给共享 `sync`，本计划不作断言（marker-agnostic 独立落地）。
2. 增加 fail-closed 测试：`.agents/mcp.json` 冲突服务器、缺少记忆模板、`.gitignore` 为 symlink/不可读、forbidden path 或强制 `sync` 失败时配置与生成文件保持不变。
3. 增加 `.gitignore` 追加/保留测试与对象形式重置为简写的 dry-run diff 测试。
4. 增加 `zh-CN` 提示/输出测试，并验证成功切换后 `check --json` 干净。
5. 运行：`python3 -m unittest tests.test_memory_switch tests.test_memory_integration tests.test_workspace`（期望通过）。

## 任务 6：文档与生成记忆更新

阻塞于：任务 5
文件：修改 `docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/10-memory-architecture.md`、`docs/zh-CN/10-memory-architecture.md`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`CHANGELOG.md`、`.agents/memorys/status.md`

1. 在中英文文档中说明 `memory switch` 用法、交互/非 TTY 行为、示例、退出码、JSON 字段与重置为简写的注意事项。
2. 增加 CHANGELOG 条目并更新项目记忆 status/decisions。
3. 仅通过项目命令重新生成或校验生成层；不手改生成文件。
4. 运行：`python3 scripts/check-doc-links.py`（期望 parity 与 style 通过）。

## 任务 7：全量验证

阻塞于：任务 6
文件：除非修复需要，否则不新增文件

1. 运行：`python3 scripts/run_tests.py --jobs 6`（期望所有模块通过）。
2. 运行：`PYTHONPATH=. python3 -m agents_kit --repo . check --json`（期望 `ok: true`）。
3. 运行：`PYTHONPATH=. python3 -m agents_kit --repo . memory switch --help` 与 `PYTHONPATH=. python3 -m agents_kit --lang zh-CN memory switch --help`（期望本地化帮助）。
4. 在临时副本或仓库只读 dry-run 运行：`PYTHONPATH=. python3 -m agents_kit --repo . memory switch sqlite-fts5 --dry-run --json`（期望零写入且 `mcp_server: local-memory-sqlite-fts5`）。
5. 在最终摘要中记录实际校验输出；不得用旧运行结果声称完成。

## MCP 运行期发现与后续

- **`local-serena` 失败（D-11）：** `packs/mcp/servers.json` 将 `local-serena` 定义为 kind `pixi`、env `serena`、task `mcp-serena`、版本 `2.1.0`。launcher 以仓库为 cwd 执行 `pixi run -e serena mcp-serena`。pixi 需要项目 manifest（`pyproject.toml` 的 `[tool.pixi]` 或包含该 env/task 的 `pixi.toml`）；本仓库原本两者都没有，因此 pixi 在 Serena 启动前退出。已通过新增 `pixi.toml` 修复：包含 `serena` 环境、Python 3.12、固定 `serena-agent == 2.1.0` 与 task `mcp-serena = "serena start-mcp-server --context=ide --project-from-cwd"`；`.pixi/` 已加入 git-ignore，`.serena/` 是 Serena 生成的本地状态。launcher JSON-RPC `initialize` 冒烟现在返回 `serverInfo.name = Serena`、`version = 2.1.0`。`mcp list` 与 `doctor` 仍只检测 pixi 可执行文件，消费项目缺少 manifest 时仍可能误报；任务 8 负责增加 manifest/env/task 就绪检查、清晰 launcher 提示与配方文档。
- **`remote-desktop`（D-12）：** Orca/OpenCode 宿主会话注入的 MCP 服务器，不由 AgentsKit 管理；无需仓库配置变更，也不影响 `memory switch`。
- **`local-playwright`（D-13）：** catalog 默认仍禁用，但本仓库已通过 `mcp enable local-playwright` + `sync` 启用；node 与 Playwright Chromium 可用，launcher JSON-RPC `initialize` 冒烟返回 Playwright MCP 服务器。新项目或其他项目仍需显式启用并在之后重载宿主会话。

## 任务 8：MCP 运行期诊断后续（提案，需单独批准）

阻塞于：owner 对 D-11 修复方案的裁决，以及若变更 catalog 就绪行为所需的 ADR/范围更新
文件：修改 `agents_kit/mcp/resolve.py`、`agents_kit/services/mcp.py`、`agents_kit/services/doctor.py`、生成 launcher 模板/测试、`docs/zh-CN/14-recipes-and-troubleshooting.md` 与英文镜像、`docs/zh-CN/13-configuration-reference.md` 与英文镜像

1. 先写 pixi 就绪失败测试：缺少 manifest、`pyproject.toml` 无 `[tool.pixi]`、manifest 存在但缺 env 或 task、完整 manifest；期望 `mcp list`/`doctor` 报告 `available: false` 并给出清晰原因且不下载。
2. 实现只读 pixi manifest/env/task 探测，以及 launcher 对缺少项目 manifest 的错误提示；不自动运行 `pixi init`。
3. 在中英文排障/配置文档中记录 Serena pixi manifest/task 配方、`remote-desktop` 宿主注入说明与 `local-playwright` 启用步骤。
4. 任何探测或文档变更后，重新验证两个 launcher 握手（`local-serena`、`local-playwright`）以及 `sync`/`check --json`。

## 验收标准

- 在 TTY 上执行 `agents-kit memory switch` 展示固定五后端菜单、标出当前后端，且仅在显式确认后写入。
- `agents-kit memory switch <backend>` 非交互运行且无提示，`--dry-run`/`--json` 对脚本安全。
- 非 TTY 无 `BACKEND` 调用 fail-closed 退出 2 且零写入；非法输入、冲突、缺少模板、guard 失败与 sync 失败均使配置与生成文件保持不变。
- 成功切换会更新 `targets.json`、必要时更新 `.gitignore`、派生 MCP 条目（含清理之前的默认名如 `local-memory-sqlite-fts5` 或旧版 `memory`）与本计划拥有的 AGENTS 根 marker（`agents-memory` / memory router）；其他 kit marker 由各自计划拥有/测试（不对兄弟 `agents-mcp` 契约前向引用）；冷 `.agents/memorys/*.md` 字节不变。
- 根/`memory`/`memory switch` 的 `-h` 帮助、中英文文档镜像、PROTOCOL、下一个空闲编号 ADR 与项目记忆已更新且 `check-doc-links.py` 通过。
- 自动化测试覆盖交互与非交互路径、fail-closed 场景、JSON 契约、本地化与全量回归。
