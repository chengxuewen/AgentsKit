# ADR-0023：采用 MIT 许可证（个人版权）

- 状态：Accepted（2026-12-21，所有者裁决）
- 关联：[ADR-0021](0021-post-review-hardening.md)、[LICENSE](../../../LICENSE)、[packs/NOTICE.md](../../../packs/NOTICE.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

仓库此前没有根 `LICENSE`；`pyproject.toml`/`setup.py` 声明 `UNLICENSED`，README/MANUAL/ADR-0021 将许可证选择记为 owner 待决。所有者现已为项目选择个人 MIT 许可证。

## 决策

1. 新增根 `LICENSE`，采用标准 MIT License 文本，版权为 `(c) 2026 chengxuewen`。
2. 更新包元数据（`pyproject.toml`、`setup.py`）为 `MIT` 并添加 OSI MIT classifier；构建文件包含 `LICENSE`。
3. 更新 README/MANUAL 许可章节与 ADR/memory 记录为 MIT；保留 `packs/NOTICE.md` 第三方来源/署名，并在其中补充 AgentsKit 的 MIT 声明。
4. 保留受第三方启发的预设内容的 MIT/Apache/CC-BY-SA 署名义务；未经显式审核不得将 CC-BY-SA 内容加入默认核心。

## 后果

- 本项目以 MIT License 开源；再分发必须保留版权与许可声明。
- 第三方预设来源仍遵循 `packs/NOTICE.md` 记录的各自许可证。
- 不再存在 owner 待决的许可证项；不改变运行时依赖、CLI/协议 schema。
