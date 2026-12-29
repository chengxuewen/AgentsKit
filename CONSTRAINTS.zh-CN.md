# CONSTRAINTS

[English](CONSTRAINTS.md) | 简体中文

> AgentsKit 仓库硬约束。变更前必须阅读；违反约束的改动不得合并。
>
> 规范项目专属规则位于 [`.agents/rules/agentskit/`](.agents/rules/agentskit/constraints.md)，此处为摘要；[`.agents/rules/common/`](.agents/rules/common/) 保存原样的已安装 pack 基线规则。提交信息由 [docs/zh-CN/commit-conventions.md](docs/zh-CN/commit-conventions.md) 约束，并由 [scripts/commit-lint.py](scripts/commit-lint.py) 与 `.githooks/commit-msg` 强制执行。

## Always-On Core

1. 每次修改后立即验证；失败先停止、重读、恢复，不叠加修复。
2. 不为了让检查通过而弱化或绕过 gate/测试。
3. 不手改生成层；生成层问题回到源或生成器修复。
4. 未获所有者明确授权，不提交、不推送、不发布。
5. 结论必须带证据（命令输出或文件:行）；未验证的推断标注为推测。

## 范围边界

- **是**：Python 3.8+ 标准库 CLI、模板/包分发、确定性渲染、只读校验、显式升级与开发覆盖。
- **不是**：Agent 运行时、记忆引擎/存储、SQLite 锁/租约/inbox 服务、MCP 网关、LSP bridge、策略拦截器、TUI/WebUI、daemon。
- 保持 `.agents/` 为消费仓库唯一真源；不新增 `.outrigger/` 或并行配置树。
- 默认只启用实际使用的宿主（OpenCode + `project` 的 `.mcp.json`）；其它 adapter 必须可禁用，不冒充可用。

## 工程约束

- 仅标准库；无第三方运行依赖；兼容 Python 3.8 与 3.12。
- `check` / `status` / `doctor` 只读；不联网、不执行项目脚本。
- `sync` 不写 `.agents/` 源树、不穿过符号链接、不写 `forbidden_paths`。
- dev 模式不得修改 `kit.lock`；`AGENTS_KIT_FORBID_DEV=1` 时必须拒绝 dev 覆盖。
- 渲染必须幂等、输出确定性；生成文件不写具体 kit 版本号。
- 不输出/提交真实密钥、令牌或 `.agents/mcp.local.json`。
- 默认界面/文档语言为英文；面向用户的修改必须补充/维护 `zh-CN` 翻译，JSON 键名保持稳定英文。
- 提交卫生：遵循 `type(scope): subject`（英文小写祈使句，subject <= 72 字符，无结尾句号），body 说明 what/why 与实际验证，footer 仅使用支持 token；一个逻辑变更一个提交；除非明确要求否则不加 AI/工具署名。不得用 `--no-verify` 绕过 `.githooks`；通过 `./scripts/install-hooks.sh` 安装 hooks。
- 跨平台：保持 POSIX `.sh` 与 Windows `.cmd` 包装共享 Python 核心；测试不得写死 `/bin/...` 或无条件假设 POSIX 行为。
- 自治理 dogfooding：本仓库规范治理位于 `.agents/`（targets、mcp.json、`rules/agentskit/` 下的项目规则、skills、agents、memorys）；`rules/common/` 与 `skills/` 下的已安装预设文件保持原样并用 `packs install --declared` 刷新。MCP 生成文件、宿主适配器与 `AGENTS.md`/`AGENTS.zh-CN.md` 的 `agents-skills`/`agents-memory`/`agents-mcp` 区域均由 `sync` 生成；不要手改这些区域，使用 `sync --prune` 清理陈旧的生成宿主产物。

## 禁止项

- 禁止把完整 AgentOutrigger 控制平面需求重新引入本仓库（Basic Memory 适配器、写锁、租约、MCP 网关、LSP bridge、cdylib、WebUI）。
- 禁止未经确认更改仓库许可证或 Remote。
- 禁止跳过测试或仅凭手工观察宣称通过。
