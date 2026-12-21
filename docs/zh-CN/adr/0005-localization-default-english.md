# ADR-0005：本地化——默认英文，可切换简体中文

[English](../../adr/0005-localization-default-english.md) | 简体中文

- 状态：Accepted（2026-12）
- 相关：[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[README.zh-CN.md](../../../README.zh-CN.md)

## 背景

AgentsKit 面向中文母语的所有者/团队，但 CLI 工具与公开文档通常默认英文，便于跨环境使用并保持标识符无歧义。所有者要求支持多语言，默认英文、可切换中文。

## 决策

- 默认界面与主文档语言：**英文（en）**。
- 支持的第二语言：**简体中文（zh-CN）**。
- CLI 解析顺序：`--lang LOCALE` > `AGENTS_KIT_LANG` > `en`；未知 locale 回退英文并警告。
- CLI 文案集中在 `agents_kit/i18n.py` 消息目录，按稳定消息 id 管理；人类可读消息本地化，JSON 键名/标识符保持英文。
- 文档：根目录与 `docs/` 主文件为英文；中文镜像位于 `*.zh-CN.md` 与 `docs/zh-CN/`；每篇文档顶部带语言切换链接。
- 项目 `.agents/targets.json` 可声明可选 `locale` 字段，用于生成文档模板/种子包（默认 `en`）。

## 后果

- 所有新增用户可见文案必须同时加入两份消息目录；CLI 路径不得硬编码散文。
- 文档改动必须在同一次变更中同步英文与中文镜像。
- 新增语言只需扩展消息目录与镜像目录，无需改协议。
