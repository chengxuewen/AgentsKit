# ADR-0030：审计修复——资产完整性与路径边界加固

- 状态：Accepted（2026-12-21，owner 指示；repo-audit 委托修复项）
- 关联：[ADR-0012](0012-packaging-resource-embedding.md)、[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0021](0021-post-review-hardening.md)、[ADR-0028](0028-self-hosted-pack-freshness-and-declared-refresh.md)、[ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

ADR-0029 之后的完整只读仓库审计发现发布/资产完整性与路径边界缺口：`iter_asset_files()` 漏掉技能目录中的辅助文件，并静默容忍损坏索引/缺失源；checkout 逻辑查找暴露本地专属文件；sdist 未包含 `.agents/` 单源内容；资产遍历跟随 symlink 文件并包含隐藏文件；发布产物丢失可执行权限；lock 路径、host source 路径、写入/链接 guard 与规则链接缺少 containment 校验；`packs install` 忽略 `forbidden_paths`；pack 健康度掩盖不可用源；memory sidecar 崩溃后可能永久锁死。以上为委托的安全/可靠性修复；MCP launcher fetch 策略缺口当时保留为 owner 裁决项，后续由 ADR-0031 解决。

## 决策

1. **精确且 fail-closed 的资产组装。** `resources.iter_asset_files()` 递归遍历技能目录全部文件（不只 `SKILL.md`），跳过隐藏文件/目录，并对损坏索引、非法 entry、缺失索引源、重复逻辑资产与 symlink 资产抛 `ValueError`。`build_release.py`/`setup.py` 嵌入完整逻辑 `packs/` 树并保留源权限位；`MANIFEST.in` 包含 `.agents/{rules,skills,agents,teams}`、`packs/` 与 `templates/`，保证 sdist→wheel 完整。
2. **Checkout 逻辑查找一致。** checkout 资源解析严格按 `packs/index.json` entry 将 `packs/{rules,skills,agents,teams}/...` 映射到 `.agents/`，本地专属文件（`.agents/rules/agentskit/*`、`.agents/agents/maintainer.md`）不会作为 pack 资源暴露；`list_files()` 在 checkout 与嵌入产物返回一致逻辑资产视图。
3. **Containment guards。** host source 路径必须相对且位于有效 source root 内（绝对路径/`..` 逃逸退出 2）。共享 write/link guard 拒绝绝对/盘符相对/冒号前缀路径并验证 `commonpath` containment。kit.lock 路径必须是安全仓库相对 POSIX 路径（`packs.files` 位于 `.agents/` 下）。rules 门禁 Markdown 链接检查先拒绝仓库外目标再做存在性检查。
4. **pack 安装策略一致。** `packs install` 与 `init`/`sync`/`mcp`/`adopt` 一样将项目 `targets.forbidden_paths` 传给 `apply_plan()`，禁止 pack 目标 fail closed。
5. **Pack 健康度区分不可用源。** `status --json.lock.packs_health` 新增 `source_unavailable`（无法解析 pack 源的未覆盖文件），`check`/workspace drift 新增 `PACK_SOURCE_UNAVAILABLE` warning；`clean + stale + modified + missing + overridden + source_unavailable == total`。
6. **Sidecar stale lock 恢复。** `memory-cache.py` 在报 `CACHE_BUSY` 前回收 stale `memory.sqlite.lock`（POSIX 死 PID 或超过 300 秒）；模板资产保持逐字节一致。
7. **文档与当前行为对齐。** MANUAL 接入流程反映 checkout/本地构建分发（公共 feed 为计划能力），dev-workflow 命令将保留参数/`upgrade` 标注为计划并写清实际 lock 归属，`packs/README.md` 指向作者在 `.agents/` 编辑，EN/zh 镜像、backlog 与 memory 同步修正。

## 后果

- 从 checkout、pyz 与 sdist→wheel 生成的产物包含一致的完整逻辑资产树与正确权限位；损坏/缺失源会让构建失败而非静默发布残缺包。
- 本地专属文件在 checkout 与发布查找中都不会进入内置 packs；预览/写入遇到路径逃逸或 forbidden path 会 fail closed。
- 审计/status 不再掩盖不可用 pack 源；sidecar 热缓存可从崩溃重建中恢复。
- MCP launcher auto-fetch 策略已由 owner 裁决 D-01 方案 A 在 ADR-0031 中确定（默认允许 fetch + 显式离线关闭）。
