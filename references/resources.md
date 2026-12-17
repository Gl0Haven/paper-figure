# 可编辑科研插图素材：来源、许可、能否进论文

2026-12-02 审计（逐个打开官方许可页；打不开或没读到许可文字的标"未核实"）。许可会变，正式使用前重新打开该页核对。
本技能不内置任何外部素材；下表只告诉你哪些可以复用、哪些只能参考。

| 来源 | 提供什么 / 可编辑格式 | 许可 | 论文复用与署名 | 注意 |
|---|---|---|---|---|
| Bioicons | SVG 图标约 2800 个 | 逐个不同：CC0、MIT、BSD、CC BY 3.0/4.0、CC BY-SA 3.0/4.0 | 按单个图标的许可；CC BY / BY-SA 需署名并注明修改 | 每个图标单独查许可 |
| Servier Medical Art | PowerPoint 素材包与图像 | CC BY 4.0 | 可用，需署名 | 条款页未读 |
| Reactome Icon Library | SVG / PNG | CC BY 4.0（代码 Apache-2.0） | 可用，需署名、附许可链接、注明修改 | — |
| Openclipart | SVG / PNG | CC0 | 可用，无需署名 | — |
| Wikimedia Commons | 各种格式，逐个文件 | 只收 CC0、公有领域、CC BY、CC BY-SA；不收 NC / ND | 按单个文件的许可 | 逐个文件核对 |
| TeXample.net 画廊 | TikZ / LaTeX 源码 | CC BY-SA 4.0（全站） | 需署名；改编后要以同许可发布 | 相同方式共享的约束 |
| Font Awesome Free | SVG、字体 | 图标 CC BY 4.0，字体 OFL 1.1，代码 MIT | 可用于文档；保留文件内署名注释 | 品牌图标是商标 |
| Noun Project | SVG / PNG | 免费档 CC BY 3.0（逐个），付费档免署名 | 免费档需署名 | 条款未明确论文用途 |
| OpenMoji | SVG | CC BY-SA 4.0 | 可用，需署名 | 改编后同许可 |
| SciDraw、NIAID BioArt、PhyloPic、BioRender、Google Material Symbols、Flaticon、Health Icons、Bootstrap Icons、TikZ/PGF 库、draw.io 形状库 | — | **未核实** | 未核实前只作参考 | 使用前打开许可页 |

公开了可编辑源文件的科研图（部分核实）：`ccnlab/figs`（CC BY 4.0，多为导出图）、`janosh/tikz`（MIT，137 个 TikZ / CeTZ 图，
与具体论文无关）。没有核实到"某篇论文以 CC0 / CC BY 公开自己的 TikZ / SVG / draw.io 源文件"的跨学科例子。

## 用法

1. 可以复用并署名：Servier、Reactome、Bioicons 中 CC0 / CC BY 的图标、Openclipart、许可为 CC0 / PD / CC BY / BY-SA 的 Wikimedia 文件。
2. CC BY-SA 来源（OpenMoji、TeXample）改编后整张图的相应部分要以同许可发布，进论文前想清楚。
3. 未核实的来源只学做法，不复制图形（reference-study.md：学抽象做法）。
4. 每个外部素材在生成脚本里记来源、作者、许可、是否修改；CC BY 与 BY-SA 必须署名，通常写进图注或致谢。
5. 期刊对第三方素材的政策另外核对。

## 已接入的图标库（`scripts/assets.py`）

| 库 | 内容 | 许可 | 署名 |
|---|---|---|---|
| Bioicons | 约 2800 个生命科学图标：实验器材、细胞、生物、分子 | 按文件夹：CC0、CC BY 3.0/4.0、CC BY-SA 3.0/4.0、BSD、MIT | CC0 以外都要署名；BY-SA 会传染到衍生图，正式论文避开 |
| Health Icons | 医疗与公共卫生图标，outline / filled 两套 | CC0 1.0 | 不需要，建议注明 |
| SBOL Visual | 合成生物学标准元件符号（启动子、CDS、终止子……） | CC BY 4.0 | 需要 |

`python scripts/assets.py fetch` 浅克隆到 `$PAPER_FIGURE_ASSETS`（默认 `~/.cache/paper-figure/assets`），
`index` 重建 `vocabulary/assets_index.json`，`search` 检索，`sheet` 出样张目检，`check` 核对文件都在。
放进图之后用 `glyphs.write_credits(fig, stem)` 生成 `<stem>.credits.md`，署名照抄进图注或致谢。
