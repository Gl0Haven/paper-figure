# 调研与借鉴说明（2026-11-27）

## 渲染路线比较

| 路线 | 优点 | 缺点 | 本技能的取舍 |
|---|---|---|---|
| 代码生成 SVG → PDF（figkit） | 真矢量、可复现、可做几何检查、字号精确 | 需要写代码；复杂插画不擅长 | 主路线 |
| TikZ | 数学与论文同字体；学术社区成熟（AutomaTikZ、DeTikZify 等研究） | 布局调试慢、编译反馈慢 | 公式极多且作者偏好时可用；成品同样过 qa_figure |
| draw.io（next-ai-draw-io、drawio-mcp） | 可视化手改方便，可导出 SVG/PDF | 默认样式偏工程流程图；本机未安装 draw.io Desktop，CLI 导出是否真正无界面需按版本核实 | 不作为主路线；作者想手改时，SVG 可导入 |
| PowerPoint / Visio | 手改最方便 | 手画坐标难复现；PowerPoint 导出 PDF 默认不嵌入系统字体；Office 图表样式差 | figkit 导出原生 .pptx / .vsdx 供手调（office_export.py），论文仍用 figkit 的 PDF |
| 图像生成模型（PaperBanana、K-Dense scientific-schematics） | 画面完成度高、出图快 | 位图；小字和下标易错；不能无损改一根箭头 | 只用于构思草图或照片风格素材，不进最终方法图 |
| 半自动矢量化（AutoFigure-Edit） | 位图草稿→可编辑 SVG | 图标仍是位图碎片；密集连线处分割易粘连；依赖外部 API 与 SAM3 | 借思路（布局与素材分离），不引入依赖 |

## 借了什么

- **PaperBanana**（dwzhu-pku/PaperBanana，Apache-2.0，arXiv 2601.23265）：检索参考图 → 规划 → 风格 → 渲染 → 审查 的分工；
  评测维度"忠实、简洁、可读、美观"。本技能把检索变成"量指纹"、把风格变成数字预算、把审查交给新上下文子代理并加确定性检查。
  它的风格指南与审查提示词具体内容本次未能读到。
- **K-Dense-AI scientific-schematics**（scientific-agent-skills）：生成后由审查模型打分、低于阈值就改提示词重来，最多两轮；
  阈值按文档类型分档（期刊 8.5、会议 8.0）。本技能借"有阈值、有轮数上限"的循环，阈值改为"无 ERROR + 无重大问题 + 各项 ≥ 4"，上限三轮；2026-11-28 起审查本身改为可选，以作者认可为准。
- **AutoFigure / AutoFigure-Edit**（ResearAI，MIT）：布局骨架与图标素材分离、最终落到可编辑 SVG。本技能的 figkit 同样把拓扑（节点、端口、连线）与
  画法（样式、部件）分开。
- **draw.io 生态**（DayuanJiang/next-ai-draw-io、jgraph/drawio-mcp，Apache-2.0）："AI 出骨架 + 人手微调"的分工；本技能用 SVG 承担可手改的角色。
- **figures4papers**（ChenLiu-1996）：定量图模板，已在 nature-figure 中使用；未声明宽松许可证，只参考做法。
- **Rougier, Droettboom, Bourne, "Ten Simple Rules for Better Figures", PLOS Comput Biol 2014**：先确定信息、按媒介调整字号线宽、为读者简化。
- **直观与记忆点**（concept-design.md）：Borkin 等，"What Makes a Visualization Memorable?"，IEEE InfoVis 2013
  （颜色与可辨认的具体物体提高记忆度，独特图型比常见图表更易记住）；Mayer 多媒体学习原则中的 coherence、signaling、
  spatial contiguity；Bang Wong，"Salience to relevance"，Nature Methods 8:889, 2011。手法库里的公开论文例子
  （MAE、CLIP、Chain-of-Thought、Dropout、NeRF、LoRA、DDPM）按记忆描述其视觉手法，引用前打开原图核对。
- **需求理解**（requirements.md）：Munzner，"A Nested Model for Visualization Design and Validation"，IEEE InfoVis 2009
  （四层嵌套、上游错误向下传导、各层各自验证）；SciCap / SciCap+（提及段落承载图的意图）；PaperBanana 以方法正文为源上下文、
  图注为沟通意图；Keshav，"How to Read a Paper"，SIGCOMM CCR 2007；Rougier 等规则 1–2；Whitesides，"Writing a Paper"，
  Adv. Mater. 2004（二手转述，待核原文）。
- **配色**：Paul Tol 的 bright/vibrant/muted 方案与 Okabe–Ito 方案，均为色盲友好；不只靠颜色编码（colorblind LaTeX 包文档的提醒）。
- **prose 技能的写作档案、patent-drafting 的受控进化**：见 learning.md 的借鉴说明。

## 原版

本技能由作者早先的 venue-paper-figure 技能重写而来（原版不随本库发布）。
与原版的主要差别：单位从"0.5 pt"改为 pt；手写坐标改为保留模式场景图 + 端口连线 + 自动跳线；新增场景级 lint、成品 QA 的
Type 3/缩放/线穿字/文字溢出检查、参考图指纹比较、画图档案；字号下限从 5.0 pt（下标 3.6 pt）提高到按会议设定；
默认字体从 Segoe UI 改为 Arial（可移植、符合 Nature/IEEE 惯例）；配色从 Tailwind 色值改为色盲友好方案；
领域部件保留并改写为 pt 单位（layer_stack、zoom_cone、lora、matrix_grid、stacked_cards、gate_track、code_card、图标）。
