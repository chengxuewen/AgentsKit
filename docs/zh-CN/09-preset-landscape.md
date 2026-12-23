# 09 · 预设全景：本地工作区与社区项目调研

[English](../09-preset-landscape.md) | 简体中文

本文记录 [`packs/`](../../packs/README.md) 内置预设库背后的调研（见 [ADR-0017](adr/0017-built-in-preset-library.md)）。目标是从已有工作区与社区 Agent 项目中提炼经验，再精选并校验一套可移植预设，而不是把找到的全部文件照搬进来。

## 1. 调研范围

### 1.1 本地工作区（机器调研，2026-12-21）

- 工作区/WorkBuddy 目录下 **约 20 个 `.agents/` 树**（含嵌套子项目与 WorkBuddy 副本），如 MediaServo、PolyOrch、VisiaEngine、AUDESYS、weftik、CxxKit、HWUV3D、DouChuan3DDocs、3DPProject、MSRCS-HUB、ms_rtc；其中 16 个包含 `.agents/skills/`（287 个技能目录，去重后 118 个技能名）。
- 这些树中的 **118 个唯一技能名**包含可复用流程/工程/治理技能（`think-before-act`、`skill-router`、`lesson-review`、`doc-audit`、`ecosystem-scan`、`test-harness`、`security-hardening`、`browser-testing`、`ci-cd-automation`、`incremental-implementation`、`api-interface-design`、`source-driven-development`、`performance-optimization` 等），以及大型工具专属族（Xmake 60+、Qt 10+、OpenSpec、工业/领域参考）。
- **14 个规则语言/领域包**：`common`、`cpp`、`csharp`、`dart`、`golang`、`java`、`kotlin`、`perl`、`php`、`python`、`rust`、`swift`、`typescript`、`web`（部分仓另有 `zh` 译文）。跨仓通用规则名包括 `agents`、`code-review`、`coding-style`、`constraints`、`decision-gates`、`development-workflow`、`edit-safety`、`git-workflow`、`hooks`、`lesson-memory`、`patterns`、`performance`、`security`、`skill-guide`、`testing`（含项目专属 Docker/platform/communication 共 21 个文件名）。
- **角色与专家团**：其他 `.agents/` 树在规则里引用共享角色名（`planner`、`architect`、`tdd-guide`、`code-reviewer`、`security-reviewer`、`build-error-resolver`、`e2e-runner`、`refactor-cleaner`、`doc-updater`、语言 reviewer 等），但没有角色卡目录。WorkBuddy/CodeBuddy 缓存了 **16 个专家插件**：13 个单 Agent 专家 + 3 个团队型插件（`ui-design-fullstack-team` 4 角色、`mn-team-lunwen` 6 角色、`fbsir-eight-seat-board` 9 角色），带明确 lead/members/交接协议。
- **全机 Agent 资产**：`~/.agents/skills`（32 个目录，多为 NocoBase 领域技能 + `orca-cli`）、`~/.codebuddy/skills-marketplace/skills`（295 个市场技能目录）、`~/.workbuddy/skills`（16）、`~/.qoder-cn/skills`（10）、`~/.junie/skills`（30）、`~/.qwen/skills`（30）、`~/.cache/opencode/skills`（4），以及 `~/.trae-cn/builtin_skills`（4）。体现了消费/领域技能的广度，也暴露出重叠多、依赖厂商/账号的问题。

### 1.2 社区项目

- **[Superpowers](https://github.com/obra/superpowers)**（MIT，v7.1.0，15 个技能）：完整软件开发流程——`using-superpowers`、`brainstorming`、`writing-plans`、`executing-plans`、`subagent-driven-development`、`dispatching-parallel-agents`、`test-driven-development`、`systematic-debugging`、`verification-before-completion`、`requesting-code-review`、`receiving-code-review`、`using-git-worktrees`、`finishing-a-development-branch`、`writing-skills`、`diagnosing-superpowers`。关键模式：技能优先触发规则、先设计/审批再编码、TDD 铁律、先证据后声明、按 severity 的评审闭环、渐进披露与会话启动 hook。
- **[Anthropic Agent Skills](https://github.com/anthropics/skills)**（19 个技能，逐目录许可证；Agent Skills 规范/最佳实践）：带触发词的 `name`/`description`、`SKILL.md` 控制在约 500 行内、按需加载 references、技能编写/评估，以及 `skill-creator`、`frontend-design`、`mcp-builder`、文档技能等样例。核心原则是只补充模型原本不知道的内容，并用真实提示词测试技能。
- **角色/Agent 集合**：[agency-agents](https://github.com/msitarzewski/agency-agents)（MIT，230+ persona/16 部门）、[wshobson/agents](https://github.com/wshobson/agents)（MIT，约 199 agents + 186 skills + commands，可按插件安装）、[VoltAgent/awesome-claude-code-subagents](https://github.com/VoltAgent/awesome-claude-code-subagents)（MIT，10 类 160+ subagents）。经验：角色权限/只读边界、按类别/插件选择性安装（避免一次加载几百条描述）、编排/元角色、模型分层路由。
- **其他生态工具**：rulesync/ruler/pre-commit/spec-kit 的项目级版本化生成与锁模式；技能目录（如 VoltAgent/claude-code-skills、awesome-claude-code、ComposioHQ/awesome-claude-skills）用于发现；OpenSpec 工作流技能依赖外部 CLI，因此保留为可选。

## 2. 关键发现

1. **规则天然分层**：精简 `common/` 基线（安全、编码风格、测试、安全审查、评审、工作流、编辑安全、Git、hooks、经验、模式、性能、编排、决策门、技能路由）+ 带 `paths:` 元数据的语言包，遵循“具体覆盖通用”的优先级，扩展性最好。
2. **少数流程技能价值最高**：设计/规划/执行/TDD/调试/验证/评审/写技能覆盖跨项目的高杠杆纪律；Superpowers 证明强制的技能触发与明确停止门禁比堆更多清单更能改变 Agent 行为。
3. **技能需要强触发描述与渐进披露**：描述是加载前唯一可见的元数据；正文聚焦（<约 500 行），深度细节放入按需加载的引用文件。避免重复模型默认常识。
4. **专家需要权限边界**：只读 reviewer/planner/architect 应禁用 edit/write/shell；可写角色需要明确范围与确认门禁。语言专属 reviewer 与专用视角（安全/性能/文档/无障碍）比一个巨型 reviewer 更可复用。
5. **专家团是编排元数据**：有效模式是 `lead` + `members` + 共享 `skills` + 阶段 + 退出标准 + 交接规则（见 WorkBuddy 团队与各类插件编排器）。不要模拟缺席专家，也不要把专家团做成 daemon/gateway。
6. **精选与署名**：社区目录大且重叠，上下文预算有限；内置只保留通用、可移植的技能/规则/角色/团队，工具/厂商专属包（Xmake、Qt、NocoBase、工业参考）和外部 CLI 工作流保留为可选/未来 pack，并在 [`packs/NOTICE.md`](../../packs/NOTICE.md) 记录来源/许可证。
7. **本地工作区包含真实踩坑经验**：规则中体现出反复出现的实践教训（编辑后立即验证、避免宽泛 `pkill -f`、检查管道退出码、保留平台/版本约束、区分工具怪癖与根因）。这些被抽象进通用规则和技能，而不是复制项目事故记录。

## 3. 新增到 AgentsKit 预设的内容

| 类别 | 位置 | 内容 |
|---|---|---|
| 规则 | [`packs/rules/`](../../packs/rules/README.md) | 22 个通用规则 + 16 个语言/领域包（83 个语言/领域规则文件；共 105 个规则文件） |
| 技能 | [`packs/skills/`](../../packs/skills/README.md) | 56 个技能：8 个薄工作流入口技能（[11-workflow-layering.md](11-workflow-layering.md)，ADR-0037）+ 48 个专项技能，覆盖质量、工程、运维、设计与治理；吸收 mattpocock/skills 工程纪律（ADR-0034） |
| 专家/角色 | [`packs/agents/`](../../packs/agents/README.md) | 27 张角色卡（3 lead + 24 专家/评审），带 Output format / Stop / When-not-to-use 契约；只读角色禁用 edit/write/shell |
| 专家团 | [`packs/teams/`](../../packs/teams/README.md) | 10 个团队：功能交付、调试响应、代码评审委员会、安全审计、发布就绪、文档治理、UI 设计、架构评审、迁移、事故复盘；均暴露停止/轮次/交接/交付物元数据 |
| 元数据/选择 | [`packs/index.json`](../../packs/index.json)、[`packs/profiles/`](../../packs/profiles/full.json)、[`packs/optional/`](../../packs/optional/README.md)、[`packs/EVALUATION.md`](../../packs/EVALUATION.md) | 机器可读目录；minimal/standard/product-delivery/frontend/backend-security/full profiles；optional 命名空间策略/模板；离线评测指引 |
| 记忆模板 | [`packs/memorys/`](../../packs/memorys/README.md) | status、conventions、decisions、pitfalls、backlog 模板 |
| 校验 | [`tests/test_presets.py`](../../tests/test_presets.py) | frontmatter/唯一性/引用/只读/输出与停止契约/团队元数据/预算/相似度/index-profile/optional 隔离校验（纯标准库 unittest） |
| 协议 | [`PROTOCOL.zh-CN.md`](../../PROTOCOL.zh-CN.md) | 可选 `.agents/teams/<team>.md` 与 packs/teams/index/profile/optional 说明 |

### 分层工作流入口技能

为了让深度专项库更易用，[ADR-0037](adr/0037-layered-workflow-entry-skills.md) 增加 8 个薄工作流入口技能（`tier: workflow`）作为小前台：`deliver-feature`、`review-change`、`debug-fix`、`refactor-architecture`、`ui-delivery`、`security-release`、`research-decide` 与 `docs-governance`。每个入口声明 `requires` 专项技能、展示用户可见计划、仅在阶段开始时加载专项技能、允许跳过/覆盖，并可回退到 `skill-router`/`using-skills`。专项技能仍可直接调用。`packs install` 对所选工作流传递安装必需的专项技能包；profiles 对工作流 requires 引用闭合；生成的根技能 marker 先列入口工作流。详见 [11-workflow-layering.md](11-workflow-layering.md)。

### 单人完整产品交付流程

单人可依次使用 6 个核心技能覆盖完整产品生命周期：

1. `spec-driven-development`：把想法整理为 `requirements.md`、`design.md` 与 `tasks.md`。
2. `api-interface-design`：先梳理模块/数据/调用边界并固定契约，再开始实现。
3. `frontend-design`：以双钻石启发的探索/定义/交付流程，由人掌控审美方向、独立截图评审 `design-reviewer` 打分迭代并加入有目的的图像/动效，而不是套用固定模板。
4. `incremental-implementation`：小块增量实现，每完成一块立即验证。
5. `browser-testing`：用真实浏览器/DevTools 模拟点击，采集控制台/网络证据与失败日志/截图。
6. `shipping-and-launch`：核对环境变量、构建产物、回滚方案与上线证据。

`feature-delivery-team` 共享同一套六技能流程用于多步骤交付；[`packs/profiles/product-delivery.json`](../../packs/profiles/product-delivery.json) 将主流程与质量/安全支持技能、`rules/common` + `rules/web` 及记忆模板打包为单人 profile。常见工作流别名对应规范技能名：`api-and-interface-design` -> `api-interface-design`，`frontend-ui-engineering` -> `frontend-design`，`browser-testing-with-devtools` -> `browser-testing`。

### 反 AI 同质化视觉设计流程

由于模型倾向预测大众稳妥的 token 选择，UI 预设显式对抗同质化（`frontend-design`、`rules/web/design-quality.md`、`ui-design-team`）：

1. **探索（发散）**：收集参考/情绪板，声明风格约束与反模式，产出 3 个真正不同的风格方向，由人选择方向与审美取舍。
2. **定义（收敛）**：将选定方向落地为 token/字体/布局/组件状态；增量实现，截取桌面/移动端/关键状态截图，由独立截图评审 `design-reviewer` 按 1-5 分打分（平均 >=4、无单项 <=2，最多 3 轮）。
3. **交付（打磨）**：删减冗余元素，只添加有目的的产品专属图像/3D/纹理或动效，移除常见 AI 生成痕迹（紫渐变 hero、发光 blob、均匀卡片网格、库存图标行、随机玻璃拟态），最后以浏览器/无障碍/性能检查与前后对比证据验收。

人类负责把控设计方向与审美取舍，AI 负责创意探索与快速落地。`design-reviewer` 是只读子 Agent，只依据 brief 与截图评分，不读取实现代码。

### mattpocock/skills 工程纪律移植（ADR-0034）

对 [mattpocock/skills](https://github.com/mattpocock/skills) commit `6634aff` 的分析促成对现有技能的增强与两个新技能（不重复命名）：

- **Grilling/领域**：`brainstorming` 按轮次处理设计树 frontier 并附推荐答案（事实由 Agent 查、决策由人定）；`domain-modeling` 采用 `GLOSSARY.md`/`GLOSSARY-MAP.md` 格式规则与三条件 ADR 门槛。
- **规格/计划/实现**：`spec-driven-development` 增加用户故事/测试 seam/测试决策；`writing-plans` 与 `incremental-implementation` 增加 tracer-bullet 切片、阻塞边/frontier 与 expand-contract 宽重构；`subagent-driven-development` 强调 fresh context 与 context pointer。
- **调试/TDD**：`systematic-debugging` 要求先建立紧凑 red-capable 反馈回路再提假设、最小化复现、排序可证伪假设、单变量插桩并在正确回归 seam 修复；`test-driven-development` 增加预约定 seam，拒绝同义反复/实现耦合/mock drift/水平切片测试。
- **评审/代码库**：`requesting-code-review` 并行运行 Standards（仓库标准 + Fowler smell baseline）与 Spec 子 Agent；新增 `codebase-design` 定义深模块/seam/adapter/leverage/locality 及 deepening 调研与 design-it-twice；`code-simplification` 应用删除测试。
- **原型/文档/复盘**：新增 `prototype` 覆盖可分享 HTML 逻辑演示与可切换 UI 变体；`writing-skills`/`context-engineering` 引入 context pointer、上下文/认知负载、完成标准、leading word、裁剪与阶段边界；`handoff`、`finishing-a-development-branch`（PR 体）与 `lesson-review`（环境复盘）同步增强。
- **未纳入**：issue tracker/triage/wayfinder/wizard/teach/software-factory/插件实现需要外部 tracker/harness 集成或范围更大；不打包上游脚本/文本。来源署名保留在 `packs/NOTICE.md`。

### 默认内置刻意排除

- **工具/厂商专属技能族**：Xmake（60+）、Qt/QML（ms_rtc）、NocoBase（15）、工业参考包（Beckhoff/CODESYS/ignition 等）、`archify`、`ui-ux-pro-max`、市场/消费类技能。它们在各自领域有价值，但对通用 kit 默认过专/过重；项目或未来可选 pack 可按需加入。
- **依赖外部 CLI 的工作流**：OpenSpec 技能需要 OpenSpec CLI，默认不打包；项目可本地引入或未来做成可选 pack。
- **巨型角色/persona 目录**：agency-agents/VoltAgent/wshobson 的数百 Agent 会挤占上下文且重叠；内置提供聚焦角色集与团队，项目可自行添加本地专家角色。
- **未审查脚本/提示词**：没有复制第三方可执行代码或提示词；`packs/` 仍为纯 Markdown/JSON，无网络或运行时依赖。
- **记忆引擎与重型框架**：Basic Memory、ReMe/MemoryScope、Mem0、Graphiti、Cognee、Letta 等服务不打包为预设；记忆保持冷 `.agents/memorys/*.md`；`targets.json.memory` 选择用户自行安装的外部 MCP 后端（默认 `basic-memory` / `reme`）或离线 `sqlite-fts5`/`markdown`，见 [10-memory-architecture.md](10-memory-architecture.md)（ADR-0026/ADR-0027）。

## 4. 与消费方衔接

- 内置规则/技能/角色/专家团内容以 `.agents/` 为唯一编写源（ADR-0029）；`packs/` 是薄目录/元数据/模板层，`packs/targets/default.json` 与 `packs/mcp/servers.json` 仍是 `init` 默认。
- 项目在 `.agents/targets.json` 选择 pack 名（`"packs": ["rules/common", "rules/rust", "skills/systematic-debugging", ...]`），并把选中内容放入 `.agents/` 对应目录（`rules/`、`skills/`、`agents/`、`teams/`、`memorys/`）。
- **实现状态**：预设内容在 AgentsKit 仓库中单源位于 `.agents/`（ADR-0029/ADR-0030），发布时组装为逻辑嵌入 `packs/` 资产；`agents-kit packs install <profile|pack-id...>` 将所选 pack 物化到消费方 `.agents/`（冲突安全，更新 `targets.json.packs` 与 `kit.lock` pack 账本，遵循 `forbidden_paths`；ADR-0019/ADR-0021/ADR-0030）；`sync`/`check` 渲染并校验 OpenCode/CodeBuddy/Qoder 适配器与根 AGENTS marker 区域；陈旧产物需 `sync --prune`。`upgrade` 可规划/写入 pack/版本升级与已映射 `lock.files` 模板目标并显式写 `.rej` 候选（ADR-0039；未知 `lock.files` 路径 fail-closed；内容匹配的已知模板由 `packs install` 记录）；远程共享 packs 仍属路线图。
- **单源编写（ADR-0029）**：内置规则/技能/角色/专家团内容只在 `.agents/` 保存一份；`packs/` 是薄目录/profiles/模板/元数据层，发布构建按 `packs/index.json` 从 `.agents/` 组装完整逻辑 `packs/` 资产树。下表链接指向薄分类 README；内容文件位于 `.agents/{rules,skills,agents,teams}/`。
- **第二阶段（2026-12-21 裁决，ADR-0018）**：核心扩展至 105 个规则、44 个技能（ADR-0022 后为 45，ADR-0026 后为 46）、26 个角色、10 个专家团；角色新增输出/停止/不适用契约；专家团新增停止/轮次/交接/交付物元数据；`packs/index.json` + profiles 提供机器可读选择元数据；`packs/optional/` 提供经审核的非默认命名空间；`tests/test_presets.py` 强制 description 预算、相似度、契约、index/profile 一致性与 optional 隔离；`packs/EVALUATION.md` 记录离线触发/行为评测方法。
- 技能与规则是指令，不能绕过项目约束、门禁或所有者审批。专家团是声明式元数据；adapter 支持后宿主可渲染为编排指令。

## 5. 来源与证据

- 本地调研命令：2026-12-21 对 `~/.agents`、`~/.codebuddy`、`~/.workbuddy`、`~/.qoder-cn`、`~/.cache/opencode` 及各工作区 `.agents/` 树做文件系统盘点。
- 社区参考：Superpowers（`https://github.com/obra/superpowers`）、Anthropic Agent Skills（`https://github.com/anthropics/skills`）、addyosmani/agent-skills（`https://github.com/addyosmani/agent-skills`）、mattpocock/skills（`https://github.com/mattpocock/skills`，2026-12-22 分析 commit `6634aff`）、EveryInc/compound-engineering-plugin（`https://github.com/EveryInc/compound-engineering-plugin`）、agency-agents（`https://github.com/msitarzewski/agency-agents`）、wshobson/agents（`https://github.com/wshobson/agents`）、VoltAgent/awesome-claude-code-subagents（`https://github.com/VoltAgent/awesome-claude-code-subagents`）、Trail of Bits skills（`https://github.com/trailofbits/skills`）。
- 预设清单/署名：[`packs/README.md`](../../packs/README.md)、[`packs/NOTICE.md`](../../packs/NOTICE.md)。
