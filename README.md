# paper-figure

paper-figure 是一个 Claude Code / Agent 技能，用来设计和绘制论文里的方法图、架构图、teaser 和机制示意图。核心原则是让科学内容决定图形形态，而不是把内容填进现成模板。它先读论文，找出正文引用这张图时要读者看什么，决定哪些内容该被看见、哪些该合并或移出，并行构思几种本质不同的构图，写成与绘图库无关的设计规格，再按会议栏宽用代码画出纯矢量 PDF（或对精细装置/场景采用“无字高分视觉模块 + Python 矢量拼装”混合构图），并在导出前后自动检查字号、重叠、线穿字与用色节制。

## 能做什么

- **科学抽象与独立构思。** 抽象台账给论文里每一项内容定去向（可见、合并、提炼、编码为图形关系、夸大或规整、移出、删除）；构思阶段按惯例、对象、机制、证据四种驱动并行出构图，"本质不同"按主角、主空间轴、核心关系编码三项判定；选定后写 Design Spec，再进入实现。规则分四级：科学不变量和出版约束必须满足，设计启发有条件，作者偏好按范围生效。
- **从论文提需求。** `paper_context.py` 扫描 LaTeX 源文件（也支持 PDF 和 Markdown），列出引用某张图的全部段落、被点名的面板、图注和符号表。交付前它会反查三件事：正文点名的面板图里都画了；图注里的符号图上都有；图里的数字正文都出现过。
- **按会议尺寸画图与混合构图。** `figkit.py` 是一个 SVG 场景图库，单位是 pt。连线端点落在框的边上，支持正交折线和曲线，交叉处自动跳线；标签默认使用实例级 Times New Roman（与 ACL/NeurIPS/ICML/CVPR/IEEE 正文一致；Nature 用 Arial），数学支持 TeX 子集。需要精细装置、物理场景或复杂视觉模块时，可用 `fig.image(...)` 嵌入 ≥ 300 dpi 的无字视觉素材并与纯矢量文字、公式和连接箭头拼装。预置了 ACL、NeurIPS、ICLR、ICML、CVPR、IEEE、Nature、Elsevier 的栏宽和字号下限。
- **两道自动检查与防仪表盘风格规范。** `principles.md` 第 4 节的 house style 默认表约定白底、纯加粗标题 + 细分割线、克制着色（盒 / 面填充 ≤ 8 种），第 6 节讲用图形关系表达概念关系；第 5 节写明每条设计启发为什么成立、何时可以违背。导出前做场景检查（`lint()`）：字号低于下限、文字出框、框重叠、线穿字、差一点没对齐、节点填色过多、混合图片分辨率不足（< 200 dpi 报错），有 ERROR 拒绝导出。导出后做成品检查（`qa_figure.py`，对任何工具画的 PDF 都适用）：Type 3 字体、未嵌入字体、缩放到栏宽后的字号、文字重叠、混用标签字体、`box_fill_colors`、`colored_area_pct` 与嵌入位图印刷 DPI（合法混合构图传 `--allow-raster`）；同时输出灰度图、`notext.png`（去字结构自检图）和 450 dpi 分块图。
- **和近邻论文比。** `fingerprint.py` 从论文 PDF 里按图注定位图，量出字号与正文之比、词数、词密度、字体数、色族数。`board.py --true-size` 把我们的图和近邻的图按印刷比例并排。两者互补：指标在范围内，不等于观感过关。
- **导出可编辑版本。** 可选导出 PowerPoint（.pptx）和 Visio（.vsdx）：框和文字成组，直连线粘在框上，文字是真实文本，也支持将 `fig.image(...)` 视觉模块一并嵌入。在示例图上，PowerPoint 和 Visio 渲染结果与 PDF 的文字位置偏差都在 0.6 pt 以内。
- **画图档案。** `profile.py` 在 `~/.claude/figure-profile/` 维护作者自己的规则、候选观察、缺陷台账、构图决定和参考图指纹，范围按图的角色、会议、元素和领域划分。客观缺陷复发时补成自动检查；一次任务里的构图决定只作参考，不推广成全局规则。

定量图（曲线、柱状、热力图）的绘图代码不在本技能内，交给其他绘图技能；本技能只管这类图的尺寸、配色和成品检查。

## 安装

```powershell
git clone https://github.com/Gl0Haven/paper-figure "$HOME\.claude\skills\paper-figure"
pip install pymupdf python-pptx
```

还需要：

- Python 3.10 及以上；
- Chrome 或 Edge，用于把 SVG 转成 PDF；
- 导出 Visio 版时，还要装 Visio 和 `pywin32`。

第一次使用先建档案：

```powershell
python "$HOME\.claude\skills\paper-figure\scripts\profile.py" init
```

## 使用

在 Claude Code 里说"重画 Figure 1"、"画方法图"、"审一下这张图"，或者直接输入 `/paper-figure`。流程写在 [SKILL.md](SKILL.md) 里。主图（teaser、方法总览）的流程如下：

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
```

## 目录

```
SKILL.md            技能入口：路由、流程、交付要求
scripts/            figkit、qa_figure、fingerprint、paper_context、board、profile、office_export
references/         需求、概念、规范、审查、参考图研究、API、档案机制、会议规格、来源
examples/           demo_method.py（通栏方法图）、smoke_primitives.py（全部部件）、cases/（跨领域设计案例与反例）
profile-template/   画图档案的空模板
```

## 已知限制

- 只在 Windows 11 上测试过。字体路径和 Chrome/Edge 路径按 Windows 写死；在其他系统上，字宽测量会退回 PDF 内置字体，SVG 转 PDF 也找不到浏览器。
- 不支持中文字体和自动换行。
- 曲线连线导出到 PowerPoint 和 Visio 时会变成折线。
- IEEE 和 Nature 的字号规定标着"待核实"，见 `references/venues.md`。
- 旧流程只在一篇论文的 Figure 1 上完整试用过；新的设计层流程（抽象、并行构思、Design Spec、设计审查）还没在真实的图上从头跑过，新旧流程的盲评对照也还没做（方法见 `examples/cases/regression-protocol.md`）。
- `examples/cases/` 的三个案例只到文字线框，方法描述按公开论文的通行理解写成，没有逐篇核对原文。
- 文档用中文写成。

## 来源

设计上借鉴的工作和资料列在 [references/sources.md](references/sources.md)，包括 PaperBanana、figures4papers、K-Dense scientific-agent-skills，以及 Munzner、Mayer、Borkin 等人的可视化研究。本库没有复制这些项目的代码。

## 许可

MIT，见 [LICENSE](LICENSE)。
