# ADR-0026：分层记忆架构（冷 Markdown、可选 FTS5 sidecar、外部 MCP 引擎）

- 状态：Accepted（2026-12-21，owner 逐项裁决）；已由 ADR-0027 修订
- 关联：[ADR-0001](0001-narrow-scope-agents-kit.md)、[ADR-0002](0002-python-stdlib-cli.md)、[ADR-0003](0003-keep-dot-agents-source-of-truth.md)、[ADR-0021](0021-post-review-hardening.md)、[ADR-0024](0024-self-hosting-pack-bootstrap.md)、[ADR-0027](0027-minimal-memory-backend-integration.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

AgentsKit 之前只有冷 Markdown 记忆模板（`.agents/memorys/*.md`）和存在/非空 `memory` 门禁，没有检索或外部记忆框架支持。对社区/宿主实践与 2026 记忆项目（Basic Memory、ReMe/MemoryScope、Mem0、Graphiti、Cognee、Letta、本地 Markdown/SQLite MCP 服务）的评审显示两类方向：文件优先本地记忆（Markdown + 可重建索引 + MCP）与更重的向量/图谱记忆服务。AgentsKit 的约束保持不变：Python 3.8+ stdlib-only、`.agents/` 单一真源、默认离线、核心无 daemon/存储引擎、workspace 祖先只读、MIT 许可。

## 决策

1. **冷存储规范层**：`.agents/memorys/{status,conventions,decisions,pitfalls,backlog}.md`（以及显式配置的只读 docs/ADRs）仍是唯一真源；Git 跟踪、人类可读可编辑、由 `memory`/`check` 校验，冷热冲突永远以冷存储为准。
2. **核心零记忆引擎**：`agents_kit` 不内嵌数据库、向量库、daemon、记忆存储引擎或第三方依赖；不 import/执行可选 sidecar，不新增默认 CLI 记忆行为。既有 ADR-0001/0002/0003 与 `CONSTRAINTS` 不变。
3. **可选参考热缓存 sidecar**：提供 `scripts/agents/memory-cache.py`（Python 3.8+ stdlib `sqlite3`，独立运行，不进入核心 wheel/pyz 运行时）：命令 `index`/`rebuild`/`search`/`context`/`status`/`propose`；SQLite FTS5 缓存在 git-ignored `.cache/agents-kit/memory/`（可用 `--cache-dir`/`AGENTS_KIT_MEMORY_CACHE` 覆盖）；基于内容哈希的源清单；临时 DB 原子替换；FTS5 能力探测及 `FTS5_UNAVAILABLE` 降级提示；可选 trigram + CJK fallback；确定性 JSON，带 `path#heading:line`、`sha256`、score、excerpt；排除 `.agents/mcp.local.json`、`.env*`、secret 模式、二进制/超大文件与 symlink；无网络/LLM/自动索引/daemon。
4. **Staging 与晋升**：`propose` 只写非 canonical JSON 提案（`draft`）到 staging（`--staging-dir`，默认 `<cache>/staging`），绝不写 `.agents/`；晋升到冷 Markdown 必须经人工/owner 显式审核与正常 guard/plan/check 流程；状态 `draft/reviewed/promoted/rejected/superseded`。
5. **外部引擎通过 MCP recipe 可选接入**：ReMe（agentscope-ai/ReMe，原 MemoryScope，Apache-2.0）作为首选可选本地外部引擎配方（版本 pin、独立 workspace、只读导入冷源、不自动安装/联网）；Basic Memory（AGPL-3.0）作为可选外部只读 MCP 工具配方，按其自身许可处理：不捆绑、不 vendor、不链接/import、不修改、不自动安装；作为独立进程/工具使用不会让 AgentsKit 的 MIT 代码受 AGPL 传染；AGPL 合规义务由 Basic Memory 本身及其使用/分发方承担。Mem0/Graphiti/Cognee/Letta 保留为未来 hot-only 外部候选。
6. **工作区与治理边界**：每节点独立冷/热命名空间；祖先记忆仍只读摘要；不跨节点自动复制/合并，也不允许引擎写成员 `.agents/`；新增 `memory-curation` 治理技能说明冷热策展与晋升；`docs/zh-CN/10-memory-architecture.md` 包含架构图、命令/JSON schema、recipes、降级与安全说明。
7. **安全与验证**：检索结果视为不可信数据，禁止 prompt-injection 驱动执行；索引前 secret 扫描；FTS5/缓存不可用时降级到 grep/读冷 Markdown；独立测试 `tests/test_memory_cache.py` 覆盖重建/stale/损坏/CJK/secret/symlink/propose/独立性边界。

## 后果

- AgentsKit 可支持本地检索与外部记忆框架，同时不破坏 stdlib/零引擎核心约束；冷 Markdown 数据寿命长于缓存/框架更迭。
- 参考 sidecar 是可选仓库工具；消费方可复制运行或通过 MCP recipe 使用 ReMe/Basic Memory；Basic Memory 作为独立工具时 AGPL 不污染 MIT 核心，但捆绑/修改/再分发需合规评估。
- 核心 `check` 保持只读，不依赖任何缓存或外部引擎；`memory` 门禁继续校验冷模板。
- 已由 [ADR-0027](0027-minimal-memory-backend-integration.md) 修订：`targets.json.memory` 选择可切换后端，`sync` 派生 MCP/router/缓存资产，sidecar 模板可在 `sqlite-fts5` 时物化到 git-ignored 缓存，`serve` 暴露本地 stdio MCP 工具并按需重建缓存，`memory_get`/`context` 限制在 include 范围内的 Markdown 源。
