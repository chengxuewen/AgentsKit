# ADR-0033：反 AI 同质化视觉设计流程

- 状态：Accepted（2026-12-22，owner 需求驱动的预设完善；扩展 ADR-0032）
- 关联：[ADR-0018](0018-preset-expansion-phase-two.md)、[ADR-0032](0032-solo-product-delivery-workflow-presets.md)、[docs/zh-CN/09-preset-landscape.md](../09-preset-landscape.md)、[packs/README.md](../../../packs/README.md)

## 背景

Owner 提供的对 Anshu Chimala《如何将你的 AI 变成世界级设计师》文章的分析（由 oil欧呦 讲解）指出：原始提示词容易生成同质化“AI 味”界面的原因是逐 token 预测倾向选择大众稳妥默认值（紫渐变、居中通用 hero、均匀卡片网格、库存图标与安全布局），而优秀设计需要打破常规、发散探索、情感共鸣与人的审美取舍。仅泛泛优化提示词不够，需要借鉴双钻石模型的引导流程：

1. **探索**：借助参考/情绪板跳出通用模板，产出真正不同的风格方向。
2. **定义**：由独立评审子 Agent 只看截图评分迭代。
3. **交付**：删减冗余元素，加入有目的的图像/动效消除 AI 生成痕迹；人负责把控方向与审美，AI 负责探索与快速落地。

本仓库已有 `frontend-design`、`rules/web/design-quality.md`、`ui-design-team`、`design-lead`、`frontend-engineer` 与 `browser-testing`，但缺少显式的发散—评审—打分闭环以及“只看截图”的独立评审角色。

## 决策

1. **在 `frontend-design` 中显式落地三阶段闭环**：探索（3 个真正不同的风格方向、参考、明确风格约束/反模式，由人选择方向/审美），定义（token/组件/布局、真实截图、独立只看截图评审按 1-5 分维度打分，通过阈值平均 >=4 且无单项 <=2，最多 3 轮/停滞即停），交付（删减冗余元素，只添加有目的的产品专属图像/3D/纹理/动效，移除常见 AI 模板痕迹，并以浏览器/无障碍/性能检查和前后对比证据验收）。
2. **强化 `rules/web/design-quality.md`**：补充模型默认偏好/AI 生成痕迹示例、同样的探索/定义/交付流程，以及人工方向批准、截图评审打分、删减与有目的媒体/动效检查项。
3. **新增只读 `design-reviewer` 角色**（subagent，工具 `read`/`grep`/`glob`）：只评审产品 brief 与渲染截图，不读取实现代码；输出评分表、PASS/ITERATE 结论、前三项具体修改与需保留项；缺截图或分数停滞时停止/升级。加入 `ui-design-team` 与 `frontend`/`standard`/`full` profiles。
4. **明确人的最终权限**：人/design lead 拥有品牌方向与最终审美取舍；AI 提出方案并快速实现。`design-lead`/`frontend-engineer`/`ui-design-team` 文档化探索/定义/交付阶段、截图循环、删减式打磨与去除 AI 痕迹；`browser-testing` 采集稳定设计截图证据供评审。
5. **校验与同步**：测试强制角色只读/只看截图契约、团队组成、技能关键内容与 profile 闭合；更新 `packs/index.json`、agents/teams/skills 目录文档、中英文档、ADR 索引、memory 与 CHANGELOG。核心技能/专家团保持 46/10；角色由 26 增至 27（含本地 `maintainer` 共 28 张 OpenCode 角色卡）；自举账本变为 100 个声明 pack / 188 个文件。

## 后果

- 项目以可复现、可打分的反同质化闭环替代泛泛的“做得好看”提示词，使设计迭代可衡量。
- 独立的 `design-reviewer` 子 Agent 不受实现细节影响地评审截图，同时人的审美仍是最终裁决。
- UI 工作增加一个只读角色与评审循环（时间/质量权衡），但不新增运行时依赖、不更换模型，也不破坏既有技能名。
- 消费方通过 profile 安装/刷新获得新角色与团队行为；仓库当前自举计数与文档同步更新。
