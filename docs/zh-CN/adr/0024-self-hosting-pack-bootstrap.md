# ADR-0024：带显式本地覆盖记录的自举预设安装

- 状态：Accepted（2026-12-21，owner 指示；已由 ADR-0028 修订）
- 关联：[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0021](0021-post-review-hardening.md)、[ADR-0022](0022-adjudication-walkthrough-and-repo-audit-skills.md)、[ADR-0028](0028-self-hosted-pack-freshness-and-declared-refresh.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

本仓库在 `.agents/targets.json.packs` 声明了预设 pack，但没有 `.agents/kit.lock` 账本；`rules/common` 只有 4 个文件（其中 3 个是 AgentsKit 自定义规则），`self-governance` 技能也是本地定制版。对仓库自身执行 `packs install rules/common` 会冲突而无法自举，项目因此无法享受自己的 packs 安装流程；`check` 也未把 `targets.json.packs` 声明与账本关联。

## 决策

1. 新增 `packs install --adopt`：已存在但内容不同的普通文件记录为显式本地覆盖而非冲突（也不擅自覆盖），同时安装缺失的 pack 文件并跳过相同文件。覆盖文件的 lock 记录为 `{sha256: <pack 基线>, pack, overridden: true}`。symlink/目录与跨 pack 冲突仍不可强制，fail-closed 不写任何文件；`--force` 显式用上游 pack 内容替换覆盖并清除标记。
2. `kit.lock` pack 账本校验/保留 `overridden`；`drift`/workspace lock 检查校验非覆盖 pack 文件哈希并跳过已记录覆盖（本地规范源仍可编辑）。当存在 pack 账本时，若 `targets.json.packs` 声明的 id 不在 `kit.lock.packs.selected`，给 `PACK_DECLARATION_MISSING` warning。
3. 使用自己的 CLI 自举本仓库：对本仓库声明的 packs 执行 `packs install --adopt`（`rules/common`、`skills/repo-audit`、`skills/self-governance`、`skills/doc-audit`、`skills/adjudication-walkthrough`），提交 `.agents/kit.lock`、补齐缺失的 19 个通用 `rules/common` 文件，保留 3 个定制规则与本地 `self-governance` 技能作为显式覆盖（`commit-message.md` 仍为项目本地额外文件）。
4. 增加 adopt/override/force 回归测试与仓库自举测试（校验 lock/声明/哈希一致）；在 README/MANUAL/PROTOCOL/memory 记录自举方式。

## 后果

- AgentsKit 现真正自举使用 `packs install`（含 rules/common 与 skills）；项目本地定制被显式记录、可审计且不会被意外覆盖。
- 消费方也可渐进采用已有定制仓库；默认 `packs install` 仍不带 `--adopt` 保持冲突安全，未来 `upgrade`/三方合并可基于记录基线与覆盖标记演进。
- 不改变运行时依赖或 CLI schema 破坏；在三方合并落地前，`--force` 仍是显式重置为上游内容的路径。
