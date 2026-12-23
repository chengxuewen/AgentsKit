# ADR-0042：工作区升级与锁账本

- 状态：Accepted（2026-12-23，ADR-0020/ADR-0039/ADR-0041 工作区 backlog 后续）
- 相关：[ADR-0020](0020-multi-workspace-manifest.md)、[ADR-0039](0039-upgrade-plan-and-3way-contract.md)、[ADR-0041](0041-workspace-memory-promotion.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[docs/zh-CN/12-cli-reference.md](../12-cli-reference.md)

## 背景

多工作区成员的 `.agents/kit.lock` 与 pack 账本此前只校验根成员：`workspace check` 复用根 lock/pack 漂移检查，`upgrade` 只升级单个项目根。因此包含已初始化子成员的工作区可能混用 kit 版本或存在子成员 pack 账本漂移而缺少工作区级账本，也没有显式命令跨所有已初始化成员以原子方式规划/应用升级。默认工作区命令必须保持子成员树只读；任何子成员写入都需要显式、带 guard 的命令。

## 决策

1. **根工作区锁账本。** 新增 `agents-kit workspace lock [--write] [--json] [--repo PATH]`。先校验工作区 manifest 无错误，再构建根 `.agents/workspace.lock`（schema 1），包含 `schema`、`kit_version`（运行中 kit 版本）、`manifest_sha256`（`.agents/workspace.json` 字节）与有序 `members[]`：`{id, path, lock_path, lock_present, lock_sha256, kit_version}`，由各成员 `.agents/kit.lock` 派生。纯源成员（或非普通/缺失成员锁）记录 `lock_present: false`、`lock_sha256: null`、`kit_version: ""`；成员锁格式/内容非法时 fail-closed（退出 2）。命令默认只读规划（`would_write`，`written: []`）；`--write` 仅通过带 guard 的事务 `RenderPlan` 写入根 `.agents/workspace.lock`（遵循根 `forbidden_paths`）。JSON 返回 `repo`、`lock_path`、`write`、`kit_version`、`manifest_sha256`、`members`、`would_write`、`written`。账本只是根簿记，不是第二事实来源；成员锁仍是权威。
2. **工作区锁与成员账本校验。** `workspace check` 在 `.agents/workspace.lock` 存在时校验它（没有账本的旧工作区仍有效）：格式/schema/类型错误报告 `WORKSPACE_LOCK_INVALID`；manifest 摘要或成员列表变化报告 `WORKSPACE_LOCK_STALE`；成员 `lock_path`/`lock_present`/`lock_sha256`/`kit_version` 不一致报告 `WORKSPACE_LOCK_DRIFT`（路径为成员锁路径）。完整/根检查执行这些 findings；`--node` 成员检查还会执行非根成员现有 lock/pack 账本漂移与 pack 声明检查，finding 路径带工作区前缀。
3. **工作区升级命令。** 新增 `agents-kit workspace upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json] [--repo PATH]`。先校验工作区 manifest 与聚合/MCP 检查，按单项目 `upgrade` 相同方式断言 `--to` 匹配运行中 kit 基础版本，并对每个同时拥有 `.agents/targets.json` 与 `.agents/kit.lock` 的成员按同一基于哈希的三方契约规划（packs + 已映射 `lock.files` 模板目标）。两者都缺失的成员列入 `skipped`（纯源）；只有其一的成员列入 `blocked` 并使规划/写入 fail-closed（退出 1、零写入）。dry-run 只读且允许 dev 模式（`dev_mode: true`）；写入与 `--write-rejects` 需要正式非 dev kit；`--write-rejects` 与 `--dry-run` 同时使用退出 2。
4. **聚合规划/写入输出与原子性。** JSON 含 `schema`、`dry_run`、`repo`、`manifest`、`workspace_lock_path`、`tool_version`、`target_version`、`dev_mode`、`ok`、`members[]`（已规划成员保留单项目规划字段并加 `id`/`path`/`status`；skipped/blocked 报告 reason 与零计数）、`skipped[]`、`blocked[]`、聚合 `actions[]`、`counts`、`conflicts[]`、`unavailable_packs[]` 与 `sync_after_apply`。聚合 actions/conflicts 增加 `member`、`member_path`、`member_relative_path`，并使用工作区相对 `path`。干净写入会预检每个成员 `forbidden_paths` 与根 `forbidden_paths`，然后在一个工作区根 `ApplyTransaction` 内应用全部成员写入/删除并刷新 `.agents/workspace.lock`；任意捕获到的失败（含中断）都会回滚全部成员文件/删除与账本。写入 JSON 增加 `mode: "apply"`、`dry_run: false`、`applied`、聚合 `written`/`deleted`、`workspace_lock_updated`，以及成员级 `applied`/`written`/`deleted`/`lock_updated`/`targets_updated`。已最新工作区重复应用为干净 no-op；升级绝不自动运行 workspace sync。`--write-rejects` 仅为已规划成员冲突写入带工作区前缀的 `.rej` 候选（不改受管理文件、成员锁、targets 或 workspace.lock），报告带 `member`/`member_path`/工作区相对路径的 `rejects[]`/`rejects_skipped[]`。
5. **边界。** `workspace upgrade --to VERSION` 是唯一允许写入已初始化成员受管理文件/lock/targets 的 workspace 命令，`workspace lock --write` 仅写根账本；默认 `workspace list/validate/check/sync` 对子成员保持只读且绝不自动写 `workspace.lock`。不引入网络拉取/版本切换、自动 sync、daemon、锁租约或隐藏第二配置树。

## 后果

- 工作区可记录成员锁快照、发现成员 pack/lock 漂移与陈旧账本，并原子升级全部已初始化成员与工作区账本（支持回滚）。
- 成员继续掌控自身 `.agents/` 与锁；纯源成员显式跳过，初始化不完整会零写入阻塞，冲突保持 fail-closed 并可选写 `.rej` 候选。
- 剩余 backlog：上游 AGENTS worker 协调、已知注册表之外的显式模板跟踪（跨进程死亡持久化崩溃日志已由 ADR-0043 实现）。
