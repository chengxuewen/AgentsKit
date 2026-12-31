# 03 · 功能模块与范围

[English](../03-features.md) | 简体中文

## 功能全景

| 模块 | 职责 | MVP | 后续 |
|---|---|---|---|
| 模板包（packs） | 精选内置预设：22 个通用规则 + 16 个语言/领域规则包（105 个规则文件）、58 个技能（8 个薄工作流入口技能 + 50 个专项技能，ADR-0037）、27 个带输出/停止契约的专家角色、10 个带停止/交接元数据的声明式专家团、6 个记忆模板、`index.json`、6 个引用闭合 profiles（含面向单人六阶段流程的 `product-delivery`）、optional 命名空间策略、MCP pin 目录与默认 targets（见 [packs/README.md](../../packs/README.md)）；`packs list`/`packs info` 提供只读目录/闭包/文件查看；`packs install` 可把 profile/pack 物化到 `.agents/` 并维护冲突安全账本，同时传递展开工作流 `requires` 专项包；`--declared` 刷新 `targets.json` 中声明的 packs；`--adopt` 记录显式本地覆盖；`--dry-run --diff` 展示覆盖与上游变化差异；pack 源新于物化副本/覆盖基线时 `check` 报 `PACK_SOURCE_UPDATED` warning；`status --json.lock.packs_health` 分类 clean/stale/modified/missing/overridden/override_source_updated/source_unavailable；项目专属规则位于 `.agents/rules/agentskit/`；本仓库在 `.agents/` 单源编写内置规则/技能/角色/专家团内容，`packs/` 保持薄目录/profiles/模板/元数据，发布构建以 fail-closed 源/symlink/index 校验组装完整逻辑 `packs/` 资产（ADR-0024/ADR-0028/ADR-0029/ADR-0030） | ✅ | pack 独立版本/optional 与领域包内容 |
| 脚手架 | `init` 生成 `.agents/` 配置（`targets.json`、`mcp.json`、本地覆盖示例）、launcher 文件与已声明的初始规则包，并确保 `.gitignore` 忽略 `.cache/agents-kit/`；`--with-hooks` 写入可执行 `.githooks/pre-commit`（已存在时拒绝覆盖）；`--with-root-docs` 生成带生成标记的最小根 `AGENTS.md`（已存在时拒绝覆盖）；根文档/宿主配置由 `sync` 生成或更新 | ✅ | 更多语言包 |
| 迁移 | `adopt --check/--write` 识别旧 targets 路径与 schema；`--from-opencode`/`--from-mcp` 将未登记生成 MCP 条目导入 schema 2 `.agents/mcp.json` | ✅ | 旧脚本清理建议 |
| 多工作区 | 显式 `.agents/workspace.json` manifest（`members/parent/inherit`）、`workspace init` 根引导、默认只读的发现式 `workspace adopt --check/--write`（确定 id/父级、默认全继承、跳过 symlink 源、不覆盖）、`workspace lock` 根 `.agents/workspace.lock` 快照、跨已初始化成员的显式原子 `workspace upgrade`（纯源跳过、不完整阻塞、事务回滚、工作区前缀 `.rej`）、显式 `workspace promote-memory`（默认规划、幂等 merge / 强制 copy、冲突 fail-closed、带 guard 仅写目标记忆）、`workspace check` 成员 lock/pack 漂移与账本校验、fail-closed 校验、根拥有的聚合生成层、本地记忆 + 只读祖先摘要、继承感知 `workspace list/validate/check/sync`、子成员写入隔离、源 symlink 拒绝、`sync/workspace sync --prune` | ✅ | 上游 AGENTS worker 协调 |
| 渲染引擎 | `.agents/` → 各宿主 Generated Layer，幂等确定性 | ✅ | 更多 adapter |
| 宿主适配 | `opencode`（原生 skills + v2 `permissions` agents）、`project`（`.mcp.json`）、`codebuddy`（rules `.md` + `paths`/skills/agents）、`qoder`（rules/skills/agents）；可配置 `delivery`（`native\|copy\|symlink`）；源 symlink 拒绝 | ✅ | Claude/Cursor/Codex 交给 rulesync/ruler |
| 门禁 | drift、skills、rules、memory、mcp、nested | ✅ | `--strict`、报告格式扩展 |
| 状态/诊断 | `status --json`、`doctor` | ✅ | Orca 只读面板消费 |
| 升级 | `upgrade --to VERSION [--dry-run] [--write-rejects] [--json]`、packs 与已映射 `lock.files` 模板的 lock 哈希三方规划/写入、持久化事务日志/回滚、覆盖/冲突/版本计划（ADR-0039） | ✅ 规划/写入/显式 `.rej` 已实现（已知模板目标已映射；`packs install` 记录匹配模板；可捕获失败回滚与崩溃日志；未知 `lock.files` 路径 fail-closed） | 远程 packs |
| 崩溃恢复 | `.cache/agents-kit/transaction/` 仓库内持久化预写事务日志（首次修改前 fsync 备份 + active/committed 清单）、默认只读的 `recover [--write] [--json]` 校验恢复/清理与损坏 fail-closed、`check`/workspace check 的 `TRANSACTION_JOURNAL_PENDING`/`INVALID` findings（ADR-0043） | ✅ 已实现 | 并发写入协调、自动恢复钩子 |
| Git 集成 | `check --staged`、`check/sync --worktrees`、子模块 P-mode | ✅ `--nested`/P-mode/`--staged`（临时索引快照）与 `check/sync --worktrees` 已实现；`-v/--verbose` 诊断 | 更深入 worktree 编排 |
| 分发/覆盖 | 版本产物、缓存、离线 wheel/vendor、dev 覆盖、`FORBID_DEV` | ✅ | `dev-remote.sh`、自动发布 |
| 本地化 | CLI 消息/帮助 + 文档支持英文（默认）与 zh-CN | ✅ | 更多语言 / locale 感知种子包 |
| MCP 生命周期 | schema 2 内置目录（4 项）、`.agents/mcp.json` schema 2 选择/覆盖/自定义条目、带 fetch 模式的 `mcp list/status/enable/disable`、`init --mcp`、launcher 分发（默认离线：项目本地安装/离线预检；`allow_fetch: true` 才允许拉取，`AGENTS_KIT_MCP_OFFLINE=1` 强制离线）、`.mcp.json` + OpenCode V1/V2 `mcp_format` 渲染（默认 V2，读取 JSONC 且含注释重写 fail-closed）、未登记条目 fail-closed sync + `adopt --from-*` 导入/`--force`、`mcp` 门禁；兼容读取与迁移旧 schema 1；根 `agents-mcp` 指引 router 与独立只读使用报告/rollout（[ADR-0046](adr/0046-mcp-guidance-and-usage-audit.md)、[docs/14 配方](14-recipes-and-troubleshooting.md#mcp-使用报告只读咨询性)） | ✅ | 参考 MSRCS `mcp-cli` 的 setup/sync/index；更丰富探测 |
| 记忆 | 冷 `.agents/memorys/*.md` 规范模板 + 存在/非空门禁；可选 `targets.json.memory` 后端选择（默认 `basic-memory`，支持 `reme`、`sqlite-fts5`、`markdown`、`none`），`init --memory`、派生 MCP 服务器条目 + 极短 `AGENTS.md` router、缓存资产（Basic Memory 镜像或带 stdio MCP `serve` 的 stdlib sidecar）；可选 `memory_lint.profile=structured` 检查 ID/分块/索引/引用/大小/证据/摘要；改配置 + `sync` 切换；无 memory 子命令树、核心无引擎（ADR-0026/ADR-0027/ADR-0052，[10-memory-architecture.md](10-memory-architecture.md)） | ✅ | 更多外部引擎评估（Mem0/Graphiti/Cognee/Letta）；共享 `.agent-memory` 小实验（独立评估） |
| 外部生态扫描 | 仓库工具：`scripts/ecosystem_scan.py`（模块位于 `scripts/ecosystem_scanner/`）+ 包装脚本 + `.agents/ecosystem-sources.json` 确定性扫描外部技能/Agent 仓库（revision/license/插件信号/技能、角色、专家团、规则、脚本、文档/风险模式/基于本目录与别名的重叠）并输出 git-ignored JSON/Markdown 报告；支持 `--offline`/`--strict`；配合 `ecosystem-scan` skill 工作流与外部定期调度；不执行抓取代码、不新增核心 CLI/网络/daemon（ADR-0035） | ✅ | 可选 packs / 结合 Agent 工作流的更丰富语义评分 |
| TUI/WebUI | 无 | ❌ | 可选 Orca 只读面板 |
| MCP 网关/LSP bridge/存储引擎/锁/租约 | 无 | ❌ | 不计划 |

---

## MVP 必须交付

1. `agents-kit init --languages ... --hosts opencode,project [--mcp ...]`：生成 MCP 完整骨架，Python 3.8+ 可运行（显式 4 项 + 跨平台 launcher 核心 `scripts/agents/mcp-launch.py` 及 `.sh`/`.cmd` 包装）。
2. `agents-kit sync`：渲染 MCP `.mcp.json` 与 OpenCode `mcp`（默认 V2/V1 策略/JSONC 兼容，未登记默认 fail-closed 除非 `--force`；保留非 MCP 键）、启用宿主 adapter 输出（OpenCode v2 agents、CodeBuddy `.md` rules/skills/agents、Qoder rules/skills/agents）与根 AGENTS marker 区域，执行只读权限降级；支持 `--prune` 清理陈旧产物；幂等。
2a. `agents-kit packs list`/`packs info`：只读目录列表/过滤与 profile/pack 详情（闭包、被依赖、所属 profiles、解析文件）；`agents-kit packs install`：从逻辑 `packs/` 资产（编写 checkout 取 `.agents/` 单源；发布产物取组装嵌入的 `packs/` 树）物化所选 profile/pack id（或使用 `--declared` 选择 `targets.json` 中声明的全部 id）到 `.agents/`，更新 `targets.json.packs` 与 `kit.lock` pack 账本，冲突安全；`--adopt` 将已有差异文件记录为显式 `overridden: true` 覆盖并安装缺失 pack 文件；`--dry-run --diff` 还会为上游已变化的覆盖显示上游与本地差异；`check` 对过期物化副本/覆盖基线报 `PACK_SOURCE_UPDATED` warning，使用 `packs install --declared` 刷新；`status --json` 增加只读 `lock.packs_health`（clean 计数与 stale/modified/missing/overridden/override_source_updated/source_unavailable 路径）；`packs install` 遵循 `targets.forbidden_paths`。
3. `agents-kit check`：只读校验生成层漂移、技能/规则/记忆/MCP 基础规则；退出码 0/1/2。
3a. `agents-kit mcp list/status/enable/disable`：只读查看 catalog/选择/依赖/一致性，以及仅改配置的启停。
4. `agents-kit status --json`、`doctor`。
5. 统一 `.agents/targets.json` schema 3 与 `.agents/kit.lock`。
6. `agents-kit adopt --check` 识别 4 种旧 targets 路径与 `targets[]`/`hosts[]`。
7. 分发与覆盖协议：dev 覆盖环境变量、`FORBID_DEV` 拒绝、缓存安装、自包含发布构建脚本。
8. 测试：标准库 unittest；至少一个 fixture 覆盖 P-mode 与生成漂移拒绝。

## 后续按需

- 按需接入 `claude`/`cursor`/`codex` 契约 adapter；远程签名 packs。
- kit 未创建/未匹配模板的自动 `lock.files` 跟踪（已有映射条目可通过 `upgrade` 升级）。
- MCP pin/launcher 探测与 setup 扩展（参考 MSRCS `scripts/gate-mcp.py`、`scripts/mcp-cli.py`），kit 不做 MCP 网关或自动安装。
- 个人全局技能安装（Superpowers 式 `agents-kit user install`，可选）。
- Orca 插件只读状态面板（读取 `status --json`）。

## 明确放弃 / 不计划

- Rust 重写（保留为未来可选，若需单二进制分发再评估）。
- Ratatui TUI、WebUI、静态导出、daemon。
- 核心内捆绑 Basic Memory/ReMe 代码或任何记忆引擎（仅通过 `targets.json.memory` 外部 MCP 后端接入，ADR-0026/ADR-0027）、OKF/MIF/UMP/OMP 标准、SQLite 写锁、租约、inbox/accept、content_hash、JSONL 审计。
- MCP 网关（mcphub/Argus）、LSP bridge、lsp-cli。
- 自研 Claude Code / Cursor / Codex 适配器（实际未使用；且现有仓库 `forbidden_paths` 禁止 `.claude/skills`、`.cursor/skills`）。
- cdylib 插件扩展、跨主机迁移。
