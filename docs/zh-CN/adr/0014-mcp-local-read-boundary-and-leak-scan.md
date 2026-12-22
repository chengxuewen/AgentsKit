# ADR-0014：`.agents/mcp.local.json` 读取边界与泄漏扫描

- 状态：Accepted (2026-12-21，用户逐项裁决通过)
- 相关：[docs/zh-CN/adr/0009-offline-fail-closed-mcp-launcher.md](0009-offline-fail-closed-mcp-launcher.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

`.agents/mcp.local.json` 保存运行期本地 env/密钥覆盖。当前文档写着“仅 launcher 运行期读取”，但 `gates/mcp.py:53,302-306` 的 `check` 也会读取它，收集潜在 secret 值与生成的 `.mcp.json`/opencode 内容比对以报告 `MCP_LOCAL_SECRET_LEAK`。实现更利于泄漏检测，但文档边界与代码矛盾。彻底移除本地文件支持会破坏现有模板/launcher 行为，也让无法用外部环境变量注入多项配置的用户更不便。

## 决策

采用 **launcher 运行期读取 + `check` 只读泄漏扫描**，并显式写入协议：

1. launcher 在运行期读取 `.agents/mcp.local.json` 合并服务器覆盖/env。
2. `check` 可只读读取 `.agents/mcp.local.json`，仅用于比对生成 MCP 文件中是否出现其值；绝不在人类输出、JSON findings、日志或错误消息中打印收集到的值，也绝不把文件/内容写入生成层。
3. `sync`、渲染器、`mcp list`、`status`、`doctor` 及其他命令不得读取 `.agents/mcp.local.json`。
4. 本地覆盖文件缺失/不可读/非法时 `check` 安全跳过；文件保持未跟踪/被 `.gitignore` 忽略，绝不渲染。
5. 将 PROTOCOL/README/MANUAL/ADR 文案从“仅 launcher 读取”修正为该精确边界；测试断言 `check` 输出不含本地值、`sync` 从不读取/渲染该文件。

实现/测试纳入已接受的 v0.2 加固批次；协议/文档措辞可在该批次同步落地。当前 `check` 扫描行为已符合本裁决。

## 后果

- 仍能捕获真实密钥泄漏（本地值被复制进生成文件），同时读取例外范围窄且写入文档。
- 工具/测试必须防止通过输出/日志泄漏密钥值；没有本地文件的 CI 自动跳过值比对。
- 无文件格式/CLI 破坏性变更，只需文档准确化与针对性测试/读取点审计。

## 实现更新（2026-12-22）

已实现：launcher 仅在运行期读取 `.agents/mcp.local.json`；`check` 仅只读扫描泄漏且绝不回显值；`sync`/渲染器/`mcp list`/`status`/`doctor` 不读取它；测试覆盖读取边界与密钥泄漏检测。
