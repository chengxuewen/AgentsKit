# 提交信息规范

[English](../commit-conventions.md) | 简体中文

本文定义 AgentsKit 仓库的提交信息与提交卫生规则。规则同时适用于人类贡献者与 AI 辅助提交，并由 [`.githooks/commit-msg`](../../.githooks/commit-msg) 调用 [`scripts/commit-lint.py`](../../scripts/commit-lint.py) 在本地强制执行。默认配置见 [`.commitlint.json`](../../.commitlint.json)。

## 1. 调研总结与来源

在确定规则前，我们调研了社区主流规范与工具，并选择一套适合 Python 3.8+ 仅标准库项目的、可自动执行的精简策略：

| 来源 | 采纳的核心思想 | 对 AgentsKit 的影响 |
|---|---|---|
| [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) | 结构化 `<type>[optional scope]: <description>`，可选 body 与 footer；用 `BREAKING CHANGE:`/`!` 表达不兼容变更 | 采用 type/scope/subject 语法与 footer 约定；使用 `BREAKING CHANGE:`（同时接受 `BREAKING-CHANGE:`）、`Refs:`/`Closes:`；不引入 npm 发布工具链 |
| [Angular 提交信息规范](https://github.com/angular/angular/blob/main/CONTRIBUTING.md#commit) | 明确 type 列表、可选 scope、简短祈使句 subject、body 说明动机与差异、footer 记录破坏性变更/引用 | 英文祈使句、首词小写、无结尾句号；body 说明 what/why；scope 映射模块 |
| [commitlint](https://commitlint.js.org/) / [规则参考](https://commitlint.js.org/reference/rules.html) | 基于规则校验 type 枚举、scope 格式、subject 长度/大小写、header 长度、body/footer 空行 | 用标准库 Python 实现可校验子集（`type-enum`、`scope-format`、`subject-max-length`、`header-max-length`、`body-leading-blank`、`footer-leading-blank`、`footer-format`）；不依赖 Node.js |
| [gitlint](https://jorisroovers.com/gitlint/) / [规则](https://jorisroovers.com/gitlint/latest/rules/) | 标题/正文行长限制、body/footer 分隔、祈使句检查 | 强制 header <= 100、subject <= 72、body 行 <= 100、body/footer 空行分隔及祈使句/空泛词启发式检查 |
| [Kubernetes 提交信息指南](https://github.com/kubernetes/community/blob/master/contributors/guide/pull-requests.md#commit-message-guidelines) | 简洁单行摘要、解释性正文、引用 trailer、可评审/原子化变更 | subject 简洁具体；需要时用 `Refs:`/`Closes:`；一个逻辑变更一个提交 |
| [Pro Git — Commit Guidelines](https://git-scm.com/book/en/v2/Distributed-Git-Contributing-to-a-Project#_commit_guidelines) | 摘要约 50 字符、空行分隔、正文约 72 字符换行、祈使句 | subject 简短祈使句（硬限制 72，尽量 <= 50）、标题后空行、正文换行（硬限制 100，尽量 <= 72）。Git 本身不强制这些规范，需要 hook/lint 落地 |

综合取舍：

- **仅标准库**：自行实现小型 linter，不引入 Node `commitlint` 或 Python `gitlint` 作为运行依赖。
- **可执行而非口号**：规则保持窄而可自动验证；正文质量与“是否解释 why”仍由评审负责。
- **revert 与 merge**：回滚使用 `revert:` 提交；当前 linter 不对 merge 提交做特殊豁免，保持线性历史，未来若采用 merge 流程需显式调整 lint 规则。
- **不强制 AI/工具署名 trailer**：人类与 AI 使用同一格式；仅当所有者/项目确有要求时添加 `Co-authored-by:`/`Signed-off-by:`。

## 2. 格式

```text
<type>(<scope>): <subject>

<body>

<footer>
```

- scope 可选；`<type>(<scope>): <subject>` 与 `<type>: <subject>` 均合法。
- header 必须单行：`type`、可选 `(scope)`、冒号、一个空格、subject。
- header 与 body 之间恰好一个空行；body 与 footer 块之间一个空行。

### 2.1 type 枚举

| type | 用途 |
|---|---|
| `feat` | 用户可见能力或新行为 |
| `fix` | 缺陷修复或正确性修复 |
| `docs` | 仅文档、注释、README/MANUAL/PROTOCOL/ADR 文本 |
| `refactor` | 不改变预期行为的内部重构 |
| `test` | 新增或修复测试、fixture、测试辅助 |
| `chore` | 维护、仓库工具、配置、hooks、杂务 |
| `build` | 打包、发布构建脚本、依赖/构建工具变更 |
| `ci` | CI 配置与自动化 |
| `perf` | 性能优化 |
| `revert` | 回滚先前提交 |
| `style` | 仅格式/空白，不改逻辑 |

拒绝 `wip`、`update`、`misc` 等临时 type；按主要意图选择 type；不要在同一个提交里混合无关 type，应拆分提交。

### 2.2 scope

scope 可选但建议在变更局部时填写；使用小写模块/领域名（字母、数字、`.`、`_`、`/`、`-`），例如本仓库可用：

`cli`、`mcp`、`init`、`sync`、`check`、`status`、`doctor`、`adopt`、`guard`、`config`、`i18n`、`launcher`、`hooks`、`commits`、`agents`、`rules`、`skills`、`memory`、`readme`、`docs`、`protocol`、`tests`、`packaging`。

### 2.3 subject

- 英文、ASCII、祈使句："add"、"fix"、"document"、"enforce"，不要用 "added"/"adds"/"adding"。
- 首词小写。
- 简洁具体；避免 "update stuff"、"fix bug"、"misc changes"、"wip" 等空泛表达。
- 无结尾句号（`.` 或 `。`）。
- 最大 **72 字符**（尽量 <= 50）；禁止重复空格。

正确示例：

```text
feat(mcp): add per-project override merge
fix(guard): reject symlinked generated targets
docs(readme): clarify clone placement and shims
test(commit): cover footer and body lint rules
```

错误示例：

```text
feat: Added mcp support.
fix: update stuff
wip: misc
docs(cli): Update docs
```

### 2.4 body

- 默认要求（`.commitlint.json` 中 `require_body: true`；简单提交可通过配置关闭）。
- 说明**改了什么、为什么改**、约束/决策与副作用，不要只复述 diff。
- 使用英文（文档正文可引用中文标识符）。
- 每行 **<= 100 字符**（尽量 <= 72）；段落间空行分隔。
- 写明验证命令与实际结果，尤其是行为变更：

```text
Validation:
- python3 -m unittest discover -s tests (<N> tests pass)
- python3 scripts/check-doc-links.py (RELATIVE_LINKS_OK + DOC_PARITY_OK + DOC_STYLE_OK)
```

### 2.5 footer

footer 位于 body 之后，并用一个空行分隔。`.commitlint.json` 支持的 token：

- `BREAKING CHANGE: <说明>` 或 `BREAKING-CHANGE: <说明>`：破坏性变更，需说明迁移方式。
- `Refs: #123` / `Closes: #123` / `Fixes: #123`：issue/引用链接。
- 可选 trailer：`Reviewed-by:`、`Co-authored-by:`、`Signed-off-by:`。
- 每个 footer 必须是 `<Token>: <非空 value>`；`BREAKING CHANGE missing colon` 或 `Refs:` 等格式错误会失败。
- 默认不添加 AI/工具署名 trailer，除非所有者明确要求。

## 3. 提交卫生与原子提交

- 一个逻辑变更一个提交；不要混合重构、功能、格式化和无关文档，拆成小而可评审的提交序列。
- 每个提交在其范围内应保持仓库可用；提交前运行相关检查。
- 不提交构建产物（`dist/`、`*.pyz`）、缓存（`__pycache__/`）、密钥/令牌或 `.agents/mcp.local.json`。
- 不手改生成文件（`.mcp.json`、`.opencode/opencode.json`、launcher 产物）；修改 `.agents/`/模板后运行 `sync`，生成层变更与源变更放在同一逻辑提交。
- 不使用 `git commit --no-verify` 绕过 hook；若 hook 本身有问题，单独提交修复 hook/配置。
- 只允许重写未推送提交信息（`git commit --amend`/交互式 rebase），且不得改变原提交的代码树/内容；不得重写已推送历史。

## 4. 本地工具与强制约束

linter 仅依赖标准库 Python 3.8+，跨平台可用：

```bash
# 校验消息文件（.githooks/commit-msg 使用）
python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG

# JSON 输出与退出码
python3 scripts/commit-lint.py --message-file msg.txt --json
git log -1 --format=%B | python3 scripts/commit-lint.py --stdin

# 校验一个 git revision 范围内的每个提交（CI/PR 模式）
python3 scripts/commit-lint.py --range origin/main..HEAD
```

退出码：`0` 合法，`1` 存在违规，`2` 用法/IO/配置错误（包括非法 git revision 范围）。`--range` 不能与 `--message-file` 或 `--stdin` 混用；空范围视为合法并报告检查了 0 个提交。范围 JSON 增加 `mode`、`range`、`commits_checked`、`commits`，并在扁平 `errors` 中带上失败提交的 SHA 与 subject。

配置解析：优先 `--config PATH`；否则读取当前目录或仓库根目录的 `.commitlint.json`；否则使用内置默认值。支持的键（见 `.commitlint.json`）：`allowed_types`、`allow_scopes`、`require_scope`、`scope_pattern`、`max_header_length`、`max_subject_length`、`max_body_line_length`、`require_body`、`require_blank_line_after_header`、`forbid_trailing_period`、`disabled_words`、`past_tense_words`、`gerund_words`、`allowed_footer_tokens`。

Git hooks（本地配置，由仓库脚本管理）：

```bash
./scripts/install-hooks.sh   # 设置 core.hooksPath=.githooks（每个 clone 执行一次）
```

- `.githooks/commit-msg`：执行 `scripts/commit-lint.py --message-file "$1"`，拦截非法提交信息。
- `.githooks/pre-commit`：运行 `agents-kit check --staged`（暂存区 Git 索引快照）、相对 Markdown 链接检查以及 commit-lint 单元测试。
- CI/远端检查可运行相同命令：`python3 scripts/commit-lint.py --message-file <saved-message>`、`python3 scripts/commit-lint.py --range <base>..<head>`（校验范围内每个提交；CI 工作流对 PR 使用 base..head，对新分支回退到 `HEAD~1..HEAD` 或 `HEAD`）与 `python3 -m unittest discover -s tests`（离线、无需网络）。
- Windows：Git for Windows 提供 `.githooks/*` 所需的 POSIX shell；手动执行时可直接用 `py -3 scripts/commit-lint.py --message-file ...`。

### AI 自动提交

自动化 Agent 与 AI 编码工具必须遵循完全相同的规则：

1. 使用英文祈使句的 `type(scope): subject` 标题。
2. 写真实 body 说明 what/why 以及实际执行过的验证命令。
3. 仅在适用时使用 footer（`BREAKING CHANGE:`、`Refs:`、`Closes:`）；默认不添加工具/AI 署名。
4. 提交前运行相关测试/lint，不宣称未执行的验证。
5. 不绕过本地 hooks；不把生成产物或密钥提交进仓库。
