---
name: paper-figure
description: >-
  Scientific visual design for papers, patents and theses: method/architecture diagrams, Page-1
  teasers, mechanism and pipeline figures. Reads the paper first (requirements come from the paragraphs
  that cite the figure), decides what the figure must show, merge or leave out, explores structurally
  different compositions before any drawing code, fixes them in a library-free Design Spec, then draws
  pure vector at exact column width with figkit (or hybrid: generated text-free visual modules assembled
  with vector text and connectors). Hard checks cover faithfulness, geometry and
  publication rules; design review checks hierarchy, containers and text dependence; comparison with
  neighbour figures at print scale. Exports editable PowerPoint (.pptx) and Visio (.vsdx). Keeps a
  per-author profile. Use for "画图 / 方法图 / 架构图 / 模型图 / 示意图 /
  Figure 1 / teaser / 主图创意 / 让图更直观 / 图太丑 / 有 AI 味 / 改图 / 审图 / 学这几张图的风格 / 导出 PPT
  或 Visio 可编辑版 / 这张图该画什么", and for auditing any figure PDF. For chart code use nature-figure.
---

# Paper Figure

这是一个科研视觉设计流程，不是套模板的绘图工具：**让科学内容决定图形形态，而不是把科学内容填进已有的图形模板。**
先读懂论文、决定什么该被看见，再独立构思几种真正不同的构图，写成一份与绘图库无关的设计规格（Design Spec），
最后才用 figkit 实现。为什么这样设计，见 [principles.md](references/principles.md) 第 1 节和第 2 节。

## 路由

- 方法图、teaser、机制图、流水线、数据构建图 → 本技能全流程，默认纯矢量。
- 需要精细装置、场景、硬件结构或复杂机理视觉模块的图 → 同一流程，在 Design Spec 里标出哪些模块走**混合构图**（`image-generator` 生成无字模块，`fig.image()` 嵌入，文字、公式、连线仍为矢量），规范见 principles.md 第 10 节。
- 定量图（曲线、柱状、散点、热力图）→ 代码交给 `nature-figure`，尺寸、配色、检查按 [data-plots.md](references/data-plots.md)。
- 只检查一张现成的图（任何工具画的）→ 第 6 步。
- 写图注 → `prose`。中文专利附图另有规范（黑白线条、附图标记），只借用本技能的检查脚本。
- 附录图、小的辅助图可以跳过第 3 步的并行构思，直接写一个简短的 Design Spec。

## 规则分四级（详见 principles.md 第 2 节）

- **L1 科学不变量**（必须满足）：图里的每个对象、关系、符号在论文里有出处；不画论文没有的东西；不暗示论文不支持的关系；
  示意与真实数据分开标明。审美改进不能改变真实的科学关系。
- **L2 出版约束**（必须满足）：栏宽、字号下限、字体嵌入、无 Type 3、单页；文字、公式、线、框为矢量（混合模块按 principles.md 第 10 节）。
- **L3 设计启发**（有条件）：主角面积、颜色数、词数、圆角、留白、对称、容器。每条都有成立条件，可以违背，违背时在 Design Spec 里写理由。
- **L4 作者偏好**（档案规则 + house style 默认表，principles.md 第 4 节）：全文统一 Times、≤ 2 个强调色、盒面填充 ≤ 8 种、纯加粗标题、白底等。默认照做，有理由时可改并写进 Design Spec。

## 流程

**0. 读档案。** `python ~/.claude/skills/paper-figure/scripts/profile.py context --type <图的角色> --venue <预设> --domain <领域>`。
档案不存在先 `init`。L4 规则照做；"以前出过的毛病"作为自查清单；"以前的构图决定"只当参考理由，换领域、换科学对象时不硬套。

**1. 读懂。** 按 [requirements.md](references/requirements.md)：
- `paper_context.py scan <main.tex> --label <fig:x>`（PDF / Markdown 用 `--fig N`）拿到提及段落、面板、图注、符号表、首次引用与定义位置；
  再读摘要、贡献、方法节。
- 用画图视角向作者复述：一句话；拿一个真实输入走一遍机制；和近邻在结构上的不同；想让读者记住的画面。
- 写需求简报：角色、提及表、Must / Could / Won't / 不能暗示（每条有来源）、符号表、理解题。只问会改变画面的事。

**2. 科学抽象。** 写抽象台账（requirements.md 第 5 节）：论文里每一项相关内容的去向，
可见 / 合并 / 提炼 / 移出（图注、正文、附录）/ 删除 / 编码为图形关系 / 夸大或规整，每项写理由。
同时列出这张图的**科学对象**（矩阵、向量、序列、空间场、时序、状态、分布、图结构……）和**关系**（属于、对应、先后、开合、相加……），
它们是构图的原材料。

**3. 独立构思（主图必做）。** 按 [concept-design.md](references/concept-design.md)：
- 先请作者说出他想要的画面（作者没有想法时再由我提）。
- 在看任何模板之前，并行出至少三个本质不同的构图：惯例驱动、对象驱动、机制驱动，必要时加证据驱动。
  "本质不同"指主角、主空间轴、核心关系的编码三项里至少两项不同；换颜色、换局部模块、换排版不算。
- 草图用文字线框或手绘级的简图表示，不用 figkit 部件起稿。
- 与近邻主图按印刷比例并排（`board.py --true-size`），附推荐和每个方案适合突出什么，作者选。选中和被否的方案都记理由
  （`profile.py composition`）。最终选传统骨架也可以，但要说明它为什么适合本方法。

**4. 写 Design Spec。** 模板在 requirements.md 第 6 节：科学命题、对象、关系、信息流、视觉层级、视觉编码、构图、内容取舍、
对 L3 默认值的违背及理由。不写绘图库 API。作者确认后进入实现。

**5. 实现与导出。** 用 figkit 按最终尺寸实现 Design Spec（API 见 [figkit-api.md](references/figkit-api.md)）。
部件只是实现手段，Design Spec 里没有的部件不加。`fig.export(stem)` 自带场景检查，有 ERROR 拒绝导出；
需要手调时加 `office=("pptx",)` 或 `("pptx", "vsdx")`。在项目原有的图目录里原地覆盖，不建 `_v2` 副本。
混合构图：先在脚本里定好模块槽位和端口，生成一个代表模块验证协调度，再逐个补齐；生成图里不带文字、公式、箭头；嵌入分辨率在印刷尺寸下 ≥ 300 dpi；用过 `fig.image()` 时导出默认允许位图。

**6. 检查。** 按 [critic.md](references/critic.md)：
- 硬检查（L1、L2，必须过）：`qa_figure.py`（混合构图加 `--allow-raster`）、`paper_context.py check`、对照方法节逐项核忠实性。
- 设计审查（默认做，不打分）：换主题测试、去容器测试、去文字测试（看 `qa_figure.py` 产出的 `notext.png`）、视觉层级、冗余编码、科学特异性；
  每个问题判断是局部修改还是要回到第 3 步重新构图。
- 同比例对照：`board.py <qa目录>/cmp.png fig.pdf <近邻...> --true-size`，主会话自己看，差距写进交付说明。
  `fingerprint.py compare` 用来了解比例、发现问题，不是让图进入同一分布的目标。

**7. 迭代，直到作者认可。** 每轮把成图和对照板一起给作者；作者的意见优先于任何启发。独立审查子代理是可选项，作者要求时才做。

**8. 记档案。** 缺陷 `profile.py defect`；作者的明确偏好 `observe`（范围带上图的角色和领域）；构图决定 `composition`。
一次任务里的决定不升级为全局规则。见 [learning.md](references/learning.md)。

## 交付

- 文件：生成脚本、需求简报（含抽象台账和 Design Spec，主图附构图草图和对比板）、混合模块素材（如有）、`.svg`、`.pdf`、`.png`，按需 `.pptx` / `.vsdx`。
- 嵌入了生成模块的图，交付和图注里如实标为"混合文件（矢量文字与连线 + 嵌入示意模块）"，不称全矢量，不充作实拍照片。
- 作者在 PowerPoint / Visio 里手调过的版本就是新的源：之后的修改在它上面做，或把改动同步回脚本。
- 说明：改了什么；硬检查结果（ERROR / WARN 数）；设计审查发现的问题和处理；同比例对照里还差在哪；违背了哪些 L3 默认值、为什么；
  没做的步骤及原因；档案里新增的条目。

## 文件

- `scripts/figkit.py`：画布、节点、端口连线、数学文字、科学对象与关系图元、混合模块嵌入（`fig.image`）、lint、导出。
- `scripts/qa_figure.py`：任意 PDF 的成品检查、分块渲染、灰度图和去字图（`notext.png`）。
- `scripts/fingerprint.py`：图的比例指纹与对照比较。
- `scripts/profile.py`：画图档案（规则、观察、缺陷、构图决定、参考图）。
- `scripts/office_export.py`：可编辑 PowerPoint / Visio 导出与回读偏差检查。
- `scripts/board.py`：构图对比板；`--true-size` 与近邻按印刷比例并排。
- `scripts/paper_context.py`：从论文抽取图的需求证据，交付时核对图与正文、图注一致。
- `examples/`：`demo_method.py`、`smoke_primitives.py`；`examples/cases/` 是跨领域设计案例。
- `references/`：requirements（读懂、抽象、Design Spec）、concept-design（独立构思）、principles（规则分级与设计启发）、
  critic（硬检查与设计审查）、reference-study（三种参考来源）、archetypes（候选构图库）、figkit-api、learning、data-plots、venues、sources。
