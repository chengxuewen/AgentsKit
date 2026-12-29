# ADR-0046：MCP 指引路由与只读使用审计

- 状态：已接受（2026-12-28，计划裁决；2026-12-29 已实现；host e2e 已接受；rollout 基线已采集，trial 待完成）
- 相关：[ADR-0021](0021-post-review-hardening.md)、[ADR-0026](0026-memory-architecture.md)、[ADR-0027](0027-minimal-memory-backend-integration.md)、[ADR-0031](0031-mcp-launcher-default-fetch-with-offline-opt-out.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

AgentsKit 会渲染 MCP 宿主配置（`.mcp.json`、`.opencode/opencode.json`）与仓库内 launcher，但根指令没有告诉 agent 何时使用已启用的 MCP server 以及如何降级。同时没有受支持的方式检查本地 OpenCode 会话数据来度量已启用 MCP server 是否真的被使用。新增指引与使用观测必须保持仓库门禁确定性/离线、避免宿主秘密，并保持 `.agents/` 单一事实来源。

## 决策

1. **第三个根 marker（`agents-mcp`）。** 根文档在 `agents-skills`/`agents-memory` 之外新增成对 `agents-mcp` marker。`sync`/`workspace sync` 只为确定性仓库/配置态 eligible 的已启用 server（`enabled && resolved valid && error is None && 确定性 entry-level 校验通过`）渲染稳定 server/能力措辞与宿主暴露名称示例；主机运行期依赖可用性不进入 router/active/drift，仅由 `mcp list`/`status`/`doctor`/宿主连接状态报告。不安全自定义名省略并给清洗警告。zero enabled 或缺失 MCP 配置时内部精确为空。
2. **Marker 生命周期。** active（memory 或 eligible MCP）创建含三组配对的最小 `AGENTS.md`；已有无 marker 文档 + active MCP 只追加 `agents-mcp`（绝不自动补 skills/memory）；zero enabled 在受管文档保留空配对；保留 legacy 省略 memory digest 行为；新最小文档在 memory none/absent/未配置时渲染空 `agents-memory`；畸形/重复/不成对 marker fail-closed 零写入；`sync` 与 `init --with-root-docs` 共用单一最小文档 renderer。
3. **确定性 eligibility。** `kind:pixi` built-in 要求仓库根 `pixi.toml` 声明 catalog 所需 env/task；缺失 manifest/env/task 报告 `MCP_PIXI_MANIFEST_MISSING`/`MCP_PIXI_TASK_MISSING`，不探测主机工具。`sync` 在 git-ignored `.cache/agents-kit/mcp-sync.json` freshness stamp 记录每 enabled server 的 `{eligible, reason}` 及输出/源 hash（结构化 `{root, path, sha256}`，根为 repo/target_root/source_dir/targets_dir，覆盖 workspace/P-mode parent 源与 eligibility 输入）。
4. **使用审计契约。** 独立 stdlib Python 3.8+ 报告脚本由 `templates/mcp-usage-report.py.tmpl` 物化到 git-ignored `.cache/agents-kit/tools/mcp-usage-report.py`，通过可插拔 `UsageSource` seam 读取 OpenCode 会话数据（默认 `sqlite-snapshot`；官方 stats/OTLP adapter 延后）。它仅作咨询性本地审计，不被核心 import 或由 `check`/CI 执行。默认快照模式 `backup` 通过 SQLite Online Backup API 只读打开宿主 DB 到私有临时快照；显式 `quiesced-copy` 绝不对宿主做 SQLite open，对活跃 WAL/hot journal 默认 fail-closed，只有 `--quiesce-confirm` 才复制 DB+WAL+journal 到私有临时目录恢复。Schema 1 输出具有确定性形状/排序、隐私 allowlist 投影（不输出 prompt/秘密/完整 session ID）、单行/单值边界与固定错误码。
5. **验证 helper。** `verify-mcp-e2e.py` 为 opt-in 真实 launcher 冒烟；`verify-mcp-host-e2e.py` 是验收签核必跑一次的隔离真实宿主 helper：使用非秘密 `--host-config`、白名单 provider env/`--env-file`、完整 env 控制、托管配置检测、CodeGraph index/telemetry/offline 检查、Serena 条件式 REPL 证据、每 server delta baseline 与受跟踪脱敏证据/waiver。skip 退出 3，绝不计通过。
6. **Rollout 度量。** Baseline 为以 `--now <rollout_start>` 固定的上线前窗口；默认 trial 为 14 天且至少 10 个项目会话（低于下限为 `inconclusive`，不得 disable）。结果记录在受跟踪 `docs/plans/2026-12-28-mcp-usage-assurance-rollout-record.md`；禁用使用既有 `mcp disable` + `sync`。
7. **治理/范围。** 本 ADR 不新增 CLI 命令树（兄弟 memory-switch 计划拥有其 `memory switch` 命令）；不向核心加入引擎/daemon/网关/网络行为；兄弟计划保持 marker-agnostic。唯一核心 SQLite 边界是独立报告/helper 例外；`check`、`sync`、`init` 与 workspace 门禁绝不读取宿主会话数据库。
8. **落地编号。** 本计划认领 ADR-0046；兄弟 memory-switch 计划将认领下一个空闲 ADR（ADR-0047），两个计划的引用同批清扫。

## 后果

- 既有项目下次 `sync` 会获得 `agents-mcp` 区域，MCP active 且缺 `AGENTS.md` 时可能被创建；在 sync 前 `check` 会报漂移。
- 本地 `init` 项目若没有 `pixi.toml` 不再广告 `local-serena`；用户需添加 manifest/env/task opt in。
- 使用审计保持本地 opt-in、隐私受限且独立；CI 保持确定性离线。
- 实现由 `docs/plans/2026-12-28-mcp-usage-assurance.md` 跟踪；历史 CHANGELOG/ADR-0037 文本不重写。
