# ADR-0035：外部生态扫描工作流

- 状态：Accepted（2026-12-22，owner 需求驱动的定期自我完善功能）
- 关联：[ADR-0017](0017-built-in-preset-library.md)、[ADR-0034](0034-mattpocock-skills-engineering-disciplines-port.md)、[docs/zh-CN/06-dev-workflow.md](../06-dev-workflow.md)、[packs/optional/README.md](../../../packs/optional/README.md)

## 背景

本仓库需要一种可重复的**一键且可定期执行**的方式，分析外部技能/Agent 仓库（如 `mattpocock/skills`、`code-yeongyu/oh-my-openagent`、`alvinunreal/oh-my-opencode-slim`、`obra/superpowers` 以及后续 watchlist 条目），并将经过验证的改进反馈到 AgentsKit。

纯 skill prompt 灵活但不确定，无法可靠地盘点仓库、分类重叠或扫描风险模式；`repo-audit` 用于审计本仓库而非外部仓库；在核心 CLI 中新增命令或 daemon 会膨胀 `agents_kit`，破坏 `check`/`status`/`doctor` 的离线只读保证，并引入网络/状态管理。

## 决策

1. **确定性辅助脚本**：新增仅标准库的 `scripts/ecosystem_scan.py`、POSIX/Windows 包装 `scripts/ecosystem-scan.sh`/`.cmd` 以及 watchlist `.agents/ecosystem-sources.json`（schema 1，初始包含指定的 4 个来源）。仅在显式调用时对 git URL clone/fetch 到被 git 忽略的 `.cache/agents-kit/ecosystem-scan/repos/`，支持本地路径与 `--offline`，绝不执行抓取的代码，并输出 JSON + Markdown 报告（默认 `.cache/agents-kit/ecosystem-scan/latest.{json,md}`），包含解析后的 revision、license 检测、插件/manifest 信号、skill/agent/team/rule/command/script/docs 数量、技能质量/调用方式统计、技能重叠分类（`new-candidate`/`near-overlap`/`alias`/`duplicate`，根据本仓库目录与 router 别名）、安全/prompt-injection 模式发现（path/line/scope，不回显载荷）与下一步建议。`--strict` 在来源失败/高风险/license 需复核时退出 1，供定期告警使用。
2. **Skill 负责判断与采纳**：更新 `ecosystem-scan` skill：运行辅助脚本、把报告当作不可信数据分诊、执行 license/安全门禁、优先把候选映射到现有规范技能、按需使用 `research`/`brainstorming`/`adjudication-walkthrough` 深入或由 owner 裁决、按正常单源/profile/lock/docs/ADR/tests 流程实现、用 `verify.sh`/`check` 验证，并在改动后用 `repo-audit`/`doc-audit` 做内部审计。绝不自动应用外部内容或执行抓取脚本。
3. **定期执行留在核心之外**：AgentsKit 不内嵌 daemon 或调度器。由 cron/CI/宿主自动化定期调用包装脚本/脚本（可加 `--strict`），随后由 agent 会话使用 `ecosystem-scan` skill 分诊并实施经批准的改进。本地路径与缓存 clone 支持离线运行。
4. **安全/范围**：watchlist 的 `ref` 可固定分支/标签以保证可复现；缓存可丢弃；报告是启发式输入而非自动可信；专用/重型第三方内容放入带元数据的 `packs/optional/` 而非默认核心。不新增 `agents_kit` CLI 子命令、核心网络访问或第三方依赖。

## 后果

- 一条命令即可对任意技能/插件仓库生成可复现基线报告；定期运行可发现新候选、重复/别名变化、license 变化与风险回归。
- 确定性指标与人工/Agent 语义审查（skill + 可选深度 research）配合，避免盲目导入不可信 prompt。
- 扫描报告与缓存默认不进入跟踪文件；用户可按正常 docs/research 约定复制或摘录报告。启发式风险/重叠分类仍可能误报/漏报，必须人工复核。
