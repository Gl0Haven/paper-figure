---
name: paper-figure
description: >-
  Publication-grade figures for papers, patents and theses: method/architecture diagrams, Page-1
  teasers, mechanism and pipeline figures drawn as pure vector at exact column width (figkit SVG ->
  PDF) or hybrid modular composition (polished visual sub-illustrations generated via image-generator
  and assembled with pure-vector typography, math, and connectors), plus sizing/QA for quantitative
  plots made with nature-figure. Measures reference figures (fingerprint) instead of copying their
  parts, lints geometry before export, and keeps a per-author figure profile that learns from defects
  and edits. Main figures go concept-first: the field's usual skeleton plus the method's own signature,
  compared with neighbour figures at print scale; the author picks; an independent critic is optional.
  Exports editable PowerPoint (.pptx) and Visio (.vsdx) with grouped shapes and glued connectors.
  Use for "画图 / 方法图 / 架构图 / 模型图 / 示意图 / Figure 1 / teaser / 主图创意 / 让图更直观 / 图太丑 / 改图 /
  审图 / 学这几张图的风格 / 导出 PPT 或 Visio 可编辑版 / 这张图该画什么", and for auditing any figure PDF.
  Starts by reading the paper: requirements come from the paragraphs that cite the figure.
  For chart code itself use nature-figure.
---

# Paper Figure

画论文插图的完整流程：先读懂论文和近邻主图、从正文提出这张图的需求，主图先做概念（近邻的惯例骨架 + 本方法的签名），
再按会议尺寸用代码画，导出前后各一道自动检查，并和近邻按印刷比例并排对照；作者认可后可选独立审查，最后把教训记进档案。为什么这样设计，见 [principles.md](references/principles.md) 第 1 节（一次复盘）。

**主图的标准**：teaser 和方法总览要直观、简洁、让外行也能瞬间看懂，并且有一个让人眼前一亮的创意。
这在概念阶段决定，检查和规范只能把好概念画干净。"简洁"指整体干净、和顶会近邻一个观感，不是内容少。做法见 [concept-design.md](references/concept-design.md)。

## 路由

- 计算图、结构图、机制图、流水线、数据构建图（几何图元可直接表达）→ 本技能纯矢量流程（`figkit`）。
- 需精细场景、实验装置、质感部件或复杂视觉子模块的图 → **混合构图**：先按本技能定需求、概念、槽位与端口，再用 `image-generator` 生成不含文字与箭头的局部/复杂精美子图，最后用 `figkit`（`fig.image(...)`）与纯矢量文字、公式、框线、箭头拼接组装；跨领域复杂工程/装置也可参考 `scientific-schematic`。
- 定量图（曲线、柱状、散点、热力图）→ 代码交给 `nature-figure`，尺寸、配色、检查按 [data-plots.md](references/data-plots.md)。
- 只是检查一张现成的图（任何工具画的）→ 直接做第 6 步，作者要求时加第 8 步。
- 写图注 → `prose`。中文专利附图另有规范（黑白线条、附图标记），只借用本技能的检查脚本。

## 流程

**0. 读档案。** `python ~/.claude/skills/paper-figure/scripts/profile.py context --type <图型> --venue <预设>`。
档案不存在先 `init`。适用规则照做，"以前出过的毛病"作为本次自查清单。

**1. 读论文和近邻，再定需求。** 按 [requirements.md](references/requirements.md) 的四层（论文 → 这张图的角色 → 信息需求 → 表达）走：
- `python ~/.claude/skills/paper-figure/scripts/paper_context.py scan <main.tex> --label <fig:x>`（PDF/Markdown 用 `--fig N`）
  拿到论文骨架、图注、全部引用段落与面板、符号表、首次引用与定义位置；再读摘要、贡献、方法节标题与公式。
- 读近邻主图（档案里没有同方向指纹时先做 [reference-study.md](references/reference-study.md)：3–6 张，量指纹并登记）。
  写**惯例骨架卡**：这个方向的主图默认画什么骨架、放大哪部分、常用哪几种符号、细节密度（[concept-design.md](references/concept-design.md) 第 0 节）。
- 向作者复述，用画图视角（requirements.md 第 5 节）：一句话；拿一个真实输入走一遍机制；和近邻在结构上的不同（签名）；
  想让读者记住的画面。不复述摘要里的主张和数字。
- 写需求简报（`figures/src/<名字>_brief.md`）：角色、提及表、Must / Could / Won't / 不能暗示（每条注明来源）、符号表、理解题。
  能推出默认值的事写成默认，不逐条问；只问会改变画面的事，最多 3 个，带推荐，最好配缩略图。

**2. 概念：惯例骨架 + 方法签名（teaser、方法总览、机制主图做；附录图和定量图跳过）。** 按 concept-design.md：
先把骨架卡和签名清单给作者，请作者说出想要的画面；再写关系表（每种概念关系配一种图形编码，principles.md 第 14 节），
以作者的画面为起点出 2–3 种签名画法，各画一张缩略图（figkit，`strict=False`）；
用 `scripts/board.py ... --true-size` 把概念和 2 张最近邻主图按印刷比例拼在一起，附推荐，交作者选。不做外行测试，除非作者要求。

**3. 先画草图。** 用 ASCII 或几行文字定主角容器、阅读方向、例子放在入口还是出口。草图过一遍预算再写代码。

**4. 用 figkit 画（或混合构图拼装），按最终尺寸。** API 见 [figkit-api.md](references/figkit-api.md)，模板从 `examples/demo_method.py` 起步。
规范见 [principles.md](references/principles.md)：第 12 节是全文统一的格式默认（一种字体 Times、两档字号、克制用色与盒填色 ≤8 种），
第 13 节是"决定而非默认"，第 14 节是用图形关系代替文字，第 11 节是和近邻比的观感清单，第 9.1 节是混合生图+矢量拼装规范。骨架见 [archetypes.md](references/archetypes.md)。
学近邻学抽象做法，部件从本方法的机制里来。若某个复杂子模块纯几何图元画不好（如物理场景、设备结构、复杂质感示意图），
先在代码里定好槽位、背景色（白底或透明）与输入输出端口，再用 `image-generator` 生成无文字、无箭头的独立视觉子图，
经 `fig.image(...)` 嵌入后用纯矢量连线与文字不断迭代拼接；简单方框和流程不为每个小部件生图。
坐标用分栏 + stack + align + 端口连线表达，不散写魔法数字；汇入 ⊗ / ⊕ 的线用 `route="curve"`。

**5. 导出（自带场景检查）。** `fig.export(stem)`：有 ERROR 拒绝导出；包含混合图像资产时默认允许嵌入位图（可用 `allow_raster=` 显式控制）。输出 `.svg`（可编辑源）、`.pdf`（论文用）、`.png`。
需要在 Office 里手调时加 `office=("pptx",)` 或 `("pptx", "vsdx")`：框和文字成组、直连线粘在框上、文字是真实文本；
Visio 版需要本机装有 Visio。导出后可用 `office_export.py verify` 量 Office 渲染与 PDF 的偏差（见 [figkit-api.md](references/figkit-api.md)）。
在项目原有的图目录里原地覆盖，不建 `_v2` 副本；旧版需要留就靠 git。

**6. 自动检查和同比例对照（必做）。** `qa_figure.py fig.pdf --venue <预设> --out <qa目录>`（含合法混合图像模块时加 `--allow-raster`）；
`paper_context.py check <main.tex> --label <fig:x> --figure fig.pdf`；然后 `board.py <qa目录>/cmp.png fig.pdf <近邻...> --true-size`，
主会话自己看 `preview.png`、`gray.png` 与自动产出的去字结构图 `notext.png` 以及对照板，按 principles.md 第 11 节与第 14 节逐行比，差距写进交付说明。
`fingerprint.py compare` 作为辅助：指标在范围内不代表观感过关。

**7. 迭代，直到作者认可设计。** 每轮把成图和对照板一起给作者。作者的意见优先于任何评分。

**8. 独立视觉审查（可选）。** 作者认可设计后问一句要不要审查，作者要求时才做：开新上下文的子代理，只给图片、理解题和
[critic.md](references/critic.md) C 节清单；"忠实"一项主会话对照论文方法节亲自核。定稿时放进论文编译，看那一页（critic.md D 节）。

**9. 记档案。** 本次发现的缺陷 `profile.py defect`（同类复发用 `--same`）；作者的修改和明确要求 `profile.py observe`；
可升级的观察在交付说明里问作者。复发的缺陷优先补自动检查。见 [learning.md](references/learning.md)。

## 交付

- 文件：生成脚本、需求简报（主图附概念卡片和对比板）、混合模块素材（如有）、`.svg`、`.pdf`、`.png`，按需 `.pptx` / `.vsdx`，放在项目图目录；论文引用 `.pdf`。
  若 SVG/PDF 嵌入了生成的栅格视觉模块，交付时明确标为"混合文件（纯矢量文字/连线 + 嵌入示意模块）"，不称整图全矢量或实拍图。
- 作者在 PowerPoint / Visio 里手调过的版本就是新的源：之后的修改在它上面做，或者把改动同步回脚本，不要再跑脚本把它覆盖掉。
- 说明：改了什么；检查结果（lint/QA 的 ERROR 与 WARN 数、填充色种数与去字结构检查）；同比例对照里和近邻还差在哪；做了审查的话附评分与未解决的问题；
  没做的步骤（例如没有放进论文编译）及原因；档案里新增或待确认的条目。

## 硬规则

- 字号按印刷尺寸，不低于会议下限；超预算先删内容，不先缩字。
- 全文所有图一种文字字体（默认 Times，Nature 用 Arial）、同一套颜色常量；每个视觉选择说得出来源，不留默认值。
- 先读懂论文再画：需求简报里的每条需求都有来源（提及段落、图注、方法节、作者原话）；机制的理解先复述给作者确认。
- 图里的每个模块、连线、符号都要在论文方法里有对应；不画论文里没有的东西。
- 不用整卡片样式的 CSS 阴影、渐变、滤镜和 emoji；图内所有文字、数学公式、框线、定量图表与箭头一律纯矢量，字体嵌入且无 Type 3。
  允许用 `image-generator` 为复杂视觉子模块生成精美无字素材并由 `fig.image(...)` 矢量拼装（印刷分辨率 ≥ 300 dpi，白底或透明背景，不含 AI 生成文字）；纯流程/计算图优先全矢量，投稿前核对目标刊物对示意插图/AI 辅助绘图的披露要求。
- 定量图的数据来自结果台账；占位数据必须显式标注，不进论文目录。
- 不自行宣布"已经好看了"：给出同比例对照板，由作者判断。

## 文件

- `scripts/figkit.py`：画布、节点、端口连线、数学文字、领域部件、lint、导出。
- `scripts/qa_figure.py`：任意 PDF 的成品检查与分块渲染。
- `scripts/fingerprint.py`：图的风格指纹与对照比较。
- `scripts/profile.py`：画图档案（规则、观察、缺陷台账、参考图）。
- `scripts/office_export.py`：可编辑 PowerPoint / Visio 导出与回读偏差检查。
- `scripts/board.py`：概念对比板；`--true-size` 与近邻按印刷比例并排。
- `scripts/paper_context.py`：从论文（LaTeX / PDF / Markdown）抽取图的需求证据，交付时核对图与正文、图注一致。
- `examples/`：`demo_method.py`（通栏方法图模板）、`smoke_primitives.py`（全部部件）。
- `references/`：requirements、concept-design、principles、archetypes、critic、reference-study、figkit-api、learning、data-plots、venues、sources。
