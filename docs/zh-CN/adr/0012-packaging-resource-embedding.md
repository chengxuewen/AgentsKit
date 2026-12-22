# ADR-0012：顶层 Pack/Template 编写源 + 构建时嵌入包资源

- 状态：Accepted (2026-12-21，用户逐项裁决通过；已由 ADR-0029/ADR-0030 修订)
- 相关：[docs/zh-CN/adr/0010-launcher-catalog-snapshot-separation.md](0010-launcher-catalog-snapshot-separation.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

运行时目前通过 `kit_root()`（`agents_kit/mcp.py:42-50`）定位 `packs/` 与 `templates/`，假设存在仓库 checkout 根。`scripts/build_release.py` 只打包 `agents_kit/`，`pyproject.toml` 也没有 package-data 配置，所以独立 wheel/pyz/uvx 安装后无法加载 MCP catalog 或 launcher 模板。把所有资产移入包内对打包最干净，但会造成仓库/文档大迁移；维持 checkout-only 又会架空分发路线。

## 决策

采用 **保留顶层 `packs/`、`templates/` 为唯一编写真源；构建时复制嵌入为包资源；运行时使用统一资源层**：

1. 顶层 `packs/`、`templates/` 继续作为规范编写/编辑位置，保留现有文档路径。
2. 新增 `agents_kit/resources.py`，固定解析优先级：显式环境变量覆盖（测试/离线）→ 已安装包内资源（如 `agents_kit/_assets/...`，使用兼容 Python 3.8 的标准库资源 API）→ checkout 根回退（源码/可编辑运行）。
3. `pyproject.toml`/`scripts/build_release.py` 在构建时把 `packs/`、`templates/` 复制进包命名空间，使 wheel、zipapp/pyz、`uvx` 产物自包含。
4. 新增测试：(a) 打包产物脱离 checkout 后能运行 `status`/`mcp list`/`init`/`sync`/`check`；(b) 包内嵌入资源与顶层编写源字节一致（CI 漂移测试）。

实现与测试纳入已接受的 v0.2 加固批次；落地前当前代码仍按 checkout 相对路径加载。

## 后果

- 仓库布局不做大迁移；checkout/submodule 用法继续有效；安装式分发成为可能。
- 构建逻辑与资源一致性/漂移测试必须到位，防止包内副本与顶层源分叉。
- 需处理 Python 3.8 资源 API 限制（如 `pkgutil.get_data`/`importlib.resources` 兼容封装）并在 3.8/3.12 测试。

## 实现更新（2026-12-21）

已实现：`agents_kit/resources.py`（env `AGENTS_KIT_ASSETS` → 包内 `_assets` → checkout 回退）；`mcp.py`/`init.py` 改用它读取 catalog/templates/default targets；`scripts/build_release.py` 与 `setup.py` 把 `packs/` + `templates/` 嵌入 `agents_kit/_assets`；`tests/test_packaging.py` 验证字节一致性、脱离 checkout 的 `.pyz`/wheel 行为、`.python-version`/wrapper 校验与 `dev install-cache`。`AGENTS_KIT_PYTHON`/`.python-version` 锚定开发解释器。公共 release feed 上传与 `upgrade` 仍待后续。
