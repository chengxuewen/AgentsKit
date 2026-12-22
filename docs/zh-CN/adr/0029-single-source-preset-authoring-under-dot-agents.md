# ADR-0029：在 `.agents/` 下保持预设内容单源编写

- 状态：Accepted（2026-12-21，owner 指示；修订 ADR-0028）
- 关联：[ADR-0003](0003-keep-dot-agents-source-of-truth.md)、[ADR-0012](0012-packaging-resource-embedding.md)、[ADR-0017](0017-built-in-preset-library.md)、[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0024](0024-self-hosting-pack-bootstrap.md)、[ADR-0028](0028-self-hosted-pack-freshness-and-declared-refresh.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

ADR-0028 让本仓库全量自举 pack 能力后，`.agents/` 与 `packs/` 同时保存了同一批 187 个内置规则/技能/角色/专家团文件（各约 930 KB）。物化副本模型对消费方安全，但让编写仓库本身重复臃肿。Owner 要求除记忆模板外，所有内容在 `.agents/` 下保持单一真源（项目记忆 `.agents/memorys/` 是状态，`packs/memorys/` 是初始化种子），同时对消费方保持稳定的嵌入 `packs/...` 资产契约。

## 决策

1. 本仓库以 `.agents/` 作为所有治理内容的唯一规范编写源：内置规则包（17 个规则包、105 个文件）、46 个技能、26 个角色卡、10 个专家团，加上项目专属 `.agents/rules/agentskit/` 与本地 `.agents/agents/maintainer.md` 角色。移除 `packs/` 下重复的内容树。
2. `packs/` 保留为薄目录/分发层，不含重复内容：`index.json`、`profiles/`、`targets/default.json`、`mcp/servers.json`、`memorys/` 模板、`optional/`、分类 README、`NOTICE.md` 与 `EVALUATION.md`。项目记忆保留在 `.agents/memorys/`；记忆模板保留在 `packs/memorys/`，因为它们是初始化种子而非项目状态。
3. 保持消费方稳定的逻辑 pack 契约。`agents_kit/resources.py` 在编写 checkout 中将逻辑 `packs/{rules,skills,agents,teams}/...` 解析到 `.agents/...`（`packs/index.json`、profiles、targets、MCP catalog、记忆模板等直接文件仍保留在 `packs/` 下）。`AGENTS_KIT_ASSETS` 覆盖与包内嵌入资产继续使用完整逻辑 `packs/` 布局。
4. 发布构建时组装资产。`scripts/build_release.py` 与 `setup.py` 通过 `resources.iter_asset_files()` 将薄 `packs/` 元数据/模板层、`templates/` 与按 `packs/index.json` 引用的 `.agents/` 内容合并进包内 `_assets/packs/` 树。仅本地文件（`agents/rules/agentskit/*`、`agents/agents/maintainer.md`）绝不进入内置 packs。打包测试断言完整逻辑资产一致并排除本地文件。
5. 自举行为保持一致：本仓库的 `packs install --declared` / `kit.lock` 账本仍然有效且幂等（99 个声明 pack / 187 个文件、零覆盖、`packs_health` 干净），但读写同一规范 `.agents/` 路径。修改预设内容只需在 `.agents/` 改一次；不引入 symlink 或运行时重定向。消费方升级 kit 后，嵌入 pack 源与安装账本基线不同时仍通过 `PACK_SOURCE_UPDATED` warning 提示。
6. 项目专属规则与本地角色保持独立于内置 pack 条目（不列入 `packs/index.json`），使 checkout 解析与发布组装只包含按索引声明的内置内容。

## 后果

- 编写仓库中预设内容只有 `.agents/` 一份；`packs/` 从约 211 个内容/元数据文件缩减为约 24 个目录/模板文件，消除约 930 KB 重复树，同时发布产物继续保留精确的消费方资产路径。
- 一次编辑同时更新本仓库自举的预设内容与未来发布构建；`sync`/`check` 继续只以 `.agents/` 为唯一规范树。
- Checkout 资源查找有明确文档化的逻辑到编写源映射；安装产物仍内嵌完整逻辑 `packs/` 树，消费方行为与 `AGENTS_KIT_ASSETS` 覆盖不变。
- 记忆模板是刻意保留的例外（`packs/memorys/` 模板 vs `.agents/memorys/` 项目状态）；pack `upgrade`/三方合并仍属后续工作。
