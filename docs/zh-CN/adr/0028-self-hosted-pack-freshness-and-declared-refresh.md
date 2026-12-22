# ADR-0028：自举 pack 新鲜度检查与按声明刷新

- 状态：Accepted（2026-12-21，owner 指示；已由 ADR-0029 修订）
- 关联：[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0024](0024-self-hosting-pack-bootstrap.md)、[ADR-0025](0025-repo-audit-hardening.md)、[ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

本仓库通过把选中的内置预设（`rules/common` 与若干技能）从 `packs/` 物化到 `.agents/` 并在 `.agents/kit.lock` 记录账本来实现自举。物化副本是有意设计：`.agents/` 始终是 agent、adapter、`sync` 与 `check` 读取的唯一规范树，而 `packs/` 是面向消费方嵌入的预设库。但原 pack 账本只把已安装文件与记录时的 lock 快照比较，不与当前 pack 源比较。修改 `packs/` 下内容后，自举的 `.agents/` 副本会静默过期而 `check` 仍然通过，刷新时还需要手工重复完整 selector 列表。

## 决策

1. 保留 `.agents/` 中物化副本，不通过 symlink 或别名指向 `packs/`（会破坏规范源契约、文件系统守卫与跨平台分发）。把 `.agents/` 视为被消费的项目实例，把 `packs/` 视为上游预设源，由 pack 账本建立关联。
2. 扩展 drift 门禁（`check` 与 workspace 根检查）新增 `PACK_SOURCE_UPDATED` warning：当当前内置/checkout pack 内容与账本基线不同——且受管理文件磁盘内容仍等于基线，或本地覆盖的基线已落后——报告路径与 pack id。受管理文件的本地改动仍为 error（`DRIFT_PACK_MISMATCH`）。门禁保持只读且不依赖缓存。warning 不让 `check` 失败，消费方使用较旧 pack 快照时仍保持有效直到主动刷新。
3. 新增 `agents-kit packs install --declared`：从 `.agents/targets.json.packs` 声明的 pack id 解析选择（与位置 selector 互斥；未声明任何 pack 时退出 2）。不带 `--force` 时安全更新未修改的受管理文件、保留已记录覆盖并刷新其基线哈希、清理同 pack 陈旧记录；已有定制仓库自举可组合 `--adopt`，审查可组合 `--dry-run`/`--diff`。
4. 更新自举工作流与文档：自举使用 `packs install --declared --adopt`，修改 `packs/` 后刷新使用 `packs install --declared`；`packs install <selectors>` 行为保持不变。
5. 最小化整文件覆盖并自举全部 pack 能力：本仓库项目专属规则放到项目自有的本地规则包 `.agents/rules/agentskit/*.md`（不列入 `packs/index.json`），所有 pack 安装目录保持原样上游副本。本仓库通过自身 CLI 安装完整能力 profile（`packs install full --only rules,skills,agents,teams`），将全部 17 个规则包（105 个规则文件）、46 个技能、26 个角色卡与 10 个专家团物化到 `.agents/`（99 个声明的 pack id、187 个账本文件、零覆盖）；`sync` 将全部角色渲染到 `.opencode/agents/`，生成的 `AGENTS.md` 技能索引列出全部 46 个技能，使本项目内 AI 可使用全部内置能力。`memorys/*` pack 项保持为项目初始化模板，不覆盖仓库真实规范记忆。
6. 扩展 `status --json.lock.packs_health` 只读 pack 健康度：`total`、`clean` 计数以及 `stale`（未修改受管理文件落后于当前 pack 源）、`modified`（未记录为覆盖的本地改动）、`missing`、`overridden`、`override_source_updated`（覆盖基线落后于上游）路径列表；保留既有 `packs_selected`/`packs_file_count`/`packs_overridden` 字段稳定。
7. 当 `packs install` 使用 `--dry-run --diff` 时，若已记录覆盖对应的上游 pack 内容相对基线发生变化，额外输出本地覆盖到当前上游内容的只读 unified diff；不自动合并或覆盖。
8. 消费方对过期 pack 源保持 warning 不失败；本仓库自举测试断言 `packs_health` 无 stale/modified/missing/override-updated 条目且 `check --json` 零 findings，在不破坏消费方升级的前提下为自举 CI 提供强校验。

## 后果

- `packs/` 与自举 `.agents/` 之间的意外漂移可在 `check` 中看到；本仓库自举测试会因新鲜度 warning 或健康度不洁失败。
- 自举使用按声明刷新与原样 pack 副本，本地规则位于 `.agents/rules/agentskit/`；不新增子命令树、依赖，也不让 `sync` 写入 `.agents/`。
- 覆盖仅作为显式最后手段；被覆盖文件的上游变化可通过 `--dry-run --diff` 与 `packs_health.override_source_updated` 查看。
- pack `upgrade`/三方合并仍属后续工作；覆盖文件只刷新上游基线并保留本地内容。
