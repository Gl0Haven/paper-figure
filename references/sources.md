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

## 构图、层次与配色（第 7 轮，2026-12-03）

- **Sivia**（exsinger-hub/Sivia，非商业许可）：读了 `fundamental-visual-grammar.md`、`overview-narrative.md`、`publication-aesthetic-review.md` 和知识库的案例记录。借了：一个主组织逻辑、每块区域回答一个问题、三档阅读层（第一眼 / 工作理解 / 技术细节）、留白必须有职能（分层、分组、连线通道、保护焦点）、反卡片墙检查、去标题灰度缩略图上判断层次、构图方案必须在轮廓上不同。它的案例图由图像生成模型画出，本技能只学组织方式，不用其图片和提示词。规则改写进 principles.md 5.10–5.11 和 concept-design.md。
- **topconf-paper-figure-gallery**（qwdwqfwq，许可未声明，图片版权归原论文）：3452 张六个会议的 Figure 1，按设计感规则筛选；读了 METHODOLOGY 和 FigureForge 的分析提示词。借了：从多张参考图归纳"共同语法"而不是拿一张当母版、要量的字段（面板划分、每面板模块数、嵌套、实 / 虚边框数、连线数、三档线宽、四档字号、配色角色）。写进 reference-study.md 的共同语法卡。未复制任何图片或代码。
- **显著性**：Bang Wong，Points of View: Salience，Nature Methods 7:773（2010）与 Salience to relevance，8:889（2011）；格式塔专栏 7:863、7:941（2010），未读原文。
- **分层与分离**：Tufte，Envisioning Information（1990）"Layering and Separation"一章；本技能只用其主旨，引文未逐字核对。
- **信号化的效果**：Richter、Scheiter、Eitel，Signaling text-picture relations in multimedia learning: A comprehensive meta-analysis，Educational Research Review 17:19–36（2016）：27 项研究、45 组比较、N = 2464，理解与迁移 r = 0.17，先验知识低者获益更多。
- **插图与局部放大**：Jambor 等，Creating clear and informative image-based figures for scientific publications，PLoS Biology 19(3): e3001161（2021）。
- **线宽分档**：ISO 128 工程制图的粗细线比例 2 : 1（按通行理解转述，未查标准原文）。

## 配色与排版：Apple 风格设计技能及同类（第 8 轮，2026-12-04）

下载到会话临时目录、只读未执行；只借规则的意思，不复制文字和代码。

- **dickwu/apple-design-skill**（MIT）：一种颜色一个含义；把大胆用在一处（一个签名元素）；交付前再删一个配件；
  "换一个产品你会不会给出同样的方案"——会，就是默认值；用数字而不是形容词描述设计。写进 principles.md 5.12、critic.md C 节 9–10。
- **Apple Human Interface Guidelines**（Charts、Charting data、Color、Typography、Layout 页面，2026-12 读取）：数据最显眼；熟悉的刻度序列；
  单位移到坐标轴标题；相邻色块之间加分隔；不只靠颜色传达信息；少用字族，用字重、字号、颜色分层次；按重要性排序、用对齐和缩进表达层级、用留白分组；
  左边线对齐。写进 principles.md 5.12–5.13、data-plots.md 3b。
- **pbakaus/impeccable**（Apache-2.0）的 colorize、typeset、layout、quieter、critique 规则：颜色是角色不是色板；最强的颜色占一块而不是撒点缀；
  灰字不写在彩色底上，用该色相的深色；顺序色在 OKLCH 里改明度、近白近黑时降彩度；非文字图形 3:1；数据要有明度或形状差；
  相邻字号太近就分不出职能；间距取自一个尺度、松紧交替形成节奏；先邻近后容器；眯眼测试；"generic quiet"（灰字、白底、单一字重、一排同样的卡片）也是默认值。
- **naplesblue/apple-design-skill**（许可未声明，只参考思路）：统一面板加 hair 分隔线代替一排碎卡片；层次来自字重加字号加灰阶，颜色只做强调；
  圆角只用几档、不发明中间值；先加粗再放大；同一时刻只用一个强调色。
- **WCAG 2.2**：1.4.3 文字对比度 4.5:1、1.4.11 非文字对比度 3:1（相对亮度公式按标准实现）。
- **OKLab**：Björn Ottosson，A perceptual color space for image processing（2020，博客发布）；`figkit.seq()` 按其公式在 OKLab 里插值。
- **实例**：本作者一篇在投论文的 7 张图（2026-12-04 核查，记录在作者的项目笔记里）。

## 原版

本技能由作者早先的 venue-paper-figure 技能重写而来（原版不随本库发布）。
与原版的主要差别：单位从"0.5 pt"改为 pt；手写坐标改为保留模式场景图 + 端口连线 + 自动跳线；新增场景级 lint、成品 QA 的
Type 3/缩放/线穿字/文字溢出检查、参考图指纹比较、画图档案；字号下限从 5.0 pt（下标 3.6 pt）提高到按会议设定；
默认字体从 Segoe UI 改为 Arial（可移植、符合 Nature/IEEE 惯例）；配色从 Tailwind 色值改为色盲友好方案；
领域部件保留并改写为 pt 单位（layer_stack、zoom_cone、lora、matrix_grid、stacked_cards、gate_track、code_card、图标）。

## 词汇与素材的调研（第 6 轮）

克隆后逐个读过实现，只借画法和命名，不复制代码：

| 库 | 许可 | 借了什么 |
|---|---|---|
| circuitikz、schemdraw | LPPL 或 GPL（双许可）、MIT | 电路元件的比例、IEC 与 ANSI 两种电阻、源和地的画法、逻辑门外形 |
| PetarV-/TikZ、PlotNeuralNet、NN-SVG、ml-visuals | MIT | LSTM（colah 布局）、注意力、卷积块的惯例画法 |
| tikz-feynman | GPL-3.0（代码与文档） | 费米子、光子（波线）、胶子（螺线）、标量（虚线）传播子 |
| SBOL Visual | CC BY 4.0 | 合成生物学元件符号，作为素材直接接入 |
| drawio-libs | Apache-2.0 | 系统图（数据库、队列、处理器）的形状 |
| smilesDrawer | MIT | 分子骨架的布局思路 |
| Bioicons、Health Icons | 按图标 / CC0 | 作为素材接入，见 resources.md |

图与文字搭配的文献依据（Kim et al. CHI 2021、Borkin et al. TVCG 2015、SciCap 系列、Mayer、Ainsworth 等）
列在 figure-text.md 第 1 节，其中未核实的条目已标出。
