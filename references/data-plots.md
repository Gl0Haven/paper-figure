# 定量图（曲线、柱状、散点、热力图）

绘图代码交给 `nature-figure` 技能（matplotlib/seaborn 或 R），它有完整的图表类型库和后端规则。本技能为定量图补三件事：
印刷尺寸、与方法图统一的视觉语言、同一套成品检查。

## 0. 先选表达：图还是表，哪一种图

按这处正文要读者做什么来选，而不是按习惯：
- 要读出精确数值、逐项比较很多个数 → 表格；
- 要看趋势、分布、相关、随某个量的变化 → 图（折线、散点、分布图、热力图）；
- 一两个数的对比 → 写进正文，往往不需要图。

无论选哪种：数值来自结果台账，精确值能在表、附录或数据文件里查到；不确定性要画出来或写明（置信区间、标准差、种子数、n）；
比较要公平：同一坐标轴、同一尺度、基线用同样的调参预算，不截断坐标轴来夸大差异，不把不同口径的指标放在一个尺度上。

## 1. 不用 PowerPoint / Excel 图表

项目 A 的一张曲线图是典型：Office 默认样式、图例 5.8 pt、两种灰两种蓝难以区分、带"示意数据"水印。
定量图一律用代码生成，数据从结果台账（`experiment_results.xlsx`）读，脚本与图放在一起，能重跑。
占位数据画的图必须在文件名和图上都标出 `PLACEHOLDER`，不能进论文目录。

## 2. 按印刷尺寸出图（matplotlib）

```python
import matplotlib as mpl, matplotlib.pyplot as plt
W = 3.03                                # 栏宽（in），与 figkit.VENUES 一致
mpl.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "mathtext.fontset": "stix",          # 数学与 Times 正文呼应
    "font.size": 7, "axes.titlesize": 7, "axes.labelsize": 7,
    "xtick.labelsize": 6.5, "ytick.labelsize": 6.5, "legend.fontsize": 6.5,
    "axes.linewidth": 0.5, "lines.linewidth": 1.0, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "pdf.fonttype": 42, "ps.fonttype": 42,   # TrueType 嵌入，避免 Type 3
    "savefig.bbox": "standard",               # 不用 tight：tight 会改变宽度
})
fig, ax = plt.subplots(figsize=(W, 1.9), constrained_layout=True)
...
fig.savefig("k_curve.pdf")
```

- `figsize` 宽度等于栏宽；不用 `bbox_inches="tight"`（会裁掉留白、改变宽度，LaTeX 再缩放回去时字号随之变化）。
- `pdf.fonttype=42` 必须设，否则 matplotlib 默认 Type 3。

## 3. 与方法图统一

- 同一方法在所有图里同一颜色：本文方法用 `figkit.make_palette("tol")["a"]["edge"]`，基线用灰阶和其余强调色；
  消融变体用本文方法色的深浅，不另起色相。
- 本文方法线更粗（1.4 pt）或唯一实心标记；基线 1.0 pt。
- 图例项 ≤ 5；超过时直接在线末端标注（direct labeling），或拆面板。
- 不用网格背景色；需要网格时用 0.3 pt 浅灰。
- 系列色只给标记和线；直接标注的文字用同色相的深色（对比度 ≥ 4.5:1），浅色系列（浅绿、浅棕黄）直接写字常常只有 2–3:1。
- 信号色不给方法：红色如果在别的图里表示"错误"或"碰撞"，就不用它画某个基线（principles.md 5.12）。
- 注释（"Ideal ↗"、阈值线说明）用墨色，不用本文方法色。
- 两个系列重叠时用形状区分（实心 / 空心、圆 / 菱形），不只靠同一色相的深浅。

## 3b. 图表的排版（借 Apple HIG 图表指南）

- 数据墨水最显眼：坐标轴、网格、图例都比数据浅一档；网格线低于 3:1 是对的，数据点和主曲线不低于 3:1。
- 单位写进坐标轴标题（"Solved (/120)"、"Bleed (pp)"），刻度标签只写数字。刻度用熟悉的序列（0、20、40 或 0、30、60、90），不用 0、17、34。
- 图例放进数据区的空角，或在曲线末端直接标名字；放在顶部单独一行时，连同空白不要超过图高的 15%。两个面板共用一份图例，
  图例项只列实际出现的系列（只在一个面板出现的，在该面板就地标注）。
- 柱顶数字之间至少留一个字宽；挤不下就只标本文方法和最强基线，其余进表格。
- 引线不穿过别的标签；标签放不下时先换位置，再缩短文字，最后才用引线。

## 4. 检查

导出后同样跑：

```bash
python ~/.claude/skills/paper-figure/scripts/qa_figure.py k_curve.pdf --venue acl-1col --out qa_k_curve
```

宽度不符、Type 3、字号低于下限都会报出来。然后按 critic.md 的 C 节做独立视觉审查（定量图把"忠实"一项换成：
数值、误差棒、坐标范围与台账一致，坐标轴从合理的值开始，没有截断误导）。
