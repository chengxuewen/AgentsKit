# AgentsKit 长程任务计划

状态：计划中（2026-12-29 已裁决）——私人使用范围内的全部长程 owner 裁决已完成；执行衔接修复计划与阶段门槛；除非单独授权，否则不做公开发布。

目标：在保持最小维护负担、明确兼容承诺与证据化门槛的前提下，引导 AgentsKit 从当前 `0.2.0` 修复基线，经 `0.3.x` 契约与互操作稳定，走到私人使用 `1.0.0` 公共 API 冻结。

架构：三个地平线。Horizon 0 按私人/本地使用调整后完成专家团修复计划；Horizon 1 稳定公共契约、宿主互操作、文档与预提交门禁分层；Horizon 2 在取得私人内部试点证据并通过 1.0 就绪评审后冻结公共 API。1.0 之后进入维护模式，除非新的 owner 批准 ADR 重新打开能力。

技术栈 / 约束：Python 3.8+ legacy compatibility 底线（1.0 时复评）、仅标准库、无第三方运行时依赖、`.agents/` 单一真源、EN/zh-CN 镜像、离线/私人使用分发、不做 gateway/daemon/控制平面漂移、未获 owner 明确授权不提交/不发布、绝不静默削弱门禁/测试。

## 决策台账

| ID | 决策 | 权威 | 裁决 | 状态 |
|---|---|---|---|---|
| D-01 | 版本轨迹与 1.0 门槛 | Owner 逐项裁决（2026-12-29，长程裁决 1 = A） | 沿 `0.2.0` 修复基线 -> `0.3.x` 契约/互操作稳定 -> `1.0.0` API 冻结推进。1.0 需要声明公共契约清单、完成弃用/移除窗口（含旧 Skills 字段）、Python 支持底线复评、docs/tests/check 门禁、私人试点证据与 owner 签核。 | 已接受 |
| D-02 | 分发与 CI 归属 | Owner 逐项裁决（2026-12-29，长程裁决 2 = A；后按私人使用范围修订） | Gitee 继续作为 canonical 私人仓库与事实来源；不要求公开 PyPI、GitHub Release 发布、外部 CI run 证据或公开推广分发。构建保持本地/source checkout `.pyz`/wheel 与 `SHA256SUMS`；CI 仅作可选本地/GitHub mirror 质量辅助，不是公开发布门禁。 | 已接受（私人使用修订） |
| D-03 | 来源证明与签名深度 | Owner 2026-12-29 裁决（私人使用；取代长程裁决 3 选项） | 不做 attestation、SBOM、PEP 740、Sigstore、GPG/minisign 或其他签名密钥流程。本地构建产物保留 `SHA256SUMS` 完整性校验；不新增签名密钥或发布来源证明步骤。修复计划 D-09 与修复计划 Task 9 相应缩减。 | 已接受 |
| D-04 | 远程 MCP 配置范围 | Owner 逐项裁决（2026-12-29，长程裁决 4 = B） | 保持最小远程 MCP 支持（`type` + `url`/enabled）；headers/OAuth/CIMD 认证由宿主负责；不做 gateway/runtime。仅在真实远程 MCP 需求出现时通过 owner 批准 ADR 重新打开。 | 已接受 |
| D-05 | 预提交门禁分层 | Owner 逐项裁决（2026-12-29，长程裁决 6 = A） | pre-commit 保留快速 staged 检查（`check --staged`、doc links、commit-msg lint）；全量测试移到 pre-push；`scripts/verify` 保持权威手动全量门禁；更新 hook 安装器与文档。 | 已接受 |
| D-06 | 内部采用与试点门槛 | Owner 逐项裁决（2026-12-29，长程裁决 7 = A） | 1.0 前在 1–2 个真实私人仓库执行轻量内部试点：init/adopt -> packs install -> sync -> check（适用时加 upgrade/recover）；记录脱敏结果摘要（版本、日期、命令/退出码、问题、修复、缺口；不含内部名称/路径）。self-host 测试/host e2e 继续作为辅助证据。 | 已接受 |
| D-07 | 延后与不计划范围 | Owner 裁决 / ADR-0044 维护模式；长程裁决 5 = 延后（远程/共享 packs 与独立 pack 签名） | 远程/共享 packs 与独立 pack 签名、超出已定 Claude 薄适配的额外宿主适配器、MCP 远程认证/gateway/runtime、daemon/lease/控制平面特性、额外 locale 与个人全局技能安装延后。仅在真实私人需求出现时通过 owner 批准 ADR 或明确请求重新打开。 | 已接受（延后） |

## 对齐说明

- 长程裁决 2 最初以公开 Gitee/GitHub/PyPI 分发形式提出；owner 明确项目为私人使用，因此 D-02 记录为私人/本地分发并移除公开 release 义务。
- 长程裁决 3 被私人使用裁决取代：不需要来源证明/签名基础设施。修复计划 Task 9 缩减为本地价值发布检查（版本/tag preflight、去除 `--clobber`、如使用 CI 则固定构建工具），Task 12 去掉公开 PyPI/`uvx`/`pipx` 发布承诺。
- 修复计划仍是 `0.2.0` 基线的执行计划（Tasks 1-18；Task 1 已完成，继续 Tasks 2-18；Task 9/12 按私人使用调整，Task 10 证据真实性与 Task 11 脱敏保留）；本长程计划负责修复之后的地平线与 1.0 门槛。
- 未经单独 owner 明确授权，不进行任何公开 release、publish 或 push；私人里程碑不要求外部证据。

## Horizon 0: 0.2.0 修复基线（当前）

- 按编号顺序执行 `docs/plans/2026-12-29-expert-panel-remediation.md` Tasks 1-18（Task 1 已完成；继续 2-18），并按私人使用调整：Task 9 仅保留最小本地发布检查；Task 12 仅做本地/离线打包与文档打磨；Task 10 证据真实性与 Task 11 脱敏保留；Task 17 Claude 适配器与 Task 18 Skills metadata 保留。
- 退出标准：修复计划验收标准全部通过；`0.2.0` 本地产物/CHANGELOG 就绪；按 D-02/D-03 明确不包含公开发布/来源证明工作。

## Horizon 1: 0.3.x 契约、互操作与开发流程稳定

### LR-1: 契约清单与兼容政策

Blocked by: remediation Task 16

Files: 修改 `PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`docs/03-features.md`、`docs/zh-CN/03-features.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/13-configuration-reference.md`、`docs/zh-CN/13-configuration-reference.md`、`ROADMAP.md`、`.agents/memorys/decisions.md`、`docs/adr/README.md`、`docs/zh-CN/adr/README.md`；创建 `docs/adr/0049-public-contract-and-version-policy.md` 与 `docs/zh-CN/adr/0049-public-contract-and-version-policy.md`（落地时取下一个空闲 ADR 编号，并协调已有 ADR；0047 已被待实现 memory-switch 计划预留，0048 被修复计划 Task 17 预留）；测试 `tests/test_json_contracts.py`、`tests/test_governance_gates.py`。

1. 为声明的公共契约清单编写失败检查/测试：CLI 命令/退出码/JSON envelope、`.agents/targets.json`、`.agents/mcp.json`、`.agents/kit.lock`、`.agents/workspace.json`、生成层/根 marker、packs 账本/install closure、usage report schema；标记 stable 与 experimental，并文档化弃用政策（移除前至少一个 minor 告警）。
2. 运行：`python3 -m unittest tests.test_json_contracts tests.test_governance_gates`（新增检查处预期失败）。
3. 实现契约清单/兼容政策（扩展修复计划 Task 16 的 additive-only JSON 政策，不另立冲突政策）并更新 EN/zh 文档/ADR 索引/memory；验证文档镜像。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`docs(contracts): declare public API and compatibility policy`。

### LR-2: 预提交门禁分层

Blocked by: remediation Task 4, remediation Task 15 (或 Horizon 0 完成)

Files: 修改 `.githooks/pre-commit`，创建 `.githooks/pre-push`，修改 `scripts/install-hooks.sh`、`scripts/install-hooks.cmd`、`docs/06-dev-workflow.md`、`docs/zh-CN/06-dev-workflow.md`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`docs/commit-conventions.md`、`docs/zh-CN/commit-conventions.md`、`CONTRIBUTING.md`、`CONTRIBUTING.zh-CN.md`；创建或更新 `tests/test_hooks.py`、`tests/test_run_tests.py`。

1. 编写失败测试：pre-commit 只运行快速 staged 检查（`agents-kit check --staged`、doc links；保留 Task 15 env 守卫；commit-msg hook 保持独立），不调用全量测试；pre-push 通过 `scripts/run_tests.py` 运行全量测试；安装器为两个 hook 文件配置 `core.hooksPath`/可执行权限（`init --with-hooks` 拒绝覆盖语义保持不变）；`scripts/verify.sh`/`scripts/verify.cmd` 保持全量手动门禁；`kit_templates.py`/`services/init.py`/`i18n.py` 中生成的消费者 hook 保持仅 pre-commit，除非后续 owner 决定更改。
2. 运行：`python3 -m unittest tests.test_hooks tests.test_run_tests`（预期失败）。
3. 实现 `.githooks/pre-commit`（仅快速检查）、创建 `.githooks/pre-push`（全量测试）、更新 POSIX/Windows 安装器与文档，commit-msg lint 与生成的消费者 hook 行为保持不变；不削弱 `scripts/verify.sh`/`scripts/verify.cmd`。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`chore(hooks): split fast pre-commit from full pre-push`。

### LR-3: 私人使用分发与文档对齐

Blocked by: remediation Task 9, Task 12, Task 15, Task 17

Files: 修改 `docs/01-positioning.md`、`docs/zh-CN/01-positioning.md`、`docs/03-features.md`、`docs/zh-CN/03-features.md`、`docs/05-distribution.md`、`docs/zh-CN/05-distribution.md`、`docs/06-dev-workflow.md`、`docs/zh-CN/06-dev-workflow.md`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`ROADMAP.md`、`.agents/memorys/backlog.md`、`.agents/memorys/status.md`、`.agents/memorys/decisions.md`，可选 `.github/workflows/release.yml`（若保留）；测试 `tests/test_packaging.py`、`scripts/check-doc-links.py`。

1. 为 Task 9/12 之后的剩余公开分发措辞编写失败检查（上述文件，包括 `docs/01-positioning.md`、`docs/06-dev-workflow.md` 的 `uvx` 示例、`docs/05-distribution.md` 的 PyPI/签名/上传声明、PROTOCOL 安装声明、ROADMAP/backlog/decisions 以及可选 release workflow）：不得残留公开 PyPI/`uvx`/`pipx` 或公开 GitHub Release 发布/attestation/SBOM 承诺；本地 `.pyz`/wheel + `SHA256SUMS` 与可选 CI 描述准确。
2. 运行：`python3 scripts/check-doc-links.py` 与聚焦文档/packaging 检查（新增断言处预期失败）。
3. 实现私人使用分发文档/路线图/backlog/status 对齐；移除过期的公开计划声明，同时保留 Gitee canonical 仓库与本地构建/cache 说明。
4. 再次运行聚焦检查（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`docs(dist): align distribution docs with private use`。

### LR-3A: 0.3.0 弃用发布与旧 Skills 字段移除窗口

Blocked by: LR-1, LR-2, LR-3, remediation Task 18

Files: 修改 `CHANGELOG.md`、`CHANGELOG.zh-CN.md`、`agents_kit/__init__.py`、`.agents/targets.json`、`.agents/kit.lock`、`packs/targets/default.json`、`.agents/skills/*/SKILL.md`（如需要）、`agents_kit/gates/skills.py`、`agents_kit/pack_catalog.py`、`agents_kit/cli/dispatch.py`、`docs/11-workflow-layering.md`、`docs/zh-CN/11-workflow-layering.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`packs/skills/README.md`、`.agents/memorys/status.md`、`README.md`、`README.zh-CN.md`；测试 `tests/test_presets.py`、`tests/test_governance_gates.py`、`tests/test_packs_adapters.py`、`tests/test_cli.py`。

1. 为 0.3.0 发布编写失败检查：版本/targets/lock 元数据与 CHANGELOG EN/zh 段升级到 `0.3.0`；旧顶层 `tier`/`requires` 仍可解析并产生弃用告警，内置内容使用 `metadata`；文档说明 `0.3.x` 为弃用窗口、1.0 移除；不新增公开发布/签名/PyPI 要求。
2. 运行聚焦测试/检查（版本/changelog 更新前预期失败）。
3. 实现 `0.3.0` 本地版本/CHANGELOG/元数据更新与弃用窗口文档（本地私人里程碑；除非单独授权，不发布/不打 tag）；仅在 pack/template 文件变化时刷新 `kit.lock`。
4. 再次运行聚焦测试/检查（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`release: cut 0.3.0 deprecation baseline`。

## Horizon 2: 1.0 就绪与 API 冻结

### LR-4: 私人仓库内部试点验证

Blocked by: LR-1, LR-2, LR-3, remediation Tasks 17-18

Files: 创建 `docs/plans/YYYY-MM-DD-internal-pilot-record.md` 与 `docs/zh-CN/plans/YYYY-MM-DD-internal-pilot-record.md`（日期=执行日期；仅脱敏摘要，详细私人记录留在仓库外）；可选在 `docs/plans/` 下增加辅助/report 模板；通过现有 CLI 命令（`init`、`adopt`、`packs install <profile|--declared>`、`sync`、`check`、`upgrade --dry-run`、`recover --json`）测试/检查。

1. 准备脱敏试点检查单：仓库形态（独立或嵌套/workspace/submodule/worktree）、版本/commit、命令与退出码、发现问题、修复/豁免、未覆盖项；不含内部名称、主机、home 路径或秘密。
2. 在 1–2 个真实私人仓库（至少一个非 self-host，条件允许时包含 workspace/submodule/worktree）执行试点：`python3 -m agents_kit --repo <repo> init|adopt` -> `packs install <profile|--declared>` -> `sync` -> `check`，适用时加 `upgrade --dry-run` 或 `recover --json`（不带 `--write` 的只读检查）。
3. 在试点记录中写脱敏结果；将阻塞项登记到 backlog/后续任务（不要写回已关闭的修复计划任务列表），不隐藏失败。
4. 阻塞修复后（如适用）重跑试点命令。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`。
6. 仅在获授权时提交：`docs(pilot): record sanitized internal pilot evidence`。

### LR-5: 1.0 就绪评审与发布门槛

Blocked by: LR-1, LR-2, LR-3, LR-3A, LR-4, remediation Tasks 1-18

Files: 修改 `CHANGELOG.md`，如尚不存在则创建 `CHANGELOG.zh-CN.md`，创建 `docs/plans/YYYY-MM-DD-1.0-readiness-record.md` 与 `docs/zh-CN/plans/YYYY-MM-DD-1.0-readiness-record.md`，修改 `agents_kit/__init__.py`、`pyproject.toml`、`setup.py`、`.python-version`、`.github/workflows/ci.yml`（若保留）、`.github/workflows/release.yml`（若保留）、`CONSTRAINTS.md`、`CONSTRAINTS.zh-CN.md`、`.agents/rules/agentskit/constraints.md`、`packs/targets/default.json`、`.agents/targets.json`、`.agents/kit.lock`、`.agents/skills/**/SKILL.md`、`packs/index.json`、`agents_kit/gates/skills.py`、`agents_kit/pack_catalog.py`、`agents_kit/cli/dispatch.py`、`agents_kit/cli/emit.py`、`docs/11-workflow-layering.md`、`docs/zh-CN/11-workflow-layering.md`、`docs/12-cli-reference.md`、`docs/zh-CN/12-cli-reference.md`、`docs/05-distribution.md`、`docs/zh-CN/05-distribution.md`、`docs/06-dev-workflow.md`、`docs/zh-CN/06-dev-workflow.md`、`PROTOCOL.md`、`PROTOCOL.zh-CN.md`、`README.md`、`README.zh-CN.md`、`MANUAL.md`、`MANUAL.zh-CN.md`、`ROADMAP.md`、`docs/03-features.md`、`docs/zh-CN/03-features.md`、`docs/08-risks-decisions.md`、`docs/zh-CN/08-risks-decisions.md`、`.agents/memorys/status.md`、`.agents/memorys/backlog.md`；测试 `tests/test_packaging.py`、`tests/test_presets.py`、`tests/test_workspace.py`、`tests/test_upgrade.py`、`tests/test_governance_gates.py`、`tests/test_packs_adapters.py`、`tests/test_cli.py`。

1. 为以下就绪检查编写失败测试：公共契约清单与 ADR 状态冻结；旧 Skills 顶层 `tier`/`requires` 已从 gates/catalog/code 移除且内容迁移完成（修复计划 D-07），0.3.x 弃用窗口完成；Python 支持底线决策已记录并明确复评最低版本（修复计划 D-04）且有显式 owner 裁决；本地/私人冒烟证据含条件允许时的 Windows cmd wrappers，或显式记录 owner 接受的缺口（不要求可选 CI）；私人试点阻塞项已关闭或显式豁免；host e2e/rollout 证据真实，若未达到 14 天/10 会话下限则 1.0 可在诚实 `inconclusive`/`exit0_only` 证据、不禁用 server 且记录残余风险的状态下关闭，但不得绕过下限；readiness record 中记录 owner 与 ISO date 的签核；docs/check/tests 全绿。
2. 运行聚焦就绪测试（清单未完成前预期失败）。
3. 仅在所有就绪项满足后为 `1.0.0` 实现版本/changelog/元数据更新；在 readiness record 中记录 owner/ISO date 签核与残余风险；按私人使用不新增公开发布签名/PyPI 任务；更新/归档路线图/backlog 状态。
4. 再次运行聚焦测试（预期通过）。
5. 验证：`python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json`、`python3 scripts/run_tests.py --jobs 6`；仅经单独明确 owner 授权才打 tag/发布。
6. 仅在获授权时提交：`release: prepare 1.0.0 readiness gate`。

## 1.0 后维护

- 1.0 后对 LR-1 stable 契约严格 SemVer：破坏 stable 契约的变更走 major；移除前至少一个 minor 的弃用提示；标记为 experimental 的契约在转正前豁免。
- 保持 ADR-0044 维护模式范围纪律；workspace/journal/recover/upgrade 编排/ecosystem-scan 无 owner 批准 ADR 不新增能力。
- 保持预设裁剪节奏与周期性 docs/check 审计；除非 owner 重新决定公开发布，否则维持私人使用分发约束。

## 延后与不计划（私人使用范围）

- 公开 PyPI/uvx/pipx 发布、GitHub 公开发布、外部 CI 证据、attestation/SBOM/PEP 740/Sigstore/GPG/minisign 签名：除非 owner 之后重新决定公开发布并有新裁决/ADR，否则不计划。
- 远程/共享 packs、独立 pack 版本/签名、长尾宿主适配器、MCP 远程认证客户端/gateway/runtime、daemon/lease/控制平面、额外 locale、个人全局技能安装：延后；仅在真实私人需求出现时通过 owner 批准 ADR 或明确请求重新打开。
- Rollout trial 结果仍锁定到 `2027-01-12T02:00:00Z` 且至少 10 个项目会话；否则 `inconclusive` 且不禁用任何 server。

## 验收标准

- Horizon 0 在私人使用调整下完成修复计划验收标准。
- Horizon 1 产出已声明公共契约清单/兼容政策、快速 pre-commit + 全量 pre-push hooks，以及与私人/本地分发一致的 docs/roadmap/backlog。
- Horizon 2 具备 1–2 个真实私人仓库的脱敏试点证据与完整 1.0 就绪清单及 owner 签核；失败门禁不允许隐藏豁免。
- 每个阶段都以新鲜输出通过 `python3 scripts/check-doc-links.py`、`PYTHONPATH=. python3 -m agents_kit --repo . check --json` 与 `python3 scripts/run_tests.py --jobs 6`。
- 未获 owner 明确授权不 commit/push/release；私人使用范围内不重新引入公开发布来源证明/签名或 PyPI 工作。
