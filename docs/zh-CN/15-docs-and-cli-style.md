# 15 · 文档与 CLI 风格

[English](../15-docs-and-cli-style.md) | 简体中文

本页约定 AgentsKit 文档、手册与 CLI 帮助的组织方式与格式。原则参考社区广泛采用的做法：[Diátaxis](https://diataxis.fr/)（文档结构）、[Command Line Interface Guidelines](https://clig.dev/)（CLI 行为）、[Standard Readme](https://github.com/RichardLitt/standard-readme)（仓库首页）、[Keep a Changelog](https://keepachangelog.com/) 与 [Conventional Commits](https://www.conventionalcommits.org/)。

## 1. 文档角色（Diátaxis）

| 文档 | 角色 | 读者需求 |
|---|---|---|
| [README.md](../../README.md) / [README.zh-CN.md](../../README.zh-CN.md) | 首页：是什么/为什么、安装、快速开始、常用命令、文档地图、贡献、许可 | 快速了解项目并上手 |
| [MANUAL.md](../../MANUAL.md) / [MANUAL.zh-CN.md](../../MANUAL.zh-CN.md) | 使用者速查手册 | 日常工作命令与流程 |
| [PROTOCOL.md](../../PROTOCOL.md) / [PROTOCOL.zh-CN.md](../../PROTOCOL.zh-CN.md) | 规范协议与数据契约（权威） | 精确兼容性/schema 规则 |
| [docs/12-cli-reference.md](12-cli-reference.md) | CLI 命令、参数、退出码与 JSON 参考 | 查具体 flag 或输出结构 |
| [docs/13-configuration-reference.md](13-configuration-reference.md) | MCP、targets 与 lock 配置参考 | 查配置字段或生成文件 |
| [docs/14-recipes-and-troubleshooting.md](14-recipes-and-troubleshooting.md) | 目标导向流程与故障修复 | 完成任务或从错误恢复 |
| [docs/01-positioning.md](01-positioning.md) 至 [docs/11-workflow-layering.md](11-workflow-layering.md) | 解释、架构、调研与设计背景 | 理解工具为何如此设计 |
| [docs/adr/](adr/) | 架构决策记录 | 长期决策、备选方案与后果 |
| [CONTRIBUTING.zh-CN.md](../../CONTRIBUTING.zh-CN.md) | 贡献流程与评审要求 | 安全地修改仓库 |
| [CHANGELOG.md](../../CHANGELOG.md) | 按版本记录用户可见变更（Keep a Changelog 风格） | 查看变化 |

每页只承担一种角色：教程不变成参数全集，参考页不重复教程，长期决策放入 ADR 而不是多页散文重复。

## 2. README 与手册规则

- 以标题、语言切换与 120 字符内简介开头；写清当前版本，未实现功能明确标注。
- 长页面保留目录；列出全部 `##` 章节。安装/快速开始放在详尽参考之前。
- README 不复制完整 CLI/配置参考，而是链接到参考页；README 回答“是什么、怎么装、先跑什么”。
- 手册命令必须可复制且与当前行为一致；计划/保留参数标注为保留项（当前退出 2），或放入明确标注的路线图章节。
- 生成/kit 管理的文件明确标注，绝不引导读者手改生成产物。

## 3. 语言与链接规则

- 英文为主文档；每个面向用户的文档都有 `zh-CN` 镜像，章节结构一致（标题、代码块数量与表格行数一致）。同一变更内同时更新。
- 每份成对文档开头放语言切换链接，并链接到镜像语言版本，不混用语言。
- 使用相对 Markdown 链接；校验文件目标与页内 `#anchor`。能提升可扫描性的场景使用带标签链接，而非裸 URL。
- 保持目录链接稳定；迁移内容时同步更新链接，不留下陈旧引用。
- `scripts/check-doc-links.py` 校验相对链接、锚点目标、镜像结构与基本 Markdown 卫生（`RELATIVE_LINKS_OK`、`DOC_PARITY_OK`、`DOC_STYLE_OK`）。

## 4. Markdown 格式规则

- 围栏代码块必须声明语言（`bash`、`json`、`python`、`text` 等）；命令输出、目录树与示意图用 `text`。
- 表格行内代码中的管道符需转义（`\|`），否则会破坏表格列。
- 使用 ATX 标题（`#`、`##`、`###`），每页一个 `#` 顶级标题；不要为了视觉强调跳级。
- 标题、列表、表格与围栏块前后保留一个空行；避免行尾空白。
- 参数/配置速查优先用简洁表格，规则优先用短列表；避免多段长文本单元格。
- 稳定标识符用反引号（`AGENTS_KIT_DEV`、`--repo`、`.agents/targets.json`）；JSON 示例保持合法。

## 5. CLI 帮助契约

社区 CLI 指南（clig.dev）强调 human-first、可发现与可预期。AgentsKit 继续使用标准库 `argparse` 并遵循：

- `-h` / `--help` 必须在主命令、所有子命令与嵌套动作可用；`--version`（及 `-V`）打印 `agents-kit <version>` 并退出 0。
- 主帮助以一行描述开头，随后列出 `Commands`/`命令`，再列简明全局参数；结尾提供 `Examples`/`Workflows`/`Documentation`/`Exit codes` 区块，按约 100 列换行且不依赖网络。
- 子命令/动作帮助只显示精简全局参数文本 + 自身参数 + 简短 `Examples`；不在每个命令重复完整全局参数长文。
- 保留或占位参数/命令在帮助中明确标注（`reserved (not implemented)`、`not implemented yet`）；帮助绝不把占位项描述为可用功能。
- 帮助本地化（默认 `en`，`--lang`/`AGENTS_KIT_LANG` 切换 `zh-CN`）；新增文案同时加入 `agents_kit/i18n.py` 两个目录，并由 key/placeholder 对齐测试覆盖。
- 主要输出到 stdout；警告、诊断和错误到 stderr。`--json` 在 stdout 输出单个确定性 JSON 文档（致命错误亦然），JSON 键在各语言保持稳定英文。
- 退出码属于契约：`0` 成功/无问题，`1` check/packs/workspace 校验存在 findings/冲突，`2` 用法/配置/guard/未实现命令错误。禁止静默 no-op 参数。
- 默认纯文本输出，不要求颜色/ANSI 转义；命令不进行交互式提示。

## 6. 变更检查清单

- 页面是否保持其 Diátaxis 角色，避免与其它页面重复？
- 英文与 zh-CN 镜像结构是否对齐，链接/锚点是否有效？
- 围栏代码块是否带语言，表格是否没有未转义管道符？
- `agents-kit -h` / `<command> -h` 是否精简、含示例、标出占位/保留项？
- 是否同时更新两种语言的 i18n 文案、帮助/行为测试，并在行为或策略变化时更新 CHANGELOG/ADR/memory？
