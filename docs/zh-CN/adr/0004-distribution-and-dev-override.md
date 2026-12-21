# ADR-0004：发布不可变产物 + 开发态显式覆盖 + CI 禁止 dev

[English](../../adr/0004-distribution-and-dev-override.md) | 简体中文

- 状态：Accepted（2026-12）
- 相关：[docs/05-distribution.md](../05-distribution.md)、[docs/06-dev-workflow.md](../06-dev-workflow.md)

## 背景

需要同时满足：

1. 使用者（项目/CI/离线主机）可复现地获得工具；
2. 开发者迭代 AgentsKit 时能覆盖已安装版本，直接在真实项目上测试；
3. 防止开发态覆盖泄漏到 CI 或生产 hook。

Superpowers 采用个人/Agent 级插件市场与用户目录安装；rulesync/ruler/pre-commit 采用版本化 CLI + 项目配置。AgentsKit 属于项目治理 CLI，需要项目级复现。

## 决策

- 发布产物：Gitee Release 提供不可变 `.pyz`/`.whl`/`SHA256SUMS`；
- 使用者：按项目/CI 固定版本安装，或用薄 shim 按 `.agents/kit.lock` 解析缓存/固化产物；不要求 clone 源码；
- 开发覆盖优先顺序：`--kit-bin`/`AGENTS_KIT_BIN` > `AGENTS_KIT_DEV` > vendor/cache > 已安装包；
- CI/生产 pre-commit 设置 `AGENTS_KIT_FORBID_DEV=1`，拒绝 dev/bin 覆盖；
- dev 模式永不写 `kit.lock`；生成文件不写版本号。

## 后果

- 使用者与开发者路径清晰隔离，支持离线；
- 需要实现可靠的解析器与缓存校验（sha256）；
- 产物传输到内网主机的运维流程待确定（镜像目录/Gitee Release 下载/vendor）。
