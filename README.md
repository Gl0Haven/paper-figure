# paper-figure

paper-figure 是一个 Agent Skills 格式的技能，可用于 Claude Code、Codex、Antigravity 等代理工具，用来设计和绘制论文里的方法图、架构图、teaser 和机制示意图。核心原则是让科学内容决定图形形态，而不是把内容填进现成模板。它先读论文，找出正文引用这张图时要读者看什么，决定哪些内容该被看见、哪些该合并或移出，并行构思几种本质不同的构图，写成与绘图库无关的设计规格，再按会议栏宽用代码画出纯矢量 PDF（或对精细装置/场景采用“无字高分视觉模块 + Python 矢量拼装”混合构图），并在导出前后自动检查字号、重叠、线穿字与用色节制。

## 能做什么

- **科学抽象与独立构思。** 抽象台账给论文里每一项内容定去向（可见、合并、提炼、编码为图形关系、夸大或规整、移出、删除）；构思阶段按惯例、对象、机制、证据四种驱动并行出构图，"本质不同"按主角、主空间轴、核心关系编码三项判定；选定后写 Design Spec，再进入实现。规则分四级：科学不变量和出版约束必须满足，设计启发有条件，作者偏好按范围生效。
- **从论文提需求，并管图和文字怎么配合。** `paper_context.py` 扫描 LaTeX 源文件（也支持 PDF 和 Markdown），列出引用某张图的全部段落、被点名的面板、图注和符号表；`list` 给出全文的图清单和每张图的首次引用位置。交付前 `check` 反查：正文点名的面板图里都画了，面板的引用顺序和字母顺序一致，首次引用不晚于图，图注里的符号图上都有，图里的数字正文都出现过。[figure-text.md](references/figure-text.md) 规定图内文字、图注、正文引用句各放什么，依据是图注与读者理解的实验（Kim 等 CHI 2021、Borkin 等 2015）、SciCap 语料研究和多媒体学习研究，未核实的条目单独标出。
- **科学视觉词汇、计算单元和组合。** `vocabulary/catalog.json` 收了 217 种科学视觉图元，每条写明语义、编码、几何约束、三级细节和常见误画，`vocab.py` 检索。其中 206 种由 `glyphs.py` 实现成计算单元，分 11 族，从统计图和网络结构到电路、量子线路和分子生物学。单元的形状由公式或固定种子的数据算出，例如 ROC 曲线由 d′ 算，阶跃响应由传递函数算。`vocabulary/compositions.json` 记 29 种常见组合（方法总览、机制特写、消融阶梯、信号链、阈值联动、同模板对照、小矩阵算式等），每种写明单元、版式、阅读顺序、细节要求、常见错误和图文分工；从顶会调研里归纳出的条目附 `evidence` 字段，写明支撑它的论文。其中 8 种有渲染好的成品，附图注和正文引用句示范。
- **授权的可编辑素材。** `assets.py` 接入 Bioicons、Health Icons、SBOL Visual 三个图标库，索引 4456 个图标的作者、许可和 Office 兼容等级，默认排除商标。`svgclean.py` 把第三方 SVG 清洗成可在 PowerPoint 里编辑的路径；`glyphs.write_credits()` 写出署名清单。图标只用于读者需要认出的实物，方法自己的计算对象仍由公式画出。
- **按会议尺寸画图与混合构图。** `figkit.py` 是一个 SVG 场景图库，单位是 pt。连线端点落在框的边上，支持正交折线和曲线，交叉处自动跳线；标签默认使用实例级 Times New Roman（与 ACL/NeurIPS/ICML/CVPR/IEEE 正文一致；Nature 用 Arial），数学支持 TeX 子集。需要精细装置、物理场景或复杂视觉模块时，可用 `fig.image(...)` 嵌入 ≥ 300 dpi 的无字视觉素材并与纯矢量文字、公式和连接箭头拼装。预置了 ACL、NeurIPS、ICLR、ICML、CVPR、IEEE、Nature、Elsevier 的栏宽和字号下限。
- **两道自动检查与防仪表盘风格规范。** `principles.md` 第 4 节的 house style 默认表约定白底、纯加粗标题 + 细分割线、克制着色（盒 / 面填充 ≤ 8 种），第 6 节讲用图形关系表达概念关系；第 5 节写明每条设计启发为什么成立、何时可以违背。导出前做场景检查（`lint()`）：字号低于下限、文字出框、框重叠、线穿字、差一点没对齐、节点填色过多、混合图片分辨率不足（< 200 dpi 报错），有 ERROR 拒绝导出。导出后做成品检查（`qa_figure.py`，对任何工具画的 PDF 都适用）：Type 3 字体、未嵌入字体、缩放到栏宽后的字号、文字重叠、混用标签字体、`box_fill_colors`、`colored_area_pct` 与嵌入位图印刷 DPI（合法混合构图传 `--allow-raster`）；还报告层次：线宽分几档、文字分几档（字号 × 字重 × 墨 / 灰）、最大空白块占内容区多少，只有一档或留白过大时给出提示。同时输出灰度图、`notext.png`（去字结构自检图）、`squint.png`（模糊灰度图，看第一眼落在哪）和 450 dpi 分块图。
- **层次与构图。** `principles.md` 5.10–5.11：每个元素归入主干、模块、注释三层，线宽（1.1 / 0.6 / 0.35 pt）、字号（标题 / 标签 / 注释）、明度和细节逐层拉开；`zone()` 用近白底色托出真实分组；一张图一个组织逻辑，每块区域回答一个问题，留白要有职能。从多张参考图归纳共同做法而不是照搬一张（reference-study.md）。
- **和近邻论文比。** `fingerprint.py` 从论文 PDF 里按图注定位图，量出字号与正文之比、词数、词密度、字体数、色族数，以及线宽档、文字档和字号落差。`board.py --true-size` 把我们的图和近邻的图按印刷比例并排。两者互补：指标在范围内，不等于观感过关。
- **从一批论文学一个领域怎么配图。** `corpus.py` 读一个文件夹的论文 PDF，给每张图记下职责（teaser、方法、结果、分析、定性样例等）、信息内容（图内词数、面板、示意还是数据）和图注形式，以及正文在哪一节引用它、引用几次、点到哪个面板；再汇总成领域画像：每篇几张图、什么顺序、图注多长、图和正文怎么分工，并按角色列出值得精读的图。用它跑过 213 篇顶会论文，结论写在 [manuscript.md](references/manuscript.md) 第 7 节。比如机器学习会议里，图 1 是方法总览的和是 teaser 的差不多一样多；一张图在正文里通常只被引用一次。职责是按图注和位置猜的，样本外抽查约八成一致，正式结论以人工编码的子集为准。
- **导出可编辑版本。** 可选导出 PowerPoint（.pptx）和 Visio（.vsdx）：框和文字成组，直连线粘在框上，文字是真实文本，也支持将 `fig.image(...)` 视觉模块一并嵌入。在示例图上，PowerPoint 和 Visio 渲染结果与 PDF 的文字位置偏差都在 0.6 pt 以内。
- **画图档案。** `profile.py` 在 `~/.figure-profile/`（已有 `~/.claude/figure-profile/` 时沿用）维护作者自己的规则、候选观察、缺陷台账、构图决定和参考图指纹，范围按图的角色、会议、元素和领域划分。客观缺陷复发时补成自动检查；一次任务里的构图决定只作参考，不推广成全局规则。

定量图（曲线、柱状、热力图）的绘图代码不在本技能内，交给其他绘图技能；本技能只管这类图的尺寸、配色和成品检查。

## 安装

把仓库克隆到所用工具的技能目录：

| 工具 | 技能目录 |
|---|---|
| Claude Code | `~/.claude/skills/paper-figure` |
| Codex | `~/.agents/skills/paper-figure`（已装在 `~/.codex/skills/` 的可以不动） |
| Antigravity | `~/.gemini/config/skills/paper-figure` |
| 只给单个项目用（Codex、Antigravity） | `<项目根>/.agents/skills/paper-figure` |

以 Codex 为例，从本仓库的 **Code → HTTPS** 复制克隆地址，按提示粘贴。其他工具换掉目标路径：

```powershell
$skill = "$HOME\.agents\skills\paper-figure"
$repo = Read-Host 'Repository HTTPS URL'
git clone -- "$repo" "$skill"
pip install pymupdf python-pptx pillow
```

还需要：

- Python 3.10 及以上；
- Chrome 或 Edge，用于把 SVG 转成 PDF；
- 导出 Visio 版时，还要装 Visio 和 `pywin32`；
- 使用图标素材时要有 git：`python scripts\assets.py fetch` 把三个图标库浅克隆到 `~/.cache/paper-figure/assets`（1 GB 以内，可用 `PAPER_FIGURE_ASSETS` 改位置）。

第一次使用先建档案：

```powershell
python "$skill\scripts\profile.py" init
```

## 使用

在代理工具里说"重画 Figure 1"、"画方法图"、"审一下这张图"即可触发；也可以点名调用，Claude Code 输入 `/paper-figure`，Codex 输入 `$paper-figure`。流程写在 [SKILL.md](SKILL.md) 里。主图（teaser、方法总览）的流程如下：

1. 读懂：向作者复述方法的机制、它和近邻在结构上哪里不同，写一份带来源的需求简报。
2. 科学抽象：抽象台账，列出科学对象和关系。
3. 独立构思：先请作者说出想要的画面，再按四种驱动并行出构图，和近邻按印刷比例并排，由作者选。
4. 写 Design Spec，作者确认后用 figkit 按最终尺寸实现（需要时混合构图）。
5. 检查：硬检查（几何、出版、忠实性）、设计审查（换主题、去容器、去文字等七项，不打分）、同比例对照；按作者意见迭代。独立审查子代理是可选项。
6. 把客观缺陷、作者偏好和构图决定分别记进档案。

也可以单独用脚本：

```powershell
python examples\demo_method.py                                  # ACL 通栏方法图示例，输出 demo_method.{svg,pdf,png}
python scripts\qa_figure.py fig.pdf --venue acl-2col --out qa   # 检查任意 PDF
python scripts\fingerprint.py measure ref.pdf --page 3 --caption "Figure 1" --out ref.json
python scripts\board.py cmp.png fig.pdf neighbour.png --true-size --cols 2
python scripts\corpus.py build pdfs --out figcorpus --crops     # 一批论文 PDF → 每张图的职责与图文分工
python scripts\corpus.py profile figcorpus\figures.jsonl        # 领域配图画像 profile.md
python scripts\vocab.py search roc                             # 检索图元；vocab.py comp 列出组合
python scripts\assets.py search pipette --license cc0          # 检索授权图标
python examples\gallery\render_units.py                        # 全部计算单元的总览图
python examples\gallery\render_compositions.py                 # 8 张组合成品（第 4 张需要先 fetch 图标库）
```

![计算单元总览（局部）](examples/gallery/units_gallery.png)

组合成品（图注和正文引用句见 [examples/gallery/compositions/README.md](examples/gallery/compositions/README.md)）：

![组合成品](examples/gallery/compositions_board.png)

## 目录

```
SKILL.md            技能入口：路由、流程、交付要求
scripts/            figkit、glyphs（计算单元）、vocab、assets、svgclean、qa_figure、fingerprint、corpus、paper_context、board、profile、office_export
references/         论文里的图、图文搭配、需求、构图、词汇、生成式构思、规范、审查、参考图研究、素材、API、档案机制、会议规格、来源
vocabulary/         catalog.json（图元目录）、compositions.json（组合库）、assets_index.json（图标索引）
examples/           demo_method.py、smoke_primitives.py、cases/（跨领域案例、设计记录与反例）、gallery/（单元总览、组合成品）
profile-template/   画图档案的空模板
```

## 配套：lit-scout

如需检索参考论文，可配合 `lit-scout` 使用。它是一个学术调研技能：在 CrossRef、arXiv、OpenAlex、DBLP、Semantic Scholar 五个来源里检索和核验，每篇论文要命中真实的 DOI 或 arXiv 并核对元数据才进入正式书目，不会凭空编出引用。它能产出逐篇总结、SOTA 对照、gap、baseline 和集合内引用图，也能核验现成 .bib 里的引用是否真实存在。

两者这样配合：lit-scout 的图语料支线按四个圈放大检索，即同题、同机制、同图职责（例如别的领域怎么画"局部干预前后"）、目标会议的获奖与口头报告论文；只保留核验通过的论文，下载开放获取的 PDF，交给本库的 `corpus.py` 分析。学到的是一个方向的配图惯例和其他领域的好做法，而不是两三张近邻图的外观。流程见 [reference-study.md](references/reference-study.md) 第 6 节。没有 lit-scout，也可以把自己收集的 PDF 直接交给 `corpus.py`。

## 已知限制

- 只在 Windows 11 上测试过。字体路径和 Chrome/Edge 路径按 Windows 写死；在其他系统上，字宽测量会退回 PDF 内置字体，SVG 转 PDF 也找不到浏览器。
- 不支持中文字体和自动换行。
- 曲线连线导出到 PowerPoint 和 Visio 时会变成折线。
- IEEE 和 Nature 的字号规定标着"待核实"，见 `references/venues.md`。
- 新旧流程尚未完成跨领域盲评，不应把设计建议视为经过验证的效果保证。评估方法见 `examples/cases/regression-protocol.md`。
- `examples/cases/` 的三个案例有文字构图、glyph 规格和渲染出的矢量图，方法描述按公开论文的通行理解写成，没有逐篇核对原文。
- 计算单元的公式和画法由作者一人核对，没有请各领域的专家逐一审过；29 种组合里只有 8 种有成品。
- 图标的许可按文件不同：CC BY 要署名，CC BY-SA 会约束衍生图，正式论文里慎用。图标库需要单独 fetch，不随本库发布。
- figure-text.md 引用的读者实验多用折线图和众包读者，多媒体学习研究多以新手为对象；用到专家读的论文图上，方向一般成立，效应量未知。
- 文档用中文写成。

## 来源

设计上借鉴的工作和资料列在 [references/sources.md](references/sources.md)，包括 PaperBanana、figures4papers、K-Dense scientific-agent-skills，以及 Munzner、Mayer、Borkin 等人的可视化研究。本库没有复制这些项目的代码。

## 许可

本项目原创部分采用 [MITNC-1.0](LICENSE)（MIT + NO CLAUDE）。第三方材料保留各自的许可与署名。
