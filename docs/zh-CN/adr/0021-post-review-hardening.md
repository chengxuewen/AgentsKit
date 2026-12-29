# ADR-0021：评审后加固：生成层收敛、宿主契约与工作区语义

- 状态：Accepted（2026-12-21，非 owner 项由 owner 委托裁决）；根文档三 marker 生命周期与 MCP 指引/使用审计已由 [ADR-0046](0046-mcp-guidance-and-usage-audit.md) 修订；根 LICENSE 已由 [ADR-0023](0023-mit-license-adoption.md) 采用个人 MIT
- 关联：[ADR-0016](0016-self-governance-non-mcp-transition.md)、[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0020](0020-multi-workspace-manifest.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

对 2026-12-21 实现的多维度评审发现可复现缺口：历史生成宿主产物不会清理或报错；OpenCode/CodeBuddy adapter 落后 2026 宿主文档（OpenCode v2 `permissions` 数组；CodeBuddy `.md` + `paths` 块列表）；源树 symlink 会被读取并复制到源外；workspace sync 可通过配置宿主目标路径写入 child `.agents/`；workspace 成员门禁忽略继承技能且 `workspace list` 在聚合冲突时仍报 `valid: true`；`kit.lock.packs.files` 只写不校验；`--force` 在不可强制 symlink 冲突时仍可能部分写入；技能二进制/可执行资产失败或丢失可执行位；根 AGENTS marker 仍手工；嵌套报告会跳过相邻目录；配置类型强制宽松；cache 安装默认接受无校验产物。

## 决策

采纳以下防护（破坏性生成层变更仅要求消费者重新生成宿主产物）：

1. **生成层收敛**：`check`/`workspace check` 对不再有 `.agents/` 源对应的 kit 生成产物报 `ADAPTER_STALE`（带头部注释的文件、带 marker 的技能目录、受管软链）；`sync`/`workspace sync` 通过显式 `--prune` 清理，默认不删除。复制技能目录带 `.agents-kit-generated` 标记；`PlannedFile` 支持 bytes/mode，workspace 聚合保留二进制与可执行位。
2. **宿主契约修复**：OpenCode 角色卡输出 v2 原生 frontmatter（`permissions` 有序数组，`action: edit|shell` + `effect: deny`，不再透传 v1 `permission`/`tools`；省略 `model: inherit`）。CodeBuddy 规则输出 `.codebuddy/rules/**/*.md`，带 `description`/`alwaysApply` 与块列表 `paths`（不再 `.mdc`/`globs`）。Qoder 保持 `.qoder/rules/**/*.md` 保留 frontmatter。不支持的 host/surface/delivery 组合与缺失的 OpenCode `instructions[]` 字面路径给 warning 而非静默跳过；rules/agents 转换面仍拒绝 symlink 投递。
3. **源树与写入边界**：adapter/workspace 源遍历拒绝并绝不跟随 symlink；workspace validate 报 `WORKSPACE_SYMLINK_SOURCE`。workspace sync 拒绝任何落入非 root 成员子树的计划路径。manifest 路径重复按大小写不敏感检测；parent 非目录祖先生成 `WORKSPACE_PARENT_NON_ANCESTOR` warning。
4. **工作区语义一致**：成员 `skills` 门禁使用 edge-local 解析视图中的继承技能名；`workspace list` 纳入聚合冲突/MCP findings，使 `valid` 与 `validate` 一致；成员解析 MCP origins 遵循 edge-local `inherit`。根聚合语义保持 ADR-0020（全部成员自身源参与聚合；`inherit` 影响节点本地解析视图/查询）。`workspace check` 复用根 marker 内容/配对、lock/pack 账本、MCP secret/legacy 与 adapter stale 检查。
5. **Packs 完整性**：`check` 校验 `kit.lock.packs.files` 哈希（`DRIFT_PACK_FILE_MISSING`/`DRIFT_PACK_MISMATCH`）；拒绝 index 重复 id；pack 目标须匹配 kind 前缀且不能覆盖保留配置/lock 文件；重装同 pack 时清理陈旧账本记录；拒绝跨 pack 覆盖；`--force` 永不覆盖 symlink/目录冲突，存在任何冲突即 fail-closed 不写任何文件；冲突提示不再无条件建议 `--force`。
6. **根文档渲染**：`sync`/`workspace sync` 从 `.agents/` 确定性渲染已存在 `AGENTS.md`/`AGENTS.zh-CN.md` 的 `agents-skills`/`agents-memory` 区域（技能描述 + 记忆摘要），保留 markers 外内容。`drift` 在内容漂移时报 `DRIFT_MARKER_CONTENT`。
7. **配置、frontmatter 与工具**：`targets.json` 严格校验布尔 `enabled`、字符串数组 `surfaces`/`packs`/`forbidden_paths` 与合法 `delivery` surface/mode。frontmatter 解析支持块标量与简单嵌套 map；skills 门禁校验可选规范字段并对风险 `allowed-tools`/过长正文告警。`--json` 致命错误输出结构化 JSON 错误对象。`dev install-cache` 除非 `--allow-unverified`，否则要求同级 `SHA256SUMS`。pre-commit 尊重 `AGENTS_KIT_PYTHON` 与 Python >=3.8。`pyproject.toml` 版本取自 `agents_kit.__version__`。
8. **待 owner 决策与延后项**：根 `LICENSE`/开源策略在裁决时为 owner 决策（已由 ADR-0023 采用个人 MIT）。公共 release/签名/上传、远程共享 packs、`upgrade`/三方合并、`workspace init/adopt`、`packs list/info`、Claude/Cursor/Codex 扩展仍留在 backlog（文档中英文 parity 由 `scripts/check-doc-links.py` 校验，提交范围 lint 由 `scripts/commit-lint.py --range` 校验）。

## 后果

- 现有消费者需重新生成宿主产物（OpenCode v2 permissions；CodeBuddy `.md` 规则），可能需要 `sync --prune` 清理陈旧产物；`check` 现会对陈旧生成产物与 pack 账本篡改失败。
- workspace 校验与继承语义、单项目门禁一致；子成员保持严格只读。
- 不引入新运行时依赖或并行配置树；`.agents/` 仍是唯一真源。
