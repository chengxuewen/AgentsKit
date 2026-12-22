# ADR-0038：文档信息架构与 CLI 帮助契约

- Status: Accepted（2026-12-22，自审后续）
- Related: [README.zh-CN.md](../../../README.zh-CN.md), [docs/zh-CN/15-docs-and-cli-style.md](../15-docs-and-cli-style.md), [PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md), [.agents/memorys/backlog.md](../../../.agents/memorys/backlog.md)

## 背景

仓库的 README 增长到 1100+ 行，混入了首页介绍、安装说明、完整 CLI 参考、配置参考、典型流程、故障排查与开发指南，`README.zh-CN.md` 同步膨胀。同时 CLI `-h` 在每个子命令重复完整的 `--repo`/P-mode 长文，分层工作流 epilog 是一整段长文，占位命令 `upgrade` 未在帮助中标注，且未展示示例或退出码。社区做法（Standard Readme、Diátaxis、clig.dev）共同指向：简洁 README、按读者需求划分的文档结构、可发现且示例优先的精简 CLI 帮助。

## 决策

建立统一的文档与 CLI 帮助契约：

1. **按 Diátaxis 划分文档角色**：README 作为首页（是什么/为什么、安装、快速开始、常用命令、文档地图、贡献、许可）；MANUAL 作为使用者速查手册；PROTOCOL 保持规范权威；详细参考迁至 `docs/12-cli-reference.md` 与 `docs/13-configuration-reference.md`；目标导向流程/故障修复迁至 `docs/14-recipes-and-troubleshooting.md`；docs/01–11 保持解释/设计调研。新增 `CONTRIBUTING.md`（含 zh-CN 镜像）与 `docs/15-docs-and-cli-style.md` 固化规则并纳入门禁。
2. **简洁 README + 完整参考页**：README 保持可导航，带简要目录，链接到参考/流程页而非重复完整 CLI/配置内容。英文与 `zh-CN` 镜像结构对齐并在同一变更内更新。
3. **CLI 帮助契约**：`-h`/`--help` 在主命令、所有子命令及嵌套动作可用。主帮助按约 100 列布局，分组显示 `Commands`、简明全局参数、`Examples`、`Documentation` 与 `Exit codes`；子命令显示精简全局参数、自身参数与示例，不重复完整全局长文。新增 `-V` 作为 `--version` 短别名。保留参数与占位命令（`upgrade`）明确标注。帮助保持 `en`/`zh-CN` 双语、纯文本、离线且确定。
4. **文档/风格门禁**：扩展 `scripts/check-doc-links.py`，在现有镜像一致性之上校验相对链接、本地 Markdown 锚点、EN/zh-CN 镜像结构以及基本 Markdown 卫生（围栏代码块语言、表格行内代码管道转义）。输出 `RELATIVE_LINKS_OK`、`DOC_PARITY_OK`、`DOC_STYLE_OK`，由 CI/verify/pre-commit 自动执行。
5. **测试与变更纪律**：新增帮助结构/标签/本地化与文档风格门禁测试；行为契约变更同步记录到 PROTOCOL/ADR 与 CHANGELOG；延后事项记入 backlog。

## 后果

- 新读者看到简洁首页，并可清晰进入参考、操作指南与解释内容；维护者编辑单一角色页面，不再维护巨型 README。
- CLI 帮助更短更易扫描，同时主帮助保留完整全局参数语义；既有命令/参数保持兼容。
- 文档格式与双语镜像漂移从依赖评审变为机械门禁。
- README 拆分到 `docs/12`–`docs/14` 需要维护新镜像对与链接目标，链接/镜像/风格门禁保护其不漂移。
- 不引入运行时依赖、网络访问或生成输出布局变化。
