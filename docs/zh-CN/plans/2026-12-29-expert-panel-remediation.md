# 专家团审查问题修复实施计划

状态：进行中（2026-12-29 已开工）——2026-12-29 已由 owner 逐项完成全部 9 项裁决；已获 owner 开工许可。

目标：以小块、可验证、保持工作树绿色的批次，修复 2026-12-29 多角色专家团审查发现的正确性与安全不变量、治理矛盾、发布与证据缺口，以及架构与开放标准偏差。

架构：Batch 1 修复写入安全不变量与文档事实；Batch 2 让发布身份、宿主验收证据、rollout 度量、CI 与分发元数据可审计；Batch 3 深化扩展边界并对齐开放标准（opt-in Claude Code 适配器、Agent Skills metadata 迁移）。每个任务测试先行、列出精确文件路径，并以聚焦测试加仓库门禁验证结束。

技术栈 / 约束：Python 3.8+ 仅标准库；无新运行时依赖；`.agents/` 继续是唯一真源；英文与 zh-CN 镜像结构对齐；涉及契约的代码之前先落协议或 ADR；仅在 owner 明确要求时提交或推送；绝不削弱门禁、测试或 hook；host e2e 与 rollout trial 保持 opt-in 边界。

## 决策台账

| ID | 决策 | 权威 | 裁决 | 状态 |
|---|---|---|---|---|
| D-01 | 发布与版本策略 | Owner 逐项裁决（2026-12-29，Adjudication 1 = A） | 保留现有 `v0.1.0` tag 不动；HEAD 升级到 `0.2.0`；`CHANGELOG.md` 改为英文主文档并加 zh-CN 镜像（现有条目也翻译），合并重复 `### Added`，补 `0.2.0` 段，增加发布 preflight，并停止使用 `--clobber` 覆盖发布产物。 | 已接受 |
| D-02 | host e2e 证据真实性与签核 | Owner 逐项裁决（2026-12-29，Adjudication 2 = A） | 当前 host e2e 证据降级为 `exit0_only / router_unverified`；恢复 `accepted` 前必须提供非空正向 instruction probe 证据与具名 owner/date 签核；验证 helper 对 `*-empty`/probe fallback 证据或缺 owner 必须失败。 | 已接受 |
| D-03 | 仓库内部名称脱敏 | Owner 逐项裁决（2026-12-29，Adjudication 3 = A） | 对活跃文档、示例、当前计划与 `packs/NOTICE.md` 用通用占位符脱敏；保留公开契约名，但 D-08 判定为内部名称的除外；历史 ADR/CHANGELOG 保留 provenance 并加显式历史记录说明；内部 denylist 保留在公开仓库之外。 | 已接受 |
| D-04 | Python 最低版本与 CI 矩阵 | Owner 逐项裁决（2026-12-29，Adjudication 4 = A） | 保持 Python 3.8 作为 legacy compatibility 底线；CI 矩阵设为 3.8、3.11、3.13、3.14；在 README/MANUAL/docs/约束中标注 3.8 为旧版兼容并推荐 3.11+；本计划不提高 `requires-python`。 | 已接受 |
| D-05 | MCP `allow_fetch` 默认与 pin 校验 | Owner 逐项裁决（2026-12-29，Adjudication 5 = A） | 保留 ADR-0031 对已验证内置 server 的默认 `allow_fetch: true`；强制内置 `pkg`/`version`/`pixi_env`/`task` 与 catalog 精确匹配，拒绝 `pkg` 覆盖与 `latest`/范围版本；custom server 默认不 fetch；保留离线 opt-out 并文档化传递依赖限制。 | 已接受 |
| D-06 | Claude/Cursor/Codex 适配范围 | Owner 逐项裁决（2026-12-29，Adjudication 6 = A） | 仅新增 opt-in Claude Code 薄适配（通过 ADR-0044 范围修订）；Codex 与 Cursor 依赖原生 `.agents/skills` 与 `AGENTS.md`；长尾宿主继续交给 rulesync/Ruler 桥接。 | 已接受 |
| D-07 | Skills 非规范 `tier`/`requires` 迁移 | Owner 逐项裁决（2026-12-29，Adjudication 7 = B） | 以 expand-contract 迁移到标准 `metadata` 映射，同时在弃用窗口内继续读取旧顶层 `tier`/`requires`；新内置内容使用 `metadata`；1.0 移除旧字段；文档化 `requires` 字符串编码并可选用 `skills-ref` 校验。 | 已接受 |
| D-08 | 旧内部 provider 名称处理 | Owner 逐项裁决（2026-12-29，Adjudication 8 = B） | 将 Adjudication 8 判定为内部的 provider 名称视为内部名称；立即通用化 `local-mcap` provider 命名/默认候选，并从活跃文档、配置、渲染器、launcher 模板/测试中移除旧 `3rdparty/<internal-provider>/...` 候选与该名称的所有活跃出现；不保留兼容 alias；增加 `0.2.0` 迁移说明（显式设置 `provider_path` 或将 provider 脚本迁移到 `scripts/agents/mcp-mcap.py`）；历史 ADR/CHANGELOG 记录仅保留 provenance 说明。 | 已接受 |
| D-09 | 发布供应链加固范围 | Owner 逐项裁决（2026-12-29，Adjudication 9 = A；按私人使用范围修订） | 私人使用修订（长程 D-02/D-03）：Task 9 缩减为本地价值发布检查——版本/tag preflight、移除 `--clobber`、使用 CI 时固定构建工具；不做 attestation/SBOM、PyPI Trusted Publishing、受保护 release environment、canonical CI/外部证据要求或签名密钥。 | 已接受（私人使用修订） |

## 假设与开放问题

- 假设：现有 `v0.1.0` tag 被视为不可变历史快照，绝不移动或删除；所有版本断言测试与自举元数据一起升级到 `0.2.0`（D-01）。
- 假设：rollout trial 窗口仍在 `2027-01-12T02:00:00Z` 结束；在满足 14 天且至少 10 个项目会话的下限前，不得禁用任何 server（D-02）。
- 假设：涉及契约的变更先更新协议/ADR：MCP pin 强制校验修订 ADR-0031（D-05）；Claude 适配器通过新 ADR-0048 修订 ADR-0044 范围（D-06；ADR-0047 已被待实现的 memory-switch 计划预留）；Skills metadata 迁移更新 PROTOCOL 与 docs/11（D-07）；host 驱动的 MCP 输出与 JSON schema 策略更新 PROTOCOL（含 D-08 迁移说明）。
- 假设：Batch 1 与 Batch 2 中的机械正确性、安全与文档修复除非改变冻结协议面，否则不需要新 ADR；任何此类变化必须在执行它的任务中显式说明。
- 假设：按 D-08，被判定为内部的 provider 名称从活跃表面移除；历史 ADR/CHANGELOG 引用保留 provenance 说明，不再属于公开契约名。
- 假设：任务按编号顺序执行；`Blocked by` 仅列硬性语义前置条件，共享文件修改通过编号顺序串行化，不按 frontier 并行执行。
- 私人使用范围：不计划公开 PyPI/uvx/wheel 发布与外部 CI 证据；本地 `.pyz`/wheel 构建 + `SHA256SUMS` 为分发路径（长程 D-02/D-03）。
- 按 ADR-0044/backlog 与长程计划 D-07 延后：远程/共享 packs、独立 pack 版本/签名、MCP 远程 HTTP headers/OAuth/CIMD（仅在真实需求出现时通过 ADR 重新打开）、长尾宿主适配器、额外 locale、个人全局技能安装；pre-commit 分层安排见长程计划 LR-2。

## Batch 1: 正确性、安全不变量与文档事实

### Task 1: 事务 commit 失败语义与原子临时写入

Blocked by: None

Files: 修改 `agents_kit/transaction.py`、`agents_kit/mcp/stamp.py`、`templates/memory-cache.py.tmpl`、`scripts/agents/memory-cache.py`；测试 `tests/test_security_hardening.py`。

1. 编写失败测试：mock `_write_manifest` 抛 `OSError` 时 `ApplyTransaction.commit()` 应抛出并保留 active journal 供恢复；预置的 `.cache/agents-kit/*.tmp` 符号链接绝不被跟随或覆盖；memory-cache 的 PID 临时路径绝不跟随悬空符号链接。
2. 运行：`python3 -m unittest tests.test_security_hardening`（预期失败）。
3. 实现：manifest 写入失败时保留 active journal 并抛出；在 stamp 与 memory-cache 中用 `tempfile.mkstemp`、独占创建、`fsync` 与失败清理替换可预测临时写入；unlink 前使用 `os.path.lexists`；保持模板与物化脚本字节一致。
4. 运行：`python3 -m unittest tests.test_security_hardening`（预期通过）。
5. 验证：`PYTHONPATH=. python3 -m agents_kit --repo . check --json` 与 `python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`fix(transaction): preserve journal on commit failure and use atomic temp files`。

### Task 2: prune、stamp、usage report 的事务保护与 canonical 大小写归一

Blocked by: Task 1

Files: 修改 `agents_kit/desired.py`、`agents_kit/services/sync.py`、`agents_kit/services/workspace/sync.py`、`agents_kit/memory.py`、`agents_kit/mcp/stamp.py`、`agents_kit/guard.py`、`agents_kit/adapters/render.py`、`agents_kit/plan.py`、`agents_kit/transaction.py`；测试 `tests/test_security_hardening.py`、`tests/test_governance_gates.py`、`tests/test_mcp_usage_report.py`。

1. 编写失败测试：stale prune、memory-cache prune、sync stamp、usage report 失败时回滚或留下可恢复的一致 journal；保护 `.cache/agents-kit` 前缀的 `forbidden_paths` 被遵守（使用前缀语义，而非 `**` glob）；单项目 sync 拒绝 `.Agents/...` host 目标且与 workspace sync 一致；目录 prune 要么有显式事务支持，要么有明确的受 guard 边界。
2. 运行：`python3 -m unittest tests.test_security_hardening tests.test_governance_gates tests.test_mcp_usage_report`（预期失败）。
3. 实现：在 `apply_desired_state` 中使用一个受 guard 保护的事务覆盖 plan 写入、prune 删除、cache prune 与 stamp/report 物化，或实现带 forbidden/symlink 检查的显式 guarded cache 事务；如 prune 含目录则扩展 transaction 目录快照/删除支持，否则文档化并保护 prune 边界；补充 stamp/report callback 参数；在共享 helper 中对 canonical `.agents` 检查做 casefold；保持 no-op 幂等与 diff 行为。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/check-doc-links.py`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`fix(sync): guard cache and prune writes under transaction and casefold .agents`。

### Task 3: MCP 迁移、升级、packs 与规则链接的数据完整性修复

Blocked by: None

Files: 修改 `agents_kit/mcp/resolve.py`、`agents_kit/mcp/migrate.py`、`agents_kit/services/upgrade.py`、`agents_kit/services/packs/install.py`、`agents_kit/gates/rules.py`；测试 `tests/test_mcp.py`、`tests/test_mcp_migration.py`、`tests/test_packs_adapters.py`、`tests/test_upgrade.py`、`tests/test_governance_gates.py`。

1. 编写失败测试：`probe_dependency("provider", ...)` 正常工作而不是抛 `NameError`；畸形 schema-1 迁移以 `ConfigError` fail-closed；上游删除且本地缺失时 upgrade 移除 pack ledger 条目；字节相等的 pack install 仍强制跨 pack 所有权；仅 mode 漂移会被修复（含 `_local_state`/upgrade mode 比较）；rules gate 不误报 fenced code 与带 title 的链接。
2. 运行：`python3 -m unittest tests.test_mcp tests.test_mcp_migration tests.test_packs_adapters tests.test_upgrade tests.test_governance_gates`（预期失败）。
3. 实现最小修复：复用 `_validate_server_entry` 与 `normalize_imported_server`；在字节相等 skip 之前检查 pack 所有权；在 local state/plan 记录与 install/upgrade 比较中加入文件 mode；抽取共享 Markdown 链接解析，跳过 fenced/inline code、处理 title 与 percent-decoding；在模块作用域提供 provider helper。
4. 再次运行聚焦命令（预期通过）。
5. 验证：`PYTHONPATH=. python3 -m agents_kit --repo . check --json` 与 `python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`fix(core): repair migration, ledger and rule-link edges`。

### Task 4: 跨平台进程与编码卫生及共享测试支持

Blocked by: None

Files: 修改 `agents_kit/gitutil.py`、`agents_kit/runner.py`、`agents_kit/cli/dispatch.py`、`agents_kit/cli/emit.py`、`agents_kit/frontmatter.py`、`scripts/run_tests.py`；创建 `.gitattributes`；创建 `tests/_support.py`；更新所有重复的测试 helper，如 `tests/test_cli.py`、`tests/test_mcp.py`、`tests/test_workspace.py`、`tests/test_mcp_guidance.py`；测试 `tests/test_boundaries.py`、`tests/test_cli.py`、`tests/test_frontmatter.py`、`tests/test_run_tests.py`。

1. 编写失败测试：非 ASCII worktree 路径与 Git 输出可安全解码；非 UTF-8 stdout 上 CLI 输出不抛 `UnicodeEncodeError`；AST 边界检查能捕获 `from .. import services`；`run_tests.py` 清洗 `AGENTS_KIT_LANG`、`AGENTS_KIT_ASSETS`、`AGENTS_KIT_CACHE`、`AGENTS_KIT_MCP_CATALOG` 与 `AGENTS_KIT_PYTHON`（由 `tests/test_run_tests.py` 覆盖）；frontmatter 处理 BOM 与歧义 YAML 标量。
2. 运行：`python3 -m unittest tests.test_boundaries tests.test_cli tests.test_frontmatter tests.test_run_tests`（预期失败）。
3. 实现显式 UTF-8 解码/错误处理与 NUL 安全 worktree 解析、安全的 stdout/stderr reconfigure、`.gitattributes` LF 规则、共享测试支持与覆盖所有重复 helper 的统一 env scrub 列表、扩展 AST import 边界检查，以及 frontmatter BOM/闭合/引号修复。
4. 再次运行聚焦命令（预期通过）。
5. 验证：`python3 scripts/run_tests.py --jobs 6` 与 `python3 scripts/check-doc-links.py`。
6. 仅在获授权时提交：`fix(cross-platform): normalize git and CLI encoding and test isolation`。

### Task 5: 文档事实、计数与治理 memory 清理

Blocked by: None

Files: 修改 `.agents/rules/agentskit/security.md`、`.agents/memorys/conventions.md`、`.agents/memorys/decisions.md`、`.agents/memorys/status.md`、`README.md`、`README.zh-CN.md`、`docs/03-features.md`、`docs/zh-CN/03-features.md`、`docs/08-risks-decisions.md`、`docs/zh-CN/08-risks-decisions.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/14-recipes-and-troubleshooting.md`、`docs/zh-CN/14-recipes-and-troubleshooting.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`.agents/memorys/pitfalls.md`、`docs/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md`、`docs/zh-CN/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md`、`agents_kit/i18n.py`；测试 `tests/test_presets.py`、`tests/test_cli.py`、`scripts/check-doc-links.py`。

1. 编写覆盖目标活跃文件（rules/conventions/decisions/status/README/docs 03/08/12/14/PROTOCOL/pitfalls/ADR-0031 修订）的失败检查：错误的 `init`/`sync` 只读短语不存在；README 专项技能数为 50 且总技能数为 58；`init` 写入列表包含 `--with-root-docs` 与 `.gitignore`；过期的占位文案、`pack upgrade Later` 与内部试点问题消失；与 ADR-0013 矛盾的决定行/声明不存在（不要求保留特定行号）；`status.md` 不含易变测试计数。
2. 运行：`python3 scripts/check-doc-links.py` 与 `python3 -m unittest tests.test_presets tests.test_cli`（新增检查处预期失败）。
3. 实现 EN 与 zh-CN 修正；将 `status.md` 收敛为当前状态加验证锚点，将 `decisions.md` 收敛为权威 ADR 索引指针加本地约定；历史批次细节保留在 `CHANGELOG.md`/ADR。
4. 再次运行聚焦检查（预期通过）。
5. 验证：`PYTHONPATH=. python3 -m agents_kit --repo . check --json` 与 `python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`docs(governance): align invariants, counts and memory state`。

### Task 6: 文档参考完整性、上下文预算与 NOTICE 卫生

Blocked by: Task 5

Files: 修改 `docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/14-recipes-and-troubleshooting.md`、`docs/zh-CN/14-recipes-and-troubleshooting.md`、`docs/04-architecture.md`、`docs/zh-CN/04-architecture.md`、`docs/adr/README.md`、`docs/zh-CN/adr/README.md`、`packs/NOTICE.md`、`AGENTS.md`、`AGENTS.zh-CN.md`、`agents_kit/render_docs.py`、`README.md`、`README.zh-CN.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`templates/AGENTS.md.tmpl`；测试 `tests/test_mcp_guidance.py`、`tests/test_presets.py`、`tests/test_governance_gates.py`、`tests/test_memory_integration.py`。

1. 编写失败测试：生成的 skills 索引保持在文档化行/字节预算内或使用短描述，同时保留 `### Workflow Entry Skills`/`### Specialist Skills` 标题与必需技能名；`MEMORY_*`、`SKILL_*`、`DRIFT_*`、`PACK_*` 与 `WORKSPACE_*` 等 finding code 被完整记录；`templates/AGENTS.md.tmpl` 要么被使用要么被移除并修正文档。
2. 运行：`python3 -m unittest tests.test_mcp_guidance tests.test_presets tests.test_governance_gates tests.test_memory_integration`（预期失败）。
3. 实现：在 `render_docs.py` 中精简或预算根 skills 索引同时保留必需标题/名称并更新 marker 测试；重新生成 `AGENTS.md`/`AGENTS.zh-CN.md`；补全 `docs/12` finding code 表与 `docs/14` 排障行；更新 `docs/04` 的 `mcp/` 模块清单；为 ADR 索引历史计数加注；合并 `packs/NOTICE.md` 中重复的 Superpowers 条目并补 revision/date 元数据；修正 README License 小节位置与重复分隔线；移除或接入未使用模板。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`docs(reference): complete finding codes and trim generated context`。

## Batch 2: 发布身份、证据与 CI 加固

### Task 7: 版本 0.2.0、英文 CHANGELOG 与发布 preflight

Blocked by: Task 5

Files: 修改 `agents_kit/__init__.py`、`agents_kit/i18n.py`、`CHANGELOG.md`，创建 `CHANGELOG.zh-CN.md`，创建 `scripts/release_preflight.py`，修改 `.github/workflows/release.yml`、`docs/05-distribution.md`、`docs/zh-CN/05-distribution.md`、`docs/06-dev-workflow.md`、`docs/zh-CN/06-dev-workflow.md`、`docs/13-configuration-reference.md`、`docs/zh-CN/13-configuration-reference.md`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`ROADMAP.md`、`docs/README.md`、`docs/zh-CN/README.md`、`.agents/targets.json`、`.agents/kit.lock`、`.agents/memorys/status.md`、`packs/targets/default.json`、`scripts/check-doc-links.py`、`scripts/build_release.py`、`scripts/release_notes.py`、`scripts/verify-mcp-e2e.py`、`scripts/verify-mcp-host-e2e.py`、`scripts/agents/memory-cache.py`、`templates/memory-cache.py.tmpl`、`.agents/memorys/backlog.md`；测试 `tests/test_release_notes.py`、`tests/test_release_preflight.py`、`tests/test_cli.py`、`tests/test_packaging.py`、`tests/test_upgrade.py`、`tests/test_workspace.py`、`tests/test_mcp_verify_helpers.py`。

1. 编写失败测试/检查：release preflight 对 tag/version 不匹配、缺失或空 CHANGELOG 版本段、脏工作树失败；CHANGELOG 英文主文档与 zh-CN 镜像的发布段结构一致且 `check-doc-links.py` 注册 CHANGELOG 镜像对；自举 targets/lock/default targets 报告 `0.2.0`；定向版本表面检查覆盖 `__version__`、`kit_version` 字段、artifact 文件名、当前版本 CLI/docs 示例与 CHANGELOG 发布标题，并排除历史 ADR/CHANGELOG 条目、显式 `v0.1.0` snapshot 说明、`packs/optional/` 模板 schema 版本、第三方 lockfile（`pixi.lock`）、任意合成测试 fixture 与本修复计划；版本断言测试改为动态或 `0.2.0` 预期；helper 版本策略显式（`verify-mcp-e2e.py` clientInfo 与 memory-cache serverInfo 随 kit 版本升级；`verify-mcp-host-e2e.py` 的 `"1"` 文档化为独立工具/schema 版本）；`.agents/memorys/backlog.md` 不再声称 `v0.1.0` tag/publication 待定。
2. 运行：`python3 -m unittest tests.test_release_notes tests.test_release_preflight tests.test_cli tests.test_packaging tests.test_upgrade tests.test_workspace tests.test_mcp_verify_helpers`（新增检查/断言处预期失败）。
3. 如有利可按两个 slice 实现：(a) 将现有 `[Unreleased]` 与 `[0.1.0]` 条目翻译到英文 `CHANGELOG.md` 并镜像到 `CHANGELOG.zh-CN.md`，将重复 `### Added` 合并为每个版本段唯一一个，补英文 `0.2.0` 段与中文镜像，更新 `docs/zh-CN/README.md` CHANGELOG 链接，并在 `check-doc-links.py` 注册 CHANGELOG 对；(b) 将 `agents_kit/__init__.py` 升至 `0.2.0`，刷新 `.agents/targets.json`、`.agents/kit.lock` 与 `packs/targets/default.json` 的 `kit_version`，将硬编码版本断言与 `--to 0.1.0` fixture 更新到 `0.2.0` 或动态预期，更新 i18n epilog、MANUAL/PROTOCOL/docs/13 示例、ROADMAP/status/build_release/release_notes 帮助示例，更新 `.agents/memorys/backlog.md` 说明 `v0.1.0` 为不可变快照、`0.2.0` 为下一发布版本，显式升级 helper `clientInfo`/`serverInfo` 版本（并文档化 host e2e `"1"` 策略），增加定向版本表面检查，如保留可选 mirror 的 `.github/workflows/release.yml`，在该 workflow 第一步运行 preflight 并移除 `--clobber` 让已发布 tag 重跑失败而不是覆盖产物（私人使用构建不依赖 release workflow）；文档说明 `v0.1.0` 为不可变历史快照。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`release: establish 0.2.0 identity and preflight changelog`。

### Task 8: Windows 可移植生成 MCP 层、可选 CI 矩阵与 wheel 冒烟

Blocked by: Task 2

Files: 修改 `agents_kit/mcp/launcher.py`、`agents_kit/mcp/render.py`、`agents_kit/gates/mcp.py`、`agents_kit/desired.py`、`agents_kit/adapters/common.py`、`templates/mcp-launch.py.tmpl`、`scripts/agents/mcp-launch.py`、`.agents/kit.lock`、`.mcp.json`、`.opencode/opencode.json`、`.github/workflows/ci.yml`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`docs/05-distribution.md`、`docs/zh-CN/05-distribution.md`、`docs/06-dev-workflow.md`、`docs/zh-CN/06-dev-workflow.md`、`docs/14-recipes-and-troubleshooting.md`、`docs/zh-CN/14-recipes-and-troubleshooting.md`、`CONSTRAINTS.md`、`CONSTRAINTS.zh-CN.md`、`.agents/rules/agentskit/constraints.md`、`tests/test_mcp.py`、`tests/test_governance_gates.py`、`tests/test_packaging.py`。

1. 编写失败测试：POSIX 与 Windows golden 生成/drift 在平台无关 launcher 调用或显式平台归一化上一致；CI 矩阵精确为 `3.8`、`3.11`、`3.13`、`3.14`；clean-venv wheel 安装冒烟运行 `--version`、`init`、`sync` 与 `check`；Windows cmd wrapper 有执行冒烟；Python 3.8 文档化为 legacy compatibility 并推荐 3.11+。
2. 运行：`python3 -m unittest tests.test_mcp tests.test_governance_gates tests.test_packaging`（本地确定性平台测试预期失败）。
3. 实现：使生成 MCP 层平台可移植或按平台归一化 drift；如生成的 launcher 调用变化则刷新模板/script/lock 并通过 `sync` 重生成已提交的 `.mcp.json`/`.opencode/opencode.json`（绝不手改），或明确保持现有调用形态；确认各 runner 的 3.8/3.14 setup-python 可用性并必要时固定 runner 版本；更新 README/MANUAL/docs/05/docs/06/docs/14/CONSTRAINTS/constraints 的 3.8 legacy 兼容、3.11+ 推荐与精确矩阵；如保留可选 mirror CI，则扩展其矩阵、wheel clean-venv 冒烟与 `.cmd` 冒烟；保持 `package-smoke` 确定性；私人使用验收不依赖 CI。
4. 再次运行聚焦测试（预期通过）。
5. 本地验证：`PYTHONPATH=. python3 -m agents_kit --repo . check --json` 与 `python3 scripts/run_tests.py --jobs 6`；仅在 owner 授权的可选 mirror CI 实际运行时可选记录 CI run URL/commit SHA（不要求）。
6. 仅在获授权时提交：`fix(mcp): make generated layer platform-portable and expand CI`。

### Task 9: 最小本地发布检查（私人使用范围）

Blocked by: Task 7, Task 8

Files: 修改 可选 `.github/workflows/ci.yml` 与 `.github/workflows/release.yml`（仅在保留时）、`docs/05-distribution.md`、`docs/zh-CN/05-distribution.md`、`docs/06-dev-workflow.md`、`docs/zh-CN/06-dev-workflow.md`、`tests/test_packaging.py`。

1. 编写失败静态测试/检查：保留 release preflight/版本检查；不包含 `--clobber`；如保留 CI/release workflow 则固定构建工具；不要求也不声称 attestation/SBOM/PyPI/受保护 environment/签名/外部 CI 证据步骤。
2. 运行：`python3 -m unittest tests.test_packaging`（新增 workflow 断言预期失败）。
3. 按 D-09 私人使用修订实现：保留本地价值发布检查（tag/version preflight、无 `--clobber`、使用 CI 时固定构建工具），移除/跳过公开发布来源证明/签名/PyPI/受保护 environment/canonical CI 要求，并文档说明构建为本地 `.pyz`/wheel + `SHA256SUMS`；可选 CI 仅作本地质量辅助。如保留 `.github/workflows/release.yml`，明确其仅作可选 mirror 工件范围（或通过文档/workflow_dispatch 限制 tag 发布），并同步更新 docs/05/README/ROADMAP/backlog/decisions。
4. 再次运行聚焦测试（预期通过）。
5. 本地验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`，如存在 workflow 则用可用工具检查 YAML。
6. 仅在获授权时提交：`ci(release): keep minimal local release checks`。

### Task 10: 使用保障证据真实性与 rollout 度量

Blocked by: Task 5, Task 7

Files: 修改 `scripts/agents/mcp-usage-report.py`、`templates/mcp-usage-report.py.tmpl`、`scripts/verify-mcp-host-e2e.py`、`tests/test_mcp_usage_report.py`、`tests/test_mcp_verify_helpers.py`、`docs/plans/2026-12-28-mcp-usage-assurance-host-e2e-evidence.json`、`docs/plans/2026-12-28-mcp-usage-assurance-rollout-baseline.json`、`docs/plans/2026-12-28-mcp-usage-assurance-rollout-record.md`、`docs/zh-CN/plans/2026-12-28-mcp-usage-assurance-rollout-record.md`、`docs/plans/2026-12-28-mcp-usage-assurance.md`、`docs/zh-CN/plans/2026-12-28-mcp-usage-assurance.md`、`docs/adr/0046-mcp-guidance-and-usage-audit.md`、`docs/zh-CN/adr/0046-mcp-guidance-and-usage-audit.md`、`docs/adr/README.md`、`docs/zh-CN/adr/README.md`、`.agents/memorys/decisions.md`、`CHANGELOG.md`、`CHANGELOG.zh-CN.md`、`docs/14-recipes-and-troubleshooting.md`、`docs/zh-CN/14-recipes-and-troubleshooting.md`、`docs/README.md`、`docs/zh-CN/README.md`、`README.md`、`README.zh-CN.md`、`.agents/memorys/status.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`。

1. 编写针对显式契约的失败测试/检查：host e2e 增加 `--owner NAME`（生成 `accepted` 必填；缺失 -> 退出 2 usage）与 `--date ISO8601`（可选覆盖，默认当前 UTC，始终写入），`accepted` 只接受 `instruction_evidence` 为 `instruction_entry` 或 `instruction_state` 且正整数 `instruction_evidence_count`，对 `*-empty`/`router-present-probe` 写入降级证据 `signoff.status: exit0_only`、`instruction_evidence: router_unverified`、`instruction_evidence_count: 0` 并以退出 1 断言失败（绝不 `accepted`）；校验精确降级值、`signoff.owner` 非空与 ISO date，并在 assurance plan CLI 契约与测试中记录 `--owner`/probe/date 行为；report 定义 `scope.project_sessions` 为 `[since, now]` 内 session 表按 `time_created` 过滤的去重项目 session 数（零调用 session 也计入；legacy 表无时间戳时使用文档化 fallback 并给出固定 warning `SESSION_TIMESTAMP_MISSING`；仅计数不含 ID）；skipped ratio 为 `(ROW_MALFORMED + ROW_TOO_LARGE) / 评估范围内读取的候选总行数`（零行 -> 0），`--max-skipped-ratio` 默认 0.01（`0..1`），超阈值产生 `SKIPPED_ROW_RATIO_EXCEEDED` 并强制 `trial_result=inconclusive`；report CLI 接受可选成对 `--rollout-start`/`--trial-end`（必须同时提供，缺一 -> 退出 2）与随该对必填的 `--owner`；请求 trial 评估时始终输出 `trial_result` `sufficient|inconclusive` 与排序后的 `trial_reasons[]`（`TRIAL_WINDOW_NOT_ELAPSED`、`SESSION_FLOOR_NOT_MET`、`SKIPPED_ROW_RATIO_EXCEEDED`、`OWNER_MISSING`），仅当 `now >= trial_end`、经过 >= 14 天、project_sessions >= 10、比例在阈值内且 owner 非空才 `sufficient`，否则 `inconclusive`；未提供 trial 参数时输出 `trial_result: null` 与 `trial_reasons: []`；report schema 1 新增字段（`scope.project_sessions`、`trial_result`、`trial_reasons`）在 PROTOCOL 文档化，破坏性形状变更需升 schema；2026-12-28 计划的 D-09 回归 fixture 覆盖零使用 -> `mcp disable` -> `sync` 与试运行门禁；当前证据 JSON 降级，baseline 的 54 会话声明通过 provenance 对齐或标记 unverified。
2. 运行：`python3 -m unittest tests.test_mcp_usage_report tests.test_mcp_verify_helpers`（预期失败）。
3. 实现 report 字段/参数/阈值与确定性 `trial_result` 及 fixture 测试、2026-12-28 计划 D-09 回归 fixture；更新 report schema 文档/PROTOCOL 与 docs/14 runbook（EN/zh）；强制 host e2e signoff allowlist 与确定性 date/owner 输入；当前证据 JSON 降级为精确 `exit0_only / router_unverified` 并如实备注；baseline JSON/rollout record 增加 provenance 或 unverified 标记并刷新记录的 SHA-256；将 `CHANGELOG.md`/`CHANGELOG.zh-CN.md` 的 `[Unreleased]`/`0.2.0` host e2e 行改写为 `exit0_only / router_unverified`（历史已发布段保持原样）；更新 ADR-0046/ADR 索引/decisions/README/计划状态，确保没有活跃行声称旧 `accepted`；将 report/template SHA 与 commit SHA 记为待 owner 授权提交后补充；保持模板与脚本字节一致。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`fix(mcp): make usage evidence and rollout measurement truthful`。

### Task 11: 内部名称脱敏、旧 provider 名称通用化与共享就绪卫生

Blocked by: Task 6, Task 7, Task 10

Files: 修改 `README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`docs/01-positioning.md`、`docs/zh-CN/01-positioning.md`、`docs/02-scenarios.md`、`docs/zh-CN/02-scenarios.md`、`docs/03-features.md`、`docs/zh-CN/03-features.md`、`docs/04-architecture.md`、`docs/zh-CN/04-architecture.md`、`docs/05-distribution.md`、`docs/zh-CN/05-distribution.md`、`docs/07-migration.md`、`docs/zh-CN/07-migration.md`、`docs/08-risks-decisions.md`、`docs/zh-CN/08-risks-decisions.md`、`docs/09-preset-landscape.md`、`docs/zh-CN/09-preset-landscape.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/13-configuration-reference.md`、`docs/zh-CN/13-configuration-reference.md`、`docs/14-recipes-and-troubleshooting.md`、`docs/zh-CN/14-recipes-and-troubleshooting.md`、`docs/plans/2026-12-28-memory-switch-cli.md`、`docs/zh-CN/plans/2026-12-28-memory-switch-cli.md`、`docs/plans/2026-12-28-mcp-usage-assurance.md`、`docs/zh-CN/plans/2026-12-28-mcp-usage-assurance.md`、`docs/plans/2026-12-28-mcp-usage-assurance-rollout-baseline.json`、`packs/NOTICE.md`、`packs/mcp/servers.json`、`agents_kit/render_docs.py`、`agents_kit/mcp/resolve.py`、`agents_kit/mcp/launcher.py`、`agents_kit/mcp/stamp.py`、`agents_kit/services/mcp.py`、`agents_kit/mcp/eligibility.py`、`templates/mcp-launch.py.tmpl`、`scripts/agents/mcp-launch.py`、`agents_kit/kit_templates.py`、`.agents/kit.lock`、`.agents/memorys/pitfalls.md`、`docs/adr/README.md`、`docs/zh-CN/adr/README.md`、`docs/adr/0001-narrow-scope-agents-kit.md`、`docs/zh-CN/adr/0001-narrow-scope-agents-kit.md`、`docs/adr/0003-keep-dot-agents-source-of-truth.md`、`docs/zh-CN/adr/0003-keep-dot-agents-source-of-truth.md`、`docs/adr/0017-built-in-preset-library.md`、`docs/zh-CN/adr/0017-built-in-preset-library.md`、`docs/adr/0019-packs-install-and-multihost-adapters.md`、`docs/zh-CN/adr/0019-packs-install-and-multihost-adapters.md`、`docs/adr/0020-multi-workspace-manifest.md`、`docs/zh-CN/adr/0020-multi-workspace-manifest.md`、`CHANGELOG.md`、`CHANGELOG.zh-CN.md`、`scripts/check-doc-links.py`、`tests/test_mcp.py`、`tests/test_mcp_guidance.py`、`tests/test_workspace.py`、`tests/test_packs_adapters.py`、`tests/test_governance_gates.py`、`tests/test_cli.py`。

1. 编写失败检查/测试，拆分为提交的确定性通用检查器与 owner 本地内部名称审计：提交的检查器扫描活跃 `.md`、`.json`、`.py`、`.sh`、`.cmd`、`.yml`、`.yaml`、`.toml`、`.ini`、`.cfg`、`.in` 文件中的绝对 `/Users/<name>/`、`/home/<name>/`、`C:\Users\<name>\` 与严格 RFC1918 IPv4 八位组（0-255，排除 `pixi.lock`，明确排除 `~/`、`/path/to`、`/tmp`、占位符 `<...>`）并加检查器测试；活跃文档/示例/当前计划/NOTICE/代码/配置/渲染器/launcher/测试不含匹配项及 Adjudication 8 判定为内部的旧 provider 名称；`local-mcap` 使用通用 project-provider 契约：将仅用于展示的旧 provider 元数据改为通用 `project` 或移除，描述不含旧名，仅保留 `scripts/agents/mcp-mcap.py` 作为默认候选（无旧 `3rdparty/<internal-provider>/...` fallback），并通过 resolve/launcher/stamp/eligibility/services 测试验证仅默认路径被探测；更新 `tests/test_mcp_guidance.py` 断言为通用 provider 文本；owner 本地清单审计使用私有 denylist 路径约定 `~/.cache/agents-kit/private-denylist.txt`（由 owner/maintainer 持有，绝不提交）；缺失时在任务/PR 记录中写入显式 `internal-name-audit: unverified` 状态/说明——提交测试不因缺私有输入失败；若 owner 日后重新决定公开发布或外部共享，该步骤需要 owner 审计或显式豁免。
2. 运行：`python3 scripts/check-doc-links.py` 与 `python3 -m unittest tests.test_mcp tests.test_mcp_guidance tests.test_workspace tests.test_packs_adapters tests.test_governance_gates tests.test_cli`（新增检查处预期失败）。
3. 如有利可按两个 slice 实现：(a) 活跃文档/示例/当前计划/NOTICE/历史 provenance 说明的脱敏扫描、baseline JSON home 路径脱敏或 provenance 注记（如变更则刷新 SHA-256）、通用检查器模式/测试，以及 `docs/07` 通用迁移步骤；(b) 在 `packs/mcp/servers.json`、渲染器 guidance、launcher 模板/script、`kit_templates.py`、`.agents/kit.lock`、测试中通用化 `local-mcap` provider 元数据/描述/默认候选，并在相应测试中补充 resolver/launcher/stamp/eligibility 默认路径探测与旧路径不存在断言，写 `0.2.0` 迁移说明（显式 `provider_path` 或将 provider 脚本迁移到 `scripts/agents/mcp-mcap.py`），同步 EN/zh 镜像；刷新 `.agents/kit.lock`/launcher 文件并重跑检查。
4. 再次运行聚焦检查（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`docs(hygiene): sanitize internal names and genericize local-mcap provider`。

### Task 12: 分发、打包元数据与 onboarding 打磨

Blocked by: Task 7, Task 8, Task 11

Files: 修改 `pyproject.toml`、`setup.py`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`docs/02-scenarios.md`、`docs/zh-CN/02-scenarios.md`、`docs/05-distribution.md`、`docs/zh-CN/05-distribution.md`、`docs/06-dev-workflow.md`、`docs/zh-CN/06-dev-workflow.md`、`docs/10-memory-architecture.md`、`docs/zh-CN/10-memory-architecture.md`、`tests/test_packaging.py`。

1. 编写失败测试：README/MANUAL 命令示例一致说明 `agents-kit` 与 `python3 -m agents_kit` 以及 Windows `py -3`；包元数据暴露项目 URL 且 classifiers 与 CI 矩阵一致；wheel 构建包含资产并可在干净环境运行。
2. 运行：`python3 -m unittest tests.test_packaging`（新增元数据/断言预期失败）。
3. 实现：增加 `[project.urls]` 与现代 license 元数据（仅在与固定 setuptools/Python 3.8 底线兼容时），同步 `setup.py` 与测试；对齐 classifiers 与 CI 矩阵；保持 wheel/pyz/MANIFEST 资产一致；将本地 source checkout 与离线 `.pyz`/wheel 构建 + `SHA256SUMS` 文档化为私人使用分发路径（不承诺公开 PyPI/`uvx`/`pipx`）；统一命令示例与 Windows 措辞；本任务不改 pre-commit 门禁（分层见长程计划 LR-2）。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`docs(dist): tighten packaging metadata and onboarding commands`。

## Batch 3: 架构与开放标准对齐

### Task 13: host 驱动生成、adapter 能力与 workspace MCP 聚合

Blocked by: Task 2, Task 8

Files: 修改 `agents_kit/desired.py`、`agents_kit/mcp/render.py`、`agents_kit/gates/mcp.py`、`agents_kit/adapters/__init__.py`、`agents_kit/adapters/base.py`、`agents_kit/adapters/common.py`、`agents_kit/adapters/opencode.py`、`agents_kit/adapters/codebuddy.py`、`agents_kit/adapters/qoder.py`、`agents_kit/adapters/project_mcp.py`、`agents_kit/adapters/render.py`、`agents_kit/gates/drift.py`、`agents_kit/services/check.py`、`agents_kit/model.py`、`agents_kit/workspace.py`、`agents_kit/config.py`、`agents_kit/services/sync.py`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`docs/04-architecture.md`、`docs/zh-CN/04-architecture.md`、`tests/test_packs_adapters.py`、`tests/test_desired_parity.py`、`tests/test_boundaries.py`、`tests/test_workspace.py`。

1. 编写失败测试：禁用 host 不会静默要求或生成其 MCP 输出（或显式声明 core-owned 默认层）；adapter `capabilities` 与实际支持 surface 一致且 `validate()` 在 check 路径中运行；host 特化由 adapter profile 承载；`aggregate_mcp` 保留 `allow_fetch` 与 raw schema-2 字段并定义合并优先级；`TargetSpec` 暴露 effective host 配置。
2. 运行：`python3 -m unittest tests.test_packs_adapters tests.test_desired_parity tests.test_boundaries tests.test_workspace`（预期失败）。
3. 实现 slice A（adapter 契约/验证）：真实 capabilities、`adapters/render.py`/check 路径中的 `validate()` 接线、host profile 行为；运行聚焦命令并在获授权时单独提交。
4. 实现 slice B（host 驱动生成与 workspace MCP 聚合）：host 驱动生成计划或显式 core-owned 输出、全 schema-2 字段聚合/合并优先级，以及完整 effective host config 输出；再次运行聚焦命令（预期通过）。
5. 验证：`PROTOCOL`/docs 镜像一致、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`refactor(adapters): validate capabilities and drive generation from hosts` 与 `refactor(workspace): preserve MCP fields in aggregation`。

### Task 14: MCP pin 强制校验、launcher/core 一致性与供应链加固

Blocked by: Task 3, Task 8, Task 11, Task 13

Files: 修改 `packs/mcp/servers.json`、`agents_kit/mcp/config.py`、`agents_kit/mcp/resolve.py`、`agents_kit/mcp/launcher.py`、`agents_kit/mcp/render.py`、`agents_kit/desired.py`、`agents_kit/services/sync.py`、`agents_kit/services/init.py`、`agents_kit/services/packs/lock.py`、`agents_kit/services/upgrade.py`、`agents_kit/kit_templates.py`、`templates/mcp-launch.py.tmpl`、`scripts/agents/mcp-launch.py`、`.agents/kit.lock`、`.mcp.json`、`.opencode/opencode.json`、`agents_kit/gates/mcp.py`、`agents_kit/gates/drift.py`、`agents_kit/i18n.py`、`docs/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md`、`docs/zh-CN/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md`、`docs/adr/README.md`、`docs/zh-CN/adr/README.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/13-configuration-reference.md`、`docs/zh-CN/13-configuration-reference.md`、`docs/14-recipes-and-troubleshooting.md`、`docs/zh-CN/14-recipes-and-troubleshooting.md`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`tests/test_mcp.py`、`tests/test_security_hardening.py`、`tests/test_upgrade.py`、`tests/test_governance_gates.py`、`tests/test_workspace.py`。

1. 编写失败测试：拒绝内置 `pkg` 覆盖与 `latest`/范围版本；pixi `pixi_env`/`task` 必须匹配 catalog 固定值；custom server 除非显式 `allow_fetch: true` 否则不 fetch；离线 opt-out 仍有效；通过差分 fixture 验证 core resolver 与生成 launcher 在合并/fetch/args 语义一致；具体 launcher 刷新策略被测试：默认 launcher 路径（`scripts/agents/mcp-launch.py/.sh/.cmd`）仅在缺失或匹配 kit 生成 header/已记录 `lock.files` 基线时视为 kit-template-managed；`packs install`/`upgrade` 刷新 kit-headed/已记录默认 launcher 并新增/更新 `lock.files`；无 kit header 的自定义 launcher 被保留并产生 `check` 告警（`MCP_LAUNCHER_CUSTOM`/`MCP_LAUNCHER_OUTDATED`）；`sync` 绝不覆盖 launcher；drift 校验已记录 launcher 哈希并对未登记的过期 kit-headed launcher 告警；init-only/未登记 legacy 项目有文档化迁移路径，旧内部 provider 路径永不被探测。
2. 运行：`python3 -m unittest tests.test_mcp tests.test_security_hardening`（预期失败）。
3. 实现内置 server 精确 catalog 匹配、custom server fetch 默认拒绝、core/launcher 共享语义或一致性强制、覆盖 init-only/自定义/未登记/不匹配 launcher 的具体刷新/迁移策略与 lock/drift 行为（如调用变化则通过 `sync` 重生成已提交 `.mcp.json`/`.opencode/opencode.json`）、旧 launcher 检测/刷新行为与自举 lock 刷新、ADR-0031 状态/修订行与 ADR 索引更新、文档更新，以及传递依赖限制文档化。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`fix(mcp): enforce catalog pins and custom fetch boundaries`。

### Task 15: 秘密导入与泄漏门禁、完整性开关、缓存产物校验与 helper 边界

Blocked by: Task 3, Task 4, Task 10, Task 13, Task 14

Files: 修改 `agents_kit/mcp/migrate.py`、`agents_kit/mcp/constants.py`、`agents_kit/mcp/catalog.py`、`agents_kit/services/adopt.py`、`agents_kit/services/cache.py`、`agents_kit/gates/mcp.py`、`agents_kit/runner.py`、`agents_kit/resources.py`、`agents_kit/kit_templates.py`、`agents_kit/i18n.py`、`.githooks/pre-commit`、`templates/agents-kit.shim.tmpl`、`templates/agents-kit.shim.cmd.tmpl`、`templates/mcp-launch.sh.tmpl`、`templates/mcp-launch.cmd.tmpl`、`scripts/agents/mcp-launch.sh`、`scripts/agents/mcp-launch.cmd`、`scripts/agents-kit`、`scripts/agents-kit.cmd`、`scripts/verify.sh`、`scripts/verify.cmd`、`scripts/build-release.sh`、`scripts/build-release.cmd`、`scripts/ecosystem-scan.sh`、`scripts/ecosystem-scan.cmd`、`scripts/run_tests.py`、`scripts/verify-mcp-e2e.py`、`scripts/verify-mcp-host-e2e.py`、`tests/_support.py`、`.github/workflows/ci.yml`、`.github/workflows/release.yml`、`tests/test_mcp_migration.py`、`tests/test_security_hardening.py`、`tests/test_mcp_verify_helpers.py`、`tests/test_packaging.py`、`tests/test_cli.py`、`tests/test_upgrade.py`、`tests/test_workspace.py`、`tests/test_packs_adapters.py`、`tests/test_memory_integration.py`、`tests/test_json_contracts.py`、`tests/test_run_tests.py`、`AGENTS.md`、`AGENTS.zh-CN.md`、`CONSTRAINTS.md`、`CONSTRAINTS.zh-CN.md`、`.agents/rules/agentskit/constraints.md`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`docs/05-distribution.md`、`docs/zh-CN/05-distribution.md`、`docs/06-dev-workflow.md`、`docs/zh-CN/06-dev-workflow.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/13-configuration-reference.md`、`docs/zh-CN/13-configuration-reference.md`、`docs/14-recipes-and-troubleshooting.md`、`docs/zh-CN/14-recipes-and-troubleshooting.md`、`SECURITY.md`、`SECURITY.zh-CN.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`。

1. 编写失败测试：`adopt --from-mcp/--from-opencode` 默认不导入 secret-like env 键/值且 `check` 扫描 `.agents/mcp.json`；`AGENTS_KIT_FORBID_DEV=1` 在所有消费点/wrapper 中拒绝 `AGENTS_KIT_ASSETS`、`AGENTS_KIT_MCP_CATALOG`、`AGENTS_KIT_CACHE` 与 `AGENTS_KIT_PYTHON`；缓存契约固定为 `<cache>/<version>/artifact-manifest.json`（schema 1：`{schema: 1, artifact, version, sha256, size, verified: true|false}`）：`install_cache` 除非 `--allow-unverified` 否则对照 sibling `SHA256SUMS` 校验源 `.pyz` 并原子写入 manifest（`verified: true` 或 `false`），shim 要求 `verified: true` 且产物 digest 匹配，存在 lock `artifact`/`sha256` 时也必须匹配，缺失/无效/未验证/不匹配时以退出 2 固定错误拒绝且无回退（未发布本地产物仍可直接用 python 运行而不经 shim）；源码 checkout 写入门禁分类独立于工具身份/banner：`tool.source` 保持 `dev|installed|locked`，增加内部/诊断 `source_checkout` 标记，写入门禁操作（`upgrade` apply/`--write-rejects`、写 lock 的 `packs install`、workspace upgrade 写入）在未设置 `AGENTS_KIT_ALLOW_UNRELEASED=1` 时拒绝（优先级：`FORBID_DEV` 仍拒绝覆盖 env 且不代表 allow；allow 仅允许这些源码 checkout 写入门禁操作），`tests/_support.py`/`run_tests.py` 为测试子进程授权，并有显式测试验证未设置时拒绝；验证 helper 在 EOF 时限制行大小与线程创建。
2. 运行：`python3 -m unittest tests.test_mcp_migration tests.test_security_hardening tests.test_mcp_verify_helpers tests.test_packaging tests.test_cli tests.test_upgrade tests.test_workspace`（预期失败）。
3. 如有利可按两个 slice 实现：(a) secret 导入/泄漏检测、`agents_kit/i18n.py` 中 EN/zh-CN 全部用户可见 CLI 文案与新 env 行为相关 docs/rules 更新、所有 env 消费点/wrapper（含 `.githooks/pre-commit`、`verify.*`、`build-release.*`、`ecosystem-scan.*`、`mcp-launch.*` 模板/script、shim 模板与 `kit_templates.py`）与文档化守卫；(b) 固定缓存 manifest 生产/消费契约与 shim 校验、`AGENTS_KIT_ALLOW_UNRELEASED=1` 源码 checkout 写入门禁分类的优先级/操作、授权未发布测试运行的 test helper/workflow 更新（含全部受影响测试文件）、受限 helper reader/线程复用、重复 pre-commit/wrapper 守卫统一，以及文档/协议更新。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`fix(security): close secret import and integrity boundaries`。

### Task 16: 统一 gate、workspace 一致性、marker 严格性与契约校验

Blocked by: Task 13, Task 15

Files: 修改 `agents_kit/services/check.py`、`agents_kit/services/workspace/check.py`、`agents_kit/gates/__init__.py`、`agents_kit/gates/drift.py`、`agents_kit/render_docs.py`、`agents_kit/config.py`、`agents_kit/runner.py`、`agents_kit/model.py`、`agents_kit/services/doctor.py`、`agents_kit/services/status.py`、`agents_kit/services/cache.py`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/13-configuration-reference.md`、`docs/zh-CN/13-configuration-reference.md`、`tests/fixtures/json_contracts/*.json`、`tests/test_governance_gates.py`、`tests/test_workspace.py`、`tests/test_json_contracts.py`、`tests/test_cli.py`、`tests/test_boundaries.py`、`tests/test_packaging.py`。

1. 编写失败测试：单项目与 workspace check 对同一 fixture 返回一致的共享 findings；畸形 marker 间距在 `check` 与 `sync` 中都失败；legacy targets 发出迁移 warning finding；JSON 输出遵循文档化的 additive-only 契约策略，新增字段落地时同步更新精确 fixture 类型断言并保持既有键类型稳定；`tool.source="locked"` 由 runner 自检测产生：解析自身产物路径（`sys.argv[0]`/`__file__`）；当位于 cache 根下时校验 Task 15 `artifact-manifest.json`、产物 sha256 以及存在时的 lock 字段——通过 -> `source="locked"`，无效/缺失/不匹配 -> `ConfigError` fail-closed 退出 2；cache 路径外保持现有 dev/installed/source_checkout 逻辑；畸形 lock/host/custom MCP 字段 fail-closed；doctor/status 报告 gates、drift、缓存新鲜度与工具/lock 版本兼容性；workspace/single 错误信封一致。
2. 运行：`python3 -m unittest tests.test_governance_gates tests.test_workspace tests.test_json_contracts tests.test_cli tests.test_boundaries`（预期失败）。
3. 实现统一 gate 注册表/workspace 检查上下文、严格 marker 处理、legacy warning、PROTOCOL/docs 中的 additive-only JSON 契约策略并更新 golden fixtures（测试保持精确顶层 fixture 类型，新增字段时同步更新并守护既有键稳定）、lock/host 校验、固定的 cache-manifest-backed locked 来源识别及其 fail-closed 测试，以及只读诊断。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`refactor(gates): unify check orchestration and contract validation`。

### Task 17: opt-in Claude Code 薄适配器

Blocked by: Task 13, Task 16

Files: 创建 `docs/adr/0048-claude-code-thin-adapter.md` 与 `docs/zh-CN/adr/0048-claude-code-thin-adapter.md`；修改 `docs/adr/README.md`、`docs/zh-CN/adr/README.md`、`docs/adr/0044-maintenance-mode-scope-governance.md`、`docs/zh-CN/adr/0044-maintenance-mode-scope-governance.md`、`docs/adr/0001-narrow-scope-agents-kit.md`、`docs/zh-CN/adr/0001-narrow-scope-agents-kit.md`、`docs/adr/0019-packs-install-and-multihost-adapters.md`、`docs/zh-CN/adr/0019-packs-install-and-multihost-adapters.md`、`agents_kit/adapters/__init__.py`、`agents_kit/adapters/render.py`、创建 `agents_kit/adapters/claude.py`、修改 `agents_kit/adapters/common.py`、`agents_kit/config.py`、`packs/targets/default.json`、`.agents/targets.json`、`.agents/memorys/backlog.md`、`.agents/memorys/pitfalls.md`、`.agents/memorys/status.md`、`tests/test_packs_adapters.py`、`tests/test_boundaries.py`、`tests/test_cli.py`、`tests/test_workspace.py`、`tests/test_model_guard.py`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`docs/01-positioning.md`、`docs/zh-CN/01-positioning.md`、`docs/03-features.md`、`docs/zh-CN/03-features.md`、`docs/04-architecture.md`、`docs/zh-CN/04-architecture.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/13-configuration-reference.md`、`docs/zh-CN/13-configuration-reference.md`、`docs/14-recipes-and-troubleshooting.md`、`docs/zh-CN/14-recipes-and-troubleshooting.md`、`.agents/memorys/decisions.md`。

1. 编写失败测试：将 `claude` 从 `DISABLED_FUTURE_KINDS` 移除，注册为默认禁用的 opt-in adapter，启用时计划 `.claude/skills`、`.claude/rules`、带只读权限降级的 `.claude/agents` 与指向 `AGENTS.md` 的 `CLAUDE.md` 桥接；遵守 forbidden paths 与 symlink 规则；既有 OpenCode/CodeBuddy/Qoder 行为不变；backlog/pitfalls/status 中占位声明被移除；历史 ADR-0001/ADR-0019 记录带 ADR-0048/ADR-0044 取代或 provenance 说明；默认 `forbidden_paths` 策略由 `tests/test_model_guard.py` 测试覆盖。
2. 运行：`python3 -m unittest tests.test_packs_adapters tests.test_boundaries tests.test_cli tests.test_workspace`（预期失败）。
3. 实现薄适配器与注册表/配置更新，协调默认 `.claude/skills` forbidden-path 策略并给既有项目迁移说明，ADR-0048 与 ADR-0044 修订/取代说明（ADR 文件与索引，并给历史 ADR-0001/0019 加 provenance 注记）、EN/zh-CN 文档、backlog/pitfalls 清理与 adapter 测试；Codex/Cursor 继续依赖原生读取，长尾宿主保持 rulesync/Ruler 桥接。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`feat(adapters): add opt-in Claude Code thin adapter`。

### Task 18: Agent Skills metadata expand-contract 迁移

Blocked by: Task 6, Task 7, Task 11, Task 16, Task 17

Files: 修改 `.agents/skills/` 下 8 个 workflow skill（`deliver-feature`、`review-change`、`debug-fix`、`refactor-architecture`、`ui-delivery`、`security-release`、`research-decide`、`docs-governance`）的 `SKILL.md`；修改 `packs/index.json`、`packs/README.md`、`packs/EVALUATION.md`、`packs/skills/README.md`、`agents_kit/gates/skills.py`、`agents_kit/pack_catalog.py`、`agents_kit/render_docs.py`、`agents_kit/cli/dispatch.py`、`agents_kit/cli/emit.py`、`.agents/kit.lock`、`.agents/memorys/status.md`、`docs/11-workflow-layering.md`、`docs/zh-CN/11-workflow-layering.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`tests/test_presets.py`、`tests/test_governance_gates.py`、`tests/test_packs_adapters.py`、`tests/test_cli.py`、`tests/test_workspace.py`、`CHANGELOG.md`、`CHANGELOG.zh-CN.md`。

1. 编写失败测试：workflow `tier`/`requires` 从标准 `metadata` 键读取并使用文档化字符串编码；旧顶层 `tier`/`requires` 仍可解析但产生弃用告警；profile closure 与 `packs info/install` 仍可解析；根 skills 索引工作流分组仍正常；非法 metadata 编码 fail-closed；`packs/index.json` 顶层 `tier`/`requires` 与 skill metadata 的 parity 映射（含 `skills/<name>` requires id）被测试；`tests/test_workspace.py` 中的现有 legacy fixture 更新为含预期告警；新 legacy warning code 被文档化。
2. 运行：`python3 -m unittest tests.test_presets tests.test_governance_gates tests.test_packs_adapters tests.test_cli tests.test_workspace`（预期失败）。
3. 实现新格式优先的双读与旧格式告警；将 8 个内置 workflow skill 迁移到 `metadata`；保留 `packs/index.json` 顶层 `tier`/`requires` 作为归一化 catalog 投影并与 skill metadata 做一致性检查（文档化编码与 `skills/<name>` 映射；不破坏 `pack_catalog`/`dispatch`/profiles 消费方）；skill 编辑后刷新 `.agents/kit.lock`；更新 `packs/skills/README.md` 与 `.agents/memorys/status.md`；文档化编码、legacy warning code 与 1.0 移除时间线；可选在开发者文档中说明用 `skills-ref validate` 校验内置 skills（不引入运行时依赖）。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`refactor(skills): migrate workflow metadata to the Agent Skills standard`。

## 延后项与解锁条件

- 私人使用范围：不计划公开 PyPI/uvx/wheel 发布与外部 CI 证据（长程 D-02/D-03）；本地构建/产物与 `SHA256SUMS` 为分发路径。
- 可选 CI 运行仅作本地质量辅助；不要求公开发布证据。
- MCP 远程 HTTP 配置支持（headers/OAuth/CIMD/tool annotations）：因为扩展 schema-2 配置契约，需要 owner 批准的 ADR；不要混入 pin 加固。
- pre-commit 门禁分层（默认快速检查 + pre-push 全量测试）：已在长程 D-05 裁决并安排 LR-2（不属于修复计划执行范围）；修复任务不得削弱现有 hook。
- 远程/共享 packs、独立 pack 版本、独立 pack 签名（发布 provenance/签名在私人使用 D-03 下不计划）、长尾宿主适配器与既有 rollout trial 决策：遵循 ADR-0044/backlog；trial 结果在 `2027-01-12T02:00:00Z` 且至少 10 个项目会话之前保持锁定，否则记为 `inconclusive` 且不禁用任何 server。

## 验收标准

- 每个任务的聚焦测试、`python3 scripts/run_tests.py --jobs 6`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json` 与 `python3 scripts/check-doc-links.py` 均以新鲜输出通过。
- 契约变更先落 ADR/PROTOCOL 的 EN 与 zh-CN 更新；生成文件由 `sync` 重现，不手工编辑。
- host e2e 证据真实：空 `*-empty`/router-fallback 证据或空 owner 不得标 `accepted`；rollout 决策遵守 14 天与 10 会话下限；ADR/README/decisions 状态行与证据 JSON 一致。
- 发布身份一致：版本 `0.2.0`、英文 CHANGELOG 含 zh-CN 镜像并注册 parity、preflight 通过、不可变 `v0.1.0` 不动、自举元数据/测试更新、本地发布检查不覆盖产物；不要求外部 CI 证据（仅在 owner 授权的 mirror CI 实际运行时可选记录）。
- 公开文档不含活跃内部名称（包括 Adjudication 8 判定为内部的旧 provider 名称）或环境秘密；`local-mcap` 使用通用 project-provider 契约且无旧默认路径/alias；历史 provenance 说明存在；公开契约名保持稳定。
- 任务按编号顺序执行；共享文件修改串行化，不假定并行 frontier 执行。
- 每次 owner 授权提交后工作树干净；没有明确 owner 授权不 push、不公开发布。
