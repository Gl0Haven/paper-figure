#!/usr/bin/env python
"""office_export.py: write a figkit Figure as an editable PowerPoint (.pptx) or Visio (.vsdx) file.

Both formats are built from the same intermediate shapes, taken from the figkit scene graph:

  node boxes / circles  -> native rectangles / rounded rectangles / ovals, grouped with their text
  text                  -> text boxes with real runs (font, size, bold/italic, colour, sub/superscript)
  straight wires        -> native connectors glued to the boxes (move a box, the wire follows)
  bent wires            -> exact polylines with arrowheads (re-route by hand if you move boxes)
  icons, adapters, cones, matrices (raw SVG) -> freeform shapes

PPTX needs only python-pptx. VSDX needs Microsoft Visio on this machine (COM automation, runs
invisibly in its own instance). The SVG/PDF from figkit stay the reference: run `verify` to measure
how far the Office rendering drifts from it.

    python office_export.py verify fig.pdf fig_office.pdf      # text position drift, in pt
Programmatic use: Figure.export(stem, office=("pptx", "vsdx")) or to_pptx(fig, path) / to_vsdx(fig, path).

Known degradations: stacked sub+superscripts (w_k^T) become sequential; rounded wire corners and
hops become sharp polyline corners; PowerPoint/Visio may substitute fonts that are not installed.
"""
from __future__ import annotations

import math
import pathlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import figkit  # noqa: E402
from figkit import Figure, Node, Port, layout_runs  # noqa: E402

FONT_NAME = {"sans": "Arial", "serif": "Times New Roman", "mono": "Consolas"}


# ------------------------------------------------------------------------------------------
# Intermediate representation
# ------------------------------------------------------------------------------------------
@dataclass
class Shape:
    kind: str                      # rect | oval | poly | image
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    rx: float = 0.0
    paths: list = field(default_factory=list)   # poly: [(points, closed)]
    image_path: str | None = None
    fill: str | None = None
    stroke: str | None = None
    sw: float = 0.6
    dash: str | None = None
    z: float = 0.0
    order: int = 0
    group: int | None = None       # id of the node this belongs to
    node_id: int | None = None     # set for node shapes (connector targets)


@dataclass
class Text:
    x: float
    y: float                       # baseline
    size: float
    runs: list                     # (text, family, bold, italic, size_pt, pos 0/1/2)
    color: str
    width: float
    halo: str | None
    z: float
    order: int
    group: int | None


@dataclass
class Wire:
    pts: list
    color: str
    width: float
    dash: str | None
    arrow: str
    src: tuple | None              # (node_id, side, frac)
    dst: tuple | None
    z: float
    order: int


def _dash_kind(dash: str | None) -> str:
    nums = _NUM.findall(dash or "")
    if not nums or float(nums[0]) <= 0:  # None, "", "none", "0"
        return "solid"
    first = float(nums[0])
    return "dot" if first < 1.2 else "dash"


# ---- a small SVG parser for the shapes figkit emits as raw snippets ----------------------
_NUM = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")


def _parse_transform(t: str | None):
    a, b, c, d, e, f = 1.0, 0.0, 0.0, 1.0, 0.0, 0.0
    if not t:
        return (a, b, c, d, e, f)
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", t):
        v = [float(x) for x in _NUM.findall(args)]
        if name == "translate":
            m = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale":
            m = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "matrix" and len(v) == 6:
            m = tuple(v)
        elif name == "rotate" and v:
            r = math.radians(v[0])
            cs, sn = math.cos(r), math.sin(r)
            px, py = (v[1], v[2]) if len(v) >= 3 else (0.0, 0.0)
            m = (cs, sn, -sn, cs, px - cs * px + sn * py, py - sn * px - cs * py)
        elif name in ("skewX", "skewY") and v:
            t = math.tan(math.radians(v[0]))
            m = (1, 0, t, 1, 0, 0) if name == "skewX" else (1, t, 0, 1, 0, 0)
        else:
            continue
        a, b, c, d, e, f = (a * m[0] + c * m[1], b * m[0] + d * m[1], a * m[2] + c * m[3], b * m[2] + d * m[3],
                            a * m[4] + c * m[5] + e, b * m[4] + d * m[5] + f)
    return (a, b, c, d, e, f)


def _compose(M, N):
    a, b, c, d, e, f = M
    a2, b2, c2, d2, e2, f2 = N
    return (a * a2 + c * b2, b * a2 + d * b2, a * c2 + c * d2, b * c2 + d * d2, a * e2 + c * f2 + e, b * e2 + d * f2 + f)


def _apply(M, p):
    a, b, c, d, e, f = M
    return (a * p[0] + c * p[1] + e, b * p[0] + d * p[1] + f)


def _arc_points(x1, y1, rx, ry, phi, fa, fs, x2, y2, n=10):
    """SVG elliptical arc -> points (endpoint parameterisation, SVG spec F.6.5)."""
    if rx == 0 or ry == 0:
        return [(x2, y2)]
    cp, sp = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cp * dx + sp * dy, -sp * dx + cp * dy
    rx, ry = abs(rx), abs(ry)
    lam = x1p ** 2 / rx ** 2 + y1p ** 2 / ry ** 2
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    co = math.sqrt(max(0.0, num / den)) if den else 0.0
    if fa == fs:
        co = -co
    cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
    cx = cp * cxp - sp * cyp + (x1 + x2) / 2
    cy = sp * cxp + cp * cyp + (y1 + y2) / 2

    def ang(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a
    t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not fs and dt > 0:
        dt -= 2 * math.pi
    elif fs and dt < 0:
        dt += 2 * math.pi
    pts = []
    for k in range(1, n + 1):
        t = t1 + dt * k / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cp * x - sp * y + cx, sp * x + cp * y + cy))
    return pts


def _path_to_subpaths(d: str):
    toks = re.findall(r"[MmLlHhVvQqTtCcSsAaZz]|" + _NUM.pattern, d)
    subs, cur, closed = [], [], False
    i, cmd = 0, None
    x = y = sx = sy = 0.0
    last_c = last_q = None  # previous cubic / quadratic control point, for S / T reflection

    def num():
        nonlocal i
        v = float(toks[i])
        i += 1
        return v

    def flag():
        """arc flags may be packed without separators ("a1 1 0 01 5 5"): take one 0/1 character"""
        nonlocal i
        t = toks[i]
        if len(t) > 1 and t[0] in "01":
            toks[i] = t[1:]
            return int(t[0])
        i += 1
        return int(float(t))
    while i < len(toks):
        if re.match(r"[A-Za-z]", toks[i]):
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                if cur:
                    subs.append((cur, True))
                cur = []
                x, y = sx, sy
                continue
        rel = cmd.islower()
        C = cmd.upper()
        if C not in "CS":
            last_c = None if C != "C" else last_c
        if C not in "QT":
            last_q = None
        if C == "M":
            if cur:
                subs.append((cur, False))
            x, y = (x + num(), y + num()) if rel else (num(), num())
            sx, sy = x, y
            cur = [(x, y)]
            cmd = "l" if rel else "L"
        elif C == "L":
            x, y = (x + num(), y + num()) if rel else (num(), num())
            cur.append((x, y))
        elif C == "H":
            x = x + num() if rel else num()
            cur.append((x, y))
        elif C == "V":
            y = y + num() if rel else num()
            cur.append((x, y))
        elif C in "QT":
            if C == "Q":
                c1 = (x + num(), y + num()) if rel else (num(), num())
            else:
                c1 = (2 * x - last_q[0], 2 * y - last_q[1]) if last_q else (x, y)
            e = (x + num(), y + num()) if rel else (num(), num())
            last_q = c1
            for k in range(1, 7):
                t = k / 6
                cur.append(((1 - t) ** 2 * x + 2 * (1 - t) * t * c1[0] + t * t * e[0],
                            (1 - t) ** 2 * y + 2 * (1 - t) * t * c1[1] + t * t * e[1]))
            x, y = e
        elif C in "CS":
            if C == "C":
                c1 = (x + num(), y + num()) if rel else (num(), num())
            else:
                c1 = (2 * x - last_c[0], 2 * y - last_c[1]) if last_c else (x, y)
            c2 = (x + num(), y + num()) if rel else (num(), num())
            e = (x + num(), y + num()) if rel else (num(), num())
            last_c = c2
            for k in range(1, 9):
                t = k / 8
                mt = 1 - t
                cur.append((mt ** 3 * x + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t ** 3 * e[0],
                            mt ** 3 * y + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t ** 3 * e[1]))
            x, y = e
        elif C == "A":
            rx_, ry_, phi = num(), num(), num()
            fa, fs = flag(), flag()
            e = (x + num(), y + num()) if rel else (num(), num())
            cur += _arc_points(x, y, rx_, ry_, phi, int(fa), int(fs), e[0], e[1])
            x, y = e
        else:
            i += 1
    if cur:
        subs.append((cur, closed))
    return subs


def _ellipse_pts(cx, cy, rx, ry, n=24):
    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def svg_snippet_shapes(svg: str, z: float, group: int | None, start_order: int) -> list[Shape]:
    root = ET.fromstring(f'<g xmlns="http://www.w3.org/2000/svg">{svg}</g>')
    out: list[Shape] = []
    order = [start_order]

    def style_of(el, inh):
        st = dict(inh)
        for k in ("fill", "stroke", "stroke-width", "stroke-dasharray", "fill-opacity"):
            if el.get(k) is not None:
                st[k] = el.get(k)
        return st

    def col(v, opacity=None):
        if v is None or v == "none":
            return None
        if opacity is not None and float(opacity) < 0.999:
            return figkit.mix(v, "#FFFFFF", 1 - float(opacity))
        return v

    def emit(paths, st, M):
        tp = [([_apply(M, p) for p in pts], closed) for pts, closed in paths if len(pts) >= 2]
        if not tp:
            return
        scale = math.sqrt(abs(M[0] * M[3] - M[1] * M[2])) or 1.0
        fill = col(st.get("fill", "#000000"), st.get("fill-opacity"))
        if not any(c for _, c in tp):
            fill = None if st.get("fill") in (None, "none") else fill
        out.append(Shape("poly", paths=tp, fill=fill, stroke=col(st.get("stroke")),
                         sw=float(st.get("stroke-width", 1.0)) * scale, dash=st.get("stroke-dasharray"),
                         z=z, order=order[0], group=group))
        order[0] += 1

    def walk(el, M, inh):
        tag = el.tag.split("}")[-1]
        st = style_of(el, inh)
        M2 = _compose(M, _parse_transform(el.get("transform")))
        g = lambda k, d=0.0: float(el.get(k, d))
        if tag == "g":
            for ch in el:
                walk(ch, M2, st)
        elif tag == "rect":
            x, y, w, h = g("x"), g("y"), g("width"), g("height")
            emit([([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True)], st, M2)
        elif tag == "circle":
            emit([(_ellipse_pts(g("cx"), g("cy"), g("r"), g("r")), True)], st, M2)
        elif tag == "ellipse":
            emit([(_ellipse_pts(g("cx"), g("cy"), g("rx"), g("ry")), True)], st, M2)
        elif tag == "line":
            st.setdefault("fill", "none")
            emit([([(g("x1"), g("y1")), (g("x2"), g("y2"))], False)], {**st, "fill": "none"}, M2)
        elif tag in ("polyline", "polygon"):
            v = [float(t) for t in _NUM.findall(el.get("points", ""))]
            pts = list(zip(v[0::2], v[1::2]))
            if tag == "polyline":
                st = {**st, "fill": st.get("fill", "none")}
            emit([(pts, tag == "polygon")], st, M2)
        elif tag == "path":
            emit(_path_to_subpaths(el.get("d", "")), st, M2)
    for ch in root:
        walk(ch, (1, 0, 0, 1, 0, 0), {})
    return out


def build_ir(fig: Figure) -> tuple[list[Shape], list[Text], list[Wire]]:
    fig._finalize()
    shapes: list[Shape] = []
    texts: list[Text] = []
    wires: list[Wire] = []
    nid = {id(n): k for k, n in enumerate(fig.nodes)}
    order = 0
    for k, nd in enumerate(fig.nodes):
        drawable = nd.shape != "none" and (nd.fill is not None or nd.stroke is not None)
        if drawable:
            kind = "oval" if nd.shape == "circle" else "rect"
            shapes.append(Shape(kind, nd.x, nd.y, nd.w, nd.h, nd.rx, fill=nd.fill, stroke=nd.stroke, sw=nd.stroke_w,
                                dash=nd.dashed, z=nd.z, order=order, group=k, node_id=k))
            order += 1
        for z, svg in nd.extra_svg:
            if "<image " in svg:
                continue
            got = svg_snippet_shapes(svg, nd.z + z, k, order)
            order += len(got)
            shapes += got
    for im in getattr(fig, "images", ()):
        nd = im["node"]
        k = nid.get(id(nd))
        borderless = nd.fill is None and nd.stroke is None
        shapes.append(Shape("image", nd.x, nd.y, nd.w, nd.h, image_path=im["path"], z=im["z"],
                            order=order, group=k, node_id=(k if borderless else None)))
        order += 1
    for z, svg, _ in fig.raws:
        got = svg_snippet_shapes(svg, z, None, order)
        order += len(got)
        shapes += got
    for t in fig.texts:
        runs = []
        for r in t.runs:
            pos = 2 if r.shift > 0.05 else 1 if r.shift < -0.05 else 0
            txt = r.text.replace(" ", " ").replace(" ", " ")   # Office fonts space these unevenly
            runs.append((txt, r.fam, r.bold, r.italic, t.size * r.scale, pos))
        halo = (t.halo if isinstance(t.halo, str) else "#FFFFFF") if t.halo else None
        grp = nid.get(id(t.owner)) if t.owner is not None and not t.owner.container else None
        texts.append(Text(t.x, t.y, t.size, runs, t.color, t.width, halo, t.z, order, grp))
        order += 1

    def end_info(end, pt):
        port = end if isinstance(end, Port) else None
        node = port.node if port else end if isinstance(end, Node) else None
        if node is None or node.shape != "rect" and node.shape != "circle":
            return None
        k = nid[id(node)]
        if abs(pt[0] - node.cx) < 0.6 and abs(pt[1] - node.y) < 0.6:
            return (k, "n", 0.5)
        if abs(pt[0] - node.cx) < 0.6 and abs(pt[1] - node.bottom) < 0.6:
            return (k, "s", 0.5)
        if abs(pt[1] - node.cy) < 0.6 and abs(pt[0] - node.x) < 0.6:
            return (k, "w", 0.5)
        if abs(pt[1] - node.cy) < 0.6 and abs(pt[0] - node.right) < 0.6:
            return (k, "e", 0.5)
        return None
    for c in fig.conns:
        if len(c.pts) < 2:
            continue
        wires.append(Wire(list(c.pts), c.color, c.width, c.dash, c.arrow, end_info(c.src, c.pts[0]),
                          end_info(c.dst, c.pts[-1]), c.z, order))
        order += 1
    return shapes, texts, wires


def _rgb(c: str):
    return tuple(round(v * 255) for v in figkit._hex(c))


# ------------------------------------------------------------------------------------------
# PowerPoint
# ------------------------------------------------------------------------------------------
ASCENT = {"sans": 0.95, "serif": 0.935, "mono": 0.875}   # PowerPoint first-baseline offset / size (calibrated 2026-11)
SCRIPT_SHRINK = 0.67   # PowerPoint and Visio shrink sub/superscripts themselves; give them the base size


def to_pptx(fig: Figure, path: str | pathlib.Path) -> pathlib.Path:
    from lxml import etree
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.dml import MSO_LINE_DASH_STYLE
    from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
    from pptx.oxml.ns import qn
    from pptx.util import Emu, Pt

    E = 12700
    shapes, texts, wires = build_ir(fig)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(round(fig.W * E)), Emu(round(fig.H * E))
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    def style_line(shp, color, width, dash):
        if color is None:
            shp.line.fill.background()
            return
        shp.line.color.rgb = RGBColor(*_rgb(color))
        shp.line.width = Pt(width)
        dk = _dash_kind(dash)
        if dk != "solid":
            shp.line.dash_style = MSO_LINE_DASH_STYLE.ROUND_DOT if dk == "dot" else MSO_LINE_DASH_STYLE.DASH

    def style_fill(shp, color):
        if color is None:
            shp.fill.background()
        else:
            shp.fill.solid()
            shp.fill.fore_color.rgb = RGBColor(*_rgb(color))

    def arrows(shp, arrow):
        ln = shp.line._get_or_add_ln()
        for tag, want in (("a:headEnd", arrow in ("start", "both")), ("a:tailEnd", arrow in ("end", "both"))):
            if want:
                el = etree.SubElement(ln, qn(tag))
                el.set("type", "triangle")
                el.set("w", "sm")
                el.set("len", "sm")

    # containers (by node group) are built lazily so z-order follows the scene
    items = [("s", s.z, s.order, s) for s in shapes] + [("t", t.z, t.order, t) for t in texts] + \
            [("w", w.z, w.order, w) for w in wires]
    # a node's text must stay with the node: give grouped items the node's z/order slot
    node_slot = {s.node_id: (s.z, s.order) for s in shapes if s.node_id is not None}
    keyed = []
    for kind, z, o, it in items:
        g = getattr(it, "group", None)
        if g is not None and g in node_slot:
            keyed.append(((node_slot[g][0], node_slot[g][1], 0 if kind == "s" and it.node_id is not None else 1, z, o), kind, it))
        else:
            keyed.append(((z, o, 0, z, o), kind, it))
    keyed.sort(key=lambda x: x[0])

    groups: dict[int, object] = {}
    node_shape: dict[int, object] = {}

    def container(g):
        if g is None:
            return slide.shapes
        if g not in groups:
            groups[g] = slide.shapes.add_group_shape()
        return groups[g].shapes

    for _, kind, it in keyed:
        if kind == "s":
            tgt = container(it.group)
            if it.kind == "image" and it.image_path:
                shp = tgt.add_picture(it.image_path, Emu(round(it.x * E)), Emu(round(it.y * E)),
                                      Emu(round(it.w * E)), Emu(round(it.h * E)))
                if it.node_id is not None:
                    node_shape[it.node_id] = shp
                continue
            if it.kind in ("rect", "oval"):
                if it.kind == "oval":
                    st = MSO_SHAPE.OVAL
                else:
                    st = MSO_SHAPE.ROUNDED_RECTANGLE if it.rx > 0.05 else MSO_SHAPE.RECTANGLE
                shp = tgt.add_shape(st, Emu(round(it.x * E)), Emu(round(it.y * E)), Emu(round(it.w * E)), Emu(round(it.h * E)))
                if st == MSO_SHAPE.ROUNDED_RECTANGLE:
                    shp.adjustments[0] = min(0.5, it.rx / max(min(it.w, it.h), 1e-6))
                if it.node_id is not None:
                    node_shape[it.node_id] = shp
            else:
                fb = None
                for pts, closed in it.paths:
                    if fb is None:
                        fb = tgt.build_freeform(pts[0][0], pts[0][1], scale=E)
                    else:
                        fb.move_to(pts[0][0], pts[0][1])
                    fb.add_line_segments(pts[1:], close=closed)
                shp = fb.convert_to_shape()
            style_fill(shp, it.fill)
            style_line(shp, it.stroke, it.sw, it.dash)
            shp.shadow.inherit = False
            if shp.has_text_frame:
                shp.text_frame.text = ""
        elif kind == "t":
            tgt = container(it.group)
            if it.halo:
                x0 = it.x - 1.0
                top = it.y - 0.74 * it.size - 0.4
                hb = tgt.add_shape(MSO_SHAPE.RECTANGLE, Emu(round(x0 * E)), Emu(round(top * E)),
                                   Emu(round((it.width + 2) * E)), Emu(round(0.96 * it.size * E + 0.8 * E)))
                style_fill(hb, it.halo)
                hb.line.fill.background()
                hb.shadow.inherit = False
            fam0 = it.runs[0][1] if it.runs else "sans"
            top = it.y - ASCENT.get(fam0, 0.9) * it.size
            tb = tgt.add_textbox(Emu(round(it.x * E)), Emu(round(top * E)), Emu(round((it.width + 3) * E)),
                                 Emu(round(it.size * 1.3 * E)))
            tf = tb.text_frame
            tf.word_wrap = False
            tf.auto_size = MSO_AUTO_SIZE.NONE
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.vertical_anchor = MSO_ANCHOR.TOP
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            p.line_spacing = 1.0
            for text, fam, bold, italic, size, pos in it.runs:
                r = p.add_run()
                r.text = text
                f = r.font
                f.name = FONT_NAME[fam]
                f.bold, f.italic = bold, italic
                f.color.rgb = RGBColor(*_rgb(it.color))
                rpr = r._r.get_or_add_rPr()
                if pos:
                    rpr.set("baseline", "30000" if pos == 1 else "-22000")
                f.size = Pt(size / 0.72 if pos else size)   # undo figkit's script scale; Office applies its own
                for tag in ("a:latin", "a:ea", "a:cs"):
                    el = rpr.find(qn(tag))
                    if el is None:
                        el = etree.SubElement(rpr, qn(tag))
                    el.set("typeface", FONT_NAME[fam])
        else:
            (x1, y1), (x2, y2) = it.pts[0], it.pts[-1]
            # python-pptx places connection points with rectangle geometry, so glue only rectangles
            glued = (len(it.pts) == 2 and it.src and it.dst and it.src[0] in node_shape and it.dst[0] in node_shape
                     and all(node_shape[e[0]].auto_shape_type != MSO_SHAPE.OVAL for e in (it.src, it.dst)))
            if glued:
                cx = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Emu(round(x1 * E)), Emu(round(y1 * E)),
                                                Emu(round(x2 * E)), Emu(round(y2 * E)))
                idx = {"n": 0, "w": 1, "s": 2, "e": 3}
                for end, (nk, side, _) in (("begin", it.src), ("end", it.dst)):
                    getattr(cx, f"{end}_connect")(node_shape[nk], idx[side])
                shp = cx
            else:
                fb = slide.shapes.build_freeform(x1, y1, scale=E)
                fb.add_line_segments(it.pts[1:], close=False)
                shp = fb.convert_to_shape()
                shp.fill.background()
            style_line(shp, it.color, it.width, it.dash)
            shp.shadow.inherit = False
            if it.arrow != "none":
                arrows(shp, it.arrow)
    out = pathlib.Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out)
    return out


# ------------------------------------------------------------------------------------------
# Visio (COM)
# ------------------------------------------------------------------------------------------
V_ASCENT = {"sans": 0.90, "serif": 0.89, "mono": 0.90}   # Visio, with absolute 1.2x line spacing (calibrated 2026-11)


def to_vsdx(fig: Figure, path: str | pathlib.Path, *, pdf: str | pathlib.Path | None = None) -> pathlib.Path:
    import win32com.client

    shapes, texts, wires = build_ir(fig)
    H = fig.H
    I = lambda v: v / 72.0                       # pt -> inch
    Y = lambda y: (H - y) / 72.0                 # flip

    app = win32com.client.DispatchEx("Visio.InvisibleApp")
    app.AlertResponse = 1
    out = pathlib.Path(path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        doc = app.Documents.Add("")
        page = doc.Pages(1)
        ps = page.PageSheet
        ps.CellsU("PageWidth").FormulaU = f"{fig.W:.3f} pt"
        ps.CellsU("PageHeight").FormulaU = f"{H:.3f} pt"
        font_id = {}
        for fam, name in FONT_NAME.items():
            try:
                font_id[fam] = doc.Fonts.Item(name).ID
            except Exception:
                font_id[fam] = None

        def rgb(c):
            r, g, b = _rgb(c)
            return f"RGB({r},{g},{b})"

        def style(shp, fill, stroke, sw, dash, rounding=0.0):
            shp.CellsU("ShdwPattern").FormulaU = "0"
            if fill is None:
                shp.CellsU("FillPattern").FormulaU = "0"
            else:
                shp.CellsU("FillPattern").FormulaU = "1"
                shp.CellsU("FillForegnd").FormulaU = rgb(fill)
            if stroke is None:
                shp.CellsU("LinePattern").FormulaU = "0"
            else:
                shp.CellsU("LineColor").FormulaU = rgb(stroke)
                shp.CellsU("LineWeight").FormulaU = f"{sw:.2f} pt"
                shp.CellsU("LinePattern").FormulaU = {"solid": "1", "dash": "2", "dot": "3"}[_dash_kind(dash)]
            if rounding:
                shp.CellsU("Rounding").FormulaU = f"{rounding:.2f} pt"

        members: dict[int, list] = {}
        node_shape: dict[int, object] = {}
        node_slot = {s.node_id: (s.z, s.order) for s in shapes if s.node_id is not None}
        items = []
        for s in shapes:
            key = (node_slot[s.group][0], node_slot[s.group][1], 0 if s.node_id is not None else 1, s.z, s.order) \
                if s.group in node_slot else (s.z, s.order, 0, s.z, s.order)
            items.append((key, "s", s))
        for t in texts:
            key = (node_slot[t.group][0], node_slot[t.group][1], 1, t.z, t.order) if t.group in node_slot \
                else (t.z, t.order, 0, t.z, t.order)
            items.append((key, "t", t))
        for w in wires:
            items.append(((w.z, w.order, 0, w.z, w.order), "w", w))
        items.sort(key=lambda x: x[0])

        def flush_group(g):
            ms = members.pop(g, [])
            if len(ms) < 2:
                return
            sel = page.CreateSelection(0)          # visSelTypeEmpty (1 would select the whole page)
            for m in ms:
                sel.Select(m, 2)                   # visSelect
            if sel.Count == len(ms):
                sel.Group()                        # a new group goes to the front, so group before drawing on

        current = None
        for _, kind, it in items:
            g = getattr(it, "group", None) if kind != "w" else None
            if g != current:
                if current is not None:
                    flush_group(current)
                current = g
            if kind == "s":
                if it.kind == "image" and it.image_path:
                    shp = page.Import(it.image_path)
                    shp.CellsU("Width").FormulaU = f"{it.w:.3f} pt"
                    shp.CellsU("Height").FormulaU = f"{it.h:.3f} pt"
                    shp.CellsU("PinX").FormulaU = f"{it.x + it.w / 2:.3f} pt"
                    shp.CellsU("PinY").FormulaU = f"{H - (it.y + it.h / 2):.3f} pt"
                    if it.node_id is not None:
                        node_shape[it.node_id] = shp
                    if it.group is not None:
                        members.setdefault(it.group, []).append(shp)
                    continue
                if it.kind == "rect":
                    shp = page.DrawRectangle(I(it.x), Y(it.y + it.h), I(it.x + it.w), Y(it.y))
                    style(shp, it.fill, it.stroke, it.sw, it.dash, it.rx)
                elif it.kind == "oval":
                    shp = page.DrawOval(I(it.x), Y(it.y + it.h), I(it.x + it.w), Y(it.y))
                    style(shp, it.fill, it.stroke, it.sw, it.dash)
                else:
                    parts = []
                    for pts, closed in it.paths:
                        pp = list(pts) + ([pts[0]] if closed and pts[0] != pts[-1] else [])
                        if len(pp) == 2:
                            sp = page.DrawLine(I(pp[0][0]), Y(pp[0][1]), I(pp[1][0]), Y(pp[1][1]))
                            style(sp, None, it.stroke, it.sw, it.dash)
                            parts.append(sp)
                            continue
                        flat = []
                        for x, y in pp:
                            flat += [I(x), Y(y)]
                        sp = page.DrawPolyline(flat, 0)
                        if closed and it.fill is not None:
                            sp.CellsU("Geometry1.NoFill").FormulaU = "FALSE"
                        style(sp, it.fill if closed else None, it.stroke, it.sw, it.dash)
                        parts.append(sp)
                    shp = parts[0]
                    if len(parts) > 1 and it.group is not None:
                        members.setdefault(it.group, []).extend(parts[1:])
                if it.node_id is not None:
                    node_shape[it.node_id] = shp
                if it.group is not None:
                    members.setdefault(it.group, []).append(shp)
            elif kind == "t":
                fam0 = it.runs[0][1] if it.runs else "sans"
                top = it.y - V_ASCENT.get(fam0, 0.9) * it.size
                if it.halo:
                    hb = page.DrawRectangle(I(it.x - 1), Y(it.y + 0.22 * it.size + 0.4), I(it.x + it.width + 1),
                                            Y(it.y - 0.74 * it.size - 0.4))
                    style(hb, it.halo, None, 0, None)
                    if it.group is not None:
                        members.setdefault(it.group, []).append(hb)
                tb = page.DrawRectangle(I(it.x), Y(top + it.size * 1.3), I(it.x + it.width * 1.4 + 6), Y(top))
                style(tb, None, None, 0, None)
                for cell in ("LeftMargin", "RightMargin", "TopMargin", "BottomMargin"):
                    tb.CellsU(cell).FormulaU = "0 pt"
                tb.CellsU("VerticalAlign").FormulaU = "0"
                tb.CellsU("Para.HorzAlign").FormulaU = "0"
                tb.CellsU("Para.SpLine").FormulaU = f"{it.size * 1.2:.2f} pt"   # absolute: scripts/fallbacks can't push the baseline
                full = "".join(r[0] for r in it.runs)
                tb.Text = full
                pos = 0
                chars = tb.Characters
                for text, fam, bold, italic, size, vpos in it.runs:
                    chars.Begin, chars.End = pos, pos + len(text)
                    chars.CharProps(2, (1 if bold else 0) | (2 if italic else 0))   # visCharacterStyle
                    row = chars.CharPropsRow(0)
                    cell = lambda col: tb.CellsSRC(3, row, col)                     # visSectionCharacter
                    if font_id.get(fam) is not None:
                        for col in (0, 51, 52):   # Font, AsianFont, ComplexScriptFont: on CJK systems
                            cell(col).FormulaU = str(font_id[fam])   # ambiguous-width glyphs use the Asian font
                    cell(1).FormulaU = rgb(it.color)                                 # Color
                    cell(7).FormulaU = f"{size / 0.72 if vpos else size:.2f} pt"     # base size; Visio shrinks scripts
                    cell(4).FormulaU = str(vpos)                                     # Pos 0/1/2
                    pos += len(text)
                if it.group is not None:
                    members.setdefault(it.group, []).append(tb)
            else:
                glued = len(it.pts) == 2 and it.src and it.dst and it.src[0] in node_shape and it.dst[0] in node_shape
                if glued:
                    cn = page.Drop(app.ConnectorToolDataObject, 0, 0)
                    cn.CellsU("BeginX").GlueTo(node_shape[it.src[0]].CellsU("PinX"))
                    cn.CellsU("EndX").GlueTo(node_shape[it.dst[0]].CellsU("PinX"))
                    cn.CellsU("ShapeRouteStyle").FormulaU = "2"      # visLORouteStraight
                    cn.CellsU("ConLineRouteExt").FormulaU = "1"
                    shp = cn
                else:
                    flat = []
                    for x, y in it.pts:
                        flat += [I(x), Y(y)]
                    shp = page.DrawPolyline(flat, 8)                 # visPolyline1D
                style(shp, None, it.color, it.width, it.dash)
                if it.arrow in ("end", "both"):
                    shp.CellsU("EndArrow").FormulaU = "4"
                    shp.CellsU("EndArrowSize").FormulaU = "1"
                if it.arrow in ("start", "both"):
                    shp.CellsU("BeginArrow").FormulaU = "4"
                    shp.CellsU("BeginArrowSize").FormulaU = "1"
        for g in list(members):
            flush_group(g)
        doc.SaveAs(str(out))
        if pdf:
            doc.ExportAsFixedFormat(1, str(pathlib.Path(pdf).resolve()), 1, 0)   # visFixedFormatPDF, print quality, all pages
        doc.Close()
    finally:
        app.Quit()
    return out


# ------------------------------------------------------------------------------------------
# Rendering through PowerPoint, and fidelity check
# ------------------------------------------------------------------------------------------

def pptx_to_pdf(pptx: str | pathlib.Path, pdf: str | pathlib.Path) -> None:
    """Render with PowerPoint itself. Quits PowerPoint afterwards only if it was not already running."""
    import win32com.client
    running = "POWERPNT.EXE" in subprocess.run(["tasklist"], capture_output=True, text=True).stdout.upper()
    app = win32com.client.Dispatch("PowerPoint.Application")
    try:
        pres = app.Presentations.Open(str(pathlib.Path(pptx).resolve()), True, False, False)  # ReadOnly, Untitled, WithWindow
        pres.SaveAs(str(pathlib.Path(pdf).resolve()), 32)   # ppSaveAsPDF
        pres.Close()
    finally:
        if not running and app.Presentations.Count == 0:
            app.Quit()


def verify(ref_pdf: str | pathlib.Path, office_pdf: str | pathlib.Path, *, quiet: bool = False) -> dict:
    """Match text lines between the figkit PDF and the Office-rendered PDF; report position drift in pt."""
    import fitz

    def lines(p):
        d = fitz.open(p)
        pg = d[0]
        out = []
        for b in pg.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                t = "".join(s["text"] for s in l["spans"]).strip()
                if t:
                    out.append((re.sub(r"\s+", "", t), l["bbox"]))
        size = (pg.rect.width, pg.rect.height)
        d.close()
        return out, size
    a, sa = lines(ref_pdf)
    b, sb = lines(office_pdf)
    used, drifts, missing = set(), [], []
    for t, bb in a:
        cands = [(k, bb2) for k, (t2, bb2) in enumerate(b) if t2 == t and k not in used]
        if not cands:
            missing.append(t)
            continue
        k, bb2 = min(cands, key=lambda c: abs(c[1][0] - bb[0]) + abs(c[1][1] - bb[1]))
        used.add(k)
        drifts.append((t, bb2[0] - bb[0], bb2[3] - bb[3]))
    res = {"page_ref": [round(v, 1) for v in sa], "page_office": [round(v, 1) for v in sb],
           "matched": len(drifts), "unmatched": missing[:12],
           "max_dx": round(max((abs(d[1]) for d in drifts), default=0), 2),
           "max_dy": round(max((abs(d[2]) for d in drifts), default=0), 2),
           "mean_dy": round(sum(d[2] for d in drifts) / max(len(drifts), 1), 2)}
    if not quiet:
        print(res)
        worst = sorted(drifts, key=lambda d: -(abs(d[1]) + abs(d[2])))[:5]
        for t, dx, dy in worst:
            print(f"  {t[:30]!r}: dx={dx:+.2f} dy={dy:+.2f}")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify")
    v.add_argument("ref_pdf")
    v.add_argument("office_pdf")
    r = sub.add_parser("render-pptx", help="render a .pptx to PDF with PowerPoint")
    r.add_argument("pptx")
    r.add_argument("pdf")
    a = ap.parse_args()
    if a.cmd == "verify":
        verify(a.ref_pdf, a.office_pdf)
    else:
        pptx_to_pdf(a.pptx, a.pdf)
