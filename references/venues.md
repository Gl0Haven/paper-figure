# 会议/期刊尺寸与要求

栏宽来自官方 LaTeX 模板的 `\columnwidth` / `\textwidth`，可直接在论文里用 `\the\columnwidth` 核对（单位 pt，除以 72.27 得 in）。
字号一栏里，"要求"是作者指南的硬性规定，"惯例"是参考图的常见值；标"待核实"的条目投稿前查最新指南并把结果写进档案的会议卡片。

| 预设 | 单栏 / 通栏（in） | 图内字号 | 来源与状态 |
|---|---|---|---|
| `acl-*` | 3.03 / 6.30 | 无硬性要求；惯例 6–8 pt | ACL 模板 7.7 cm / 16 cm |
| `neurips`, `iclr` | 5.50（单栏版式） | 无硬性要求；NeurIPS 指南要求图中文字清晰可读 | 模板 \textwidth 5.5 in |
| `icml-*` | 3.25 / 6.75 | 无硬性要求 | ICML 模板 |
| `cvpr-*` | 3.25 / 6.875 | 无硬性要求 | CVPR 模板 |
| `ieee-*` | 3.50 / 7.16 | 惯例 8–10 pt，下限常引 8 pt（待核实：IEEE Author Center 图形指南） | IEEE 图形指南的栏宽 |
| `nature-*` | 3.50（89 mm）/ 7.20（183 mm） | 5–7 pt，Arial/Helvetica（待核实：Nature 最终投稿指南，本次检索未能打开页面） | Nature 图形指南 |
| `elsevier-*` | 3.54（90 mm）/ 7.48（190 mm） | 待核实 | Elsevier artwork 指南 |

figkit 的默认下限：ML 会议 6 pt，IEEE 7 pt（比常引的 8 pt 宽松一档，方便草稿；投 TIFS 等 IEEE 期刊时在档案里把下限设为 8 pt），
Nature 5 pt。上下标下限 4.5 pt（IEEE 5.5 pt）。用 `Figure(venue, floor=8)` 覆盖。

## 格式与字体

- 交付 PDF（矢量）+ SVG（可编辑源）+ 生成脚本；位图只用于照片类内容。
- 字体嵌入，不用 Type 3（IEEE PDF eXpress 会拒）。Chrome 导出的 TrueType 子集没问题；字体缺字回退到 emoji 字体时会产生 Type 3。
- PowerPoint 导出 PDF 默认不嵌入 Times New Roman 等系统字体（`qa_figure.py` 会报"may not be embedded"）。

## 生成式图像

用代码画的矢量图不含生成式图像。若某一部分用了图像生成模型（例如图标、照片风格示意），按目标会议当年的政策披露；
各会议政策每年变化，投稿前核对。
