# figkit 速查

`scripts/figkit.py`，依赖 PyMuPDF（`fitz`）和本机 Chrome/Edge（导出 PDF）。完整可运行示例：
`examples/demo_method.py`（ACL 通栏方法图）、`examples/smoke_primitives.py`（全部部件）。

```python
import sys, pathlib
sys.path.insert(0, str(pathlib.Path.home() / ".claude/skills/paper-figure/scripts"))
from figkit import Figure, layer_stack, lora, zoom_cone, code_card, icon, badge, legend, matrix_grid, stacked_cards, gate_track
```

## 画布

`Figure(venue, *, width_in=None, height_in=None, palette="tol", body=None, floor=None, corner=2.0, text_font=None)`

- 单位 pt，原点左上。`fig.W` 是栏宽；`height_in=None` 时高度按内容自动收紧。
- `venue`：`acl-1col acl-2col neurips iclr icml-1col icml-2col cvpr-1col cvpr-2col ieee-1col ieee-2col nature-1col nature-2col elsevier-1col elsevier-2col slide-16x9`；
  其他尺寸用 `width_in=`。
- 字号角色 `fig.size`：`panel`（正文+1）、`title`、`label`（=正文）、`small`、`code`、`tiny`（=下限）。参数里写角色名，不写数字。
- 调色板：`tol`（默认）、`okabe`、`mono`（单强调色）、`warm`；`Figure(..., a="#336699")` 覆盖单个强调色。
- 文字字体 `text_font`：默认 `"serif"`，全部标签用 Times New Roman（与论文正文一致）；Nature 预设默认 `"sans"`（Arial）。API 里 `fam="sans"` 表示"标签字体"，实际字体由各 `Figure` 实例的 `text_font` 决定；数学始终用衬线，`fam="mono"` 只给字面代码。不同 `Figure` 实例之间互不覆盖；独立调用 `text_width(..., text_font=...)` 默认为 `"serif"`，图内测量优先用 `fig.text_width(...)`。

## 节点

| 调用 | 作用 |
|---|---|
| `fig.box(x, y, w=None, h=None, *, text, title, style, size, align, pad, fam, cx, cy, name)` | 框。缺省 w/h 时按文字自动定尺寸；`title` 粗体一行 + `text` 说明；`fam="mono"` 写代码；不给位置就先放在 0，稍后用 stack/align 定位 |
| `fig.label(x, y, content)` | 无边框文字节点（可作为连线端点） |
| `fig.panel(x, y, w, h, "(a)", "Title", note=)` | 面板框（容器）；`fig.frame_title_height()` 是标题占用的高度；面板高度可事后改 `panel.h = ...` |
| `fig.op(cx, cy, "+", style=)` | 圆形算子（`+ × ⊕ ⊗`），端口在圆周上 |
| `fig.text(x, y, content, *, size, color, bold, anchor, valign, fam)` | 自由文字；多行用 `\n` |
| `fig.image(x, y, w, h, path, *, border=None, rx=0.0, name="")` | 嵌入无字精细视觉子模块（PNG/JPG/WebP），返回可连接端口和可移动的 `Node`，印刷等效分辨率要求 ≥ 300 dpi |

样式 `style`：`plain frozen panel ghost none`，强调 `a b c d`、浅色 `a-soft`、实心 `a!`，判定 `ok err ok-soft err-soft`。

Node 属性：`x y w h cx cy right bottom bbox`；方法 `port(side, frac)`（side ∈ n/s/e/w）、`move(dx, dy)`、`move_to(x, y)`。
节点移动后，已连的线自动跟随（线在导出时才求路径）。

## 连线

`fig.connect(src, dst, *, src_side, dst_side, route, via, kind, color, label, label_at, label_side, src_frac, dst_frac, mid, snap, arrow, hop, bend)`

- `src`/`dst`：节点、`node.port("s", 0.3)` 或坐标 `(x, y)`。不写 side 时按相对位置自动选。
- `kind`：`data` 实线、`control` 虚线、`aux` 点线（灰）、`write` 虚线（强调色）。
- `route`：`auto`（按两端朝向选 hvh / vhv / hv / vh）、`straight`、`curve`；`mid` 指定 hvh/vhv 中段位置；`via=[(x,y),...]` 手动折点。
  `curve` 是一条沿两端端口法向出入的三次曲线（`bend` 调弯曲程度，默认 0.45），用于汇入 ⊗ / ⊕ 的线，近邻架构图（ELDER、LoRAMoE）的常见画法；箭头按曲线末端切向落在边框上。曲线不参与跨线跳弧；导出 Office 时变成 25 点折线。
- `snap="src"`：把源端口挪到与目标端口对齐，得到一条直线（替代手算 `src_frac`）。
- 跳线：横线遇到别的竖线自动加半圆跳线（`hop=False` 关闭）。
- 标签：`label="$g_1$"`、`label_at` 沿线比例、`label_side`（above/below/left/right/on）；强调色线的标签自动加深以保证对比度。

## 布局

```python
(ax, aw), (bx, bw) = fig.columns(0, fig.W, [0.3, 0.7], gap=6)   # 先分栏
fig.vstack([n1, n2, n3], y=top, gap=12, cx=ax + aw / 2)        # 纵向堆叠并居中
fig.hstack(nodes, x, gap, cy=)                                  # 横向
fig.align(nodes, "cy")                                          # 对齐：cx cy left right top bottom
fig.same_size(nodes)                                            # 同排同尺寸
```

## 文字与数学

`"Layer $\\ell_{key}$"`：`$...$` 内是 TeX 子集。支持 `_ ^ {}`、希腊字母、`\ell \top \times \cdot \oplus \otimes \to \leq \geq \approx \in \sum`、
`\hat \bar \tilde \vec \dot`、`\mathrm{} \text{} \mathbf{}`、`\, \; \quad`。单字母斜体，多字母下标直立，关系符和二元运算符两侧自动留空，
相邻上下标自动叠放（`w_k^{\top}`）。不支持的命令原样显示并被 lint 报 ERROR。

## 科学对象与关系图元（2026-11-28）

按 Design Spec 里写的科学对象形态选用；部件是实现手段，不是构图的起点。

| 函数 | 画什么 |
|---|---|
| `group(fig, nodes, pad=3, label="(a) ...")` | 无边框分组：不可见的容器（供连线、lint、布局用），分组靠对齐和间距表达；`label` 放在下方居中。也可用 `panel(..., style="none")` 只画面板号 |
| `brace(fig, a, b, side="above"/"below"/"left"/"right", depth=4, label=)` | 花括号，标出一段范围（几个 token、几层、一段时间） |
| `vector(fig, x, y, n, cell=5, values=[0..1], horizontal=False, style=, label=)` | 向量画成 n 个格子；`values` 按强度着色（稀疏、one-hot、激活） |
| `token_strip(fig, x, y, tokens, highlight={i: style})` | 一行字面 token（等宽），只给起作用的位置上底色；返回每个 token 的节点，可接线和括号 |
| `distribution(fig, x, y, w, h, mu=, sigma=, style=)` | 一维分布曲线加基线；同一坐标里画两条表示偏移或收窄 |

## 领域部件（惯例图型常用）

| 函数 | 画什么 |
|---|---|
| `layer_stack(fig, x, y, w, labels, row_h=, gap=, highlight={i: style}, horizontal=False)` | 层堆叠，冻结层带雪花；返回节点列表 |
| `zoom_cone(fig, src, dst, side="e", color="a")` | 从小节点到放大面板的虚线锥 |
| `lora(fig, x, cy, w, h, rank="r", style="a")` | 低秩适配器（A/B 两个梯形+秩颈） |
| `matrix_grid(fig, x, y, w, h, rows, cols, label="$W$", active=[(r, c, style)])` | 权重矩阵 |
| `stacked_cards(fig, x, y, w, h, count=3, title=, styles=)` | 叠卡（库、记忆、数据集） |
| `gate_track(fig, x, y, w, h, spans=[(u0, u1)], color=, label=, ticks=)` | 二值门控随时间/token 的方波 |
| `code_card(fig, x, y, w, lines, title=)` | 等宽代码框，`{"text", "marks": [(c0, c1, style, dash)]}` 按字符列高亮 |
| `icon(fig, kind, cx, cy, size)` | `snowflake flame key lock check cross db doc` |
| `badge(fig, cx, cy, n, color=)` | 实心步骤编号 |
| `legend(fig, x, y, [(kind, style, label)], horizontal=True)` | 图例；kind = `box line dash dot icon:<name>` |

## 检查与导出

```python
fig.lint()                                          # 打印 ERROR/WARN/INFO，返回列表
fig.export(out_dir / "overview", allow_raster=None) # 写 .svg/.pdf/.png；有 ERROR 拒绝导出，用过 fig.image() 时默认允许嵌入栅格
```

导出后再跑 `qa_figure.py <fig.pdf> --venue <预设> --out <qa>`（混合构图加 `--allow-raster`），除了 `preview.png` / `gray.png` / `tiles/` 外会自动产出遮去全部文字的 `notext.png`，以及 `box_fill_colors` / `colored_area_pct` / `font_classes` 统计（见 critic.md）。

## 可编辑 Office 版（`scripts/office_export.py`）

```python
fig.export(out_dir / "overview", office=("pptx", "vsdx"))   # 另写 overview.pptx / overview.vsdx
```

| figkit | PowerPoint（python-pptx，不需要装 Office） | Visio（COM，需要本机 Visio，后台不可见实例） |
|---|---|---|
| 框 / 圆 + 框内文字 | 圆角矩形 / 椭圆，与文字成组 | 矩形 / 椭圆，与文字成组 |
| 文字 | 文本框，字体、字号、粗斜体、颜色、上下标都是真实属性 | 同左（固定行距，防止上下标把基线挤偏） |
| 两端落在框边中点的直线 | 连接符，粘在矩形上（拖动框线会跟着走；圆形算子不粘） | 动态连接线，粘在形状上 |
| 折线连线 | 精确折线 + 箭头（不粘，挪框后需手动改线） | 同左 |
| 图标、适配器、缩放锥、矩阵（raw SVG） | 任意多边形 | 折线 / 多边形 |
| `fig.image(...)` 视觉子模块 | 原生嵌入图片（与边框同组） | `Import` 嵌入图片（与边框同组） |

回读检查：用 Office 自己渲染成 PDF，再与 figkit 的 PDF 按文字逐行比位置：

```bash
python office_export.py render-pptx overview.pptx overview_ppt.pdf    # 用 PowerPoint 渲染（PowerPoint 原本没开就渲染后退出）
python office_export.py verify overview.pdf overview_ppt.pdf          # 打印最大 / 平均偏差（pt）与对不上的行
```

2026-11 在示例图上实测：PowerPoint 最大偏差 0.46 pt，Visio 0.54 pt，35 行里 33 行对上；
对不上的是叠放的上下标（`w_k^{\top}` 在 Office 里变成先下标后上标）。其他已知退化：连线圆角和跳线变成直角折线；
字体没装时 Office 会替换字体。

## 习惯与坑

- 坐标只在三处出现：分栏、行的 y、少数手动 `via`。其余用 stack/align/端口。出现第二个魔法数字时停下来想想能不能用关系表达。
- 面板高度最后再定：`panel.h = max(各栏内容 bottom) + 6`。
- 想让线变直，用 `snap`，不要微调 `frac`。
- `fig.raw(svg, bbox=...)` 是最后手段：raw 元素不参与重叠检查，务必给 bbox 让画布尺寸算对。
- 字体缺字（✓、✗、emoji）会回退到别的字体，可能生成 Type 3。对错用 `icon(fig, "check")`。
- 要手调就用 `office=("pptx",)` 导出的原生 PowerPoint 文件，不要用"插入 SVG 再转换为形状"（文字会变成碎片）。SVG 留给 Inkscape / Illustrator。手调后的文件就是新的源，不要再跑脚本覆盖。
