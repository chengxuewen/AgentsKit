# ADR-0039：显式升级规划、写入与基于哈希的三方契约

- 状态：Accepted（2026-12-22，owner 批准 ADR + dry-run 切片；后续写入/rejects 与已映射模板 `lock.files` 已实现）
- 相关：[docs/zh-CN/05-distribution.md](../05-distribution.md)、[docs/zh-CN/12-cli-reference.md](../12-cli-reference.md)、[docs/zh-CN/13-configuration-reference.md](../13-configuration-reference.md)、[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0024](0024-self-hosting-pack-bootstrap.md)、[ADR-0028](0028-self-hosted-pack-freshness-and-declared-refresh.md)、[ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md)

## 背景

`agents-kit upgrade` 曾是已接受的 CLI 占位命令（退出 2）。kit 已在 `.agents/kit.lock` 记录 `kit_version`、产物元数据、`files` 与带基线 SHA-256/覆盖标记的 `packs.files`；`packs install --declared` 可用当前运行 kit 刷新已声明 packs，保留覆盖并在冲突时 fail-closed。缺少的是版本化升级契约：目标版本如何选择、候选文件范围、本地修改如何分类、dry-run/写入/rejects 报告什么，以及真正写入时必须遵守的保证。AgentsKit 仅依赖标准库且默认离线，升级不得隐式拉取产物、部分应用被阻止的计划或静默覆盖本地修改。

## 决策

1. **模式与版本断言。** 提供 `agents-kit upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json] [--repo PATH]`。`--to` 默认当前运行 kit 的基础版本，且必须与当前运行版本一致，因为目标内容来自当前产物的嵌入资产。不执行网络拉取、下载或隐式版本切换；要升级到版本 X，请使用该发布版本 X 的产物（例如来自缓存/CI）。`--dry-run` 只读且允许在 dev 模式运行（`dev_mode: true`）。写入与 `--write-rejects` 是写模式：要求非 dev 的正式发布产物（dev 模式退出 2，且绝不写 `kit.lock` 或 reject 文件）；`--write-rejects` 不能与 `--dry-run` 同时使用。
2. **前置条件与 fail-closed。** 规划要求已初始化的 `.agents/targets.json` 与 `.agents/kit.lock`；缺少/非法配置或 lock、缺少 lock、非法/不匹配目标版本与非法参数均退出 2。规划绝不写文件、lock 或缓存。symlink/目录/越界/不可读目标、所选 pack 不可用、目标冲突、pack 所有权变更以及没有已知模板目标映射的通用 `lock.files` 条目都转为 conflict 或 blocker。
3. **基于哈希的三方规划。** 对 `lock.packs.files` 与当前运行 kit 解析出的所选 pack 文件目标并集，按旧基线哈希、当前本地哈希与目标哈希比较，使用稳定动作词表：
   - `unchanged`：本地已与目标一致，或上游相对基线未变而本地有修改（保留本地修改），或上游删除后本地已不存在。
   - `create`：不在 lock 基线、本地缺失、目标包存在。
   - `update`：本地匹配基线且目标不同。
   - `delete`：基线文件已从目标内容移除且本地仍匹配基线。
   - `preserve_override`：已记录 `overridden: true` 的文件存在并保留；`upstream_changed` 表示基线与目标不同（绝不覆盖本地）。
   - 通用 `kit.lock.files` 模板条目只从已有 lock 条目规划（不隐式 create/delete），以当前运行 kit 对已知模板目标的确定性内容为准（`.agents/mcp.local.json.example`、`.githooks/pre-commit`、`scripts/agents/mcp-launch.py`/`.sh`/`.cmd`）：本地 == 目标 -> `unchanged`；本地 == 基线且目标不同 -> `update`；上游未变而本地已改 -> `unchanged`（保留本地修改）；本地缺失/symlink/目录/越界/不可读、未知路径、与 pack 账本冲突或本地与上游分歧 -> `conflict`。这些动作省略 `pack` 并设置 `source: "template"`；写入会为已映射的 unchanged/update 条目刷新 `lock.files` 基线。非 dev `packs install` 仅为已存在、受仓库 containment/forbidden 约束且内容匹配当前运行 kit 目标的已知模板输出写入/刷新 `lock.files` 基线（保留已有/未知条目；自定义/symlink/缺失/被禁止文件保持不受管理）。
   - `conflict`：本地同时不同于基线与目标、本地缺失但基线存在、未登记本地文件与目标不同、本地修改与上游删除冲突、已记录覆盖文件本地缺失、目标是 symlink/目录/逃逸/不可读、来源 pack 不可用、所有权/目标冲突，或通用 `lock.files` 路径没有已知模板目标映射或与 pack 账本冲突。
   每个 action 携带 `path`、`action`，以及可用的 `pack`、`reason`、old/local/new SHA-256、`overridden`、`upstream_changed`。
4. **计划输出与退出码。** JSON 确定且排序，包含 `schema`、`dry_run`、`repo`、`targets_path`、`lock_path`、`tool_version`、`current_version`（lock）、`targets_version`、`target_version`、`version_updates: {lock, targets}`、`dev_mode`、`actions[]`、`counts`（`unchanged/create/update/delete/preserve_override/conflict`）、`conflicts[]`、`unavailable_packs[]`、`ok` 与 `sync_after_apply`。dry-run 无问题退出 `0`，存在冲突或不可用 pack 退出 `1`，用法/配置/版本错误退出 `2`。版本元数据或文件动作（`create`/`update`/`delete`）有变化时 `sync_after_apply` 为 true；生成层刷新仍由写入后单独的 `sync` 完成。
5. **版本元数据。** 计划报告 lock `kit_version`、targets `kit_version`、运行工具版本与目标版本。写入时仅当它们与目标不同才更新 `lock.kit_version` 与 `targets.json.kit_version`，保留其他字段；`adopt`/`init`/`sync` 的归属规则不变。版本更新只在显式非 dev upgrade 写入时发生。
6. **严格全有或全无写入。** `upgrade --to VERSION`（不带 `--dry-run`）计算相同计划；存在任何冲突或不可用 pack 时退出 `1` 且不写任何东西——不写受管理文件、lock、targets 或 `.rej` 候选。计划干净时先预检全部写入/删除 guard，再仅执行带 guard 的原子 `create`/`update`/`delete`（保留 pack 可执行/模板 mode）、保留覆盖并刷新其账本基线、为创建/更新/已一致文件写入 pack 账本记录、移除已删除记录、刷新已映射 `lock.files` 模板基线、按需更新版本元数据，且不自动 `sync`。写入 JSON 增加 `mode: "apply"`、`dry_run: false`、`applied`、`written`、`deleted`、`lock_updated`、`targets_updated`；成功应用（含无变化）退出 `0`，被阻止退出 `1`。写入与删除共享持久化事务（`ApplyTransaction`）：原始目标在首次修改前快照到仓库内 `.cache/agents-kit/transaction/` 日志（fsync 备份 + active 清单），任何被捕获的 IO/guard/中断失败都会按逆序回滚已替换/创建/删除的文件、symlink、mode 与新建空目录；回滚不完整会以组合错误 fail-closed 并保留日志。校验/冲突失败不写任何文件。
7. **显式 reject 候选。** `upgrade --to VERSION --write-rejects` 为有目标内容的冲突（含已映射通用模板冲突）写 `<path>.rej` 候选文件，不修改受管理文件、`targets.json` 或 `kit.lock`。使用带 guard 的原子写入，报告 `mode: "write-rejects"`、`applied: false`、`rejects[]`（`path`/`reject_path`）、`rejects_skipped[]`（无目标内容或不安全/非普通本地路径的冲突）与 `written[]`；操作成功退出 `0`，错误退出 `2`。默认被阻止的写入绝不写 `.rej`。
8. **与 packs install 的边界。** `packs install --declared` 仍是当前 kit 的即时 pack 刷新命令；`upgrade` 是显式版本化规划/写入路径，共享相同的哈希基线分类。远程/共享 packs、独立 pack 版本元数据、已知模板注册表之外文件的自动 `lock.files` 跟踪（已有条目按已知模板目标规划/写入；未知/缺失/不安全路径 fail-closed）、`init` 写 `kit.lock` 与自动制品下载不在范围内。

## 后果

- 用户得到确定、离线、只读的预览，并可安全应用干净升级；冲突会阻止整次写入且零改动，除非显式请求 `.rej` 候选。
- `--to` 断言防止用不匹配产物执行错误标注的升级；目标版本选择通过产物/缓存/CI 编排显式完成。
- 本地修改与已记录覆盖绝不被静默覆盖；未知/不支持的输入 fail-closed。
- 保守冲突可提前暴露；dry-run/写入使用哈希基线而非自动合并引擎（未解决的本地/上游分歧报告为 conflict；`.rej` 提供上游内容供人工合并）。
- 多文件写入在写前预检全部 guard、使用逐文件原子替换，并在任何被捕获的 IO/guard/中断失败（含 `KeyboardInterrupt`）时从仓库内持久化事务日志回滚写入与后续删除；回滚不完整会作为错误报告并保留日志。进程死亡留下的 active 日志由显式 `recover [--write]` 恢复/清理（ADR-0043），不隐式重试。
- pack 分类逻辑与 `packs install` 有部分重叠；后续清理应共享 helper。跨进程死亡的持久化崩溃恢复已由 ADR-0043 实现（`recover [--write]`）；kit 未创建/未匹配模板的 `lock.files` 跟踪与公共 release 上传仍为后续跟踪项。

## 实现状态（2026-12-22）

已实现：只读 `upgrade --to VERSION --dry-run [--json]` 规划、冲突阻止的严格 `upgrade --to VERSION [--json]` 写入（带 guard 的 create/update/delete，覆盖 packs 与带 `source: "template"` 的已映射 `lock.files` 模板目标、覆盖保留/基线刷新、lock/targets 版本更新）以及通过 `--write-rejects [--json]` 的 `.rej` 显式候选；含本地化人类输出/帮助/模板标签、错误与测试。非 dev `packs install` 也会为内容匹配的已知模板输出记录/刷新 `lock.files` 基线（自定义/被禁止文件保持不受管理；`init` 仍不写 lock）。持久化事务日志/回滚（`agents_kit/transaction.py`）覆盖 `apply_plan` 写入以及 upgrade/workspace 共享事务的写入/删除（修改前 fsync 备份 + active/committed 清单，恢复文件/symlink/mode/新建文件/空目录，已捕获失败含 `KeyboardInterrupt`，回滚不完整保留日志 fail-closed，进程死亡通过 `recover [--write]` 恢复；ADR-0043）。待实现：已知模板注册表之外文件的 `lock.files` 跟踪与公共 release 上传自动化。
