---
name: paper-figure
description: >-
  Scientific visual design for papers, patents and theses: method/architecture diagrams, Page-1
  teasers, mechanism and pipeline figures. Reads the paper first (requirements come from the paragraphs
  that cite the figure), decides what the figure must show, merge or leave out, explores structurally
  different compositions before any drawing code, fixes them in a library-free Design Spec, then draws
  pure vector at exact column width with figkit (or hybrid: generated text-free modules plus vector text
  and connectors). Hard checks cover faithfulness, geometry and publication rules; design review checks
  hierarchy, containers and text dependence; neighbour comparison at print scale. Exports editable
  .pptx / .vsdx. 206 computed units, 29 compositions, licensed icons; drafts captions. Keeps a per-author
  profile. Use for "画图 / 方法图 / 架构图 / 模型图 / 示意图 / Figure 1 / teaser / 主图创意 / 让图更直观 /
  图太丑 / 有 AI 味 / 改图 / 审图 / 学这几张图的风格 / 导出 PPT 或 Visio 可编辑版 / 这张图该画什么", and
  auditing any figure PDF. For chart code use nature-figure.
---

# Paper Figure

这是一个科研视觉设计流程，不是套模板的绘图工具：**让科学内容决定图形形态，而不是把科学内容填进已有的图形模板。**
先读懂论文、决定什么该被看见，再独立构思几种真正不同的构图，写成一份与绘图库无关的设计规格（Design Spec），
最后才用 figkit 实现。为什么这样设计，见 [principles.md](references/principles.md) 第 1 节和第 2 节。

下文的 `<技能目录>` 指本 SKILL.md 所在的目录，运行命令前换成实际路径。

## 路由

- 方法图、teaser、机制图、流水线、数据构建图 → 本技能全流程，默认纯矢量。
- 需要精细装置、场景、硬件结构或复杂机理视觉模块的图 → 同一流程，在 Design Spec 里标出哪些模块走**混合构图**（用当前工具的图像生成能力做无字模块，`fig.image()` 嵌入，文字、公式、连线仍为矢量），规范见 principles.md 第 10 节。
- 定量图（曲线、柱状、散点、热力图）→ 代码交给 `nature-figure`，尺寸、配色、检查按 [data-plots.md](references/data-plots.md)。
- 只检查一张现成的图（任何工具画的）→ 第 7 步。
- 写图注 → `prose`。中文专利附图另有规范（黑白线条、附图标记），只借用本技能的检查脚本。
- 附录图、小的辅助图可以跳过第 4 步的并行构思，直接写一个简短的 Design Spec。

## 规则分四级（详见 principles.md 第 2 节）

- **L1 科学不变量**（必须满足）：图里的每个对象、关系、符号在论文里有出处；不画论文没有的东西；不暗示论文不支持的关系；
  示意与真实数据分开标明。审美改进不能改变真实的科学关系。
- **L2 出版约束**（必须满足）：栏宽、字号下限、字体嵌入、无 Type 3、单页；文字、公式、线、框为矢量（混合模块按 principles.md 第 10 节）。
- **L3 设计启发**（有条件）：主角面积、颜色数、词数、圆角、留白、对称、容器。每条都有成立条件，可以违背，违背时在 Design Spec 里写理由。
- **L4 作者偏好**（档案规则 + house style 默认表，principles.md 第 4 节）：全文统一 Times、≤ 2 个强调色、盒面填充 ≤ 8 种、纯加粗标题、白底等。默认照做，有理由时可改并写进 Design Spec。

## 流程

**0. 读档案。** `python <技能目录>/scripts/profile.py context --type <图的角色> --venue <预设> --domain <领域>`。
档案不存在先 `init`。L4 规则照做；"以前出过的毛病"作为自查清单；"以前的构图决定"只当参考理由。修订已有的图时，先读它的设计记录（requirements.md 第 8 节）。

**1. 论文里的位置。** 按 [manuscript.md](references/manuscript.md)：论文有多张图时，`paper_context.py list <main.tex>` 列出全部图和引用位置，
做全文图计划：每张图的局部读者任务、视觉贡献、与图注 / 正文 / 其他图的分工；用删除、替换、位置、重叠、理解五个检验决定留、拆、并、换、删。
不规定图的数量；不是每张图都要呈现证据。总览图和 teaser 先框定论文带来的新东西。
同时按 [figure-text.md](references/figure-text.md) 定图内文字、图注、正文引用句各放什么（第 2 节），术语和符号四处同名（第 5 节）。
项目已有图语料画像（`figcorpus/profile.md`、`figure_programme.md`）时，把它当目标会议的默认编排和审稿人预期；没有、而作者想按领域惯例来时，
用 `lit-scout` 图语料支线建一个（[reference-study.md](references/reference-study.md) 第 6 节）。

**2. 读懂这张图。** 按 [requirements.md](references/requirements.md)：
- `paper_context.py scan <main.tex> --label <fig:x>`（PDF / Markdown 用 `--fig N`）拿到提及段落、面板、图注、符号表；再读摘要、贡献、方法节。
- 用画图视角向作者复述（第 9 节）；写需求简报（第 4 节）；只问会改变画面的事。
- 有完整研究项目时，只读与这张图的命题直接相关的代码和数据，写证据台账（第 5 节，状态：已确认 / 暂定 / 理论 / 示意 / 未验证假设）；不改实验代码和数据。

**3. 科学抽象。** 抽象台账（第 6 节）：每项内容的去向（可见 / 合并 / 提炼 / 编码 / 夸大或规整 / 移出 / 删除）；列出科学对象的真实形态和关系。
科学范围、视觉颗粒度、渲染保真度是三个独立的属性（manuscript.md 第 4 节）。

**4. 宏观构图（主图必做）。** 按 [concept-design.md](references/concept-design.md)：先请作者说画面；并行出本质不同的构图
（主角、主空间轴、核心关系编码三项里至少两项不同）；草图可以是文字线框、手绘、代码低保真图，或图像生成模型的候选
（[generative-design.md](references/generative-design.md)：先探测宿主有没有生图能力，没有就不伪造）。这些都只是构图参考，不是科学来源。
与近邻主图按印刷比例并排，作者选；选中和被否的方案都记理由。
组合库 `scripts/vocab.py comp` 有 29 种常见组合（单元、版式、阅读顺序、细节要求、常见错误、图文分工），8 种有成品（`examples/gallery/compositions/`），只当起点，不套模板。

**5. Design Spec、glyph 规格、Implementation Plan。** Design Spec（requirements.md 第 7 节）只写科学对象、关系、空间组织、视觉映射、阅读顺序、
层级和抽象边界，每个对象注明语义层与几何来源（[vocabulary.md](references/vocabulary.md) 第 2 节）；不出现绘图库 API。
再为反复出现的对象写 glyph 规格（7.1 节；图元目录用 `scripts/vocab.py search` 检索），先渲染一个代表性局部请作者确认。
`scripts/glyphs.py` 有 206 个按公式或数据计算的单元（11 族，总览见 `examples/gallery/units_gallery.png`）；读者需要认出的实物（器材、生物、细胞）用 `scripts/assets.py` 检索授权图标，方法自己的计算对象不用图标。
最后写 Implementation Plan（7.2 节），决定每个对象用 figkit、raw SVG、公式计算、数据脚本还是混合模块。

**6. 语义矢量重建与导出。** 按 glyph 规格逐个对象重建（API 见 [figkit-api.md](references/figkit-api.md)），不描摹生成图、不继承未核实的标签和数值。
`fig.export(stem)` 自带场景检查；需要手调时加 `office=("pptx",)` 或 `("pptx", "vsdx")`；也可以写 PowerPoint 友好的 SVG（插入后"转换为形状"）。
在项目原有的图目录里原地覆盖，不建 `_v2` 副本。混合构图按 principles.md 第 10 节。外部素材按 [resources.md](references/resources.md) 记来源与许可。

**7. 检查。** 按 [critic.md](references/critic.md)：
- 硬检查（L1、L2，必须过）：`qa_figure.py`、`paper_context.py check`、对照方法节逐项核忠实性。
- 图文搭配：figure-text.md 第 7 节核对；交付时附图注草稿（标题句写结论或机制）和正文引用句。
- 设计审查（C，不打分）：换主题、去容器、去文字（`notext.png`）、层级（`squint.png` 和 `hierarchy` 报告的线宽档、文字档、最大空白块，principles.md 5.10–5.11）、冗余、科学特异性、颗粒度与保真度分开看、配色角色（全文一色一义、对比度，`contrast` 报告，5.12）、再删一个配件；局部改还是回到第 4 步重新构图。
- 设计与实现一致（C2）；修订守住设计记录（C3）。
- 裁切图和论文版面都要看（D）：连同图注和周围正文；与其他图是否互补、不重复。同比例对照用 `board.py --true-size`。

**8. 迭代与记录。** 作者的意见优先于任何启发。更新设计记录（requirements.md 第 8 节）；缺陷 `profile.py defect`；明确偏好 `observe`；
构图决定 `composition`。一次任务里的决定不升级为全局规则（[learning.md](references/learning.md)）。

## 交付

- 文件：生成脚本、需求简报（含证据台账、抽象台账、Design Spec、glyph 规格，主图附构图草图和对比板）、设计记录、混合模块素材（如有）、`.svg`、`.pdf`、`.png`，按需 `.pptx` / `.vsdx`。
- 嵌入了生成模块的图，交付和图注里如实标为"混合文件（矢量文字与连线 + 嵌入示意模块）"，不称全矢量，不充作实拍照片。
- 作者在 PowerPoint / Visio 里手调过的版本就是新的源：之后的修改在它上面做，或把改动同步回脚本。
- 说明：改了什么；硬检查结果（ERROR / WARN 数）；设计审查发现的问题和处理；同比例对照里还差在哪；违背了哪些 L3 默认值、为什么；
  没做的步骤及原因；档案里新增的条目。

## 文件

- `scripts/figkit.py`：画布、节点、端口连线、数学文字、科学对象图元（向量、矩阵、低秩、token 序列、分布、协方差椭圆、离散分布柱、波形、图结构）、混合模块嵌入、lint、导出。
- `scripts/vocab.py` + `vocabulary/catalog.json`：可检索的科学视觉图元目录（217 条：语义、编码、几何约束、三级细节、常见误画）；`vocab.py comp` 查 `vocabulary/compositions.json` 的 29 种组合。
- `scripts/glyphs.py`：206 个计算单元（数学、统计、神经网络、信号、电路、物理、化学生物、系统、视觉、结构、标注）和 `asset()` / `write_credits()`。
- `scripts/assets.py` + `scripts/svgclean.py` + `vocabulary/assets_index.json`：Bioicons、Health Icons、SBOL Visual 的取回、索引（4456 个，含许可与 Office 等级）、检索、样张；第三方 SVG 清洗成可编辑路径。
- `examples/gallery/`：单元总览、素材样张、8 张组合成品及其图注与引用句示范（`compositions/README.md`）。
- `scripts/qa_figure.py`：任意 PDF 的成品检查、分块渲染、灰度图和去字图（`notext.png`）。
- `scripts/paper_context.py`：从论文抽取图的需求证据；`list` 给出全文图清单与引用位置；`check` 核对图与正文、图注一致。
- `scripts/fingerprint.py`、`scripts/board.py`：比例指纹；同比例对照板。
- `scripts/corpus.py`：图语料（一批论文 PDF）→ 每张图的职责、信息内容、图注形式与正文引用，汇成领域画像 `profile.md`；论文由 `lit-scout` 图语料支线取得（reference-study 第 6 节）。
- `scripts/profile.py`：画图档案（规则、观察、缺陷、构图决定、参考图）。
- `scripts/office_export.py`：可编辑 PowerPoint / Visio 导出与回读偏差检查。
- `examples/`：`demo_method.py`、`smoke_primitives.py`；`examples/cases/`：跨领域案例（文字构图 + `render_cases.py` 渲染的可编辑矢量图、glyph 规格与设计记录）。
- `references/`：manuscript（论文里的图）、figure-text（图、图注、正文怎样分工，有文献依据）、requirements（简报、证据、抽象、Design Spec、glyph、Implementation Plan、设计记录）、
  concept-design（宏观构图）、vocabulary（图元、语义层、glyph 规格）、generative-design（图像模型、宏观—微观、宿主探测）、
  principles（规则分级与设计启发）、critic（检查与审查）、reference-study（读懂参考图、批量学图语料）、resources（素材来源与许可）、
  archetypes、figkit-api、learning、data-plots、venues、sources。
