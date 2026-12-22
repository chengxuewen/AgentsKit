# ADR-0039：显式升级规划与基于哈希的三方契约

- 状态：Accepted（2026-12-22，owner 批准 ADR + dry-run 规划切片）
- 相关：[docs/zh-CN/05-distribution.md](../05-distribution.md)、[docs/zh-CN/12-cli-reference.md](../12-cli-reference.md)、[docs/zh-CN/13-configuration-reference.md](../13-configuration-reference.md)、[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0024](0024-self-hosting-pack-bootstrap.md)、[ADR-0028](0028-self-hosted-pack-freshness-and-declared-refresh.md)、[ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md)

## 背景

`agents-kit upgrade` 一直是已接受的 CLI 占位命令（退出 2）。kit 已在 `.agents/kit.lock` 记录 `kit_version`、产物元数据、`files` 与带基线 SHA-256/覆盖标记的 `packs.files`；`packs install --declared` 可用当前运行 kit 刷新已声明 packs，保留覆盖并在冲突时 fail-closed。缺少的是版本化升级契约：目标版本如何选择、候选文件范围、本地修改如何分类、dry-run 报告什么，以及真正写入时必须遵守的保证。AgentsKit 仅依赖标准库且默认离线，升级不得隐式拉取产物或部分写入项目。

## 决策

1. **模式与版本断言。** 提供 `agents-kit upgrade [--to VERSION] [--dry-run] [--json] [--repo PATH]`。`--to` 默认当前运行 kit 的基础版本，且必须与当前运行版本一致，因为目标内容来自当前产物的嵌入资产。不执行网络拉取、下载或隐式版本切换；要升级到版本 X，请使用该发布版本 X 的产物（例如来自缓存/CI）运行规划/写入。`--dry-run` 只读且允许在 dev 模式运行（`dev_mode: true`）；真正写入要求非 dev 的正式发布产物，dev 模式永不写 `kit.lock`。
2. **前置条件与 fail-closed。** 规划要求已初始化的 `.agents/targets.json` 与 `.agents/kit.lock`；缺少/非法配置或 lock、缺少 lock、非法/不匹配目标版本与非法参数均退出 2。规划绝不写文件、lock 或缓存。symlink/目录/越界/不可读目标、所选 pack 不可用、目标冲突、pack 所有权变更以及不支持的通用 `lock.files` 条目都转为 conflict 或 blocker。
3. **基于哈希的三方规划。** 对 `lock.packs.files` 与当前运行 kit 解析出的所选 pack 文件目标并集，按旧基线哈希、当前本地哈希与目标哈希比较，使用稳定动作词表：
   - `unchanged`：本地已与目标一致，或上游相对基线未变而本地有修改（保留本地修改），或上游删除后本地已不存在。
   - `create`：不在 lock 基线、本地缺失、目标包存在。
   - `update`：本地匹配基线且目标不同。
   - `delete`：基线文件已从目标内容移除且本地仍匹配基线。
   - `preserve_override`：已记录 `overridden: true` 的文件存在并保留；`upstream_changed` 表示基线与目标不同（绝不覆盖本地）。
   - `conflict`：本地同时不同于基线与目标、本地缺失但基线存在、未登记本地文件与目标不同、本地修改与上游删除冲突、已记录覆盖文件本地缺失、目标是 symlink/目录/逃逸/不可读、来源 pack 不可用、所有权/目标冲突，或存在通用 `lock.files` 条目（模板升级映射延后）。
   每个 action 携带 `path`、`action`，以及可用的 `pack`、`reason`、old/local/new SHA-256、`overridden`、`upstream_changed`。
4. **计划输出与退出码。** JSON 确定且排序，包含 `schema`、`dry_run`、`repo`、`targets_path`、`lock_path`、`tool_version`、`current_version`（lock）、`targets_version`、`target_version`、`version_updates: {lock, targets}`、`dev_mode`、`actions[]`、`counts`（`unchanged/create/update/delete/preserve_override/conflict`）、`conflicts[]`、`unavailable_packs[]`、`ok` 与 `sync_after_apply`。dry-run 无问题退出 `0`，存在冲突或不可用 pack 退出 `1`，用法/配置/版本错误退出 `2`。版本元数据或文件动作（`create`/`update`/`delete`）有变化时 `sync_after_apply` 为 true；生成层刷新仍由写入后单独的 `sync` 完成。
5. **版本元数据。** 计划报告 lock `kit_version`、targets `kit_version`、运行工具版本与目标版本。写入时仅当它们与目标不同才更新 `lock.kit_version` 与 `targets.json.kit_version`，保留其他字段；`adopt`/`init`/`sync` 的归属规则不变。版本更新只在显式非 dev upgrade 写入时发生。
6. **后续写入契约（下一片）。** 写入必须在任何修改前拒绝 dev 模式以及任何 conflicts/不可用 pack，随后仅以 guard/原子方式执行 `create`/`update`/`delete`，保留覆盖，更新 pack 账本基线与版本元数据，且不自动 `sync`。冲突保持本地文件不变，并把目标上游内容写到 `<path>.rej`（或显式结构化报告）供人工审阅；绝不删除被本地修改的文件。通用 `lock.files` 模板三方合并与 lock 写入待模板源映射落地后在后续实现；dry-run 已对非空 `lock.files` fail-closed。
7. **与 packs install 的边界。** `packs install --declared` 仍是当前 kit 的即时 pack 刷新命令；`upgrade` 是显式版本化规划/写入路径，共享相同的哈希基线分类。远程/共享 packs、独立 pack 版本元数据与自动制品下载不在范围内。

## 后果

- 用户在任何写入前得到确定、离线、只读的版本/文件/冲突预览；脚本可安全消费 `--json`。
- `--to` 断言防止用不匹配产物执行错误标注的升级；目标版本选择通过产物/缓存/CI 编排显式完成。
- 本地修改与已记录覆盖绝不被静默覆盖；未知/不支持的输入 fail-closed。
- 保守冲突可提前暴露；lock 基线基于哈希，dry-run 不需要合并引擎（未解决的本地/上游分歧报告为 conflict，不自动合并）。
- pack 分类逻辑与 `packs install` 有部分重叠；后续写入应抽取共享 helper 避免漂移。写入、`.rej` 输出、通用模板 lock 文件与公共 release 上传仍为后续跟踪项。

## 实现状态（2026-12-22）

已实现：只读 `upgrade --to VERSION --dry-run [--json]` 规划（上述动作/冲突/版本结构）、本地化人类输出、帮助示例与测试；不带 `--dry-run` 的 `upgrade` 退出 2 并给出本地化“写入升级尚未实现”错误。待实现：带 guard 的原子写入、`.rej` 候选文件、通用 `lock.files` 模板升级映射与公共 release 上传自动化。
