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

## 4. 检查

导出后同样跑：

```bash
python ~/.claude/skills/paper-figure/scripts/qa_figure.py k_curve.pdf --venue acl-1col --out qa_k_curve
```

宽度不符、Type 3、字号低于下限都会报出来。然后按 critic.md 的 C 节做独立视觉审查（定量图把"忠实"一项换成：
数值、误差棒、坐标范围与台账一致，坐标轴从合理的值开始，没有截断误导）。
