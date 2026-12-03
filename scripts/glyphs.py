"""glyphs.py: basic scientific visual units on top of figkit (vocabulary/catalog.json lists them).

Every unit has the same interface  unit(fig, x, y, w, h, **params) -> Node  and draws inside the box (pt, origin top-left).
Geometry is computed from parameters, formulas or seeded synthetic data, never hand-placed; synthetic content is a
schematic and must be labelled so in a paper. Units are vector-only (raw SVG paths, no filters, no markers), so they
export to PDF, SVG and editable PowerPoint (`fig.export(..., office=("pptx",))`).

Families: linear algebra / math, statistics, neural networks, signal processing, physics & engineering, chemistry &
biology, structures (graphs, trees, state machines), relations & annotations. `UNITS` maps catalog ids to functions.
"""
from __future__ import annotations

import cmath
import math
import random

from functools import partial

from figkit import Figure, Node, mix

# ------------------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------------------


def _node(fig: Figure, x, y, w, h, name, shape="none") -> Node:
    nd = Node(x, y, w, h, None, None, 0.0, 0.0, None, shape=shape, name=name, allow_overlap=True)
    fig.nodes.append(nd)
    return nd


def _raw(fig: Figure, svg: str, x, y, w, h, z=0.3):
    fig.raw(svg, z=z, bbox=(x, y, x + w, y + h))


def _c(fig: Figure, key: str) -> str:
    """palette key ('a', 'b', 'c', 'ink', 'muted', 'line', 'hair', 'frozen' = de-emphasised grey) or '#hex'"""
    return fig.color("frozen_edge" if key == "frozen" else key)


def _fill(fig: Figure, key: str, t=0.82) -> str:
    return mix(_c(fig, key), "#FFFFFF", t)


def _path(pts, close=False) -> str:
    return "M " + " L ".join(f"{a:.2f} {b:.2f}" for a, b in pts) + (" Z" if close else "")


def _line(x1, y1, x2, y2, col, w=0.6, dash=None) -> str:
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{col}" stroke-width="{w:.2f}"{da}/>'


def _arrowhead(x1, y1, x2, y2, col, L=3.0) -> str:
    a = math.atan2(y2 - y1, x2 - x1)
    bx, by = x2 - L * math.cos(a), y2 - L * math.sin(a)
    p = [(x2, y2), (bx - L * 0.42 * math.sin(a), by + L * 0.42 * math.cos(a)), (bx + L * 0.42 * math.sin(a), by - L * 0.42 * math.cos(a))]
    return f'<path d="{_path(p, True)}" fill="{col}"/>'


def _arrow(x1, y1, x2, y2, col, w=0.6, L=3.0, dash=None) -> str:
    a = math.atan2(y2 - y1, x2 - x1)
    return _line(x1, y1, x2 - L * 0.8 * math.cos(a), y2 - L * 0.8 * math.sin(a), col, w, dash) + _arrowhead(x1, y1, x2, y2, col, L)


def _circle(cx, cy, r, fill, stroke, w=0.5) -> str:
    return f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="{w:.2f}"/>'


def _rect(x, y, w, h, fill, stroke="none", sw=0.5, rx=0.0) -> str:
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rx:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:.2f}"/>'


def _axes(x, y, w, h, col, arrow=True, lw=0.5) -> str:
    s = _line(x, y + h, x + w, y + h, col, lw) + _line(x, y + h, x, y, col, lw)
    if arrow:
        s += _arrowhead(x, y + h, x + w + 1.5, y + h, col, 2.2) + _arrowhead(x, y + h, x, y - 1.5, col, 2.2)
    return s


def _poly_from_fn(f, x, y, w, h, lo, hi, ylo, yhi, n=80):
    pts = []
    for i in range(n + 1):
        t = lo + (hi - lo) * i / n
        v = f(t)
        pts.append((x + w * i / n, y + h - h * (v - ylo) / ((yhi - ylo) or 1)))
    return pts


def _rng(seed):
    return random.Random(seed)


# ==========================================================================================
# 1. linear algebra / mathematical objects
# ==========================================================================================
def scalar(fig, x, y, w, h, *, color="a", label=""):
    r = min(w, h) * 0.18
    _raw(fig, _circle(x + w / 2, y + h / 2, r, _c(fig, color), "none"), x, y, w, h)
    return _node(fig, x, y, w, h, "scalar")


def vector_col(fig, x, y, w, h, *, n=6, values=None, color="a"):
    """column vector; values in [0,1] shade cells (seeded if None)"""
    vals = values or [_rng(3).random() for _ in range(n)]
    cs = min(w * 0.35, h / n)
    x0 = x + (w - cs) / 2
    y0 = y + (h - cs * n) / 2
    s = "".join(_rect(x0, y0 + i * cs, cs, cs, mix("#FFFFFF", _c(fig, color), 0.12 + 0.8 * v), _c(fig, color), 0.4)
                for i, v in enumerate(vals))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "vector")


def matrix_heat(fig, x, y, w, h, *, rows=6, cols=6, data=None, color="a", values=False):
    """matrix as a heat grid; data rows x cols in [0,1] (seeded if None); one sequential scale"""
    rng = _rng(5)
    data = data or [[rng.random() for _ in range(cols)] for _ in range(rows)]
    cs = min(w / cols, h / rows)
    x0, y0 = x + (w - cs * cols) / 2, y + (h - cs * rows) / 2
    s = ""
    for i, row in enumerate(data):
        for j, v in enumerate(row):
            s += _rect(x0 + j * cs, y0 + i * cs, cs, cs, mix("#FFFFFF", _c(fig, color), 0.08 + 0.85 * v), _c(fig, "hair") if False else "#FFFFFF", 0.3)
    s += _rect(x0, y0, cs * cols, cs * rows, "none", _c(fig, "line"), 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "matrix")


def sparse_matrix(fig, x, y, w, h, *, n=10, density=0.18, color="a"):
    rng = _rng(11)
    cs = min(w, h) / n
    x0, y0 = x + (w - cs * n) / 2, y + (h - cs * n) / 2
    s = _rect(x0, y0, cs * n, cs * n, "#FFFFFF", _c(fig, "line"), 0.5)
    for i in range(n):
        for j in range(n):
            if i == j or rng.random() < density:
                s += _rect(x0 + j * cs + cs * 0.15, y0 + i * cs + cs * 0.15, cs * 0.7, cs * 0.7, _c(fig, color))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "sparse_matrix")


def block_matrix(fig, x, y, w, h, *, blocks=(3, 2, 4), color="a"):
    """block-diagonal structure; block sizes in units"""
    n = sum(blocks)
    cs = min(w, h) / n
    x0, y0 = x + (w - cs * n) / 2, y + (h - cs * n) / 2
    s = _rect(x0, y0, cs * n, cs * n, "#FFFFFF", _c(fig, "line"), 0.5)
    o = 0
    for k, b in enumerate(blocks):
        s += _rect(x0 + o * cs, y0 + o * cs, b * cs, b * cs, _fill(fig, color, 0.55 - 0.12 * k), _c(fig, color), 0.5)
        o += b
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "block_matrix")


def tensor3d(fig, x, y, w, h, *, depth=4, color="a"):
    """3-D tensor as stacked oblique slices (C x H x W)"""
    d = min(w, h) * 0.12
    sw, sh = w - depth * d - 2, h - depth * d * 0.7 - 2
    s = ""
    for k in reversed(range(depth)):
        ox, oy = x + 1 + k * d, y + 1 + (depth - 1 - k) * d * 0.7
        s += _rect(ox, oy, sw, sh, _fill(fig, color, 0.55 + 0.08 * k), _c(fig, color), 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "tensor3d")


def factor_bars(fig, x, y, w, h, *, d=32, r=4, color="a"):
    """W (d x d) = ... + B (d x r) A (r x d) at true area ratio"""
    lab = fig.floor + 2
    u = min((h - lab) / d, (w - 10) / (2 * d + r + 6))
    s = _rect(x, y, d * u, d * u, _fill(fig, "line", 0.85), _c(fig, "line"), 0.5)
    bx = x + d * u + 6
    s += _rect(bx, y, r * u, d * u, _fill(fig, color), _c(fig, color), 0.5)
    s += _rect(bx + r * u + 3, y, d * u, r * u, _fill(fig, color), _c(fig, color), 0.5)
    _raw(fig, s, x, y, w, h)
    for tx, t in ((x + d * u / 2, "W"), (bx + r * u / 2, "B"), (bx + r * u + 3 + d * u / 2, "A")):
        fig.text(tx, y + d * u + 1, t, size=fig.floor, italic=True, anchor="middle", valign="top")
    return _node(fig, x, y, w, h, "low_rank_true_ratio")


def kernel_slide(fig, x, y, w, h, *, n=7, k=3, at=(2, 3), color="a"):
    """convolution kernel k x k sliding over an n x n input; output cell highlighted"""
    cs = min(w * 0.55 / n, h / n)
    s = ""
    for i in range(n):
        for j in range(n):
            s += _rect(x + j * cs, y + i * cs, cs, cs, "#FFFFFF", _c(fig, "hair"), 0.35)
    r0, c0 = at
    s += _rect(x + c0 * cs, y + r0 * cs, k * cs, k * cs, _fill(fig, color, 0.6), _c(fig, color), 0.8)
    m = n - k + 1
    ox = x + n * cs + 8
    for i in range(m):
        for j in range(m):
            s += _rect(ox + j * cs, y + i * cs + (n - m) * cs / 2, cs, cs, _c(fig, color) if (i, j) == at else "#FFFFFF",
                       _c(fig, "hair"), 0.35)
    s += _arrow(x + (c0 + k) * cs, y + (r0 + k / 2) * cs, ox + at[1] * cs, y + (at[0] + 0.5) * cs + (n - m) * cs / 2,
                _c(fig, color), 0.5, 2.4)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "kernel")


def number_line_interval(fig, x, y, w, h, *, a=0.3, b=0.7, color="a"):
    cy = y + h / 2
    s = _arrow(x, cy, x + w, cy, _c(fig, "line"), 0.5, 2.4)
    s += _line(x + w * a, cy, x + w * b, cy, _c(fig, color), 2.0)
    s += _circle(x + w * a, cy, 1.6, _c(fig, color), _c(fig, color)) + _circle(x + w * b, cy, 1.6, "#FFFFFF", _c(fig, color), 0.8)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "interval")


def function_curve(fig, x, y, w, h, *, f=None, lo=-3.0, hi=3.0, color="a"):
    f = f or (lambda t: math.tanh(t))
    vals = [f(lo + (hi - lo) * i / 60) for i in range(61)]
    s = _axes(x, y, w, h, _c(fig, "line"))
    s += f'<path d="{_path(_poly_from_fn(f, x, y + 2, w, h - 4, lo, hi, min(vals), max(vals)))}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.9"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "function_curve")


def vector_field(fig, x, y, w, h, *, f=None, n=6, color="line"):
    """arrows sampled from a 2-D field f(u, v) -> (du, dv) on [-1,1]^2 (default: rotation)"""
    f = f or (lambda u, v: (-v, u))
    s = ""
    for i in range(n):
        for j in range(n):
            u, v = -1 + 2 * (j + 0.5) / n, 1 - 2 * (i + 0.5) / n
            du, dv = f(u, v)
            m = math.hypot(du, dv) or 1
            L = min(w, h) / n * 0.42
            cx, cy = x + w * (j + 0.5) / n, y + h * (i + 0.5) / n
            s += _arrow(cx - du / m * L, cy + dv / m * L, cx + du / m * L, cy - dv / m * L, _c(fig, color), 0.5, 2.0)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "vector_field")


def surface3d(fig, x, y, w, h, *, f=None, n=10, color="a"):
    """wireframe of z = f(u, v) in oblique projection"""
    f = f or (lambda u, v: math.exp(-(u * u + v * v) * 2.2))

    def P(u, v):
        z = f(u, v)
        return (x + w * (0.5 + 0.38 * u + 0.22 * v), y + h * (0.72 - 0.16 * v + 0.12 * u - 0.5 * z))
    s = ""
    for i in range(n + 1):
        u = -1 + 2 * i / n
        s += f'<path d="{_path([P(u, -1 + 2 * k / 30) for k in range(31)])}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.4"/>'
        s += f'<path d="{_path([P(-1 + 2 * k / 30, u) for k in range(31)])}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.4"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "surface3d")


def hyperplane(fig, x, y, w, h, *, angle=30, color="a", other="b", n=14):
    """2-D linear decision boundary w·p = 0 with seeded points on both sides; shading = the positive half-space"""
    rng = _rng(21)
    a = math.radians(angle)
    nx, ny = math.cos(a), math.sin(a)
    cx, cy = x + w / 2, y + h / 2
    sd = lambda q: (q[0] - cx) * nx - (q[1] - cy) * ny  # signed distance to the boundary
    box = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    half = []  # Sutherland-Hodgman against the single plane sd >= 0
    for i, q in enumerate(box):
        r = box[(i + 1) % 4]
        if sd(q) >= 0:
            half.append(q)
        if (sd(q) >= 0) != (sd(r) >= 0):
            t = sd(q) / (sd(q) - sd(r))
            half.append((q[0] + t * (r[0] - q[0]), q[1] + t * (r[1] - q[1])))
    s = f'<path d="{_path(half, True)}" fill="{_fill(fig, color, 0.9)}" stroke="none"/>'
    s += _rect(x, y, w, h, "none", _c(fig, "hair"), 0.4)
    for _ in range(n):
        px, py = rng.uniform(x + 3, x + w - 3), rng.uniform(y + 3, y + h - 3)
        side = (px - cx) * nx - (py - cy) * ny
        if abs(side) < 3:
            continue
        s += _circle(px, py, 1.3, _c(fig, color) if side > 0 else _c(fig, other), "none")
    tm = min(w / 2 / abs(ny) if ny else 1e9, h / 2 / abs(nx) if nx else 1e9)
    s += _line(cx - ny * tm, cy - nx * tm, cx + ny * tm, cy + nx * tm, _c(fig, "ink"), 0.7)
    s += _arrow(cx, cy, cx + nx * min(w, h) * 0.25, cy - ny * min(w, h) * 0.25, _c(fig, "ink"), 0.6, 2.4)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "hyperplane")


def norm_balls(fig, x, y, w, h, *, color="a"):
    """unit balls of L1, L2, Linf around one origin"""
    cx, cy, r = x + w / 2, y + h / 2, min(w, h) * 0.38
    s = _line(x + 2, cy, x + w - 2, cy, _c(fig, "hair"), 0.4) + _line(cx, y + 2, cx, y + h - 2, _c(fig, "hair"), 0.4)
    s += _rect(cx - r, cy - r, 2 * r, 2 * r, "none", _c(fig, "muted"), 0.5)
    s += _circle(cx, cy, r, "none", _c(fig, color), 0.7)
    s += f'<path d="{_path([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], True)}" fill="none" stroke="{_c(fig, "b")}" stroke-width="0.7"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "norm_balls")


def simplex(fig, x, y, w, h, *, p=(0.6, 0.25, 0.15), color="a"):
    """probability simplex with one point (barycentric coordinates)"""
    A, B, C = (x + w / 2, y + 2), (x + 2, y + h - 2), (x + w - 2, y + h - 2)
    s = f'<path d="{_path([A, B, C], True)}" fill="{_fill(fig, "line", 0.9)}" stroke="{_c(fig, "line")}" stroke-width="0.6"/>'
    px = p[0] * A[0] + p[1] * B[0] + p[2] * C[0]
    py = p[0] * A[1] + p[1] * B[1] + p[2] * C[1]
    s += _circle(px, py, 1.8, _c(fig, color), "#FFFFFF", 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "simplex")


def projection(fig, x, y, w, h, *, angle=20, vec=(0.75, 0.55), color="a"):
    """orthogonal projection of a vector onto a line (subspace), with the residual"""
    ox, oy = x + 4, y + h - 4
    a = math.radians(angle)
    ux, uy = math.cos(a), math.sin(a)
    L = min(w, h) * 1.1
    vx, vy = vec[0] * w * 0.9, vec[1] * h * 0.9
    t = vx * ux + vy * uy
    px, py = t * ux, t * uy
    s = _line(ox, oy, ox + ux * L, oy - uy * L, _c(fig, "muted"), 0.6)
    s += _arrow(ox, oy, ox + vx, oy - vy, _c(fig, "ink"), 0.7, 2.6)
    s += _arrow(ox, oy, ox + px, oy - py, _c(fig, color), 1.0, 2.8)
    s += _line(ox + vx, oy - vy, ox + px, oy - py, _c(fig, "muted"), 0.5, "1.2 1.2")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "projection")


def angle_between(fig, x, y, w, h, *, deg=40, color="a"):
    ox, oy, L = x + 4, y + h - 4, min(w, h) * 0.9
    a = math.radians(deg)
    s = _arrow(ox, oy, ox + L, oy, _c(fig, "ink"), 0.7, 2.6) + _arrow(ox, oy, ox + L * math.cos(a), oy - L * math.sin(a), _c(fig, "ink"), 0.7, 2.6)
    r = L * 0.35
    s += f'<path d="M {ox + r:.2f} {oy:.2f} A {r:.2f} {r:.2f} 0 0 0 {ox + r * math.cos(a):.2f} {oy - r * math.sin(a):.2f}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.8"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "angle")


def set_regions(fig, x, y, w, h, *, color="a", other="b"):
    """two overlapping sets (Venn); overlap = intersection"""
    r = min(w * 0.3, h * 0.42)
    cy = y + h / 2
    s = f'<circle cx="{x + w / 2 - r * 0.55:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{_c(fig, color)}" fill-opacity="0.18" stroke="{_c(fig, color)}" stroke-width="0.7"/>'
    s += f'<circle cx="{x + w / 2 + r * 0.55:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{_c(fig, other)}" fill-opacity="0.18" stroke="{_c(fig, other)}" stroke-width="0.7"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "sets")


def manifold(fig, x, y, w, h, *, color="a"):
    """a curved 1-D manifold (data curve) embedded in 2-D with points on it"""
    f = lambda t: (x + w * (0.1 + 0.8 * t), y + h * (0.55 - 0.35 * math.sin(2.6 * t + 0.4)))
    pts = [f(i / 60) for i in range(61)]
    s = f'<path d="{_path(pts)}" fill="none" stroke="{_c(fig, "muted")}" stroke-width="0.6"/>'
    for i in range(0, 61, 7):
        s += _circle(*pts[i], 1.4, _c(fig, color), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "manifold")


# ==========================================================================================
# 2. statistics / data marks
# ==========================================================================================
def histogram(fig, x, y, w, h, *, samples=None, bins=12, color="a"):
    rng = _rng(4)
    samples = samples or [rng.gauss(0, 1) for _ in range(400)]
    lo, hi = min(samples), max(samples)
    counts = [0] * bins
    for v in samples:
        counts[min(int((v - lo) / (hi - lo) * bins), bins - 1)] += 1
    top = max(counts)
    bw = w / bins
    s = "".join(_rect(x + i * bw, y + h - h * c / top, bw, h * c / top, _fill(fig, color, 0.5), _c(fig, color), 0.4)
                for i, c in enumerate(counts))
    s += _line(x, y + h, x + w, y + h, _c(fig, "line"), 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "histogram")


def cdf_curve(fig, x, y, w, h, *, color="a"):
    erf = math.erf
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False)
    s += f'<path d="{_path(_poly_from_fn(lambda t: 0.5 * (1 + erf(t / math.sqrt(2))), x, y, w, h, -3, 3, 0, 1))}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.9"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "cdf")


def box_plot(fig, x, y, w, h, *, groups=3, color="a"):
    rng = _rng(8)
    s = _line(x, y + h, x + w, y + h, _c(fig, "line"), 0.5)
    for g in range(groups):
        d = sorted(rng.gauss(0.5 + 0.12 * g, 0.12) for _ in range(60))
        q = [d[int(p * (len(d) - 1))] for p in (0.05, 0.25, 0.5, 0.75, 0.95)]
        Y = lambda v: y + h - h * min(max(v, 0), 1)
        cx = x + w * (g + 0.5) / groups
        bw = w / groups * 0.42
        s += _line(cx, Y(q[0]), cx, Y(q[4]), _c(fig, "line"), 0.5)
        s += _rect(cx - bw / 2, Y(q[3]), bw, Y(q[1]) - Y(q[3]), _fill(fig, color), _c(fig, color), 0.6)
        s += _line(cx - bw / 2, Y(q[2]), cx + bw / 2, Y(q[2]), _c(fig, color), 1.0)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "box_plot")


def violin(fig, x, y, w, h, *, groups=2, color="a"):
    s = _line(x, y + h, x + w, y + h, _c(fig, "line"), 0.5)
    for g in range(groups):
        cx = x + w * (g + 0.5) / groups
        mu, sd = 0.45 + 0.15 * g, 0.12 + 0.05 * g
        half = w / groups * 0.35
        right, left = [], []
        for i in range(41):
            v = i / 40
            dens = math.exp(-0.5 * ((v - mu) / sd) ** 2)
            yy = y + h - h * v
            right.append((cx + half * dens, yy))
            left.append((cx - half * dens, yy))
        s += f'<path d="{_path(right + left[::-1], True)}" fill="{_fill(fig, color)}" stroke="{_c(fig, color)}" stroke-width="0.5"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "violin")


def error_bars(fig, x, y, w, h, *, means=(0.4, 0.62, 0.55, 0.8), errs=(0.08, 0.06, 0.1, 0.05), color="a"):
    n = len(means)
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False)
    Y = lambda v: y + h - h * v
    for i, (m, e) in enumerate(zip(means, errs)):
        cx = x + w * (i + 0.5) / n
        s += _line(cx, Y(m - e), cx, Y(m + e), _c(fig, color), 0.6)
        s += _line(cx - 2, Y(m - e), cx + 2, Y(m - e), _c(fig, color), 0.6) + _line(cx - 2, Y(m + e), cx + 2, Y(m + e), _c(fig, color), 0.6)
        s += _circle(cx, Y(m), 1.5, _c(fig, color), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "error_bars")


def confidence_band(fig, x, y, w, h, *, color="a"):
    f = lambda t: 0.35 + 0.4 * (1 - math.exp(-t * 3))
    up = _poly_from_fn(lambda t: f(t) + 0.08 * (1 - t * 0.5), x, y, w, h, 0, 1, 0, 1)
    dn = _poly_from_fn(lambda t: f(t) - 0.08 * (1 - t * 0.5), x, y, w, h, 0, 1, 0, 1)
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False)
    s += f'<path d="{_path(up + dn[::-1], True)}" fill="{_fill(fig, color, 0.75)}" stroke="none"/>'
    s += f'<path d="{_path(_poly_from_fn(f, x, y, w, h, 0, 1, 0, 1))}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.9"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "confidence_band")


def scatter_clusters(fig, x, y, w, h, *, k=3, n=18, colors=("a", "b", "c")):
    rng = _rng(13)
    s = _rect(x, y, w, h, "none", _c(fig, "hair"), 0.4)
    centres = [(0.28, 0.32), (0.72, 0.36), (0.5, 0.74)][:k]
    for c, (mx, my) in zip(colors, centres):
        for _ in range(n):
            px = x + w * min(max(rng.gauss(mx, 0.08), 0.04), 0.96)
            py = y + h * min(max(rng.gauss(my, 0.08), 0.04), 0.96)
            s += _circle(px, py, 1.2, _c(fig, c), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "scatter_clusters")


def line_series(fig, x, y, w, h, *, series=2, colors=("a", "b")):
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False)
    for k in range(series):
        f = (lambda t, k=k: 0.2 + 0.6 * (1 - math.exp(-t * (2 + 2 * k))) - 0.05 * k)
        pts = _poly_from_fn(f, x, y, w, h, 0, 1, 0, 1, 10)
        s += f'<path d="{_path(pts)}" fill="none" stroke="{_c(fig, colors[k])}" stroke-width="0.8"/>'
        s += "".join((_circle(px, py, 1.1, _c(fig, colors[k]), "none") if k == 0 else
                      _rect(px - 1.1, py - 1.1, 2.2, 2.2, _c(fig, colors[k]))) for px, py in pts)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "line_series")


def grouped_bars(fig, x, y, w, h, *, values=((0.5, 0.7), (0.6, 0.85), (0.4, 0.55)), colors=("frozen", "a")):
    g = len(values)
    s = _line(x, y + h, x + w, y + h, _c(fig, "line"), 0.5)
    for i, grp in enumerate(values):
        gw = w / g
        bw = gw * 0.32
        for j, v in enumerate(grp):
            st = fig.style(colors[j])
            bx = x + i * gw + gw * 0.15 + j * (bw + 1)
            s += _rect(bx, y + h - h * v, bw, h * v, st["fill"] or _fill(fig, colors[j]), st["stroke"] or _c(fig, "line"), 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "grouped_bars")


def confusion_matrix(fig, x, y, w, h, *, n=4, color="a"):
    data = [[(0.8 if i == j else 0.07 * ((i + 2 * j) % 3)) for j in range(n)] for i in range(n)]
    return matrix_heat(fig, x, y, w, h, rows=n, cols=n, data=data, color=color)


# ==========================================================================================
# 3. neural networks / ML
# ==========================================================================================
def neuron(fig, x, y, w, h, *, inputs=3, color="a"):
    cx, cy, r = x + w * 0.6, y + h / 2, min(w, h) * 0.18
    s = ""
    for i in range(inputs):
        iy = y + h * (i + 0.5) / inputs
        s += _arrow(x + 2, iy, cx - r, cy + (iy - cy) * 0.3, _c(fig, "line"), 0.5, 2.2)
    s += _circle(cx, cy, r, _fill(fig, color), _c(fig, color), 0.7)
    s += _arrow(cx + r, cy, x + w - 1, cy, _c(fig, "line"), 0.5, 2.2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "neuron")


def mlp(fig, x, y, w, h, *, sizes=(3, 4, 4, 2), color="a"):
    L = len(sizes)
    pos = [[(x + w * (l + 0.5) / L, y + h * (i + 0.5) / n) for i in range(n)] for l, n in enumerate(sizes)]
    s = ""
    for a, b in zip(pos, pos[1:]):
        for p in a:
            for q in b:
                s += _line(*p, *q, _c(fig, "hair"), 0.35)
    r = min(w / L, h / max(sizes)) * 0.18
    for l, layer in enumerate(pos):
        for p in layer:
            s += _circle(*p, r, _fill(fig, color) if 0 < l < L - 1 else "#FFFFFF", _c(fig, color), 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "mlp")


def feature_maps(fig, x, y, w, h, *, stages=((4, 1.0), (6, 0.7), (8, 0.45)), color="a"):
    """CNN feature-map stacks shrinking in space and growing in channels (PlotNeuralNet-style)"""
    s = ""
    n = len(stages)
    for k, (ch, sc) in enumerate(stages):
        sx = x + w * k / n
        side = h * 0.75 * sc
        oy = y + (h - side) / 2
        d = min(1.6, w / n * 0.35 / ch)
        for c in reversed(range(ch)):
            s += _rect(sx + c * d, oy - c * d * 0.6, side * 0.55, side, _fill(fig, color, 0.75 - 0.03 * c), _c(fig, color), 0.35)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "feature_maps")


def attention_matrix(fig, x, y, w, h, *, tokens=("the", "cat", "sat", "on", "mat"), causal=True, color="a"):
    n = len(tokens)
    rng = _rng(17)
    data = []
    for i in range(n):
        row = [(rng.random() ** 2 if (j <= i or not causal) else 0.0) for j in range(n)]
        row[i] = max(row) + 0.3
        z = sum(row) or 1
        data.append([v / z for v in row])
    lab = w * 0.28
    cs = min((w - lab) / n, (h - lab * 0.6) / n)
    x0, y0 = x + lab, y + h - n * cs
    s = ""
    for i in range(n):
        for j in range(n):
            s += _rect(x0 + j * cs, y0 + i * cs, cs, cs, mix("#FFFFFF", _c(fig, color), 0.05 + 0.9 * min(data[i][j] * 1.6, 1)), "#FFFFFF", 0.3)
    s += _rect(x0, y0, n * cs, n * cs, "none", _c(fig, "line"), 0.5)
    _raw(fig, s, x, y, w, h)
    for i, t in enumerate(tokens):
        fig.text(x0 - 1.5, y0 + (i + 0.5) * cs, t, size=fig.floor, fam="mono", anchor="end", valign="middle")
    return _node(fig, x, y, w, h, "attention_matrix")


def qkv_head(fig, x, y, w, h, *, color="a"):
    """one attention head: x -> Q, K, V; softmax(QK^T) V"""
    bw, bh = w * 0.18, h * 0.2
    s = ""
    cols = []
    for i, name in enumerate("QKV"):
        bx = x + w * 0.08
        by = y + h * (0.12 + 0.3 * i)
        s += _rect(bx, by, bw, bh, _fill(fig, color), _c(fig, color), 0.5)
        cols.append((bx + bw, by + bh / 2, name))
    mx, my = x + w * 0.55, y + h * 0.35
    s += _circle(mx, my, bh * 0.6, "#FFFFFF", _c(fig, "line"), 0.6)
    s += _arrow(cols[0][0], cols[0][1], mx - bh * 0.6, my, _c(fig, "line"), 0.5, 2.2)
    s += _arrow(cols[1][0], cols[1][1], mx - bh * 0.5, my + bh * 0.3, _c(fig, "line"), 0.5, 2.2)
    ox, oy = x + w * 0.85, y + h * 0.6
    s += _circle(ox, oy, bh * 0.6, "#FFFFFF", _c(fig, "line"), 0.6)
    s += _arrow(mx + bh * 0.6, my, ox - bh * 0.5, oy - bh * 0.3, _c(fig, "line"), 0.5, 2.2)
    s += _arrow(cols[2][0], cols[2][1], ox - bh * 0.6, oy, _c(fig, "line"), 0.5, 2.2)
    _raw(fig, s, x, y, w, h)
    for cx, cy, name in cols:
        fig.text(cx - bw / 2, cy, f"${name}$", size=fig.floor, anchor="middle", valign="middle")
    fig.text(mx, my, "σ", size=fig.floor, anchor="middle", valign="middle")
    fig.text(ox, oy, "×", size=fig.floor, anchor="middle", valign="middle")
    return _node(fig, x, y, w, h, "attention_head")


def transformer_block(fig, x, y, w, h, *, color="a", highlight=None):
    """pre-norm block read bottom-up: x -> [Norm -> Attention] (+) -> [Norm -> MLP] (+); residual stream on the left
    carries an upward arrow. highlight: name of the sub-layer this paper changes ("MLP" / "Attention"), drawn stronger."""
    bw = w * 0.5
    bx = x + w * 0.32
    rows = [("MLP", 0.18), ("Norm", 0.38), ("Attention", 0.62), ("Norm", 0.82)]
    s = _arrow(x + w * 0.14, y + h - 1, x + w * 0.14, y + 0.3, _c(fig, "line"), 0.6, 2.2)  # head above the top (+)
    for name, fy in rows:
        hot = name == highlight
        fill = _fill(fig, color, 0.45 if hot else (0.85 if name == "Norm" else 0.7))
        s += _rect(bx, y + h * fy, bw, h * 0.14, fill, _c(fig, color), 0.9 if hot else 0.5)
    for fy in (0.13, 0.56):
        cy = y + h * fy
        s += _circle(x + w * 0.14, cy, 2.2, "#FFFFFF", _c(fig, "line"), 0.6)
        s += _line(bx, cy + h * 0.1, x + w * 0.14 + 2.2, cy, _c(fig, "line"), 0.5)
    _raw(fig, s, x, y, w, h)
    short = bw < fig.floor * 4.4          # "Attention" needs about 4.2 em; abbreviate in narrow blocks
    for name, fy in rows:
        fig.text(bx + bw / 2, y + h * (fy + 0.07), "Attn" if short and name == "Attention" else name,
                 size=fig.floor, anchor="middle", valign="middle")
    return _node(fig, x, y, w, h, "transformer_block")


def residual_add(fig, x, y, w, h, *, color="line"):
    cx, cy = x + w / 2, y + h * 0.2
    s = _arrow(cx, y + h - 1, cx, cy + 2.6, _c(fig, color), 0.6, 2.2)
    s += _rect(cx + 4, y + h * 0.42, w * 0.3, h * 0.22, _fill(fig, "a"), _c(fig, "a"), 0.5)
    s += f'<path d="M {cx:.2f} {y + h * 0.82:.2f} L {cx + 4 + w * 0.15:.2f} {y + h * 0.82:.2f} L {cx + 4 + w * 0.15:.2f} {y + h * 0.64:.2f}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.5"/>'
    s += f'<path d="M {cx + 4 + w * 0.15:.2f} {y + h * 0.42:.2f} L {cx + 4 + w * 0.15:.2f} {cy:.2f} L {cx + 2.6:.2f} {cy:.2f}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.5"/>'
    s += _circle(cx, cy, 2.6, "#FFFFFF", _c(fig, color), 0.6) + _line(cx - 1.6, cy, cx + 1.6, cy, _c(fig, color), 0.6) + _line(cx, cy - 1.6, cx, cy + 1.6, _c(fig, color), 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "residual")


def gate_sigmoid(fig, x, y, w, h, *, color="a"):
    return function_curve(fig, x, y, w, h, f=lambda t: 1 / (1 + math.exp(-t)), lo=-6, hi=6, color=color)


def router_bars(fig, x, y, w, h, *, scores=(0.62, 0.18, 0.12, 0.08), top_k=1, color="a"):
    """router scores over experts; the top-k bars are coloured, the rest grey"""
    n = len(scores)
    order = sorted(range(n), key=lambda i: -scores[i])[:top_k]
    s = _line(x, y + h, x + w, y + h, _c(fig, "line"), 0.5)
    bw = w / n * 0.6
    for i, v in enumerate(scores):
        bx = x + w * (i + 0.2) / n
        s += _rect(bx, y + h - h * v / max(scores), bw, h * v / max(scores), _c(fig, color) if i in order else _fill(fig, "line", 0.75))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "router")


def embedding_table(fig, x, y, w, h, *, rows=6, dim=5, pick=2, color="a"):
    ch = h / rows
    cw = min(w * 0.7 / dim, ch)
    s = ""
    for i in range(rows):
        for j in range(dim):
            s += _rect(x + w * 0.2 + j * cw, y + i * ch, cw, ch, _fill(fig, color, 0.45) if i == pick else "#FFFFFF", _c(fig, "hair"), 0.35)
    s += _rect(x + w * 0.2, y + pick * ch, dim * cw, ch, "none", _c(fig, color), 0.8)
    s += _arrow(x + 1, y + (pick + 0.5) * ch, x + w * 0.2 - 1, y + (pick + 0.5) * ch, _c(fig, color), 0.6, 2.2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "embedding")


def codebook(fig, x, y, w, h, *, k=6, color="a"):
    """vector quantisation: a query snaps to its nearest codeword"""
    rng = _rng(31)
    cw = [(rng.uniform(0.15, 0.85), rng.uniform(0.15, 0.85)) for _ in range(k)]
    q = (0.55, 0.45)
    near = min(range(k), key=lambda i: (cw[i][0] - q[0]) ** 2 + (cw[i][1] - q[1]) ** 2)
    s = _rect(x, y, w, h, "none", _c(fig, "hair"), 0.4)
    for i, (u, v) in enumerate(cw):
        s += _rect(x + w * u - 1.6, y + h * v - 1.6, 3.2, 3.2, _c(fig, color) if i == near else "#FFFFFF", _c(fig, color), 0.5)
    s += _circle(x + w * q[0], y + h * q[1], 1.4, _c(fig, "ink"), "none")
    s += _arrow(x + w * q[0], y + h * q[1], x + w * cw[near][0], y + h * cw[near][1], _c(fig, "ink"), 0.5, 2.0)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "codebook")


def latent_gaussian(fig, x, y, w, h, *, color="a"):
    """isotropic Gaussian latent: concentric contours and a sample"""
    cx, cy, r = x + w / 2, y + h / 2, min(w, h) * 0.42
    s = "".join(_circle(cx, cy, r * k / 3, "none", _c(fig, color), 0.4) for k in (1, 2, 3))
    s += _circle(cx + r * 0.3, cy - r * 0.2, 1.5, _c(fig, color), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "latent")


def noise_chain(fig, x, y, w, h, *, steps=4, n=6, color="a"):
    """diffusion forward chain: a pattern gets noisier step by step (seeded)"""
    rng = _rng(41)
    base = [[1.0 if (abs(i - n / 2 + 0.5) + abs(j - n / 2 + 0.5)) < n / 3 else 0.0 for j in range(n)] for i in range(n)]
    side = min(h, w / steps * 0.7)
    cs = side / n
    s = ""
    for k in range(steps):
        t = k / (steps - 1)
        ox = x + w * k / steps
        for i in range(n):
            for j in range(n):
                v = (1 - t) * base[i][j] + t * rng.random()
                s += _rect(ox + j * cs, y + (h - side) / 2 + i * cs, cs, cs, mix("#FFFFFF", _c(fig, color), 0.1 + 0.8 * v))
        s += _rect(ox, y + (h - side) / 2, side, side, "none", _c(fig, "line"), 0.4)
        if k < steps - 1:
            s += _arrow(ox + side + 1, y + h / 2, x + w * (k + 1) / steps - 1, y + h / 2, _c(fig, "line"), 0.5, 2.0)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "noise_chain")


def loss_contour(fig, x, y, w, h, *, color="a"):
    """contours of an anisotropic quadratic and a gradient-descent path computed on it"""
    A = (1.0, 6.0)
    s = _rect(x, y, w, h, "none", _c(fig, "hair"), 0.4)
    cx, cy = x + w / 2, y + h / 2
    for lvl in (0.4, 1.2, 2.4, 4.0):
        pts = [(cx + w * 0.45 * math.sqrt(lvl / A[0]) / 2.2 * math.cos(t * 2 * math.pi / 60),
                cy - h * 0.45 * math.sqrt(lvl / A[1]) / 0.9 * math.sin(t * 2 * math.pi / 60)) for t in range(61)]
        s += f'<path d="{_path(pts)}" fill="none" stroke="{_c(fig, "muted")}" stroke-width="0.4"/>'
    p = [-1.9, 0.75]
    path = []
    for _ in range(14):
        path.append((cx + w * 0.45 * p[0] / 2.2, cy - h * 0.45 * p[1] / 0.9))
        p = [p[0] - 0.15 * A[0] * p[0], p[1] - 0.15 * A[1] * p[1]]
    s += f'<path d="{_path(path)}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.8"/>'
    s += "".join(_circle(px, py, 0.9, _c(fig, color), "none") for px, py in path)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "loss_contour")


# more statistical marks (from Vega-Lite / Data Viz Catalogue taxonomies)
def stacked_bars(fig, x, y, w, h, *, data=((0.3, 0.4, 0.2), (0.5, 0.2, 0.2), (0.2, 0.3, 0.4)), colors=("a", "b", "c")):
    s = _line(x, y + h, x + w, y + h, _c(fig, "line"), 0.5)
    n = len(data)
    for i, parts in enumerate(data):
        bx, bw, acc = x + w * (i + 0.2) / n, w / n * 0.6, 0.0
        for j, v in enumerate(parts):
            s += _rect(bx, y + h - h * (acc + v), bw, h * v, _fill(fig, colors[j], 0.35 + 0.15 * j), "#FFFFFF", 0.4)
            acc += v
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "stacked_bars")


def radar(fig, x, y, w, h, *, profiles=((0.8, 0.6, 0.7, 0.5, 0.9), (0.5, 0.8, 0.4, 0.7, 0.6)), colors=("a", "b")):
    k = len(profiles[0])
    cx, cy, r = x + w / 2, y + h / 2, min(w, h) * 0.42
    P = lambda i, v: (cx + r * v * math.sin(2 * math.pi * i / k), cy - r * v * math.cos(2 * math.pi * i / k))
    s = "".join(f'<path d="{_path([P(i, lv) for i in range(k)], True)}" fill="none" stroke="{_c(fig, "hair")}" stroke-width="0.4"/>' for lv in (0.5, 1.0))
    s += "".join(_line(cx, cy, *P(i, 1.0), _c(fig, "hair"), 0.4) for i in range(k))
    for prof, col in zip(profiles, colors):
        s += f'<path d="{_path([P(i, v) for i, v in enumerate(prof)], True)}" fill="{_c(fig, col)}" fill-opacity="0.15" stroke="{_c(fig, col)}" stroke-width="0.7"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "radar")


def parallel_coords(fig, x, y, w, h, *, n=10, axes=4, color="a"):
    rng = _rng(19)
    s = "".join(_line(x + w * i / (axes - 1), y, x + w * i / (axes - 1), y + h, _c(fig, "line"), 0.5) for i in range(axes))
    for k in range(n):
        base = rng.random()
        pts = [(x + w * i / (axes - 1), y + h * min(max(base + rng.gauss(0, 0.15), 0), 1)) for i in range(axes)]
        s += f'<path d="{_path(pts)}" fill="none" stroke="{_c(fig, color if k < 3 else "hair")}" stroke-width="{0.7 if k < 3 else 0.4}"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "parallel_coordinates")


def flow_sankey(fig, x, y, w, h, *, flows=((0, 0, 0.4), (0, 1, 0.2), (1, 1, 0.3), (1, 0, 0.1)), colors=("a", "b")):
    """two-stage flow between categories; band width = quantity"""
    lh, rh = {0: 0.0, 1: 0.0}, {0: 0.0, 1: 0.0}
    tot_l = {i: sum(f[2] for f in flows if f[0] == i) for i in (0, 1)}
    tot_r = {i: sum(f[2] for f in flows if f[1] == i) for i in (0, 1)}
    gap = 0.06
    lb, rb = {0: 0.0, 1: tot_l[0] + gap}, {0: 0.0, 1: tot_r[0] + gap}
    sc = h / (sum(tot_l.values()) + gap)
    s = ""
    for a, b, v in flows:
        y1, y2 = y + (lb[a] + lh[a]) * sc, y + (rb[b] + rh[b]) * sc
        lh[a] += v
        rh[b] += v
        x1, x2 = x + 5, x + w - 5
        d = (f"M {x1:.2f} {y1:.2f} C {x1 + w * 0.4:.2f} {y1:.2f} {x2 - w * 0.4:.2f} {y2:.2f} {x2:.2f} {y2:.2f} "
             f"L {x2:.2f} {y2 + v * sc:.2f} C {x2 - w * 0.4:.2f} {y2 + v * sc:.2f} {x1 + w * 0.4:.2f} {y1 + v * sc:.2f} {x1:.2f} {y1 + v * sc:.2f} Z")
        s += f'<path d="{d}" fill="{_c(fig, colors[a])}" fill-opacity="0.25" stroke="none"/>'
    for i in (0, 1):
        s += _rect(x, y + lb[i] * sc, 5, tot_l[i] * sc, _c(fig, colors[i])) + _rect(x + w - 5, y + rb[i] * sc, 5, tot_r[i] * sc, _c(fig, "line"))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "sankey")


def timeline(fig, x, y, w, h, *, events=(0.1, 0.35, 0.6, 0.9), spans=((0.15, 0.45), (0.5, 0.8)), color="a"):
    cy = y + h * 0.6
    s = _arrow(x, cy, x + w, cy, _c(fig, "line"), 0.6, 2.4)
    for t in events:
        s += _line(x + w * t, cy - 3, x + w * t, cy + 3, _c(fig, "ink"), 0.6)
    for k, (a, b) in enumerate(spans):
        s += _rect(x + w * a, cy - 9 - k * 6, w * (b - a), 4, _fill(fig, color, 0.4 + 0.3 * k), _c(fig, color), 0.4)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "timeline")


def recurrent_unrolled(fig, x, y, w, h, *, steps=4, color="a"):
    """RNN unrolled in time: one cell copied per step, hidden state passed right"""
    cw, ch = w / steps * 0.5, h * 0.34
    s = ""
    for t in range(steps):
        cx = x + w * (t + 0.25) / steps
        s += _rect(cx, y + h * 0.33, cw, ch, _fill(fig, color), _c(fig, color), 0.5, 1.5)
        s += _arrow(cx + cw / 2, y + h - 1, cx + cw / 2, y + h * 0.33 + ch + 0.5, _c(fig, "line"), 0.5, 2.0)
        s += _arrow(cx + cw / 2, y + h * 0.33, cx + cw / 2, y + 1, _c(fig, "line"), 0.5, 2.0)
        if t < steps - 1:
            s += _arrow(cx + cw, y + h / 2, x + w * (t + 1.25) / steps, y + h / 2, _c(fig, color), 0.6, 2.2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "rnn_unrolled")


def pooling(fig, x, y, w, h, *, n=4, color="a"):
    """2x2 max pooling: each output cell takes the max of its block (computed on seeded values)"""
    rng = _rng(23)
    vals = [[rng.random() for _ in range(n)] for _ in range(n)]
    cs = min(w * 0.45 / n, h / n)
    s = ""
    for i in range(n):
        for j in range(n):
            bi, bj = i // 2, j // 2
            m = max(vals[a][b] for a in range(bi * 2, bi * 2 + 2) for b in range(bj * 2, bj * 2 + 2))
            s += _rect(x + j * cs, y + i * cs, cs, cs, _c(fig, color) if vals[i][j] == m else "#FFFFFF", _c(fig, "hair"), 0.35)
    ox = x + n * cs + 8
    for i in range(n // 2):
        for j in range(n // 2):
            s += _rect(ox + j * cs, y + (i + 0.5) * cs, cs, cs, _c(fig, color), "#FFFFFF", 0.35)
    s += _arrow(x + n * cs + 1, y + n * cs / 2, ox - 1, y + n * cs / 2, _c(fig, "line"), 0.5, 2.0)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "pooling")


# ==========================================================================================
# 4. signal processing
# ==========================================================================================
def _signal(n=128, seed=2):
    rng = _rng(seed)
    return [math.sin(2 * math.pi * 5 * t / n) + 0.5 * math.sin(2 * math.pi * 17 * t / n) + 0.15 * rng.gauss(0, 1) for t in range(n)]


def stem_samples(fig, x, y, w, h, *, n=16, color="a"):
    """sampled sequence x[n] as stems (discrete time)"""
    vals = [math.sin(2 * math.pi * k / n * 1.5) for k in range(n)]
    cy = y + h / 2
    s = _line(x, cy, x + w, cy, _c(fig, "line"), 0.5)
    for k, v in enumerate(vals):
        px = x + w * (k + 0.5) / n
        s += _line(px, cy, px, cy - v * h * 0.42, _c(fig, color), 0.6) + _circle(px, cy - v * h * 0.42, 1.2, _c(fig, color), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "stem")


def spectrum(fig, x, y, w, h, *, color="a"):
    """magnitude of the DFT of a two-tone signal (computed)"""
    sig = _signal()
    n = len(sig)
    mags = [abs(sum(sig[t] * cmath.exp(-2j * math.pi * k * t / n) for t in range(n))) / n for k in range(n // 2)]
    top = max(mags)
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False)
    s += f'<path d="{_path([(x + w * k / (n // 2 - 1), y + h - h * m / top) for k, m in enumerate(mags)])}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.7"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "spectrum")


def spectrogram(fig, x, y, w, h, *, frames=24, win=32, color="a"):
    """short-time Fourier magnitude of a chirp (computed, Hann window)"""
    n = frames * win // 2 + win
    sig = [math.sin(2 * math.pi * (0.02 * t + 0.00018 * t * t)) for t in range(n)]
    bins = win // 2
    hann = [0.5 - 0.5 * math.cos(2 * math.pi * i / (win - 1)) for i in range(win)]
    cols = []
    for f in range(frames):
        seg = sig[f * win // 2: f * win // 2 + win]
        cols.append([abs(sum(seg[t] * hann[t] * cmath.exp(-2j * math.pi * k * t / win) for t in range(win))) for k in range(bins)])
    top = max(max(c) for c in cols)
    cw, ch = w / frames, h / bins
    s = ""
    for f, col in enumerate(cols):
        for k, v in enumerate(col):
            s += _rect(x + f * cw, y + h - (k + 1) * ch, cw + 0.05, ch + 0.05, mix("#FFFFFF", _c(fig, color), min(v / top, 1) ** 0.6))
    s += _rect(x, y, w, h, "none", _c(fig, "line"), 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "spectrogram")


def fir_tapped_delay(fig, x, y, w, h, *, taps=4, color="a"):
    """FIR filter as a tapped delay line: delay blocks, tap weights, and a summing bus"""
    bw, bh = w / (taps + 1) * 0.45, h * 0.22
    top, bot = y + h * 0.18, y + h * 0.8
    s = _line(x, top + bh / 2, x + w, top + bh / 2, _c(fig, "line"), 0.5)
    for k in range(taps):
        cx = x + w * (k + 0.5) / (taps + 0.5)
        if k > 0:
            s += _rect(cx - bw - 4, top, bw, bh, "#FFFFFF", _c(fig, "line"), 0.5)
        s += _arrow(cx, top + bh / 2, cx, bot - 3, _c(fig, color), 0.5, 2.0)
        s += _circle(cx, (top + bot) / 2 + 3, 2.4, _fill(fig, color), _c(fig, color), 0.5)
        s += _circle(cx, bot, 2.6, "#FFFFFF", _c(fig, "line"), 0.5)
    s += _arrow(x + w * (taps - 0.5) / (taps + 0.5) + 2.6, bot, x + w, bot, _c(fig, "line"), 0.5, 2.2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "fir")


def bode_magnitude(fig, x, y, w, h, *, fc=0.3, order=2, color="a"):
    """magnitude response of a Butterworth low-pass in log frequency (computed)"""
    f = lambda t: max(-40.0, -10 * math.log10(1 + (10 ** (3 * t - 2) / fc) ** (2 * order)))
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False)
    s += f'<path d="{_path(_poly_from_fn(f, x, y, w, h, 0, 1, -40, 3))}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.8"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "bode")


def constellation(fig, x, y, w, h, *, m=16, noise=0.08, color="a"):
    """square QAM constellation with noisy received points (seeded)"""
    rng = _rng(29)
    k = int(math.sqrt(m))
    cx, cy, r = x + w / 2, y + h / 2, min(w, h) * 0.42
    s = _line(x + 2, cy, x + w - 2, cy, _c(fig, "hair"), 0.4) + _line(cx, y + 2, cx, y + h - 2, _c(fig, "hair"), 0.4)
    for i in range(k):
        for j in range(k):
            px, py = cx + r * (2 * i - k + 1) / (k - 1), cy + r * (2 * j - k + 1) / (k - 1)
            for _ in range(6):
                s += _circle(px + rng.gauss(0, noise * r), py + rng.gauss(0, noise * r), 0.5, _c(fig, "muted"), "none")
            s += _circle(px, py, 1.2, _c(fig, color), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "constellation")


def window_function(fig, x, y, w, h, *, color="a"):
    return function_curve(fig, x, y, w, h, f=lambda t: 0.5 - 0.5 * math.cos(2 * math.pi * t), lo=0, hi=1, color=color)


def beam_pattern(fig, x, y, w, h, *, n=8, steer=20, color="a"):
    """array factor of a uniform linear array steered to `steer` degrees (computed, polar)"""
    cx, cy, R = x + w / 2, y + h * 0.9, min(w / 2, h * 0.85)
    st = math.radians(steer)
    pts = []
    for i in range(181):
        th = math.radians(i - 90)
        psi = math.pi * (math.sin(th) - math.sin(st))
        af = abs(sum(cmath.exp(1j * k * psi) for k in range(n))) / n
        pts.append((cx + R * af * math.sin(th), cy - R * af * math.cos(th)))
    s = f'<path d="M {cx - R:.2f} {cy:.2f} A {R:.2f} {R:.2f} 0 0 1 {cx + R:.2f} {cy:.2f}" fill="none" stroke="{_c(fig, "hair")}" stroke-width="0.4"/>'
    s += f'<path d="{_path(pts)}" fill="{_fill(fig, color, 0.8)}" stroke="{_c(fig, color)}" stroke-width="0.6"/>'
    s += "".join(_circle(cx + (k - (n - 1) / 2) * 2.2, cy + 2, 0.8, _c(fig, "ink"), "none") for k in range(n))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "beam_pattern")


def phasor(fig, x, y, w, h, *, mag=0.8, deg=35, color="a"):
    cx, cy, R = x + w / 2, y + h / 2, min(w, h) * 0.42
    a = math.radians(deg)
    s = _circle(cx, cy, R, "none", _c(fig, "hair"), 0.4) + _line(cx - R, cy, cx + R, cy, _c(fig, "hair"), 0.4) + _line(cx, cy - R, cx, cy + R, _c(fig, "hair"), 0.4)
    s += _arrow(cx, cy, cx + R * mag * math.cos(a), cy - R * mag * math.sin(a), _c(fig, color), 0.9, 3.0)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "phasor")


def timing_diagram(fig, x, y, w, h, *, signals=("clk", "en", "data"), color="a"):
    """digital timing diagram: clock, an enable window, and a data bus (tikz-timing style)"""
    n = len(signals)
    lab = w * 0.18
    s = ""
    for k, name in enumerate(signals):
        y0 = y + h * (k + 0.2) / n
        hh = h / n * 0.55
        if k == 0:
            pts, steps = [], 10
            for i in range(steps):
                xa, xb = x + lab + (w - lab) * i / steps, x + lab + (w - lab) * (i + 1) / steps
                lvl = y0 if i % 2 == 0 else y0 + hh
                pts += [(xa, lvl), (xb, lvl)]
            s += f'<path d="{_path(pts)}" fill="none" stroke="{_c(fig, "ink")}" stroke-width="0.6"/>'
        elif k == 1:
            a, b = x + lab + (w - lab) * 0.3, x + lab + (w - lab) * 0.7
            s += f'<path d="{_path([(x + lab, y0 + hh), (a, y0 + hh), (a, y0), (b, y0), (b, y0 + hh), (x + w, y0 + hh)])}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.7"/>'
        else:
            for i in range(4):
                xa, xb = x + lab + (w - lab) * i / 4, x + lab + (w - lab) * (i + 1) / 4
                fill = _fill(fig, color, 0.85) if i in (1, 2) else "#FFFFFF"
                s += f'<path d="{_path([(xa + 1.5, y0), (xb - 1.5, y0), (xb, y0 + hh / 2), (xb - 1.5, y0 + hh), (xa + 1.5, y0 + hh), (xa, y0 + hh / 2)], True)}" fill="{fill}" stroke="{_c(fig, "ink")}" stroke-width="0.5"/>'
    _raw(fig, s, x, y, w, h)
    for k, name in enumerate(signals):
        fig.text(x + lab - 3, y + h * (k + 0.2) / n + h / n * 0.28, name, size=fig.floor, fam="mono", anchor="end", valign="middle")
    return _node(fig, x, y, w, h, "timing_diagram")


# ==========================================================================================
# 5. physics / engineering
# ==========================================================================================
def resistor_circuit(fig, x, y, w, h, *, color="ink"):
    """series RC loop: AC source, resistor (zig-zag), capacitor (plates)"""
    c = _c(fig, color)
    l, r, t, b = x + w * 0.15, x + w * 0.85, y + h * 0.15, y + h * 0.85
    zz = [(x + w * 0.35, t)] + [(x + w * (0.38 + 0.03 * i), t + (3 if i % 2 == 0 else -3)) for i in range(8)] + [(x + w * 0.65, t)]
    s = _line(l, t, x + w * 0.35, t, c, 0.6) + f'<path d="{_path(zz)}" fill="none" stroke="{c}" stroke-width="0.6"/>' + _line(x + w * 0.65, t, r, t, c, 0.6)
    cy = (t + b) / 2
    s += _line(r, t, r, cy - 2, c, 0.6) + _line(r - 5, cy - 2, r + 5, cy - 2, c, 0.9) + _line(r - 5, cy + 2, r + 5, cy + 2, c, 0.9) + _line(r, cy + 2, r, b, c, 0.6)
    s += _line(r, b, l, b, c, 0.6) + _line(l, b, l, cy + 5, c, 0.6) + _circle(l, cy, 5, "#FFFFFF", c, 0.6) + _line(l, cy - 5, l, t, c, 0.6)
    s += f'<path d="M {l - 2.5:.2f} {cy:.2f} Q {l - 1.2:.2f} {cy - 2.5:.2f} {l:.2f} {cy:.2f} T {l + 2.5:.2f} {cy:.2f}" fill="none" stroke="{c}" stroke-width="0.5"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "rc_circuit")


def opamp(fig, x, y, w, h, *, color="ink"):
    c = _c(fig, color)
    tx, ty, tw, th = x + w * 0.25, y + h * 0.15, w * 0.5, h * 0.7
    s = f'<path d="{_path([(tx, ty), (tx + tw, ty + th / 2), (tx, ty + th)], True)}" fill="#FFFFFF" stroke="{c}" stroke-width="0.7"/>'
    s += _line(x, ty + th * 0.3, tx, ty + th * 0.3, c, 0.6) + _line(x, ty + th * 0.7, tx, ty + th * 0.7, c, 0.6) + _line(tx + tw, ty + th / 2, x + w, ty + th / 2, c, 0.6)
    s += _line(tx + 2, ty + th * 0.3, tx + 5, ty + th * 0.3, c, 0.6)
    s += _line(tx + 2, ty + th * 0.7, tx + 5, ty + th * 0.7, c, 0.6) + _line(tx + 3.5, ty + th * 0.7 - 1.5, tx + 3.5, ty + th * 0.7 + 1.5, c, 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "opamp")


def logic_gate_and(fig, x, y, w, h, *, color="ink"):
    c = _c(fig, color)
    gx, gy, gw, gh = x + w * 0.25, y + h * 0.2, w * 0.4, h * 0.6
    s = f'<path d="M {gx:.2f} {gy:.2f} L {gx + gw * 0.5:.2f} {gy:.2f} A {gh / 2:.2f} {gh / 2:.2f} 0 0 1 {gx + gw * 0.5:.2f} {gy + gh:.2f} L {gx:.2f} {gy + gh:.2f} Z" fill="#FFFFFF" stroke="{c}" stroke-width="0.7"/>'
    s += _line(x, gy + gh * 0.3, gx, gy + gh * 0.3, c, 0.6) + _line(x, gy + gh * 0.7, gx, gy + gh * 0.7, c, 0.6) + _line(gx + gw * 0.5 + gh / 2, gy + gh / 2, x + w, gy + gh / 2, c, 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "logic_and")


def thin_lens(fig, x, y, w, h, *, f=0.22, color="a"):
    """thin lens imaging: object, real image from 1/f = 1/u + 1/v, two principal rays (computed)"""
    cx, cy = x + w * 0.5, y + h * 0.5
    F, u = w * f, w * 0.36
    v = 1 / (1 / F - 1 / u)
    oh = h * 0.3
    ih = -oh * v / u
    ox, ix = cx - u, cx + v
    s = _line(x, cy, x + w, cy, _c(fig, "hair"), 0.4)
    s += f'<path d="M {cx:.2f} {cy - h * 0.45:.2f} Q {cx + 5:.2f} {cy:.2f} {cx:.2f} {cy + h * 0.45:.2f} Q {cx - 5:.2f} {cy:.2f} {cx:.2f} {cy - h * 0.45:.2f} Z" fill="{_fill(fig, color, 0.8)}" stroke="{_c(fig, color)}" stroke-width="0.6"/>'
    s += _arrow(ox, cy, ox, cy - oh, _c(fig, "ink"), 0.8, 2.4)
    s += _arrow(ix, cy, ix, cy - ih, _c(fig, "muted"), 0.8, 2.4)
    s += f'<path d="{_path([(ox, cy - oh), (cx, cy - oh), (ix, cy - ih)])}" fill="none" stroke="{_c(fig, "b")}" stroke-width="0.5"/>'
    s += f'<path d="{_path([(ox, cy - oh), (ix, cy - ih)])}" fill="none" stroke="{_c(fig, "b")}" stroke-width="0.5"/>'
    s += _circle(cx - F, cy, 0.9, _c(fig, "ink"), "none") + _circle(cx + F, cy, 0.9, _c(fig, "ink"), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "thin_lens")


def spring_mass(fig, x, y, w, h, *, color="a"):
    c = _c(fig, "ink")
    wall, cy = x + 3, y + h / 2
    s = _line(wall, y + 2, wall, y + h - 2, c, 0.9)
    s += "".join(_line(wall, y + 2 + i * 4, wall - 2.5, y + 5 + i * 4, c, 0.4) for i in range(int((h - 4) / 4)))
    coils = [(wall, cy)] + [(wall + 4 + i * (w * 0.5 - 8) / 10, cy + (3 if i % 2 else -3)) for i in range(11)] + [(x + w * 0.55, cy)]
    s += f'<path d="{_path(coils)}" fill="none" stroke="{c}" stroke-width="0.6"/>'
    s += _rect(x + w * 0.55, cy - h * 0.25, w * 0.3, h * 0.5, _fill(fig, color), _c(fig, color), 0.6)
    s += _line(x, y + h - 1, x + w, y + h - 1, c, 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "spring_mass")


def coord_frame3d(fig, x, y, w, h, *, color="ink"):
    """right-handed 3-D frame in oblique view (x red, y green, z blue by convention)"""
    ox, oy, L = x + w * 0.35, y + h * 0.7, min(w, h) * 0.5
    s = _arrow(ox, oy, ox + L, oy, _c(fig, "err"), 0.8, 2.6) + _arrow(ox, oy, ox, oy - L, _c(fig, "ok"), 0.8, 2.6)
    s += _arrow(ox, oy, ox - L * 0.5, oy + L * 0.35, _c(fig, "a"), 0.8, 2.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "frame3d")


def camera_frustum(fig, x, y, w, h, *, color="a"):
    """pinhole camera: centre, image plane and viewing frustum"""
    cx, cy = x + w * 0.15, y + h * 0.5
    nx_, fh = x + w * 0.45, h * 0.18
    fx_, Fh = x + w * 0.95, h * 0.45
    s = f'<path d="{_path([(cx, cy), (fx_, cy - Fh), (fx_, cy + Fh)], True)}" fill="{_fill(fig, color, 0.9)}" stroke="{_c(fig, color)}" stroke-width="0.4"/>'
    s += _rect(nx_, cy - fh, 2, 2 * fh, _fill(fig, color, 0.5), _c(fig, color), 0.6)
    s += _circle(cx, cy, 1.4, _c(fig, "ink"), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "camera")


def point_cloud3d(fig, x, y, w, h, *, n=120, color="a"):
    """points sampled on a sphere, oblique projection, depth by shade (seeded)"""
    rng = _rng(37)
    cx, cy, R = x + w / 2, y + h / 2, min(w, h) * 0.42
    pts = []
    for _ in range(n):
        z = rng.uniform(-1, 1)
        t = rng.uniform(0, 2 * math.pi)
        r = math.sqrt(1 - z * z)
        pts.append((r * math.cos(t), r * math.sin(t), z))
    pts.sort(key=lambda p: p[1])
    s = "".join(_circle(cx + R * px, cy - R * (pz * 0.9 + py * 0.25), 0.9, mix("#FFFFFF", _c(fig, color), 0.35 + 0.6 * (py + 1) / 2), "none") for px, py, pz in pts)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "point_cloud")


def dipole_field(fig, x, y, w, h, *, color="line"):
    """electric field lines of a dipole, integrated numerically from the positive charge"""
    q = [(x + w * 0.35, y + h / 2, 1), (x + w * 0.65, y + h / 2, -1)]

    def E(px, py):
        ex = ey = 0.0
        for qx, qy, sg in q:
            dx, dy = px - qx, py - qy
            r3 = (dx * dx + dy * dy) ** 1.5 + 1e-6
            ex += sg * dx / r3
            ey += sg * dy / r3
        return ex, ey
    svg = ""
    for k in range(10):
        a = 2 * math.pi * (k + 0.5) / 10
        px, py = q[0][0] + 2.5 * math.cos(a), q[0][1] + 2.5 * math.sin(a)
        pts = [(px, py)]
        for _ in range(400):
            ex, ey = E(px, py)
            m = math.hypot(ex, ey) or 1
            px += ex / m * 0.6
            py += ey / m * 0.6
            if not (x <= px <= x + w and y <= py <= y + h) or math.hypot(px - q[1][0], py - q[1][1]) < 2.5:
                break
            pts.append((px, py))
        svg += f'<path d="{_path(pts)}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.45"/>'
    svg += _circle(q[0][0], q[0][1], 2.2, _c(fig, "err"), "none") + _circle(q[1][0], q[1][1], 2.2, _c(fig, "a"), "none")
    _raw(fig, svg, x, y, w, h)
    return _node(fig, x, y, w, h, "dipole_field")


# ==========================================================================================
# 6. chemistry / biology
# ==========================================================================================
def molecule_ballstick(fig, x, y, w, h, *, color="a"):
    """benzene from regular-hexagon coordinates: carbons, alternating double bonds, hydrogens"""
    cx, cy, R = x + w / 2, y + h / 2, min(w, h) * 0.26
    C = [(cx + R * math.cos(math.pi / 3 * k + math.pi / 6), cy + R * math.sin(math.pi / 3 * k + math.pi / 6)) for k in range(6)]
    s = ""
    for k in range(6):
        a, b = C[k], C[(k + 1) % 6]
        s += _line(*a, *b, _c(fig, "ink"), 0.8)
        if k % 2 == 0:
            jx, jy = (a[0] - cx) * 0.75 + cx, (a[1] - cy) * 0.75 + cy
            kx, ky = (b[0] - cx) * 0.75 + cx, (b[1] - cy) * 0.75 + cy
            s += _line(jx, jy, kx, ky, _c(fig, "ink"), 0.6)
        hx, hy = cx + (a[0] - cx) * 1.55, cy + (a[1] - cy) * 1.55
        s += _line(*a, hx, hy, _c(fig, "muted"), 0.6) + _circle(hx, hy, 1.4, "#FFFFFF", _c(fig, "muted"), 0.5)
    s += "".join(_circle(px, py, 2.2, _c(fig, "ink"), "none") for px, py in C)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "molecule")


def dna_helix(fig, x, y, w, h, *, turns=2.0, color="a"):
    """double helix as two phase-shifted sinusoids with base-pair rungs (computed)"""
    cy, A = y + h / 2, h * 0.38
    s1 = [(x + w * i / 120, cy + A * math.sin(2 * math.pi * turns * i / 120)) for i in range(121)]
    s2 = [(x + w * i / 120, cy + A * math.sin(2 * math.pi * turns * i / 120 + math.pi * 0.8)) for i in range(121)]
    s = "".join(_line(s1[i][0], s1[i][1], s2[i][0], s2[i][1], _c(fig, "hair"), 0.5) for i in range(0, 121, 6))
    s += f'<path d="{_path(s1)}" fill="none" stroke="{_c(fig, color)}" stroke-width="1.0"/><path d="{_path(s2)}" fill="none" stroke="{_c(fig, "b")}" stroke-width="1.0"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "dna")


def cell_schematic(fig, x, y, w, h, *, color="a"):
    """eukaryotic cell (illustrative): membrane, nucleus, a few organelles"""
    cx, cy = x + w / 2, y + h / 2
    s = f'<ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{w * 0.45:.2f}" ry="{h * 0.42:.2f}" fill="{_fill(fig, color, 0.9)}" stroke="{_c(fig, color)}" stroke-width="0.8"/>'
    nr = min(w, h) * 0.15
    s += _circle(cx - w * 0.08, cy, nr, _fill(fig, "c", 0.6), _c(fig, "c"), 0.6)
    rng = _rng(43)
    for k in range(5):
        th = 2 * math.pi * (k + rng.uniform(0.1, 0.4)) / 5
        ox, oy = cx + math.cos(th) * w * 0.31, cy + math.sin(th) * h * 0.27
        s += f'<ellipse cx="{ox:.2f}" cy="{oy:.2f}" rx="3" ry="1.6" fill="{_fill(fig, "b", 0.6)}" stroke="{_c(fig, "b")}" stroke-width="0.4"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "cell")


def genetic_parts(fig, x, y, w, h, *, color="a"):
    """SBOL-style genetic circuit: promoter (bent arrow), RBS (half circle), CDS (block arrow), terminator (T)"""
    cy = y + h * 0.65
    c = _c(fig, "ink")
    s = _line(x, cy, x + w, cy, c, 0.7)
    px = x + w * 0.12
    s += f'<path d="M {px:.2f} {cy:.2f} L {px:.2f} {cy - h * 0.4:.2f} L {px + w * 0.12:.2f} {cy - h * 0.4:.2f}" fill="none" stroke="{c}" stroke-width="0.7"/>' + _arrowhead(px, cy - h * 0.4, px + w * 0.14, cy - h * 0.4, c, 2.6)
    rx = x + w * 0.33
    s += f'<path d="M {rx - 4:.2f} {cy:.2f} A 4 4 0 0 1 {rx + 4:.2f} {cy:.2f} Z" fill="{_fill(fig, "b", 0.5)}" stroke="{c}" stroke-width="0.5"/>'
    ax, aw, ah = x + w * 0.42, w * 0.32, h * 0.3
    s += f'<path d="{_path([(ax, cy - ah / 2), (ax + aw * 0.75, cy - ah / 2), (ax + aw * 0.75, cy - ah * 0.8), (ax + aw, cy), (ax + aw * 0.75, cy + ah * 0.8), (ax + aw * 0.75, cy + ah / 2), (ax, cy + ah / 2)], True)}" fill="{_fill(fig, color, 0.5)}" stroke="{c}" stroke-width="0.6"/>'
    tx = x + w * 0.85
    s += _line(tx, cy, tx, cy - h * 0.4, c, 0.8) + _line(tx - 4, cy - h * 0.4, tx + 4, cy - h * 0.4, c, 0.8)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "genetic_parts")


def neuron_bio(fig, x, y, w, h, *, color="a"):
    """biological neuron (illustrative): soma, branching dendrites, axon with terminals (seeded tree)"""
    rng = _rng(47)
    sx, sy = x + w * 0.25, y + h * 0.5
    parts = []

    def branch(px, py, ang, L, depth):
        ex, ey = px + L * math.cos(ang), py - L * math.sin(ang)
        parts.append(_line(px, py, ex, ey, _c(fig, color), 0.3 + 0.25 * depth))
        if depth > 0:
            for d in (-0.5, 0.45):
                branch(ex, ey, ang + d + rng.uniform(-0.15, 0.15), L * 0.6, depth - 1)
    for a in (2.2, 2.9, 3.6, 4.2):
        branch(sx, sy, a, w * 0.1, 2)
    ax = [(sx, sy)] + [(sx + w * 0.65 * i / 10, sy + 2.5 * math.sin(i)) for i in range(1, 11)]
    s = "".join(parts) + f'<path d="{_path(ax)}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.8"/>'
    ex, ey = ax[-1]
    for d in (-0.6, 0, 0.6):
        tx, ty = ex + 5 * math.cos(d), ey - 5 * math.sin(d)
        s += _line(ex, ey, tx, ty, _c(fig, color), 0.5) + _circle(tx, ty, 0.9, _c(fig, color), "none")
    s += _circle(sx, sy, min(w, h) * 0.08, _fill(fig, color, 0.5), _c(fig, color), 0.7)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "neuron_bio")


# ==========================================================================================
# 7. structures
# ==========================================================================================
def tree_layout(fig, x, y, w, h, *, depth=3, branching=2, color="a"):
    """balanced tree, levels aligned; leaves evenly spaced"""
    pos = {}
    for d in range(depth + 1):
        n = branching ** d
        for i in range(n):
            pos[(d, i)] = (x + w * (i + 0.5) / n, y + 4 + (h - 8) * d / depth)
    s = ""
    for (d, i), p in pos.items():
        if d < depth:
            for c in range(branching):
                s += _line(*p, *pos[(d + 1, i * branching + c)], _c(fig, "line"), 0.5)
    for (d, i), p in pos.items():
        s += _circle(*p, 2.0, _c(fig, color) if d == 0 else "#FFFFFF", _c(fig, color), 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "tree")


def dag_layers(fig, x, y, w, h, *, layers=((0,), (1, 2), (3, 4, 5), (6,)),
               edges=((0, 1), (0, 2), (1, 3), (1, 4), (2, 4), (2, 5), (3, 6), (4, 6), (5, 6)), color="a"):
    pos = {}
    for li, layer in enumerate(layers):
        for k, nid in enumerate(layer):
            pos[nid] = (x + w * (li + 0.5) / len(layers), y + h * (k + 0.5) / len(layer))
    s = "".join(_arrow(pos[a][0] + 2.4, pos[a][1], pos[b][0] - 2.4, pos[b][1], _c(fig, "line"), 0.5, 2.2) for a, b in edges)
    s += "".join(_circle(px, py, 2.4, _fill(fig, color), _c(fig, color), 0.6) for px, py in pos.values())
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "dag")


def bipartite(fig, x, y, w, h, *, left=4, right=3, color="a"):
    rng = _rng(53)
    L = [(x + w * 0.2, y + h * (i + 0.5) / left) for i in range(left)]
    R = [(x + w * 0.8, y + h * (j + 0.5) / right) for j in range(right)]
    E = {(i, j) for i in range(left) for j in range(right) if rng.random() < 0.45}
    E |= {(i, rng.randrange(right)) for i in range(left)}
    s = "".join(_line(*L[i], *R[j], _c(fig, "line"), 0.5) for i, j in sorted(E))
    s += "".join(_circle(*p, 2.2, _fill(fig, color), _c(fig, color), 0.6) for p in L)
    s += "".join(_rect(p[0] - 2.2, p[1] - 2.2, 4.4, 4.4, _fill(fig, "b"), _c(fig, "b"), 0.6) for p in R)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "bipartite")


def state_machine(fig, x, y, w, h, *, n=3, color="a"):
    """states on a circle with transitions and one self-loop; the start state has an incoming arrow"""
    cx, cy, R, r = x + w / 2, y + h / 2, min(w, h) * 0.32, min(w, h) * 0.11
    P = [(cx + R * math.cos(2 * math.pi * k / n - math.pi / 2), cy + R * math.sin(2 * math.pi * k / n - math.pi / 2)) for k in range(n)]
    s = ""
    for k in range(n):
        a, b = P[k], P[(k + 1) % n]
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        bx, by = mx + (mx - cx) * 0.35, my + (my - cy) * 0.35
        s += f'<path d="M {a[0]:.2f} {a[1]:.2f} Q {bx:.2f} {by:.2f} {b[0]:.2f} {b[1]:.2f}" fill="none" stroke="{_c(fig, "line")}" stroke-width="0.5"/>'
        d = max(math.hypot(bx - b[0], by - b[1]), 1e-6)
        s += _arrowhead(bx, by, b[0] + (bx - b[0]) * r / d, b[1] + (by - b[1]) * r / d, _c(fig, "line"), 2.4)
    for k, (px, py) in enumerate(P):
        s += _circle(px, py, r, _fill(fig, color) if k == 0 else "#FFFFFF", _c(fig, color), 0.6)
    s += f'<path d="M {P[1][0] + r * 0.6:.2f} {P[1][1] - r * 0.8:.2f} C {P[1][0] + r * 2.6:.2f} {P[1][1] - r * 2.4:.2f} {P[1][0] + r * 2.8:.2f} {P[1][1] + r * 0.6:.2f} {P[1][0] + r:.2f} {P[1][1] + r * 0.2:.2f}" fill="none" stroke="{_c(fig, "line")}" stroke-width="0.5"/>'
    s += _arrow(P[0][0] - r * 3, P[0][1], P[0][0] - r, P[0][1], _c(fig, "ink"), 0.6, 2.2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "state_machine")


# ==========================================================================================
# 8. relations & annotations
# ==========================================================================================
def arrow_kinds(fig, x, y, w, h):
    """four arrow meanings: data flow (solid), control / condition (dashed), transformation (hollow block), correspondence (dotted)"""
    s = ""
    for k in range(4):
        cy = y + h * (k + 0.5) / 4
        if k == 0:
            s += _arrow(x + 2, cy, x + w - 2, cy, _c(fig, "ink"), 0.7, 3)
        elif k == 1:
            s += _arrow(x + 2, cy, x + w - 2, cy, _c(fig, "ink"), 0.7, 3, dash="2 1.5")
        elif k == 2:
            s += f'<path d="{_path([(x + 2, cy - 2), (x + w - 9, cy - 2), (x + w - 9, cy - 4.5), (x + w - 2, cy), (x + w - 9, cy + 4.5), (x + w - 9, cy + 2), (x + 2, cy + 2)], True)}" fill="#FFFFFF" stroke="{_c(fig, "ink")}" stroke-width="0.6"/>'
        else:
            s += _line(x + 2, cy, x + w - 2, cy, _c(fig, "muted"), 0.6, "0.8 1.4")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "arrow_kinds")


def callout(fig, x, y, w, h, *, color="a"):
    """leader line from a point on an object to a label position"""
    s = _circle(x + w * 0.2, y + h * 0.7, 1.4, _c(fig, color), "none")
    s += f'<path d="{_path([(x + w * 0.2, y + h * 0.7), (x + w * 0.45, y + h * 0.3), (x + w * 0.9, y + h * 0.3)])}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.5"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "callout")


def zoom_inset(fig, x, y, w, h, *, color="a"):
    """a region of a large object magnified into an inset, joined by two guide lines"""
    bx, by, bw, bh = x + 2, y + h * 0.35, w * 0.35, h * 0.55
    rx, ry, rw, rh = bx + bw * 0.55, by + bh * 0.2, bw * 0.25, bh * 0.25
    ix, iy, iw, ih = x + w * 0.55, y + 2, w * 0.42, h * 0.55
    s = _rect(bx, by, bw, bh, _fill(fig, "line", 0.9), _c(fig, "line"), 0.5) + _rect(rx, ry, rw, rh, "none", _c(fig, color), 0.7)
    s += _rect(ix, iy, iw, ih, "#FFFFFF", _c(fig, color), 0.7)
    s += _line(rx + rw, ry, ix, iy, _c(fig, color), 0.4, "1.2 1.2") + _line(rx + rw, ry + rh, ix, iy + ih, _c(fig, color), 0.4, "1.2 1.2")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "zoom_inset")


def scale_bar(fig, x, y, w, h, *, frac=0.5, label="10 µm", color="ink"):
    cy = y + h * 0.6
    s = _rect(x + 2, cy - 1.2, (w - 4) * frac, 2.4, _c(fig, color))
    _raw(fig, s, x, y, w, h)
    fig.text(x + 2 + (w - 4) * frac / 2, cy - 3, label, size=fig.floor, anchor="middle")
    return _node(fig, x, y, w, h, "scale_bar")


def significance_bracket(fig, x, y, w, h, *, color="ink"):
    a, b, top = x + w * 0.25, x + w * 0.75, y + h * 0.35
    s = _rect(a - 4, y + h * 0.55, 8, h * 0.45, _fill(fig, "line", 0.75)) + _rect(b - 4, y + h * 0.42, 8, h * 0.58, _fill(fig, "a", 0.5))
    s += f'<path d="{_path([(a, top + 4), (a, top), (b, top), (b, top + 4)])}" fill="none" stroke="{_c(fig, color)}" stroke-width="0.5"/>'
    _raw(fig, s, x, y, w, h)
    fig.text((a + b) / 2, top - 1, "**", size=fig.floor, anchor="middle")
    return _node(fig, x, y, w, h, "significance")


def axis_break(fig, x, y, w, h, *, color="line"):
    cy = y + h / 2
    s = _line(x + 2, cy, x + w * 0.45, cy, _c(fig, color), 0.6) + _line(x + w * 0.55, cy, x + w - 2, cy, _c(fig, color), 0.6)
    for dx in (0.42, 0.52):
        s += _line(x + w * dx, cy + 3, x + w * dx + 3, cy - 3, _c(fig, color), 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "axis_break")


def highlight_band(fig, x, y, w, h, *, a=0.4, b=0.65, color="a"):
    """a region of interest marked on a shared axis (e.g. where an intervention acts)"""
    s = _rect(x + w * a, y, w * (b - a), h, _fill(fig, color, 0.85))
    s += f'<path d="{_path(_poly_from_fn(lambda t: math.sin(6 * t) * 0.4 + 0.5, x, y, w, h, 0, 1, 0, 1))}" fill="none" stroke="{_c(fig, "ink")}" stroke-width="0.6"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "highlight_band")


# ==========================================================================================
# 9. more mathematical objects (computed)
# ==========================================================================================


def _txt(fig, x, y, s, *, anchor="middle", valign="middle", color="ink", italic=False, size=None, bold=False, bg=None):
    fig.text(x, y, s, size=size or fig.floor, anchor=anchor, valign=valign, color=color, italic=italic, bold=bold, bg=bg)


def _wavy(x1, y1, x2, y2, amp=1.6, waves=5, n=60):
    L = math.hypot(x2 - x1, y2 - y1) or 1
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    return [(x1 + ux * L * i / n - uy * amp * math.sin(2 * math.pi * waves * i / n),
             y1 + uy * L * i / n + ux * amp * math.sin(2 * math.pi * waves * i / n)) for i in range(n + 1)]


def _coil(x1, y1, x2, y2, r=1.8, loops=6, n=160):
    """gluon-style curly line: trochoid along the segment"""
    L = math.hypot(x2 - x1, y2 - y1) or 1
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    pts = []
    for i in range(n + 1):
        t = i / n
        ph = 2 * math.pi * loops * t
        a = L * t - r * 0.9 * math.sin(ph)
        b = r * (1 - math.cos(ph))
        pts.append((x1 + ux * a - uy * b, y1 + uy * a + ux * b))
    return pts


def _stroke(pts, col, w=0.6, close=False, fill="none", dash=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="{_path(pts, close)}" fill="{fill}" stroke="{col}" stroke-width="{w:.2f}"{da}/>'


def linear_map(fig, x, y, w, h, *, A=((1.2, 0.5), (0.2, 0.9)), n=5, color="a"):
    """unit grid and its image under a 2x2 matrix A; eigenvectors drawn when real (computed)"""
    cx, cy = x + w / 2, y + h / 2
    u = min(w, h) / (2 * 1.9)
    T = lambda p, q: (cx + u * (A[0][0] * p + A[0][1] * q), cy - u * (A[1][0] * p + A[1][1] * q))
    s = ""
    for k in range(-n // 2 + 1, n // 2 + 1):
        t = k / (n // 2)
        s += _line(cx + u * t, cy - u, cx + u * t, cy + u, _c(fig, "hair"), 0.35)
        s += _line(cx - u, cy - u * t, cx + u, cy - u * t, _c(fig, "hair"), 0.35)
        s += _stroke([T(t, -1), T(t, 1)], _fill(fig, color, 0.35), 0.45)
        s += _stroke([T(-1, t), T(1, t)], _fill(fig, color, 0.35), 0.45)
    tr, det = A[0][0] + A[1][1], A[0][0] * A[1][1] - A[0][1] * A[1][0]
    disc = tr * tr / 4 - det
    if disc >= 0:
        for lam in (tr / 2 + math.sqrt(disc), tr / 2 - math.sqrt(disc)):
            vx, vy = (A[0][1], lam - A[0][0]) if abs(A[0][1]) > 1e-9 else (lam - A[1][1], A[1][0])
            nv = math.hypot(vx, vy) or 1
            s += _arrow(cx, cy, cx + u * lam * vx / nv, cy - u * lam * vy / nv, _c(fig, "b"), 0.7, 2.4)
    s += _arrow(cx, cy, *T(1, 0), _c(fig, "ink"), 0.6, 2.2) + _arrow(cx, cy, *T(0, 1), _c(fig, "ink"), 0.6, 2.2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "linear_map")


def roots_of_unity(fig, x, y, w, h, *, n=8, color="a"):
    """n-th roots of unity on the unit circle in the complex plane (computed)"""
    cx, cy, r = x + w / 2, y + h / 2, min(w, h) * 0.4
    s = _line(cx - r * 1.2, cy, cx + r * 1.2, cy, _c(fig, "hair"), 0.4) + _line(cx, cy - r * 1.2, cx, cy + r * 1.2, _c(fig, "hair"), 0.4)
    s += _circle(cx, cy, r, "none", _c(fig, "line"), 0.5)
    pts = [(cx + r * math.cos(2 * math.pi * k / n), cy - r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    s += _stroke(pts, _fill(fig, color, 0.4), 0.4, close=True)
    s += "".join(_circle(px, py, 1.4, _c(fig, color), "none") for px, py in pts)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "roots_of_unity")


def gaussian_2d(fig, x, y, w, h, *, rho=0.6, color="a"):
    """contours of a bivariate Gaussian at 1, 2, 3 sigma (eigen-decomposition of the covariance)"""
    cx, cy, u = x + w / 2, y + h / 2, min(w, h) / 7.0
    l1, l2 = 1 + rho, 1 - rho
    s = _line(x + 2, cy, x + w - 2, cy, _c(fig, "hair"), 0.4) + _line(cx, y + 2, cx, y + h - 2, _c(fig, "hair"), 0.4)
    for k, t in ((1, 0.5), (2, 0.7), (3, 0.85)):
        pts = []
        for i in range(73):
            th = 2 * math.pi * i / 72
            a, b = k * math.sqrt(l1) * math.cos(th), k * math.sqrt(l2) * math.sin(th)
            pts.append((cx + u * (a - b) / math.sqrt(2), cy - u * (a + b) / math.sqrt(2)))
        s += _stroke(pts, _c(fig, color), 0.5, close=True, fill=_fill(fig, color, t) if k == 1 else "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "gaussian_2d")


def _clip_poly(poly, a, b, c):
    """keep part of polygon with a*x + b*y <= c"""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if (fp <= 0) != (fq <= 0):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def voronoi(fig, x, y, w, h, *, n=9, seed=5, color="a"):
    """Voronoi cells of seeded sites (each cell = intersection of half-planes, computed exactly)"""
    rng = _rng(seed)
    P = [(rng.uniform(x + 4, x + w - 4), rng.uniform(y + 4, y + h - 4)) for _ in range(n)]
    s = ""
    for i, p in enumerate(P):
        cell = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        for j, q in enumerate(P):
            if i != j and cell:
                a, b = q[0] - p[0], q[1] - p[1]
                cell = _clip_poly(cell, a, b, (q[0] ** 2 - p[0] ** 2 + q[1] ** 2 - p[1] ** 2) / 2)
        if len(cell) >= 3:
            s += _stroke(cell, _c(fig, "line"), 0.5, close=True, fill=_fill(fig, color, 0.75 + 0.2 * (i % 3) / 2))
    s += "".join(_circle(px, py, 1.1, _c(fig, "ink"), "none") for px, py in P)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "voronoi")


def triangle_mesh(fig, x, y, w, h, *, nx=6, ny=4, jitter=0.25, seed=8, color="a"):
    """jittered structured triangulation (valid mesh: jitter < half a cell)"""
    rng = _rng(seed)
    dx, dy = w / nx, h / ny
    V = [[(x + i * dx + (rng.uniform(-jitter, jitter) * dx if 0 < i < nx else 0),
           y + j * dy + (rng.uniform(-jitter, jitter) * dy if 0 < j < ny else 0)) for j in range(ny + 1)] for i in range(nx + 1)]
    s = ""
    for i in range(nx):
        for j in range(ny):
            a, b, c, d = V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1]
            for tri in ((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d)):
                cxm = sum(p[0] for p in tri) / 3
                s += _stroke(list(tri), _c(fig, color), 0.4, close=True, fill=_fill(fig, color, 0.6 + 0.35 * (cxm - x) / w))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "triangle_mesh")


def convex_hull(fig, x, y, w, h, *, n=22, seed=12, color="a"):
    """seeded points and their convex hull (Andrew's monotone chain)"""
    rng = _rng(seed)
    P = sorted((rng.gauss(x + w / 2, w / 6), rng.gauss(y + h / 2, h / 6)) for _ in range(n))
    P = [(min(max(px, x + 2), x + w - 2), min(max(py, y + 2), y + h - 2)) for px, py in P]
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    hull = lo[:-1] + up[:-1]
    s = _stroke(hull, _c(fig, color), 0.7, close=True, fill=_fill(fig, color, 0.88))
    s += "".join(_circle(px, py, 1.1, _c(fig, "ink") if (px, py) not in hull else _c(fig, color), "none") for px, py in P)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "convex_hull")


def lp_region(fig, x, y, w, h, *, cons=((1, 1, 1.0), (1, -0.4, 0.6), (-0.3, 1, 0.7)), c=(0.8, 1.0), color="a"):
    """feasible polygon of a 2-D LP {x>=0, y>=0, a x + b y <= r}, objective direction and the optimal vertex (computed)"""
    u = min(w, h) * 0.85
    ox, oy = x + w * 0.12, y + h * 0.92
    poly = [(0, 0), (1.5, 0), (1.5, 1.5), (0, 1.5)]
    for a, b, r in cons:
        poly = _clip_poly(poly, a, b, r)
    opt = max(poly, key=lambda p: c[0] * p[0] + c[1] * p[1])
    M = lambda p: (ox + u * p[0], oy - u * p[1])
    s = _axes(ox, y + 2, w * 0.85, oy - y - 2, _c(fig, "line"))
    s += _stroke([M(p) for p in poly], _c(fig, color), 0.6, close=True, fill=_fill(fig, color, 0.85))
    val = c[0] * opt[0] + c[1] * opt[1]
    for t in (0.4, 0.7, 1.0):  # objective level lines c.x = t * val
        p1 = (0, t * val / c[1]); p2 = (t * val / c[0], 0)
        s += _line(*M(p1), *M(p2), _c(fig, "muted"), 0.35, "1.5 1.2")
    s += _arrow(*M(opt), M(opt)[0] + 8 * c[0] / math.hypot(*c), M(opt)[1] - 8 * c[1] / math.hypot(*c), _c(fig, "b"), 0.6, 2.2)
    s += _circle(*M(opt), 1.6, _c(fig, "b"), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "lp_region")


def fourier_series(fig, x, y, w, h, *, terms=(1, 3, 9), color="a"):
    """partial Fourier sums of a square wave (Gibbs overshoot visible) — computed"""
    sq = lambda t: 1.0 if math.sin(t) >= 0 else -1.0
    s = _line(x, y + h / 2, x + w, y + h / 2, _c(fig, "hair"), 0.4)
    s += _stroke(_poly_from_fn(sq, x, y, w, h, 0, 4 * math.pi, -1.4, 1.4, 200), _c(fig, "line"), 0.5)
    for i, K in enumerate(terms):
        f = lambda t, K=K: 4 / math.pi * sum(math.sin((2 * k + 1) * t) / (2 * k + 1) for k in range((K + 1) // 2))
        s += _stroke(_poly_from_fn(f, x, y, w, h, 0, 4 * math.pi, -1.4, 1.4, 240), mix(_c(fig, color), "#FFFFFF", 0.55 - 0.27 * i), 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "fourier_series")


def probability_tree(fig, x, y, w, h, *, p=(0.3, 0.7), q=((0.8, 0.2), (0.1, 0.9)), color="a"):
    """two-stage probability tree; branch width ∝ probability, leaves show joint mass as bars (computed)"""
    r0 = (x + 3, y + h / 2)
    s = ""
    for i, pi in enumerate(p):
        m = (x + w * 0.4, y + h * (0.25 + 0.5 * i))
        s += _line(*r0, *m, _c(fig, color), 0.4 + 2.2 * pi)
        for j, qj in enumerate(q[i]):
            lf = (x + w * 0.78, y + h * (0.12 + 0.25 * (2 * i + j)))
            s += _line(*m, *lf, _c(fig, color), 0.4 + 2.2 * pi * qj)
            s += _rect(lf[0] + 2, lf[1] - 2, (w * 0.2) * pi * qj / 0.63, 4, _fill(fig, color, 0.4))
        s += _circle(*m, 1.5, "#FFFFFF", _c(fig, color), 0.6)
    s += _circle(*r0, 1.6, _c(fig, color), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "probability_tree")


# ==========================================================================================
# 10. more statistical marks (computed from seeded data)
# ==========================================================================================


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def roc_curve(fig, x, y, w, h, *, dprimes=(0.8, 1.8), colors=("frozen", "a")):
    """ROC of an equal-variance Gaussian detector for two d' values; AUC = Φ(d'/√2) (closed form)"""
    s = _rect(x, y, w, h, "none", _c(fig, "line"), 0.5) + _line(x, y + h, x + w, y, _c(fig, "hair"), 0.4, "1.5 1.2")
    for d, col in zip(dprimes, colors):
        pts = []
        for i in range(81):
            t = -4 + 8 * i / 80
            fpr, tpr = 1 - _phi(t), 1 - _phi(t - d)
            pts.append((x + w * fpr, y + h - h * tpr))
        s += _stroke(sorted(pts), _c(fig, col), 0.8)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "roc_curve")


def pr_curve(fig, x, y, w, h, *, d=1.5, prior=0.2, color="a"):
    """precision-recall of the same Gaussian detector at class prior π (computed); baseline = π"""
    s = _rect(x, y, w, h, "none", _c(fig, "line"), 0.5) + _line(x, y + h - h * prior, x + w, y + h - h * prior, _c(fig, "hair"), 0.4, "1.5 1.2")
    pts = []
    for i in range(1, 80):
        t = -3 + 7 * i / 80
        tpr, fpr = 1 - _phi(t - d), 1 - _phi(t)
        prec = prior * tpr / (prior * tpr + (1 - prior) * fpr + 1e-12)
        pts.append((x + w * tpr, y + h - h * prec))
    s += _stroke(sorted(pts), _c(fig, color), 0.8)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "pr_curve")


def qq_plot(fig, x, y, w, h, *, n=40, seed=4, color="a"):
    """sample quantiles of a heavy-tailed sample against normal quantiles; departures in the tails"""
    rng = _rng(seed)
    smp = sorted(rng.gauss(0, 1) * (1 + 0.6 * abs(rng.gauss(0, 1))) for _ in range(n))
    inv = lambda p: math.sqrt(2) * _erfinv(2 * p - 1)
    th = [inv((i + 0.5) / n) for i in range(n)]
    lim = 3.2
    M = lambda a, b: (x + w * (a + lim) / (2 * lim), y + h - h * (min(max(b, -lim), lim) + lim) / (2 * lim))
    s = _rect(x, y, w, h, "none", _c(fig, "line"), 0.5) + _line(*M(-lim, -lim), *M(lim, lim), _c(fig, "muted"), 0.5, "1.5 1.2")
    s += "".join(_circle(*M(a, b), 1.0, _c(fig, color), "none") for a, b in zip(th, smp))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "qq_plot")


def _erfinv(v):
    v = min(max(v, -0.999999), 0.999999)
    a = 0.147
    ln = math.log(1 - v * v)
    t = 2 / (math.pi * a) + ln / 2
    return math.copysign(math.sqrt(math.sqrt(t * t - ln / a) - t), v)


def density_kde(fig, x, y, w, h, *, groups=2, seed=6, colors=("frozen", "a")):
    """Gaussian kernel density estimates of seeded samples, filled, on a shared axis (computed)"""
    rng = _rng(seed)
    s = _line(x, y + h, x + w, y + h, _c(fig, "line"), 0.5)
    for g in range(groups):
        smp = [rng.gauss(-0.6 + 1.3 * g, 0.5 + 0.2 * g) for _ in range(60)]
        bw = 1.06 * 0.6 * 60 ** -0.2
        f = lambda t: sum(math.exp(-0.5 * ((t - v) / bw) ** 2) for v in smp) / (60 * bw * math.sqrt(2 * math.pi))
        pts = _poly_from_fn(f, x, y, w, h, -3, 3, 0, 0.8)
        s += f'<path d="{_path(pts + [(x + w, y + h), (x, y + h)], True)}" fill="{_fill(fig, colors[g], 0.75)}" stroke="none"/>'
        s += _stroke(pts, _c(fig, colors[g]), 0.7)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "density_kde")


def regression_fit(fig, x, y, w, h, *, n=24, seed=9, color="a"):
    """least-squares line through seeded data, with residual segments (computed)"""
    rng = _rng(seed)
    X = [rng.uniform(0.05, 0.95) for _ in range(n)]
    Y = [0.2 + 0.6 * v + rng.gauss(0, 0.08) for v in X]
    mx, my = sum(X) / n, sum(Y) / n
    b = sum((a - mx) * (c - my) for a, c in zip(X, Y)) / sum((a - mx) ** 2 for a in X)
    a0 = my - b * mx
    M = lambda u, v: (x + w * u, y + h - h * v)
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False)
    for u, v in zip(X, Y):
        s += _line(*M(u, v), *M(u, a0 + b * u), _c(fig, "hair"), 0.4)
    s += _line(*M(0, a0), *M(1, a0 + b), _c(fig, "b"), 0.8)
    s += "".join(_circle(*M(u, v), 1.1, _c(fig, color), "none") for u, v in zip(X, Y))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "regression_fit")


def forest_plot(fig, x, y, w, h, *, effects=((0.2, 0.15), (0.35, 0.2), (0.1, 0.25), (0.28, 0.1)), color="a"):
    """per-study effect ± CI with the inverse-variance pooled estimate as a diamond (computed)"""
    k = len(effects)
    lo, hi = -0.4, 0.8
    X = lambda v: x + w * (v - lo) / (hi - lo)
    s = _line(X(0), y, X(0), y + h, _c(fig, "line"), 0.5, "1.5 1.2")
    rowh = h / (k + 1.5)
    for i, (m, se) in enumerate(effects):
        cy = y + rowh * (i + 0.7)
        s += _line(X(m - 1.96 * se), cy, X(m + 1.96 * se), cy, _c(fig, "ink"), 0.5)
        sz = 1.2 + 2.0 * (0.1 / se)
        s += _rect(X(m) - sz / 2, cy - sz / 2, sz, sz, _c(fig, color))
    wts = [1 / se ** 2 for _, se in effects]
    pm = sum(wi * m for wi, (m, _) in zip(wts, effects)) / sum(wts)
    pse = 1 / math.sqrt(sum(wts))
    cy = y + rowh * (k + 0.9)
    s += f'<path d="{_path([(X(pm - 1.96 * pse), cy), (X(pm), cy - 2.4), (X(pm + 1.96 * pse), cy), (X(pm), cy + 2.4)], True)}" fill="{_c(fig, "b")}"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "forest_plot")


def clustered_heatmap(fig, x, y, w, h, *, n=8, seed=3, color="a"):
    """heatmap reordered by single-linkage clustering of rows, with the dendrogram (computed)"""
    rng = _rng(seed)
    proto = [[rng.random() for _ in range(n)] for _ in range(3)]
    D = [[min(1, max(0, proto[i % 3][j] + rng.gauss(0, 0.12))) for j in range(n)] for i in range(n)]
    dist = lambda a, b: math.sqrt(sum((p - q) ** 2 for p, q in zip(a, b)))
    clusters = [([i], 0.0) for i in range(n)]
    merges = []
    while len(clusters) > 1:
        best = None
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                d = min(dist(D[a], D[b]) for a in clusters[i][0] for b in clusters[j][0])
                if best is None or d < best[0]:
                    best = (d, i, j)
        d, i, j = best
        merges.append((clusters[i], clusters[j], d))
        new = (clusters[i][0] + clusters[j][0], d)
        clusters = [c for k, c in enumerate(clusters) if k not in (i, j)] + [new]
    order = clusters[0][0]
    dw = w * 0.25
    cw, ch = (w - dw) / n, h / n
    s = ""
    for r, i in enumerate(order):
        for j in range(n):
            s += _rect(x + dw + j * cw, y + r * ch, cw, ch, mix(_c(fig, color), "#FFFFFF", 1 - D[i][j]))
    dmax = merges[-1][2] or 1
    xof = lambda d: x + dw - 1 - (dw - 2) * d / dmax
    cpos = {(i,): (x + dw - 1, y + (r + 0.5) * ch) for r, i in enumerate(order)}
    for (ca, _), (cb, _), d in merges:
        (xa, ya), (xb, yb) = cpos[tuple(ca)], cpos[tuple(cb)]
        xm = xof(d)
        s += _stroke([(xa, ya), (xm, ya), (xm, yb), (xb, yb)], _c(fig, "line"), 0.45)
        cpos[tuple(ca + cb)] = (xm, (ya + yb) / 2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "clustered_heatmap")


def pie_donut(fig, x, y, w, h, *, parts=(0.45, 0.3, 0.15, 0.1), colors=("a", "b", "c", "frozen"), hole=0.55):
    """donut chart; slices ∝ parts (use only for a few parts of one whole)"""
    cx, cy, R = x + w / 2, y + h / 2, min(w, h) * 0.45
    tot, a0, s = sum(parts), -math.pi / 2, ""
    for p, col in zip(parts, colors):
        a1 = a0 + 2 * math.pi * p / tot
        n = max(4, int(40 * p / tot))
        outer = [(cx + R * math.cos(a0 + (a1 - a0) * i / n), cy + R * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
        inner = [(cx + R * hole * math.cos(a1 - (a1 - a0) * i / n), cy + R * hole * math.sin(a1 - (a1 - a0) * i / n)) for i in range(n + 1)]
        s += _stroke(outer + inner, "#FFFFFF", 0.6, close=True, fill=_fill(fig, col, 0.25))
        a0 = a1
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "pie_donut")


def venn3(fig, x, y, w, h, *, colors=("a", "b", "c")):
    """three-set Venn diagram (all 7 regions present)"""
    cx, cy, r = x + w / 2, y + h / 2 + h * 0.06, min(w, h) * 0.27
    s = ""
    for k, col in enumerate(colors):
        a = -math.pi / 2 + 2 * math.pi * k / 3
        s += f'<circle cx="{cx + r * 0.62 * math.cos(a):.2f}" cy="{cy + r * 0.62 * math.sin(a):.2f}" r="{r:.2f}" fill="{_c(fig, col)}" fill-opacity="0.18" stroke="{_c(fig, col)}" stroke-width="0.6"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "venn3")


def bland_altman(fig, x, y, w, h, *, n=30, seed=10, color="a"):
    """difference vs mean of two measurements, with bias and 95% limits of agreement (computed)"""
    rng = _rng(seed)
    pts = []
    for _ in range(n):
        t = rng.uniform(0.1, 0.9)
        a, b = t + rng.gauss(0, 0.04), t + 0.03 + rng.gauss(0, 0.04)
        pts.append(((a + b) / 2, b - a))
    d = [p[1] for p in pts]
    mu = sum(d) / n
    sd = math.sqrt(sum((v - mu) ** 2 for v in d) / (n - 1))
    Y = lambda v: y + h / 2 - h * v / 0.3
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False) + _line(x, Y(0), x + w, Y(0), _c(fig, "hair"), 0.4)
    s += _line(x, Y(mu), x + w, Y(mu), _c(fig, "b"), 0.6)
    for k in (-1.96, 1.96):
        s += _line(x, Y(mu + k * sd), x + w, Y(mu + k * sd), _c(fig, "b"), 0.5, "1.5 1.2")
    s += "".join(_circle(x + w * m, Y(v), 1.0, _c(fig, color), "none") for m, v in pts)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "bland_altman")


def calibration(fig, x, y, w, h, *, bins=8, color="a"):
    """reliability diagram: accuracy per confidence bin vs the diagonal; gap = miscalibration (synthetic)"""
    s = _rect(x, y, w, h, "none", _c(fig, "line"), 0.5)
    bw = w / bins
    for i in range(bins):
        conf = (i + 0.5) / bins
        acc = conf ** 1.6
        s += _rect(x + i * bw + 0.5, y + h - h * acc, bw - 1, h * acc, _fill(fig, color, 0.35), _c(fig, color), 0.4)
        s += _rect(x + i * bw + 0.5, y + h - h * conf, bw - 1, h * (conf - acc), _fill(fig, "b", 0.75), _c(fig, "b"), 0.3)
    s += _line(x, y + h, x + w, y, _c(fig, "ink"), 0.5, "1.5 1.2")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "calibration")


def pareto_front(fig, x, y, w, h, *, n=30, seed=14, color="a"):
    """trade-off scatter (cost vs quality) with the computed Pareto-optimal set connected"""
    rng = _rng(seed)
    P = [(rng.uniform(0.05, 0.95), 0.0) for _ in range(n)]
    P = [(c, min(0.95, math.sqrt(c) * rng.uniform(0.55, 1.0))) for c, _ in P]
    front = [p for p in P if not any(q[0] <= p[0] and q[1] >= p[1] and q != p for q in P)]
    front.sort()
    M = lambda c, q: (x + w * c, y + h - h * q)
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False)
    s += "".join(_circle(*M(*p), 1.0, _c(fig, "frozen"), "none") for p in P if p not in front)
    s += _stroke([M(*p) for p in front], _c(fig, color), 0.7)
    s += "".join(_circle(*M(*p), 1.4, _c(fig, color), "none") for p in front)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "pareto_front")


def waterfall(fig, x, y, w, h, *, steps=(0.5, 0.15, -0.08, 0.2, -0.05), color="a"):
    """cumulative contribution chart: start, signed increments, total (ablation or cost breakdown)"""
    tot = [0.0]
    for v in steps:
        tot.append(tot[-1] + v)
    top = max(tot) * 1.1
    k = len(steps) + 1
    bw = w / k
    Y = lambda v: y + h - h * v / top
    s = _line(x, y + h, x + w, y + h, _c(fig, "line"), 0.5)
    for i, v in enumerate(steps):
        a, b = tot[i], tot[i + 1]
        col = "a" if i == 0 else ("c" if v >= 0 else "b")
        s += _rect(x + i * bw + 1, Y(max(a, b)), bw - 2, abs(Y(a) - Y(b)), _fill(fig, col, 0.35), _c(fig, col), 0.4)
        s += _line(x + i * bw + bw - 1, Y(b), x + (i + 1) * bw + 1, Y(b), _c(fig, "hair"), 0.4, "1 1")
    s += _rect(x + (k - 1) * bw + 1, Y(tot[-1]), bw - 2, Y(0) - Y(tot[-1]), _c(fig, "ink"))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "waterfall")


def ridgeline(fig, x, y, w, h, *, rows=4, color="a"):
    """stacked density rows shifting with a condition (overlap allowed by design)"""
    s = ""
    for r in range(rows):
        base = y + h * (0.35 + 0.65 * r / rows) + h * 0.1
        mu = -1 + 2 * r / (rows - 1)
        f = lambda t: math.exp(-0.5 * ((t - mu) / 0.45) ** 2) + 0.5 * math.exp(-0.5 * ((t - mu - 1) / 0.3) ** 2)
        pts = [(x + w * i / 80, base - h * 0.32 * f(-2.5 + 5 * i / 80)) for i in range(81)]
        s += _stroke(pts + [(x + w, base), (x, base)], _c(fig, color), 0.5, close=True, fill=_fill(fig, color, 0.85 - 0.15 * r))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "ridgeline")


def slope_chart(fig, x, y, w, h, *, pairs=((0.3, 0.6), (0.5, 0.55), (0.7, 0.4), (0.4, 0.75)), color="a"):
    """paired before / after values; line direction shows change per unit"""
    s = _line(x + w * 0.2, y, x + w * 0.2, y + h, _c(fig, "line"), 0.5) + _line(x + w * 0.8, y, x + w * 0.8, y + h, _c(fig, "line"), 0.5)
    for a, b in pairs:
        col = _c(fig, color) if b > a else _c(fig, "frozen")
        s += _line(x + w * 0.2, y + h - h * a, x + w * 0.8, y + h - h * b, col, 0.7)
        s += _circle(x + w * 0.2, y + h - h * a, 1.3, col, "none") + _circle(x + w * 0.8, y + h - h * b, 1.3, col, "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "slope_chart")


def dumbbell(fig, x, y, w, h, *, pairs=((0.3, 0.55), (0.45, 0.8), (0.2, 0.35), (0.6, 0.7)), colors=("frozen", "a")):
    """two values per row joined by a segment: the gap is the message"""
    rh = h / len(pairs)
    s = ""
    for i, (a, b) in enumerate(pairs):
        cy = y + rh * (i + 0.5)
        s += _line(x, cy, x + w, cy, _c(fig, "hair"), 0.3) + _line(x + w * a, cy, x + w * b, cy, _c(fig, "line"), 1.0)
        s += _circle(x + w * a, cy, 1.7, _c(fig, colors[0]), "none") + _circle(x + w * b, cy, 1.7, _c(fig, colors[1]), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "dumbbell")


# ==========================================================================================
# 11. more neural-network / learning units
# ==========================================================================================


def _op(fig, cx, cy, r, kind, col):
    """circle operator: + (sum), x (product), s (sigmoid), t (tanh) — drawn as paths, no font needed"""
    s = _circle(cx, cy, r, "#FFFFFF", col, 0.5)
    k = r * 0.55
    if kind == "+":
        s += _line(cx - k, cy, cx + k, cy, col, 0.5) + _line(cx, cy - k, cx, cy + k, col, 0.5)
    elif kind == "x":
        s += _line(cx - k * 0.7, cy - k * 0.7, cx + k * 0.7, cy + k * 0.7, col, 0.5) + _line(cx - k * 0.7, cy + k * 0.7, cx + k * 0.7, cy - k * 0.7, col, 0.5)
    elif kind in ("s", "t"):
        s += _curve_icon(cx, cy, k, kind, col)
    return s


def _curve_icon(cx, cy, k, kind, col):
    """tiny σ (sigmoid) or tanh curve used as a gate label without fonts"""
    lo = 0.0 if kind == "s" else -1.0
    f = (lambda t: 1 / (1 + math.exp(-t))) if kind == "s" else math.tanh
    return _stroke(_poly_from_fn(f, cx - k, cy - k, 2 * k, 2 * k, -4, 4, lo, 1, 20), col, 0.45)


def lstm_cell(fig, x, y, w, h, *, color="a"):
    """LSTM cell (colah layout): cell-state highway c on top; gates σ_f, σ_i, tanh, σ_o on the bottom row;
    ⊗ forget, ⊗ input·candidate, ⊕ update, tanh(c) ⊗ σ_o -> h_t"""
    col, ink = _c(fig, color), _c(fig, "ink")
    r = min(w, h) * 0.055
    yt, ym, yg, yb = y + h * 0.2, y + h * 0.46, y + h * 0.66, y + h * 0.9
    gx = [x + w * f for f in (0.2, 0.36, 0.52, 0.68)]
    gw, gh = w * 0.1, h * 0.13
    s = _rect(x + 2, y + h * 0.08, w - 4, h * 0.88, _fill(fig, color, 0.93), col, 0.5, 2)
    s += _arrow(x, yt, x + w, yt, ink, 0.7, 2.4)                       # c_{t-1} -> c_t
    s += _line(x, yb, gx[3], yb, ink, 0.5)                             # [h_{t-1}, x_t] bus
    for g, kind in zip(gx, ("s", "s", "t", "s")):
        s += _line(g, yb, g, yg + gh / 2, ink, 0.45)
        s += _rect(g - gw / 2, yg - gh / 2, gw, gh, _fill(fig, color, 0.45), col, 0.45, 0.8)
        s += _curve_icon(g, yg, min(gw, gh) * 0.32, kind, ink)
    s += _line(gx[0], yg - gh / 2, gx[0], yt + r, ink, 0.45) + _op(fig, gx[0], yt, r, "x", ink)           # forget
    mi = (gx[1] + gx[2]) / 2
    s += _stroke([(gx[1], yg - gh / 2), (gx[1], ym), (mi - r, ym)], ink, 0.45) + _stroke([(gx[2], yg - gh / 2), (gx[2], ym), (mi + r, ym)], ink, 0.45)
    s += _op(fig, mi, ym, r, "x", ink) + _line(mi, ym - r, mi, yt + r, ink, 0.45) + _op(fig, mi, yt, r, "+", ink)
    ox = x + w * 0.84
    s += _stroke([(gx[3], yg - gh / 2), (gx[3], ym), (ox - r, ym)], ink, 0.45) + _op(fig, ox, ym, r, "x", ink)
    s += _line(ox, yt, ox, ym - r, ink, 0.45)
    s += _rect(ox - gw * 0.45, (yt + ym) / 2 - gh * 0.4, gw * 0.9, gh * 0.8, "#FFFFFF", ink, 0.4, 0.8) + _curve_icon(ox, (yt + ym) / 2, gh * 0.3, "t", ink)
    s += _stroke([(ox, ym + r), (ox, yb), (x + w, yb)], ink, 0.5) + _arrowhead(ox, yb, x + w + 0.5, yb, ink, 2.2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "lstm_cell")


def dropout(fig, x, y, w, h, *, sizes=(4, 5, 5, 3), p=0.35, seed=2, color="a"):
    """MLP with dropped units (crossed, edges removed) for one sampled mask"""
    rng = _rng(seed)
    L = len(sizes)
    pos = [[(x + w * (i + 0.5) / L, y + h * (j + 0.5) / n) for j in range(n)] for i, n in enumerate(sizes)]
    keep = [[i in (0, L - 1) or rng.random() > p for _ in range(n)] for i, n in enumerate(sizes)]
    s = ""
    for i in range(L - 1):
        for a, ka in zip(pos[i], keep[i]):
            for b, kb in zip(pos[i + 1], keep[i + 1]):
                if ka and kb:
                    s += _line(*a, *b, _c(fig, "hair"), 0.35)
    r = min(w / L, h / max(sizes)) * 0.22
    for lay, kl in zip(pos, keep):
        for (px, py), k in zip(lay, kl):
            s += _circle(px, py, r, _fill(fig, color) if k else "#FFFFFF", _c(fig, color) if k else _c(fig, "frozen"), 0.5)
            if not k:
                s += _line(px - r, py - r, px + r, py + r, _c(fig, "b"), 0.5) + _line(px - r, py + r, px + r, py - r, _c(fig, "b"), 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "dropout")


def _trap(x0, x1, h0, h1, cy):
    return [(x0, cy - h0 / 2), (x1, cy - h1 / 2), (x1, cy + h1 / 2), (x0, cy + h0 / 2)]


def autoencoder(fig, x, y, w, h, *, color="a", other="b"):
    """encoder trapezoid -> bottleneck code -> decoder trapezoid (widths encode dimensionality)"""
    cy = y + h / 2
    s = _stroke(_trap(x + 2, x + w * 0.42, h * 0.9, h * 0.3, cy), _c(fig, color), 0.5, True, _fill(fig, color))
    s += _rect(x + w * 0.45, cy - h * 0.16, w * 0.1, h * 0.32, _fill(fig, other, 0.5), _c(fig, other), 0.6)
    s += _stroke(_trap(x + w * 0.58, x + w - 2, h * 0.3, h * 0.9, cy), _c(fig, color), 0.5, True, _fill(fig, color))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "autoencoder")


def vae(fig, x, y, w, h, *, color="a", other="b"):
    """encoder -> (μ, σ) -> z = μ + σ ⊙ ε (reparameterisation) -> decoder"""
    cy = y + h / 2
    s = _stroke(_trap(x + 1, x + w * 0.3, h * 0.85, h * 0.4, cy), _c(fig, color), 0.5, True, _fill(fig, color))
    s += _rect(x + w * 0.33, cy - h * 0.3, w * 0.07, h * 0.22, _fill(fig, other, 0.5), _c(fig, other), 0.5)
    s += _rect(x + w * 0.33, cy + h * 0.08, w * 0.07, h * 0.22, _fill(fig, other, 0.75), _c(fig, other), 0.5)
    s += _circle(x + w * 0.5, cy + h * 0.38, 2.2, "#FFFFFF", _c(fig, "muted"), 0.5)  # ε ~ N(0, I)
    s += _arrow(x + w * 0.5, cy + h * 0.38 - 2.2, x + w * 0.5, cy + h * 0.06, _c(fig, "muted"), 0.45, 2)
    s += _line(x + w * 0.4, cy - h * 0.19, x + w * 0.5, cy, _c(fig, "ink"), 0.45) + _line(x + w * 0.4, cy + h * 0.19, x + w * 0.5, cy, _c(fig, "ink"), 0.45)
    s += _rect(x + w * 0.52, cy - h * 0.14, w * 0.07, h * 0.28, _fill(fig, other, 0.3), _c(fig, other), 0.6)
    s += _stroke(_trap(x + w * 0.66, x + w - 1, h * 0.4, h * 0.85, cy), _c(fig, color), 0.5, True, _fill(fig, color))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "vae")


def gan(fig, x, y, w, h, *, color="a", other="b"):
    """noise -> generator -> fake sample; real and fake -> discriminator -> real / fake score"""
    ink = _c(fig, "ink")
    s = _circle(x + 4, y + h * 0.3, 2.5, _fill(fig, "muted", 0.7), _c(fig, "muted"), 0.5)
    s += _stroke(_trap(x + w * 0.14, x + w * 0.36, h * 0.2, h * 0.42, y + h * 0.3), _c(fig, color), 0.5, True, _fill(fig, color))
    s += _rect(x + w * 0.42, y + h * 0.18, w * 0.1, h * 0.24, _fill(fig, color, 0.5), _c(fig, color), 0.5)
    s += _rect(x + w * 0.42, y + h * 0.6, w * 0.1, h * 0.24, _fill(fig, "c", 0.5), _c(fig, "c"), 0.5)
    s += _stroke(_trap(x + w * 0.62, x + w * 0.84, h * 0.55, h * 0.2, y + h * 0.5), _c(fig, other), 0.5, True, _fill(fig, other))
    s += _arrow(x + 6.5, y + h * 0.3, x + w * 0.14, y + h * 0.3, ink, 0.45, 2) + _arrow(x + w * 0.36, y + h * 0.3, x + w * 0.42, y + h * 0.3, ink, 0.45, 2)
    s += _arrow(x + w * 0.52, y + h * 0.3, x + w * 0.62, y + h * 0.42, ink, 0.45, 2) + _arrow(x + w * 0.52, y + h * 0.72, x + w * 0.62, y + h * 0.58, ink, 0.45, 2)
    s += _arrow(x + w * 0.84, y + h * 0.5, x + w - 1, y + h * 0.5, ink, 0.45, 2)
    s += _arrow(x + w * 0.92, y + h * 0.5, x + w * 0.92, y + h * 0.05, _c(fig, other), 0.4, 1.8, "1.2 1")
    s += _line(x + w * 0.92, y + h * 0.05, x + w * 0.25, y + h * 0.05, _c(fig, other), 0.4, "1.2 1") + _arrow(x + w * 0.25, y + h * 0.05, x + w * 0.25, y + h * 0.18, _c(fig, other), 0.4, 1.8, "1.2 1")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "gan")


def rl_loop(fig, x, y, w, h, *, color="a", other="b"):
    """agent–environment loop: action a_t down, state s_{t+1} and reward r_{t+1} back"""
    ink = _c(fig, "ink")
    s = _rect(x + w * 0.3, y + 1, w * 0.4, h * 0.3, _fill(fig, color), _c(fig, color), 0.6, 2)
    s += _rect(x + w * 0.3, y + h * 0.68, w * 0.4, h * 0.3, _fill(fig, other), _c(fig, other), 0.6, 2)
    s += _stroke([(x + w * 0.7, y + h * 0.16), (x + w * 0.9, y + h * 0.16), (x + w * 0.9, y + h * 0.83)], ink, 0.5)
    s += _arrow(x + w * 0.9, y + h * 0.83, x + w * 0.7, y + h * 0.83, ink, 0.5, 2.2)
    for k, dx in enumerate((0.1, 0.18)):
        s += _stroke([(x + w * 0.3, y + h * (0.8 + 0.06 * k)), (x + w * dx, y + h * (0.8 + 0.06 * k)), (x + w * dx, y + h * (0.2 - 0.06 * k))], ink if k == 0 else _c(fig, "c"), 0.5)
        s += _arrow(x + w * dx, y + h * (0.2 - 0.06 * k), x + w * 0.3, y + h * (0.2 - 0.06 * k), ink if k == 0 else _c(fig, "c"), 0.5, 2.2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "rl_loop")


def graph_attention(fig, x, y, w, h, *, k=5, seed=6, color="a"):
    """one node aggregating neighbours; edge width ∝ softmax attention α_ij (computed)"""
    rng = _rng(seed)
    cx, cy, R = x + w / 2, y + h / 2, min(w, h) * 0.4
    sc = [rng.gauss(0, 1) for _ in range(k)]
    z = sum(math.exp(v) for v in sc)
    al = [math.exp(v) / z for v in sc]
    s = ""
    for i, a in enumerate(al):
        th = 2 * math.pi * i / k + 0.3
        px, py = cx + R * math.cos(th), cy + R * 0.85 * math.sin(th)
        s += _arrow(px, py, cx + 4.2 * math.cos(th), cy + 4.2 * math.sin(th), mix(_c(fig, color), "#FFFFFF", 0.7 - 0.7 * a / max(al)), 0.3 + 2.4 * a, 2.0)
        s += _circle(px, py, 2.6, _fill(fig, "frozen", 0.6), _c(fig, "frozen"), 0.5)
    s += _circle(cx, cy, 3.6, _fill(fig, color, 0.3), _c(fig, color), 0.7)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "graph_attention")


def hmm(fig, x, y, w, h, *, T=4, color="a"):
    """hidden Markov chain z_1..z_T (top) emitting observations x_t (shaded, bottom)"""
    r = min(w / (T * 3), h / 6)
    s = ""
    for t in range(T):
        cx = x + w * (t + 0.5) / T
        s += _circle(cx, y + h * 0.28, r, "#FFFFFF", _c(fig, color), 0.6)
        s += _circle(cx, y + h * 0.75, r, _fill(fig, "frozen", 0.5), _c(fig, "ink"), 0.6)
        s += _arrow(cx, y + h * 0.28 + r, cx, y + h * 0.75 - r, _c(fig, "ink"), 0.45, 2)
        if t < T - 1:
            s += _arrow(cx + r, y + h * 0.28, x + w * (t + 1.5) / T - r, y + h * 0.28, _c(fig, color), 0.5, 2.2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "hmm")


def patch_embedding(fig, x, y, w, h, *, g=3, color="a"):
    """image split into g x g patches, flattened into a token sequence (ViT patchify)"""
    sz = min(h - 2, w * 0.38)
    s = ""
    rng = _rng(31)
    cell = sz / g
    for i in range(g):
        for j in range(g):
            t = 0.35 + 0.5 * rng.random()
            s += _rect(x + 1 + j * cell, y + 1 + i * cell, cell, cell, _fill(fig, color, t), "#FFFFFF", 0.6)
    tw = (w - sz - 10) / (g * g)
    for k in range(g * g):
        i, j = divmod(k, g)
        s += _rect(x + sz + 8 + k * tw, y + h / 2 - tw * 0.9, tw - 0.6, tw * 1.8, _fill(fig, color, 0.55), _c(fig, color), 0.35)
    s += _arrow(x + sz + 2, y + h / 2, x + sz + 7, y + h / 2, _c(fig, "ink"), 0.5, 2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "patch_embedding")


def mixture_of_experts(fig, x, y, w, h, *, experts=4, scores=(0.55, 0.05, 0.3, 0.1), top_k=2, color="a",
                       router_color="b", token_color=None):
    """token -> router -> top-k experts (solid, line width = gate weight) others idle (dashed) -> weighted sum.
    token_color=None draws the token as data (white, ink edge) rather than in a parameter colour."""
    ink = _c(fig, "ink")
    ranked = sorted(range(experts), key=lambda i: -scores[i])[:top_k]
    cy = y + h / 2
    s = (_rect(x + 1, cy - 3, 6, 6, "#FFFFFF", ink, 0.5) if token_color is None
         else _rect(x + 1, cy - 3, 6, 6, _fill(fig, token_color), _c(fig, token_color), 0.5))
    s += f'<path d="{_path([(x + w * 0.18, cy - h * 0.18), (x + w * 0.28, cy - h * 0.1), (x + w * 0.28, cy + h * 0.1), (x + w * 0.18, cy + h * 0.18)], True)}" fill="{_fill(fig, router_color)}" stroke="{_c(fig, router_color)}" stroke-width="0.5"/>'
    s += _arrow(x + 7, cy, x + w * 0.18, cy, ink, 0.45, 2)
    eh = h / experts
    for i in range(experts):
        ey = y + eh * (i + 0.5)
        on = i in ranked
        col = _c(fig, color) if on else _c(fig, "frozen")
        s += _line(x + w * 0.28, cy, x + w * 0.42, ey, col, 0.3 + 1.6 * scores[i] if on else 0.35, None if on else "1.2 1")
        s += _rect(x + w * 0.42, ey - eh * 0.35, w * 0.22, eh * 0.7, _fill(fig, color, 0.6) if on else "#FFFFFF", col, 0.5, 1)
        if on:
            s += _line(x + w * 0.64, ey, x + w * 0.8, cy, col, 0.3 + 1.6 * scores[i])
    s += _op(fig, x + w * 0.84, cy, 3, "+", ink) + _arrow(x + w * 0.84 + 3, cy, x + w - 1, cy, ink, 0.45, 2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "mixture_of_experts")


def kv_cache(fig, x, y, w, h, *, blocks=6, slots=4, filled=(4, 4, 3, 0, 4, 1), table=(0, 1, 4, 2, 5), color="a"):
    """paged KV cache: physical blocks of fixed slots; a block table maps logical order to physical blocks"""
    bw = (w - 4) / blocks
    s = ""
    for b in range(blocks):
        for k in range(slots):
            on = k < filled[b]
            s += _rect(x + 2 + b * bw, y + h * 0.45 + k * h * 0.13, bw - 2, h * 0.12, _fill(fig, color, 0.4) if on else "#FFFFFF", _c(fig, color) if on else _c(fig, "hair"), 0.4)
    tw = (w - 4) / len(table)
    for i, b in enumerate(table):
        tx = x + 2 + i * tw
        s += _rect(tx, y + 1, tw - 2, h * 0.16, _fill(fig, "b", 0.7), _c(fig, "b"), 0.4)
        s += _line(tx + tw / 2 - 1, y + 1 + h * 0.16, x + 2 + b * bw + bw / 2 - 1, y + h * 0.45, _c(fig, "b"), 0.4)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "kv_cache")


def normalization_axes(fig, x, y, w, h, *, kind="layer", color="a"):
    """N x C x (H·W) cube with the slice a normaliser averages over shaded (batch / layer / instance / group)"""
    d = min(w, h) * 0.25
    bw, bh = w - d - 4, h - d - 4
    ox, oy = x + 2, y + 2 + d
    s = _rect(ox, oy, bw, bh, "#FFFFFF", _c(fig, "line"), 0.5)
    s += _stroke([(ox, oy), (ox + d, oy - d), (ox + d + bw, oy - d), (ox + bw, oy)], _c(fig, "line"), 0.5, True, "#FFFFFF")
    s += _stroke([(ox + bw, oy), (ox + bw + d, oy - d), (ox + bw + d, oy - d + bh), (ox + bw, oy + bh)], _c(fig, "line"), 0.5, True, "#FFFFFF")
    f, c = _fill(fig, color, 0.45), _c(fig, color)
    if kind == "batch":   # one channel, all N and HW
        s += _rect(ox, oy, bw * 0.2, bh, f, c, 0.5)
    elif kind == "instance":
        s += _rect(ox, oy, bw * 0.2, bh * 0.2, f, c, 0.5)
    elif kind == "group":
        s += _rect(ox, oy, bw * 0.5, bh * 0.2, f, c, 0.5)
    else:                 # layer: one sample, all C and HW
        s += _rect(ox, oy, bw, bh * 0.2, f, c, 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, f"norm_{kind}")


def contrastive(fig, x, y, w, h, *, color="a", other="b"):
    """anchor pulled towards its positive, pushed from negatives on the unit hypersphere (2-D slice)"""
    cx, cy, R = x + w / 2, y + h / 2, min(w, h) * 0.42
    s = _circle(cx, cy, R, "none", _c(fig, "hair"), 0.5)
    P = lambda deg: (cx + R * math.cos(math.radians(deg)), cy - R * math.sin(math.radians(deg)))
    a, p = P(70), P(40)
    s += _arrow(*a, a[0] + (p[0] - a[0]) * 0.55, a[1] + (p[1] - a[1]) * 0.55, _c(fig, color), 0.6, 2)
    s += _arrow(*p, p[0] + (a[0] - p[0]) * 0.35, p[1] + (a[1] - p[1]) * 0.35, _c(fig, color), 0.6, 2)
    for deg in (150, 210, 290):
        n = P(deg)
        s += _arrow(*n, n[0] + (n[0] - a[0]) * 0.12, n[1] + (n[1] - a[1]) * 0.12, _c(fig, other), 0.5, 1.8)
        s += _circle(*n, 1.8, _fill(fig, other, 0.4), _c(fig, other), 0.5)
    s += _circle(*a, 2.2, _c(fig, color), "none") + _circle(*p, 1.9, _fill(fig, color, 0.4), _c(fig, color), 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "contrastive")


def distillation(fig, x, y, w, h, *, color="a", other="b"):
    """large teacher (frozen) and small student; soft targets flow teacher -> student loss"""
    s = _stroke(_trap(x + 1, x + w * 0.4, h * 0.6, h * 0.6, y + h * 0.33), _c(fig, "frozen"), 0.5, True, _fill(fig, "frozen", 0.7))
    s += _stroke(_trap(x + w * 0.08, x + w * 0.32, h * 0.28, h * 0.28, y + h * 0.82), _c(fig, color), 0.5, True, _fill(fig, color))
    for k, (cy, col) in enumerate(((y + h * 0.33, "frozen"), (y + h * 0.82, color))):
        for i, p in enumerate((0.6, 0.25, 0.15) if k == 0 else (0.45, 0.35, 0.2)):
            s += _rect(x + w * 0.5 + i * w * 0.07, cy + h * 0.12 - h * 0.3 * p, w * 0.05, h * 0.3 * p, _fill(fig, col, 0.3), _c(fig, col), 0.3)
    s += _arrow(x + w * 0.62, y + h * 0.5, x + w * 0.62, y + h * 0.62, _c(fig, other), 0.5, 2)
    s += _rect(x + w * 0.78, y + h * 0.48, w * 0.2, h * 0.2, _fill(fig, other), _c(fig, other), 0.5, 1)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "distillation")


def unet(fig, x, y, w, h, *, depth=3, color="a"):
    """U-shaped encoder-decoder: resolution falls then rises; skip connections at equal resolution"""
    s = ""
    bw = w / (2 * depth + 1)
    for i in range(depth + 1):
        hh = h * 0.9 * 0.55 ** i
        yy = y + h * 0.05 + (h * 0.9 - hh) * 0.0 + h * 0.18 * i
        for side in ((i,) if i == depth else (i, 2 * depth - i)):
            s += _rect(x + side * bw + 1, yy, bw * (0.45 + 0.15 * i), hh * 0.6 + 2, _fill(fig, color, 0.75 - 0.12 * i), _c(fig, color), 0.45)
        if i < depth:
            s += _arrow(x + i * bw + bw * (0.45 + 0.15 * i) + 1, yy + hh * 0.3, x + (2 * depth - i) * bw + 1, yy + hh * 0.3, _c(fig, "muted"), 0.4, 1.8, "1.2 1")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "unet")


def multi_head(fig, x, y, w, h, *, heads=4, color="a"):
    """d_model split into h heads of d_model/h, each with its own attention map, then concatenated"""
    s = _rect(x + 1, y + h * 0.1, w * 0.1, h * 0.8, _fill(fig, color, 0.6), _c(fig, color), 0.5)
    hh = h * 0.8 / heads
    rng = _rng(17)
    for k in range(heads):
        yy = y + h * 0.1 + k * hh
        s += _line(x + w * 0.11, yy + hh / 2, x + w * 0.22, yy + hh / 2, _c(fig, "hair"), 0.4)
        n = 4
        cs = (hh - 1.5) / n
        for i in range(n):
            for j in range(n):
                s += _rect(x + w * 0.24 + j * cs * 1.6, yy + 0.5 + i * cs, cs * 1.6, cs, mix(_c(fig, ("a", "b", "c", "frozen")[k % 4]), "#FFFFFF", rng.random() * 0.85))
    s += _rect(x + w * 0.86, y + h * 0.1, w * 0.1, h * 0.8, _fill(fig, color, 0.4), _c(fig, color), 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "multi_head")


# ==========================================================================================
# 12. systems / computing
# ==========================================================================================


def memory_hierarchy(fig, x, y, w, h, *, levels=4, color="a"):
    """pyramid: faster and smaller at the top (registers -> cache -> HBM / DRAM -> storage)"""
    s = ""
    for i in range(levels):
        t0, t1 = i / levels, (i + 1) / levels
        s += _stroke([(x + w / 2 - w / 2 * t0, y + h * t0), (x + w / 2 + w / 2 * t0, y + h * t0), (x + w / 2 + w / 2 * t1, y + h * t1), (x + w / 2 - w / 2 * t1, y + h * t1)],
                     "#FFFFFF", 0.8, True, _fill(fig, color, 0.25 + 0.17 * i))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "memory_hierarchy")


def pipeline_parallel(fig, x, y, w, h, *, stages=4, micro=4, color="a"):
    """GPipe-style schedule: forward (light) then backward (dark) micro-batches per stage; idle = bubble"""
    T = 2 * (stages + micro - 1)
    cw, rh = w / T, h / stages
    s = _rect(x, y, w, h, "#FFFFFF", _c(fig, "hair"), 0.4)
    for st in range(stages):
        for m in range(micro):
            for t, t2 in ((st + m, 0.75), (stages + micro - 1 + (stages - 1 - st) + m, 0.25)):
                s += _rect(x + t * cw + 0.3, y + st * rh + 0.5, cw - 0.6, rh - 1, _fill(fig, color, t2), _c(fig, color), 0.3)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "pipeline_parallel")


def network_topology(fig, x, y, w, h, *, kind="ring", n=6, color="a"):
    """communication topology among n devices: ring (all-reduce) or star (parameter server)"""
    cx, cy, R = x + w / 2, y + h / 2, min(w, h) * 0.38
    P = [(cx + R * math.cos(2 * math.pi * k / n - math.pi / 2), cy + R * math.sin(2 * math.pi * k / n - math.pi / 2)) for k in range(n)]
    s = ""
    if kind == "star":
        s += "".join(_line(cx, cy, *p, _c(fig, "line"), 0.5) for p in P) + _rect(cx - 3, cy - 3, 6, 6, _fill(fig, "b"), _c(fig, "b"), 0.6)
    else:
        for k in range(n):
            a, b = P[k], P[(k + 1) % n]
            m = 3.4 / math.hypot(b[0] - a[0], b[1] - a[1])
            s += _arrow(a[0] + (b[0] - a[0]) * m, a[1] + (b[1] - a[1]) * m, b[0] - (b[0] - a[0]) * m, b[1] - (b[1] - a[1]) * m, _c(fig, color), 0.5, 2)
    s += "".join(_rect(px - 2.6, py - 2.2, 5.2, 4.4, _fill(fig, color), _c(fig, color), 0.5, 0.6) for px, py in P)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, f"topology_{kind}")


def queue_fifo(fig, x, y, w, h, *, n=5, filled=3, color="a"):
    """FIFO queue: slots with enqueue (in) and dequeue (out) arrows"""
    cw = (w - 16) / n
    cy = y + h / 2
    s = ""
    for i in range(n):
        s += _rect(x + 8 + i * cw, cy - h * 0.2, cw, h * 0.4, _fill(fig, color, 0.45) if i >= n - filled else "#FFFFFF", _c(fig, color), 0.5)
    s += _arrow(x, cy, x + 7, cy, _c(fig, "ink"), 0.5, 2) + _arrow(x + w - 8, cy, x + w, cy, _c(fig, "ink"), 0.5, 2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "queue")


def database(fig, x, y, w, h, *, color="a"):
    """storage cylinder (dataset, database, KV store)"""
    rw, rh = min(w * 0.35, h * 0.45), min(w, h) * 0.08
    cx, top, bot = x + w / 2, y + h * 0.15, y + h * 0.85
    side = [(cx - rw, top)] + [(cx - rw * math.cos(math.pi * i / 30), bot + rh * math.sin(math.pi * i / 30)) for i in range(31)] + [(cx + rw, top)]
    s = _stroke(side, _c(fig, color), 0.6, True, _fill(fig, color))
    s += f'<ellipse cx="{cx:.2f}" cy="{top:.2f}" rx="{rw:.2f}" ry="{rh:.2f}" fill="{_fill(fig, color, 0.6)}" stroke="{_c(fig, color)}" stroke-width="0.6"/>'
    for t in (0.35, 0.6):
        yy = top + (bot - top) * t
        s += _stroke([(cx - rw * math.cos(math.pi * i / 30), yy + rh * math.sin(math.pi * i / 30)) for i in range(31)], _c(fig, color), 0.4)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "database")


def processor(fig, x, y, w, h, *, cores=(4, 4), color="a"):
    """chip package with pins and a grid of compute units (GPU SMs / CPU cores)"""
    m = min(w, h) * 0.12
    s = ""
    for k in range(6):
        t = (k + 0.5) / 6
        s += _line(x + m + (w - 2 * m) * t, y, x + m + (w - 2 * m) * t, y + m, _c(fig, "line"), 0.6)
        s += _line(x + m + (w - 2 * m) * t, y + h - m, x + m + (w - 2 * m) * t, y + h, _c(fig, "line"), 0.6)
        s += _line(x, y + m + (h - 2 * m) * t, x + m, y + m + (h - 2 * m) * t, _c(fig, "line"), 0.6)
        s += _line(x + w - m, y + m + (h - 2 * m) * t, x + w, y + m + (h - 2 * m) * t, _c(fig, "line"), 0.6)
    s += _rect(x + m, y + m, w - 2 * m, h - 2 * m, "#FFFFFF", _c(fig, "ink"), 0.6, 1)
    r, c = cores
    gw, gh = (w - 2 * m - 4) / c, (h - 2 * m - 4) / r
    for i in range(r):
        for j in range(c):
            s += _rect(x + m + 2 + j * gw + 0.5, y + m + 2 + i * gh + 0.5, gw - 1, gh - 1, _fill(fig, color, 0.6), _c(fig, color), 0.3)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "processor")


def matrix_tiling(fig, x, y, w, h, *, tiles=4, color="a", other="b"):
    """tiled GEMM: C tile (i, j) accumulates A row-panel i x B column-panel j"""
    sz = min((w - 8) / 3, h * 0.9)
    t = sz / tiles
    oy = y + (h - sz) / 2
    s = ""
    for k, ox in enumerate((x, x + sz + 4, x + 2 * sz + 8)):
        s += _rect(ox, oy, sz, sz, "#FFFFFF", _c(fig, "line"), 0.5)
        for i in range(1, tiles):
            s += _line(ox + i * t, oy, ox + i * t, oy + sz, _c(fig, "hair"), 0.3) + _line(ox, oy + i * t, ox + sz, oy + i * t, _c(fig, "hair"), 0.3)
    s += _rect(x, oy + t, sz, t, _fill(fig, color, 0.5), _c(fig, color), 0.5)                 # A row panel
    s += _rect(x + sz + 4 + 2 * t, oy, t, sz, _fill(fig, other, 0.5), _c(fig, other), 0.5)    # B col panel
    s += _rect(x + 2 * sz + 8 + 2 * t, oy + t, t, t, _c(fig, "ink"))                            # C tile
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "matrix_tiling")


def sequence_diagram(fig, x, y, w, h, *, actors=3, msgs=((0, 1), (1, 2), (2, 1), (1, 0)), color="a"):
    """lifelines with time running down; horizontal arrows = messages in order"""
    xs = [x + w * (i + 0.5) / actors for i in range(actors)]
    s = ""
    for ax in xs:
        s += _rect(ax - 5, y, 10, 5, _fill(fig, color), _c(fig, color), 0.5) + _line(ax, y + 5, ax, y + h, _c(fig, "line"), 0.4, "1.5 1.2")
    for k, (a, b) in enumerate(msgs):
        yy = y + 9 + (h - 12) * k / max(1, len(msgs) - 1)
        s += _arrow(xs[a], yy, xs[b], yy, _c(fig, "ink"), 0.5, 2, None if a < b else "1.5 1")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "sequence_diagram")


def flowchart(fig, x, y, w, h, *, color="a"):
    """start (pill) -> process (box) -> decision (diamond) -> yes / no branches"""
    ink = _c(fig, "ink")
    cx = x + w * 0.35
    s = _rect(cx - w * 0.15, y + 1, w * 0.3, h * 0.16, _fill(fig, color, 0.7), _c(fig, color), 0.5, h * 0.08)
    s += _rect(cx - w * 0.17, y + h * 0.3, w * 0.34, h * 0.18, "#FFFFFF", _c(fig, color), 0.5)
    dy = y + h * 0.72
    s += _stroke([(cx, dy - h * 0.13), (cx + w * 0.17, dy), (cx, dy + h * 0.13), (cx - w * 0.17, dy)], _c(fig, "b"), 0.6, True, _fill(fig, "b"))
    s += _arrow(cx, y + 1 + h * 0.16, cx, y + h * 0.3, ink, 0.45, 2) + _arrow(cx, y + h * 0.48, cx, dy - h * 0.13, ink, 0.45, 2)
    s += _arrow(cx + w * 0.17, dy, x + w * 0.75, dy, ink, 0.45, 2) + _rect(x + w * 0.75, dy - h * 0.08, w * 0.22, h * 0.16, "#FFFFFF", _c(fig, color), 0.5)
    s += _stroke([(cx, dy + h * 0.13), (cx, y + h - 1), (x + 2, y + h - 1), (x + 2, y + h * 0.39)], ink, 0.45) + _arrow(x + 2, y + h * 0.39, cx - w * 0.17, y + h * 0.39, ink, 0.45, 2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "flowchart")


def bit_field(fig, x, y, w, h, *, fields=(1, 8, 23), colors=("b", "c", "a")):
    """bit layout of a word (default IEEE-754 float32: sign | exponent | mantissa), widths ∝ bits"""
    tot = sum(fields)
    cy = y + h / 2
    xx = x
    s = ""
    for f, col in zip(fields, colors):
        fw = w * f / tot
        s += _rect(xx, cy - h * 0.18, fw, h * 0.36, _fill(fig, col, 0.6), _c(fig, col), 0.5)
        for b in range(1, f):
            s += _line(xx + fw * b / f, cy + h * 0.1, xx + fw * b / f, cy + h * 0.18, _c(fig, col), 0.25)
        xx += fw
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "bit_field")


# ==========================================================================================
# 13. vision / imaging geometry
# ==========================================================================================


def _scene(fig, x, y, w, h, seed=3):
    """a small synthetic 'image': graded background with two blobs (schematic, not data)"""
    s = _rect(x, y, w, h, _fill(fig, "frozen", 0.85), _c(fig, "line"), 0.4)
    s += f'<ellipse cx="{x + w * 0.32:.2f}" cy="{y + h * 0.58:.2f}" rx="{w * 0.17:.2f}" ry="{h * 0.25:.2f}" fill="{_fill(fig, "c", 0.55)}"/>'
    s += _rect(x + w * 0.58, y + h * 0.2, w * 0.28, h * 0.45, _fill(fig, "b", 0.6), "none", 0, 2)
    return s


def bounding_boxes(fig, x, y, w, h, *, color="a", gt=True):
    """detections: boxes around objects with class colour; gt=True adds one dashed ground-truth box (IoU pair),
    which the caption must define"""
    s = _scene(fig, x, y, w, h)
    s += _rect(x + w * 0.13, y + h * 0.3, w * 0.38, h * 0.56, "none", _c(fig, "c"), 0.8)
    s += _rect(x + w * 0.56, y + h * 0.16, w * 0.32, h * 0.53, "none", _c(fig, "b"), 0.8)
    if gt:
        s += _rect(x + w * 0.6, y + h * 0.22, w * 0.32, h * 0.5, "none", _c(fig, "ink"), 0.5)
    s = s.replace(f'stroke="{_c(fig, "ink")}" stroke-width="0.50"/>', f'stroke="{_c(fig, "ink")}" stroke-width="0.50" stroke-dasharray="1.5 1"/>')
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "bounding_boxes")


def segmentation_mask(fig, x, y, w, h, *, n=12, color="a"):
    """per-pixel labels on a coarse grid next to the image (each cell = one class)"""
    s = _scene(fig, x, y, w * 0.48, h)
    cw, ch = w * 0.48 / n, h / n
    ox = x + w * 0.52
    for i in range(n):
        for j in range(n):
            u, v = (j + 0.5) / n, (i + 0.5) / n
            cls = "c" if ((u - 0.32) / 0.17) ** 2 + ((v - 0.58) / 0.25) ** 2 <= 1 else ("b" if 0.58 <= u <= 0.86 and 0.2 <= v <= 0.65 else "frozen")
            s += _rect(ox + j * cw, y + i * ch, cw, ch, _fill(fig, cls, 0.45 if cls != "frozen" else 0.85))
    s += _rect(ox, y, w * 0.48, h, "none", _c(fig, "line"), 0.4)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "segmentation_mask")


def pinhole_projection(fig, x, y, w, h, *, f=0.3, color="a"):
    """3-D point X projects through the camera centre to x = f·X/Z on the image plane (similar triangles)"""
    cy = y + h / 2
    C = (x + w * 0.25, cy)
    img = x + w * 0.25 + w * f * 0.6
    P = (x + w * 0.95, y + h * 0.12)
    Z = P[0] - C[0]
    p = (img, cy + (P[1] - cy) * (img - C[0]) / Z)
    s = _line(x, cy, x + w, cy, _c(fig, "hair"), 0.4, "1.5 1")
    s += _line(img, y + h * 0.1, img, y + h * 0.9, _c(fig, color), 0.9)
    s += _line(*C, *P, _c(fig, "ink"), 0.45) + _circle(*C, 1.5, _c(fig, "ink"), "none")
    s += _circle(*P, 1.6, _c(fig, "b"), "none") + _circle(*p, 1.4, _c(fig, color), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "pinhole_projection")


def epipolar(fig, x, y, w, h, *, color="a"):
    """two cameras, a 3-D point, its two projections, baseline and the epipolar plane"""
    C1, C2 = (x + w * 0.1, y + h * 0.85), (x + w * 0.9, y + h * 0.85)
    X = (x + w * 0.5, y + h * 0.08)
    s = _stroke([C1, X, C2], _c(fig, color), 0.4, True, _fill(fig, color, 0.9))
    s += _line(*C1, *C2, _c(fig, "ink"), 0.5, "1.5 1")
    for C, sgn in ((C1, 1), (C2, -1)):
        q = (C[0] + (X[0] - C[0]) * 0.35, C[1] + (X[1] - C[1]) * 0.35)
        dx, dy = 0.18 * w * sgn, 0.0
        s += _stroke([(q[0] - 6, q[1] - 5), (q[0] + 6, q[1] - 5 + 3 * sgn), (q[0] + 6, q[1] + 5 + 3 * sgn), (q[0] - 6, q[1] + 5)], _c(fig, "line"), 0.5, True, "#FFFFFF")
        s += _circle(*q, 1.2, _c(fig, "b"), "none") + _circle(*C, 1.4, _c(fig, "ink"), "none")
    s += _circle(*X, 1.6, _c(fig, "b"), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "epipolar")


def optical_flow(fig, x, y, w, h, *, n=7, color="a"):
    """dense motion vectors: rotation about a centre plus translation (computed)"""
    s = _rect(x, y, w, h, "#FFFFFF", _c(fig, "hair"), 0.4)
    for i in range(n):
        for j in range(n):
            px, py = x + w * (j + 0.5) / n, y + h * (i + 0.5) / n
            u, v = -(py - y - h / 2) * 0.12 + 2.0, (px - x - w / 2) * 0.12
            m = math.hypot(u, v)
            s += _arrow(px, py, px + u, py + v, mix(_c(fig, color), "#FFFFFF", max(0, 0.6 - m / 10)), 0.45, 1.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "optical_flow")


def image_pyramid(fig, x, y, w, h, *, levels=4, color="a"):
    """multi-scale pyramid: each level half the resolution (Gaussian / feature pyramid)"""
    s = ""
    xx = x
    for k in range(levels):
        sz = (h - 2) * 0.5 ** k
        n = max(1, 8 >> k)
        s += _rect(xx, y + (h - sz) / 2, sz, sz, _fill(fig, color, 0.5 + 0.1 * k), _c(fig, color), 0.5)
        for i in range(1, n):
            s += _line(xx + sz * i / n, y + (h - sz) / 2, xx + sz * i / n, y + (h + sz) / 2, "#FFFFFF", 0.3)
            s += _line(xx, y + (h - sz) / 2 + sz * i / n, xx + sz, y + (h - sz) / 2 + sz * i / n, "#FFFFFF", 0.3)
        xx += sz + 3
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "image_pyramid")


# ==========================================================================================
# 14. circuit symbols and DSP / control blocks (IEEE / IEC 60617 conventions, as in schemdraw)
# ==========================================================================================


def two_terminal(fig, x, y, w, h, *, kind="resistor", color="ink"):
    """two-terminal element on a horizontal lead: resistor, capacitor, inductor, diode, led, battery,
    source-v, source-i, switch, fuse, ground (IEEE style; IEC resistor = kind='resistor-iec')"""
    col = _c(fig, color)
    cy = y + h / 2
    a, b = x + w * 0.3, x + w * 0.7
    mid = (a + b) / 2
    hh = min(h * 0.3, (b - a) * 0.45)
    s = _line(x + 1, cy, a, cy, col, 0.6) + _line(b, cy, x + w - 1, cy, col, 0.6)
    if kind == "resistor":
        pts = [(a, cy)] + [(a + (b - a) * (k + 0.5) / 6, cy + hh * 0.6 * (1 if k % 2 == 0 else -1)) for k in range(6)] + [(b, cy)]
        s += _stroke(pts, col, 0.6)
    elif kind == "resistor-iec":
        s += _rect(a, cy - hh * 0.45, b - a, hh * 0.9, "#FFFFFF", col, 0.6)
    elif kind == "capacitor":
        s = _line(x + 1, cy, mid - 1.4, cy, col, 0.6) + _line(mid + 1.4, cy, x + w - 1, cy, col, 0.6)
        s += _line(mid - 1.4, cy - hh, mid - 1.4, cy + hh, col, 0.8) + _line(mid + 1.4, cy - hh, mid + 1.4, cy + hh, col, 0.8)
    elif kind == "inductor":
        pts = []
        for k in range(4):
            x0 = a + (b - a) * k / 4
            pts += [(x0 + (b - a) / 8 - (b - a) / 8 * math.cos(math.pi * i / 12), cy - hh * 0.7 * math.sin(math.pi * i / 12)) for i in range(13)]
        s += _stroke(pts, col, 0.6)
    elif kind in ("diode", "led"):
        s += _stroke([(mid - hh * 0.8, cy - hh), (mid + hh * 0.6, cy), (mid - hh * 0.8, cy + hh)], col, 0.6, True, "#FFFFFF" if kind == "diode" else _fill(fig, "a", 0.6))
        s += _line(mid + hh * 0.6, cy - hh, mid + hh * 0.6, cy + hh, col, 0.8) + _line(a, cy, mid - hh * 0.8, cy, col, 0.6) + _line(mid + hh * 0.6, cy, b, cy, col, 0.6)
        if kind == "led":
            for d in (0, 2.4):
                s += _arrow(mid + d, cy - hh - 0.5, mid + d + 3, cy - hh - 3.5, col, 0.4, 1.5)
    elif kind == "battery":
        s = _line(x + 1, cy, mid - 1.4, cy, col, 0.6) + _line(mid + 1.4, cy, x + w - 1, cy, col, 0.6)
        s += _line(mid - 1.4, cy - hh, mid - 1.4, cy + hh, col, 0.8) + _line(mid + 1.4, cy - hh * 0.5, mid + 1.4, cy + hh * 0.5, col, 1.4)
    elif kind in ("source-v", "source-i"):
        r = hh
        s = _line(x + 1, cy, mid - r, cy, col, 0.6) + _line(mid + r, cy, x + w - 1, cy, col, 0.6) + _circle(mid, cy, r, "#FFFFFF", col, 0.6)
        if kind == "source-i":
            s += _arrow(mid - r * 0.6, cy, mid + r * 0.6, cy, col, 0.5, 1.6)
        else:
            s += _stroke([(mid - r * 0.6 + r * 1.2 * i / 20, cy - r * 0.35 * math.sin(2 * math.pi * i / 20)) for i in range(21)], col, 0.5)
    elif kind == "switch":
        s = _line(x + 1, cy, a, cy, col, 0.6) + _line(b, cy, x + w - 1, cy, col, 0.6)
        s += _circle(a, cy, 0.9, "#FFFFFF", col, 0.5) + _circle(b, cy, 0.9, "#FFFFFF", col, 0.5) + _line(a + 0.9, cy, b - 1, cy - hh, col, 0.6)
    elif kind == "fuse":
        s += _rect(a, cy - hh * 0.4, b - a, hh * 0.8, "#FFFFFF", col, 0.6) + _line(a, cy, b, cy, col, 0.5)
    elif kind == "ground":
        s = _line(mid, y + h * 0.15, mid, cy, col, 0.6)
        for k, f in enumerate((1.0, 0.65, 0.3)):
            s += _line(mid - hh * f, cy + k * 2, mid + hh * f, cy + k * 2, col, 0.7)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, kind)


def transistor_npn(fig, x, y, w, h, *, color="ink"):
    """NPN BJT: base, collector, emitter (arrow out of emitter), in a circle"""
    col = _c(fig, color)
    cx, cy, r = x + w / 2, y + h / 2, min(w, h) * 0.32
    s = _circle(cx, cy, r, "#FFFFFF", col, 0.5)
    bx = cx - r * 0.25
    s += _line(x + w * 0.15, cy, bx, cy, col, 0.6) + _line(bx, cy - r * 0.55, bx, cy + r * 0.55, col, 1.0)
    s += _line(bx, cy - r * 0.25, cx + r * 0.45, cy - r * 0.75, col, 0.6) + _line(cx + r * 0.45, cy - r * 0.75, cx + r * 0.45, y + 1, col, 0.6)
    s += _arrow(bx, cy + r * 0.25, cx + r * 0.45, cy + r * 0.75, col, 0.6, 2) + _line(cx + r * 0.45, cy + r * 0.75, cx + r * 0.45, y + h - 1, col, 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "transistor_npn")


def logic_gate(fig, x, y, w, h, *, kind="or", color="ink"):
    """distinctive-shape gates: or, xor, not, nand, nor (and is logic_gate_and)"""
    col = _c(fig, color)
    gx, gw, cy = x + w * 0.25, w * 0.45, y + h / 2
    gh = min(h * 0.7, gw * 1.1)
    s = ""
    if kind == "not":
        s += _stroke([(gx, cy - gh / 2), (gx + gw, cy), (gx, cy + gh / 2)], col, 0.6, True, "#FFFFFF")
        s += _circle(gx + gw + 1.5, cy, 1.5, "#FFFFFF", col, 0.6)
        s += _line(x + 1, cy, gx, cy, col, 0.6) + _line(gx + gw + 3, cy, x + w - 1, cy, col, 0.6)
    else:
        if kind in ("or", "xor", "nor"):
            back = [(gx + gw * 0.25 * math.sin(math.pi * i / 20), cy - gh / 2 + gh * i / 20) for i in range(21)]
            top = [(gx + gw * t, cy - gh / 2 + gh / 2 * t ** 2) for t in [i / 20 for i in range(21)]]
            bot = [(gx + gw * t, cy + gh / 2 - gh / 2 * t ** 2) for t in [i / 20 for i in range(21)]]
            s += _stroke(top + bot[::-1] + back[::-1][1:], col, 0.6, True, "#FFFFFF")
            if kind == "xor":
                s += _stroke([(p[0] - 2, p[1]) for p in back], col, 0.6)
            inx = gx + gw * 0.2
        else:  # nand
            arc = [(gx + gw * 0.5 + gw * 0.5 * math.sin(math.pi * i / 20), cy - gh / 2 * math.cos(math.pi * i / 20)) for i in range(21)]
            s += _stroke([(gx, cy - gh / 2)] + arc + [(gx, cy + gh / 2)], col, 0.6, True, "#FFFFFF")
            inx = gx
        out = gx + gw
        if kind in ("nand", "nor"):
            s += _circle(out + 1.5, cy, 1.5, "#FFFFFF", col, 0.6)
            out += 3
        s += _line(out, cy, x + w - 1, cy, col, 0.6)
        for d in (-gh * 0.25, gh * 0.25):
            s += _line(x + 1, cy + d, inx, cy + d, col, 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, f"gate_{kind}")


def flip_flop(fig, x, y, w, h, *, color="ink"):
    """D flip-flop: box with D, Q, Q̄ pins and the clock triangle (edge-triggered)"""
    col = _c(fig, color)
    bx, by, bw, bh = x + w * 0.25, y + h * 0.1, w * 0.5, h * 0.8
    s = _rect(bx, by, bw, bh, "#FFFFFF", col, 0.6)
    s += _stroke([(bx, by + bh * 0.62), (bx + 3, by + bh * 0.72), (bx, by + bh * 0.82)], col, 0.5)
    for yy in (0.3, 0.72):
        s += _line(x + 1, by + bh * yy, bx, by + bh * yy, col, 0.6)
    for yy in (0.3, 0.72):
        s += _line(bx + bw, by + bh * yy, x + w - 1, by + bh * yy, col, 0.6)
    _raw(fig, s, x, y, w, h)
    _txt(fig, bx + 2, by + bh * 0.3, "D", anchor="start")
    _txt(fig, bx + bw - 2, by + bh * 0.3, "Q", anchor="end")
    return _node(fig, x, y, w, h, "flip_flop")


def mux(fig, x, y, w, h, *, inputs=4, color="ink"):
    """multiplexer trapezoid with a select line"""
    col = _c(fig, color)
    a, b = x + w * 0.35, x + w * 0.65
    s = _stroke([(a, y + 1), (b, y + h * 0.25), (b, y + h * 0.75), (a, y + h - 1)], col, 0.6, True, "#FFFFFF")
    for k in range(inputs):
        yy = y + h * (k + 0.5) / inputs
        s += _line(x + 1, yy, a, yy, col, 0.5)
    s += _line(b, y + h / 2, x + w - 1, y + h / 2, col, 0.6) + _line((a + b) / 2, y + h - 1 - h * 0.12, (a + b) / 2, y + h, col, 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "mux")


def dsp_block(fig, x, y, w, h, *, kind="sum", color="ink", waves="out", leads=True):
    """signal-flow blocks with leads: sum (Σ junction), mult, mixer, delay (z^-1 box), integrator,
    filter (box with response sketch), amp (triangle), adc, dac, antenna, oscillator.
    antenna: waves="out" (transmit, arcs on the right), "in" (receive, arcs on the left), None.
    leads=False drops the horizontal in/out leads, for a chain whose signal wire is drawn once at the spine weight."""
    col = _c(fig, color)
    _lead_line, _lead_arrow = (_line, _arrow) if leads else ((lambda *a, **k: ""), (lambda *a, **k: ""))
    cy, cx = y + h / 2, x + w / 2
    r = min(w, h) * 0.22
    s = ""
    if kind in ("sum", "mult", "mixer"):
        s += _lead_line(x + 1, cy, cx - r, cy, col, 0.6) + _lead_arrow(cx + r, cy, x + w - 1, cy, col, 0.6, 2)
        s += _line(cx, y + h - 1, cx, cy + r, col, 0.6)
        s += _op(fig, cx, cy, r, "+" if kind == "sum" else "x", col)
        if kind == "mixer":
            s += _circle(cx, y + h - 3, 2.2, "#FFFFFF", col, 0.5) + _stroke([(cx - 1.4 + 2.8 * i / 12, y + h - 3 - 0.9 * math.sin(2 * math.pi * i / 12)) for i in range(13)], col, 0.4)
    elif kind in ("delay", "integrator", "filter", "adc", "dac"):
        bw, bh = min(w * 0.45, h * 0.9), min(h * 0.6, w * 0.4)
        s += _lead_line(x + 1, cy, cx - bw / 2, cy, col, 0.6) + _lead_arrow(cx + bw / 2, cy, x + w - 1, cy, col, 0.6, 2)
        if kind in ("adc", "dac"):
            pts = [(cx - bw / 2, cy - bh / 2), (cx + bw / 2 - bh / 2, cy - bh / 2), (cx + bw / 2, cy), (cx + bw / 2 - bh / 2, cy + bh / 2), (cx - bw / 2, cy + bh / 2)]
            if kind == "dac":
                pts = [(2 * cx - px, py) for px, py in pts]
            s += _stroke(pts, col, 0.6, True, "#FFFFFF")
            for k in range(4):  # staircase / ramp icon
                sx = cx - bw * 0.3 + bw * 0.12 * k
                s += _line(sx, cy + bh * 0.2 - bh * 0.12 * k, sx + bw * 0.12, cy + bh * 0.2 - bh * 0.12 * k, col, 0.4)
        else:
            s += _rect(cx - bw / 2, cy - bh / 2, bw, bh, "#FFFFFF", col, 0.6)
            if kind == "filter":
                s += _stroke(_poly_from_fn(lambda t: 1 / math.sqrt(1 + (t / 0.5) ** 8), cx - bw * 0.35, cy - bh * 0.3, bw * 0.7, bh * 0.6, 0, 1, 0, 1.1, 24), col, 0.45)
    if kind == "delay":
        _raw(fig, s, x, y, w, h)
        _txt(fig, cx, cy, "z⁻¹", italic=True, size=fig.floor + 1.5)
        return _node(fig, x, y, w, h, "delay")
    if kind == "integrator":
        _raw(fig, s, x, y, w, h)
        _txt(fig, cx, cy, "∫", size=fig.floor + 2.5)
        return _node(fig, x, y, w, h, "integrator")
    if kind == "amp":
        s += _lead_line(x + 1, cy, cx - r * 1.4, cy, col, 0.6) + _lead_arrow(cx + r * 1.4, cy, x + w - 1, cy, col, 0.6, 2)
        s += _stroke([(cx - r * 1.4, cy - r * 1.4), (cx + r * 1.4, cy), (cx - r * 1.4, cy + r * 1.4)], col, 0.6, True, "#FFFFFF")
    elif kind == "antenna":
        s += _line(cx, y + h - 1, cx, y + h * 0.3, col, 0.6) + _stroke([(cx - r * 1.3, y + 2), (cx, y + h * 0.3), (cx + r * 1.3, y + 2)], col, 0.6, True, "#FFFFFF")
        for k in (1, 2) if waves else ():   # arcs stay inside the unit box: centre beside the dish, radius ≤ the free width
            rr = min(r * 0.55 * k, (w / 2 - r * 1.5) * k / 2.2)
            sg, t0 = (1, 0.0) if waves == "out" else (-1, math.pi)
            s += _stroke([(cx + sg * r * 1.45 + rr * math.cos(t), y + h * 0.22 + rr * math.sin(t)) for t in [t0 - 0.7 + 1.4 * i / 10 for i in range(11)]], col, 0.4)
    elif kind == "oscillator":
        s += _circle(cx, cy, r * 1.3, "#FFFFFF", col, 0.6) + _line(cx + r * 1.3, cy, x + w - 1, cy, col, 0.6)
        s += _stroke([(cx - r * 0.8 + r * 1.6 * i / 20, cy - r * 0.5 * math.sin(2 * math.pi * i / 20)) for i in range(21)], col, 0.5)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, kind)


def feedback_loop(fig, x, y, w, h, *, color="a", plant_color="b"):
    """closed loop: r -> Σ -> controller C (color) -> plant P (plant_color) -> y, with sensor feedback (−) to Σ.
    Use a neutral plant_color when other colours in the figure already encode something else."""
    ink = _c(fig, "ink")
    cy = y + h * 0.38
    r = min(w, h) * 0.08
    sx = x + w * 0.14
    s = _arrow(x, cy, sx - r, cy, ink, 0.5, 2) + _op(fig, sx, cy, r, "+", ink)
    s += _arrow(sx + r, cy, x + w * 0.3, cy, ink, 0.5, 2) + _rect(x + w * 0.3, cy - h * 0.15, w * 0.2, h * 0.3, _fill(fig, color), _c(fig, color), 0.5)
    s += _arrow(x + w * 0.5, cy, x + w * 0.6, cy, ink, 0.5, 2) + _rect(x + w * 0.6, cy - h * 0.15, w * 0.2, h * 0.3, _fill(fig, plant_color), _c(fig, plant_color), 0.5)
    s += _arrow(x + w * 0.8, cy, x + w, cy, ink, 0.5, 2)
    s += _stroke([(x + w * 0.9, cy), (x + w * 0.9, y + h * 0.88), (sx, y + h * 0.88)], ink, 0.5) + _arrow(sx, y + h * 0.88, sx, cy + r, ink, 0.5, 2)
    s += _line(sx - r * 1.9, cy + r * 1.6, sx - r * 1.1, cy + r * 1.6, ink, 0.5)  # minus sign at feedback input
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "feedback_loop")


# ==========================================================================================
# 15. more physics (computed)
# ==========================================================================================


def snell_refraction(fig, x, y, w, h, *, n1=1.0, n2=1.5, theta1=50, color="a"):
    """refraction at an interface: n1 sin θ1 = n2 sin θ2 (θ2 computed), with the reflected ray"""
    cy, cx = y + h / 2, x + w / 2
    t1 = math.radians(theta1)
    t2 = math.asin(min(1, n1 * math.sin(t1) / n2))
    L = min(w, h) * 0.48
    s = _rect(x, cy, w, h / 2, _fill(fig, color, 0.85)) + _line(x, cy, x + w, cy, _c(fig, color), 0.6)
    s += _line(cx, y + 1, cx, y + h - 1, _c(fig, "muted"), 0.4, "1.5 1.2")
    s += _arrow(cx - L * math.sin(t1), cy - L * math.cos(t1), cx, cy, _c(fig, "b"), 0.7, 2.2)
    s += _arrow(cx, cy, cx + L * math.sin(t2), cy + L * math.cos(t2), _c(fig, "b"), 0.7, 2.2)
    s += _arrow(cx, cy, cx + L * 0.7 * math.sin(t1), cy - L * 0.7 * math.cos(t1), _fill(fig, "b", 0.45), 0.45, 1.8)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "snell_refraction")


def double_slit(fig, x, y, w, h, *, slits_d=4.0, width_a=1.0, color="a"):
    """two-slit intensity I(θ) ∝ cos²(π d sinθ/λ) · sinc²(π a sinθ/λ) (computed), with the slit screen"""
    def I(t):
        u = math.pi * width_a * t
        sinc = 1.0 if abs(u) < 1e-9 else math.sin(u) / u
        return math.cos(math.pi * slits_d * t) ** 2 * sinc ** 2
    s = _line(x + 4, y, x + 4, y + h, _c(fig, "ink"), 0.9)
    for d in (-0.1, 0.1):
        s += _line(x + 4, y + h / 2 + d * h - 1, x + 4, y + h / 2 + d * h + 1, "#FFFFFF", 1.4)
    pts = [(x + w * 0.25 + w * 0.7 * I(-1.5 + 3 * i / 200), y + h * i / 200) for i in range(201)]
    s += _line(x + w * 0.25, y, x + w * 0.25, y + h, _c(fig, "line"), 0.5)
    s += _stroke(pts, _c(fig, color), 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "double_slit")


def em_wave(fig, x, y, w, h, *, cycles=2, color="a", other="b"):
    """plane EM wave: E in the vertical plane, B in the oblique plane, in phase, ⊥ each other and to k"""
    cy = y + h / 2
    E = [(x + w * i / 120, cy - h * 0.38 * math.sin(2 * math.pi * cycles * i / 120)) for i in range(121)]
    B = [(x + w * i / 120 + h * 0.22 * math.sin(2 * math.pi * cycles * i / 120) * 0.7, cy + h * 0.22 * math.sin(2 * math.pi * cycles * i / 120) * 0.7) for i in range(121)]
    s = _arrow(x, cy, x + w, cy, _c(fig, "ink"), 0.5, 2.2)
    for i in range(0, 121, 6):
        s += _line(E[i][0], cy, *E[i], _fill(fig, color, 0.5), 0.3) + _line(x + w * i / 120, cy, *B[i], _fill(fig, other, 0.5), 0.3)
    s += _stroke(E, _c(fig, color), 0.7) + _stroke(B, _c(fig, other), 0.7)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "em_wave")


def pendulum(fig, x, y, w, h, *, theta=30, color="a"):
    """simple pendulum: pivot, rod at θ, bob, gravity and tangential restoring force"""
    px, py = x + w / 2, y + 3
    L = h * 0.75
    t = math.radians(theta)
    bx, by = px + L * math.sin(t), py + L * math.cos(t)
    s = _line(px - w * 0.2, py, px + w * 0.2, py, _c(fig, "ink"), 0.8) + _line(px, py, px, py + L, _c(fig, "muted"), 0.4, "1.5 1.2")
    s += _stroke([(px + L * 0.3 * math.sin(t * i / 12), py + L * 0.3 * math.cos(t * i / 12)) for i in range(13)], _c(fig, "muted"), 0.4)
    s += _line(px, py, bx, by, _c(fig, "ink"), 0.6) + _circle(bx, by, 3, _fill(fig, color, 0.4), _c(fig, color), 0.6)
    s += _arrow(bx, by, bx, by + h * 0.2, _c(fig, "b"), 0.5, 2)
    s += _arrow(bx, by, bx - h * 0.15 * math.cos(t), by + h * 0.15 * math.sin(t), _c(fig, "c"), 0.5, 2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "pendulum")


def energy_levels(fig, x, y, w, h, *, levels=5, transitions=((4, 1), (3, 1), (2, 0)), color="a"):
    """hydrogen-like levels E_n ∝ −1/n² (computed spacing) with emission transitions"""
    E = [-1 / (n + 1) ** 2 for n in range(levels)]
    Y = lambda e: y + h - 2 - (h - 4) * (e - E[0]) / (0 - E[0])
    s = "".join(_line(x + w * 0.15, Y(e), x + w * 0.9, Y(e), _c(fig, "ink"), 0.6) for e in E)
    s += _line(x + w * 0.15, Y(0), x + w * 0.9, Y(0), _c(fig, "muted"), 0.4, "1.5 1.2")
    for k, (a, b) in enumerate(transitions):
        tx = x + w * (0.3 + 0.18 * k)
        s += _arrow(tx, Y(E[a]), tx, Y(E[b]), _c(fig, ("b", "a", "c")[k % 3]), 0.6, 2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "energy_levels")


def quantum_well(fig, x, y, w, h, *, states=3, color="a"):
    """infinite square well: E_n ∝ n², ψ_n(x) = sin(nπx/L) drawn on its energy level (computed)"""
    L0, L1 = x + w * 0.15, x + w * 0.85
    s = _line(L0, y, L0, y + h, _c(fig, "ink"), 0.8) + _line(L1, y, L1, y + h, _c(fig, "ink"), 0.8) + _line(L0, y + h - 1, L1, y + h - 1, _c(fig, "ink"), 0.8)
    Emax = states ** 2
    for n in range(1, states + 1):
        yy = y + h - 1 - (h - 6) * (n * n) / (Emax + 0.6)
        s += _line(L0, yy, L1, yy, _c(fig, "hair"), 0.4, "1.5 1")
        amp = (h - 6) / (Emax + 0.6) * 0.9
        s += _stroke([(L0 + (L1 - L0) * i / 60, yy - amp * math.sin(n * math.pi * i / 60)) for i in range(61)], _c(fig, ("a", "b", "c")[(n - 1) % 3]), 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "quantum_well")


def bloch_sphere(fig, x, y, w, h, *, theta=50, phi=40, color="a"):
    """qubit state on the Bloch sphere: |0> north, |1> south, state vector at (θ, φ) (oblique projection)"""
    cx, cy, R = x + w / 2, y + h / 2, min(w, h) * 0.42
    s = _circle(cx, cy, R, "none", _c(fig, "line"), 0.5)
    s += _stroke([(cx + R * math.cos(t), cy + R * 0.3 * math.sin(t)) for t in [math.pi * i / 30 for i in range(31)]], _c(fig, "line"), 0.4)
    s += _stroke([(cx + R * math.cos(t), cy + R * 0.3 * math.sin(t)) for t in [math.pi + math.pi * i / 30 for i in range(31)]], _c(fig, "hair"), 0.4, dash="1.2 1")
    s += _line(cx, cy - R, cx, cy + R, _c(fig, "hair"), 0.4)
    th, ph = math.radians(theta), math.radians(phi)
    vx, vy, vz = math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)
    P = (cx + R * vy, cy - R * vz + R * 0.3 * vx)  # oblique view: x axis toward the viewer
    s += _line(cx, cy, P[0], cy + R * 0.3 * vx, _c(fig, "muted"), 0.4, "1.2 1") + _line(P[0], cy + R * 0.3 * vx, *P, _c(fig, "muted"), 0.4, "1.2 1")
    s += _arrow(cx, cy, *P, _c(fig, color), 0.8, 2.4) + _circle(cx, cy - R, 1.2, _c(fig, "ink"), "none") + _circle(cx, cy + R, 1.2, _c(fig, "ink"), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "bloch_sphere")


def quantum_circuit(fig, x, y, w, h, *, color="a"):
    """two-qubit circuit: H on q0, CNOT (q0 control, q1 target), then measurement — a Bell-state preparation"""
    ink = _c(fig, "ink")
    y0, y1 = y + h * 0.3, y + h * 0.72
    s = _line(x + 2, y0, x + w - 2, y0, ink, 0.5) + _line(x + 2, y1, x + w - 2, y1, ink, 0.5)
    g = min(h * 0.3, w * 0.16)
    s += _rect(x + w * 0.18, y0 - g / 2, g, g, _fill(fig, color, 0.6), _c(fig, color), 0.5)
    cx = x + w * 0.5
    s += _circle(cx, y0, 1.3, ink, "none") + _line(cx, y0, cx, y1 + 2.4, ink, 0.5) + _circle(cx, y1, 2.4, "#FFFFFF", ink, 0.5)
    s += _line(cx - 2.4, y1, cx + 2.4, y1, ink, 0.5)
    for yy in (y0, y1):
        mx = x + w * 0.75
        s += _rect(mx, yy - g / 2, g, g, "#FFFFFF", ink, 0.5)
        s += _stroke([(mx + g * 0.5 + g * 0.32 * math.cos(math.pi - math.pi * i / 12), yy + g * 0.2 - g * 0.32 * math.sin(math.pi * i / 12)) for i in range(13)], ink, 0.4)
        s += _line(mx + g * 0.5, yy + g * 0.2, mx + g * 0.8, yy - g * 0.3, ink, 0.4)
    _raw(fig, s, x, y, w, h)
    _txt(fig, x + w * 0.18 + g / 2, y0, "H")
    return _node(fig, x, y, w, h, "quantum_circuit")


def lattice(fig, x, y, w, h, *, a=(1.0, 0.0), b=(0.45, 0.85), color="a"):
    """2-D Bravais lattice with primitive vectors a, b and the unit cell (computed)"""
    u = min(w, h) / 3.6
    ox, oy = x + w * 0.2, y + h * 0.85
    M = lambda i, j: (ox + u * (i * a[0] + j * b[0]), oy - u * (i * a[1] + j * b[1]))
    s = _stroke([M(0, 0), M(1, 0), M(1, 1), M(0, 1)], _c(fig, color), 0.5, True, _fill(fig, color, 0.8))
    for i in range(-2, 5):
        for j in range(-1, 4):
            px, py = M(i, j)
            if x + 1 < px < x + w - 1 and y + 1 < py < y + h - 1:
                s += _circle(px, py, 1.4, _c(fig, "ink"), "none")
    s += _arrow(*M(0, 0), *M(1, 0), _c(fig, "b"), 0.7, 2) + _arrow(*M(0, 0), *M(0, 1), _c(fig, "b"), 0.7, 2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "lattice")


def feynman(fig, x, y, w, h, *, color="a"):
    """tree-level e⁻e⁺ → γ* → μ⁻μ⁺: fermion lines with charge-flow arrows, photon propagator (wavy), two vertices"""
    ink = _c(fig, "ink")
    v1, v2 = (x + w * 0.33, y + h / 2), (x + w * 0.67, y + h / 2)
    s = ""
    for (a, b) in (((x + 1, y + 2), v1), (v1, (x + 1, y + h - 2)), (v2, (x + w - 1, y + 2)), ((x + w - 1, y + h - 2), v2)):
        s += _line(*a, *b, ink, 0.6)
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        s += _arrowhead(a[0], a[1], m[0] + (b[0] - a[0]) * 0.06, m[1] + (b[1] - a[1]) * 0.06, ink, 2.4)
    s += _stroke(_wavy(*v1, *v2, amp=1.6, waves=4), _c(fig, color), 0.6)
    s += _circle(*v1, 1.2, ink, "none") + _circle(*v2, 1.2, ink, "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "feynman")


def propagators(fig, x, y, w, h):
    """Feynman-diagram line styles: fermion (arrow), photon (wavy), gluon (curly), scalar (dashed), ghost (dotted)"""
    ink = _c(fig, "ink")
    rows = 5
    s = ""
    for k in range(rows):
        yy = y + h * (k + 0.5) / rows
        a, b = x + 2, x + w - 2
        if k == 0:
            s += _line(a, yy, b, yy, ink, 0.6) + _arrowhead(a, yy, (a + b) / 2 + 2, yy, ink, 2.4)
        elif k == 1:
            s += _stroke(_wavy(a, yy, b, yy, amp=1.4, waves=7), ink, 0.6)
        elif k == 2:
            s += _stroke(_coil(a, yy - 1.2, b, yy - 1.2, r=1.2, loops=9), ink, 0.5)
        elif k == 3:
            s += _line(a, yy, b, yy, ink, 0.6, "2.5 1.5")
        else:
            s += _line(a, yy, b, yy, ink, 0.7, "0.6 1.2")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "propagators")


def band_diagram(fig, x, y, w, h, *, gap=0.35, fermi=0.45, color="a"):
    """semiconductor bands: valence band (filled), conduction band, gap E_g and Fermi level E_F"""
    vb, cb = y + h * (0.5 + gap / 2), y + h * (0.5 - gap / 2)
    s = _rect(x + 2, vb, w - 4, y + h - vb - 1, _fill(fig, color, 0.45), _c(fig, color), 0.5)
    s += _rect(x + 2, y + 1, w - 4, cb - y - 1, _fill(fig, color, 0.9), _c(fig, color), 0.5)
    s += _line(x + 2, y + h * (1 - fermi), x + w - 2, y + h * (1 - fermi), _c(fig, "b"), 0.6, "2 1.2")
    s += _arrow(x + w * 0.2, vb, x + w * 0.2, cb, _c(fig, "ink"), 0.5, 2) + _arrow(x + w * 0.2, cb, x + w * 0.2, vb, _c(fig, "ink"), 0.5, 2)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "band_diagram")


# ==========================================================================================
# 16. more chemistry & biology (computed where a law exists)
# ==========================================================================================


def reaction_profile(fig, x, y, w, h, *, ea=0.75, dh=-0.3, cat=0.45, color="a"):
    """energy along the reaction coordinate; catalysed path (lower barrier) dashed; ΔH unchanged"""
    base = 0.35
    f = lambda t, e: base + dh * (0.5 + 0.5 * math.tanh(8 * (t - 0.6))) + (e - base) * math.exp(-((t - 0.5) / 0.12) ** 2)
    s = _axes(x, y, w, h, _c(fig, "line"))
    s += _stroke(_poly_from_fn(lambda t: f(t, ea), x + 2, y + 2, w - 4, h - 4, 0, 1, 0, 1, 120), _c(fig, color), 0.8)
    s += _stroke(_poly_from_fn(lambda t: f(t, cat), x + 2, y + 2, w - 4, h - 4, 0, 1, 0, 1, 120), _c(fig, "b"), 0.6, dash="2 1.2")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "reaction_profile")


def orbitals(fig, x, y, w, h, *, color="a", other="b"):
    """s orbital (sphere) and p_x orbital (two lobes of opposite phase) — schematic iso-surfaces"""
    cy = y + h / 2
    px = x + w * 0.65
    R = min(h * 0.45, w * 0.3)
    s = _line(x + w * 0.4, cy, x + w - 1, cy, _c(fig, "hair"), 0.4, "1.2 1")  # x axis under the lobes
    s += _circle(x + w * 0.16, cy, min(w * 0.12, R * 0.6), _fill(fig, color, 0.6), _c(fig, color), 0.6)
    lobe = lambda sgn: [(px + sgn * R * math.cos(t) ** 3, cy + R * math.cos(t) ** 2 * math.sin(t)) for t in [-math.pi / 2 + math.pi * i / 40 for i in range(41)]]
    s += _stroke(lobe(1), _c(fig, color), 0.6, True, _fill(fig, color, 0.6)) + _stroke(lobe(-1), _c(fig, other), 0.6, True, _fill(fig, other, 0.6))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "orbitals")


def equilibrium(fig, x, y, w, h, *, k_ratio=1.0, color="ink"):
    """reversible reaction harpoons (⇌); arrow lengths can encode the forward / backward rate ratio"""
    col = _c(fig, color)
    cy = y + h / 2
    a, b = x + w * 0.1, x + w * 0.9
    s = _line(a, cy - 1.4, b, cy - 1.4, col, 0.6) + _stroke([(b, cy - 1.4), (b - 3, cy - 3.8)], col, 0.6)
    a2 = b - (b - a) * min(1, 1 / k_ratio)
    s += _line(a2, cy + 1.4, b, cy + 1.4, col, 0.6) + _stroke([(a2, cy + 1.4), (a2 + 3, cy + 3.8)], col, 0.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "equilibrium")


def titration_curve(fig, x, y, w, h, *, ca=0.1, color="a"):
    """strong acid titrated with strong base: pH vs added volume, equivalence point (computed from charge balance)"""
    def pH(v):
        acid, base = ca * 1.0, ca * v
        vol = 1.0 + v
        ex = (acid - base) / vol
        hplus = ex / 2 + math.sqrt(ex * ex / 4 + 1e-14)
        return -math.log10(hplus)
    s = _axes(x, y, w, h, _c(fig, "line"))
    s += _stroke(_poly_from_fn(pH, x, y, w, h, 0, 2, 0, 14, 200), _c(fig, color), 0.8)
    s += _line(x + w / 2, y, x + w / 2, y + h, _c(fig, "muted"), 0.4, "1.5 1.2")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "titration_curve")


def dose_response(fig, x, y, w, h, *, ec50=(0.0, 0.8), hill=1.2, colors=("a", "frozen"), inhibit=False):
    """Hill equation on log dose: E = 1 / (1 + 10^{n (logEC50 − log d)}); EC50 marked (computed).
    inhibit=True draws 1 − E (viability falling with dose; the midpoint is then an IC50)"""
    s = _axes(x, y, w, h, _c(fig, "line"))
    for e, col in zip(ec50, colors):
        f = lambda t, e=e: (lambda v: 1 - v if inhibit else v)(1 / (1 + 10 ** (hill * (e - t))))
        s += _stroke(_poly_from_fn(f, x, y, w, h, -2, 2.5, 0, 1.05, 100), _c(fig, col), 0.8)
        ex = x + w * (e + 2) / 4.5
        s += _line(ex, y + h, ex, y + h - h * 0.5 / 1.05, _c(fig, col), 0.4, "1.2 1")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "dose_response")


def phylogeny(fig, x, y, w, h, *, leaves=6, seed=7, color="a"):
    """rectangular cladogram of a seeded random ultrametric tree: adjacent leaves merge, one merge per step (computed)"""
    rng = _rng(seed)
    nodes = [(i, 0.0) for i in range(leaves)]
    ypos = {i: y + h * (i + 0.5) / leaves for i in range(leaves)}
    xpos = {i: x + w - 2 for i in range(leaves)}
    t, nid = 0.0, leaves
    s = ""
    while len(nodes) > 1:
        t += rng.uniform(0.6, 1.4)
        i = rng.randrange(len(nodes) - 1)
        (a, _), (b, _) = nodes[i], nodes[i + 1]
        xpos[nid] = t
        ypos[nid] = (ypos[a] + ypos[b]) / 2
        nodes[i:i + 2] = [(nid, t)]
        s += f"{a},{b},{nid};"
        nid += 1
    tmax = t
    X = lambda k: x + w - 2 - (w - 6) * (xpos[k] / tmax if k >= leaves else 0)
    out = ""
    for trip in s.strip(";").split(";"):
        a, b, p = map(int, trip.split(","))
        out += _stroke([(X(a), ypos[a]), (X(p), ypos[a]), (X(p), ypos[b]), (X(b), ypos[b])], _c(fig, "ink"), 0.5)
    out += _line(X(nid - 1) - 3, ypos[nid - 1], X(nid - 1), ypos[nid - 1], _c(fig, "ink"), 0.5)
    out += "".join(_circle(x + w - 2, ypos[i], 1.2, _c(fig, color), "none") for i in range(leaves))
    _raw(fig, out, x, y, w, h)
    return _node(fig, x, y, w, h, "phylogeny")


def membrane(fig, x, y, w, h, *, channel=True, color="a"):
    """lipid bilayer (heads and tails) with a transmembrane channel and transported ions"""
    cy = y + h / 2
    n = int(w / 3.2)
    s = ""
    for k in range(n):
        px = x + (k + 0.5) * w / n
        if channel and abs(px - (x + w / 2)) < w * 0.12:
            continue
        for sgn in (-1, 1):
            hy = cy + sgn * h * 0.22
            s += _line(px - 0.5, hy - sgn * 1.2, px - 0.5, cy + sgn * 0.6, _c(fig, "line"), 0.35) + _line(px + 0.5, hy - sgn * 1.2, px + 0.5, cy + sgn * 0.6, _c(fig, "line"), 0.35)
            s += _circle(px, hy, 1.2, _fill(fig, color, 0.5), _c(fig, color), 0.35)
    if channel:
        for sgn in (-1, 1):
            s += _rect(x + w / 2 + sgn * w * 0.07 - w * 0.04, cy - h * 0.3, w * 0.08, h * 0.6, _fill(fig, "c", 0.5), _c(fig, "c"), 0.5, 1.5)
        s += _arrow(x + w / 2, y + 1, x + w / 2, y + h - 1, _c(fig, "b"), 0.5, 2)
        s += _circle(x + w / 2, y + h * 0.15, 1.2, _c(fig, "b"), "none")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "membrane")


def protein_cartoon(fig, x, y, w, h, *, color="a", other="b"):
    """secondary structure cartoon: α-helix (coil), loop, β-strand (broad arrow) — schematic"""
    cy = y + h / 2
    a, b = x + 2, x + w * 0.45
    pts = [(a + (b - a) * i / 80 + 2.2 * math.cos(2 * math.pi * 4 * i / 80), cy - h * 0.25 * math.sin(2 * math.pi * 4 * i / 80)) for i in range(81)]
    s = _stroke(pts, _c(fig, color), 1.2)
    s += _stroke([(b + 2, cy), (b + w * 0.06, cy - h * 0.2), (b + w * 0.12, cy)], _c(fig, "ink"), 0.5)
    sx = b + w * 0.13
    s += f'<path d="{_path([(sx, cy - h * 0.1), (x + w * 0.85, cy - h * 0.1), (x + w * 0.85, cy - h * 0.22), (x + w - 1, cy), (x + w * 0.85, cy + h * 0.22), (x + w * 0.85, cy + h * 0.1), (sx, cy + h * 0.1)], True)}" fill="{_fill(fig, other, 0.5)}" stroke="{_c(fig, other)}" stroke-width="0.5"/>'
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "protein_cartoon")


def gel(fig, x, y, w, h, *, lanes=((1000, 500, 200), (700, 300), (1000, 500, 200), (400,)), ladder=(1500, 1000, 700, 500, 300, 200, 100), color="ink"):
    """electrophoresis gel: band migration ∝ −log(size) (computed), ladder in lane 0"""
    nl = len(lanes) + 1
    lw = w / nl
    Y = lambda bp: y + 3 + (h - 6) * (math.log10(2000) - math.log10(bp)) / (math.log10(2000) - math.log10(80))
    s = _rect(x, y, w, h, _fill(fig, "frozen", 0.7), _c(fig, "line"), 0.4)
    for k in range(nl):
        s += _rect(x + k * lw + lw * 0.2, y + 1, lw * 0.6, 1.5, "#FFFFFF")
        for bp in (ladder if k == 0 else lanes[k - 1]):
            s += _rect(x + k * lw + lw * 0.15, Y(bp) - 0.6, lw * 0.7, 1.2, _c(fig, color) if k else _c(fig, "muted"))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "gel")


def sequence_logo(fig, x, y, w, h, *, cols=((0.7, 0.1, 0.1, 0.1), (0.25, 0.25, 0.25, 0.25), (0.05, 0.85, 0.05, 0.05), (0.1, 0.1, 0.6, 0.2), (0.4, 0.1, 0.1, 0.4)), color="a"):
    """information content per position: stack height = 2 − H (bits), letter height ∝ p · stack (computed);
    letters are drawn as filled bars coloured A/C/G/T — replace with glyph text if the venue allows"""
    pal = ("c", "a", "b", "frozen")
    cw = w / len(cols)
    s = _line(x, y + h, x + w, y + h, _c(fig, "line"), 0.5)
    for i, p in enumerate(cols):
        H = -sum(v * math.log2(v) for v in p if v > 0)
        R = 2 - H
        yy = y + h
        for v, col in sorted(zip(p, pal)):
            hh = h * (R / 2) * v
            s += _rect(x + i * cw + 1, yy - hh, cw - 2, hh, _fill(fig, col, 0.25), "none")
            yy -= hh
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "sequence_logo")


def survival_curve(fig, x, y, w, h, *, n=30, seed=11, hazards=(0.6, 1.1), colors=("a", "frozen")):
    """Kaplan–Meier estimates of seeded exponential survival with censoring ticks (computed)"""
    rng = _rng(seed)
    s = _axes(x, y, w, h, _c(fig, "line"), arrow=False)
    for lam, col in zip(hazards, colors):
        data = []
        for _ in range(n):
            t, c = rng.expovariate(lam), rng.uniform(0.5, 3.0)
            data.append((min(t, c), t <= c))
        data.sort()
        S, at, pts = 1.0, n, [(x, y)]
        for t, ev in data:
            if t > 3:
                break
            px = x + w * t / 3
            if ev:
                pts += [(px, y + h - h * S)]
                S *= (at - 1) / at
                pts += [(px, y + h - h * S)]
            else:
                s += _line(px, y + h - h * S - 1.2, px, y + h - h * S + 1.2, _c(fig, col), 0.4)
            at -= 1
        pts += [(x + w, y + h - h * S)]
        pts[0] = (x, y + h - h * 1.0)
        s += _stroke(pts, _c(fig, col), 0.7)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "survival_curve")


def well_plate(fig, x, y, w, h, *, rows=8, cols=12, seed=2, color="a", layout=None):
    """96-well plate; fill = condition / readout. layout(row, col) -> None (empty well) or (t, colour key) with
    t in [0, 1] the intensity (e.g. dose rank); without a layout the fills are seeded random (a readout map)."""
    rng = _rng(seed)
    s = _rect(x, y, w, h, "#FFFFFF", _c(fig, "line"), 0.5, 2)
    dx, dy = (w - 4) / cols, (h - 4) / rows
    r = min(dx, dy) * 0.38
    for i in range(rows):
        for j in range(cols):
            cell = (rng.random(), color) if layout is None else layout(i, j)
            fill = "#FFFFFF" if cell is None else mix(_c(fig, cell[1]), "#FFFFFF", 0.2 + 0.75 * cell[0])
            s += _circle(x + 2 + (j + 0.5) * dx, y + 2 + (i + 0.5) * dy, r, fill, _c(fig, "hair"), 0.25)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "well_plate")


def plasmid(fig, x, y, w, h, *, features=((0.02, 0.22, "a"), (0.3, 0.38, "b"), (0.5, 0.75, "c"), (0.82, 0.9, "frozen")), color="ink"):
    """circular plasmid map: backbone circle and directional feature arcs (fractions of the sequence)"""
    cx, cy, R = x + w / 2, y + h / 2, min(w, h) * 0.38
    s = _circle(cx, cy, R, "none", _c(fig, color), 0.6)
    for a, b, col in features:
        th = [2 * math.pi * (a + (b - a) * i / 30) - math.pi / 2 for i in range(31)]
        outer = [(cx + (R + 2) * math.cos(t), cy + (R + 2) * math.sin(t)) for t in th[:-3]]
        inner = [(cx + (R - 2) * math.cos(t), cy + (R - 2) * math.sin(t)) for t in th[:-3]][::-1]
        tip = (cx + R * math.cos(th[-1]), cy + R * math.sin(th[-1]))
        s += _stroke(outer + [tip] + inner, _c(fig, col), 0.4, True, _fill(fig, col, 0.4))
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "plasmid")


def regulation_arrows(fig, x, y, w, h, *, color="ink"):
    """SBOL Visual interaction glyphs: stimulation (open head), inhibition (bar), degradation (∅), process (filled), control (diamond)"""
    col = _c(fig, color)
    rows = 5
    s = ""
    for k in range(rows):
        yy = y + h * (k + 0.5) / rows
        a, b = x + 3, x + w - 6
        s += _line(a, yy, b, yy, col, 0.6)
        if k == 0:
            s += _stroke([(b - 2.5, yy - 2.2), (b + 1.5, yy), (b - 2.5, yy + 2.2)], col, 0.6, True, "#FFFFFF")
        elif k == 1:
            s += _line(b + 0.5, yy - 2.6, b + 0.5, yy + 2.6, col, 0.9)
        elif k == 2:
            s += _circle(b + 3, yy, 2.2, "#FFFFFF", col, 0.5) + _line(b + 1.3, yy + 1.8, b + 4.7, yy - 1.8, col, 0.5)
        elif k == 3:
            s += _arrowhead(a, yy, b + 2, yy, col, 3)
        else:
            s += _stroke([(b - 2, yy), (b + 0.5, yy - 2), (b + 3, yy), (b + 0.5, yy + 2)], col, 0.5, True, "#FFFFFF")
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "regulation_arrows")


# ==========================================================================================
# 17. more relations & annotations
# ==========================================================================================


def colorbar(fig, x, y, w, h, *, color="a", diverging=False, steps=24):
    """continuous colour scale (sequential or diverging around a midpoint) with end ticks"""
    s = ""
    bh = h * 0.35
    for i in range(steps):
        t = i / (steps - 1)
        c = (mix(_c(fig, "b"), "#FFFFFF", t * 2) if t < 0.5 else mix(_c(fig, color), "#FFFFFF", 2 - t * 2)) if diverging else mix(_c(fig, color), "#FFFFFF", 0.95 - 0.95 * t)
        s += _rect(x + w * i / steps, y + h / 2 - bh / 2, w / steps + 0.2, bh, c)
    s += _rect(x, y + h / 2 - bh / 2, w, bh, "none", _c(fig, "line"), 0.4)
    for t in (0, 0.5, 1):
        s += _line(x + w * t, y + h / 2 + bh / 2, x + w * t, y + h / 2 + bh / 2 + 1.5, _c(fig, "line"), 0.4)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "colorbar")


def step_badges(fig, x, y, w, h, *, n=3, color="a"):
    """numbered step markers that tie figure regions to steps in the caption or text"""
    r = min(h * 0.3, w / (n * 3))
    s = ""
    for k in range(n):
        cx = x + w * (k + 0.5) / n
        s += _circle(cx, y + h / 2, r, _c(fig, color), "none")
    _raw(fig, s, x, y, w, h)
    for k in range(n):
        _txt(fig, x + w * (k + 0.5) / n, y + h / 2, str(k + 1), color="#FFFFFF", bold=True, bg=_c(fig, color))
    return _node(fig, x, y, w, h, "step_badges")


def ablation_cross(fig, x, y, w, h, *, color="b"):
    """a component removed in an ablation: dashed ghost outline with a cross"""
    s = _rect(x + w * 0.2, y + h * 0.2, w * 0.6, h * 0.6, "#FFFFFF", _c(fig, "frozen"), 0.6, 1.5).replace("/>", ' stroke-dasharray="2 1.2"/>')
    s += _line(x + w * 0.3, y + h * 0.3, x + w * 0.7, y + h * 0.7, _c(fig, color), 0.9) + _line(x + w * 0.3, y + h * 0.7, x + w * 0.7, y + h * 0.3, _c(fig, color), 0.9)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "ablation_cross")


def legend_keys(fig, x, y, w, h, *, keys=(("line", "a"), ("dash", "b"), ("marker", "c"), ("patch", "frozen"))):
    """legend swatches (line, dashed line, marker, patch); labels are added with fig.text"""
    s = ""
    for k, (kind, col) in enumerate(keys):
        yy = y + h * (k + 0.5) / len(keys)
        if kind == "line":
            s += _line(x + 2, yy, x + w * 0.35, yy, _c(fig, col), 0.9)
        elif kind == "dash":
            s += _line(x + 2, yy, x + w * 0.35, yy, _c(fig, col), 0.9, "2 1.2")
        elif kind == "marker":
            s += _circle(x + w * 0.18, yy, 1.6, _c(fig, col), "none")
        else:
            s += _rect(x + 2, yy - 2, w * 0.33, 4, _fill(fig, col, 0.5), _c(fig, col), 0.4)
        s += _line(x + w * 0.45, yy, x + w * 0.95, yy, _c(fig, "hair"), 1.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "legend_keys")


def before_after(fig, x, y, w, h, *, color="a"):
    """paired state change: muted 'before' object → highlighted 'after' object with a transition arrow"""
    s = _rect(x + 1, y + h * 0.25, w * 0.3, h * 0.5, _fill(fig, "frozen", 0.7), _c(fig, "frozen"), 0.5, 1.5)
    s += _rect(x + w * 0.69, y + h * 0.25, w * 0.3, h * 0.5, _fill(fig, color, 0.6), _c(fig, color), 0.7, 1.5)
    s += _arrow(x + w * 0.35, y + h / 2, x + w * 0.65, y + h / 2, _c(fig, "ink"), 0.8, 2.6)
    _raw(fig, s, x, y, w, h)
    return _node(fig, x, y, w, h, "before_after")


# ==========================================================================================
# 18. licensed third-party SVG assets (Bioicons, Health Icons, SBOL Visual) as editable vectors
# ==========================================================================================
import json as _json  # noqa: E402
import os as _os  # noqa: E402
import pathlib as _pl  # noqa: E402

_SKILL = _pl.Path(__file__).resolve().parent.parent
ASSET_INDEX = _SKILL / "vocabulary" / "assets_index.json"


def asset_root() -> _pl.Path:
    """where `assets.py fetch` put the libraries: $PAPER_FIGURE_ASSETS, else ~/.cache/paper-figure/assets"""
    return _pl.Path(_os.environ.get("PAPER_FIGURE_ASSETS") or (_pl.Path.home() / ".cache" / "paper-figure" / "assets"))


_INDEX_CACHE: dict | None = None


def asset_meta(ref: str) -> dict | None:
    global _INDEX_CACHE
    if _INDEX_CACHE is None:
        _INDEX_CACHE = {e["id"]: e for e in _json.loads(ASSET_INDEX.read_text(encoding="utf-8"))["assets"]} if ASSET_INDEX.exists() else {}
    return _INDEX_CACHE.get(ref)


def asset(fig, x, y, w, h, ref, *, recolor=None, align="center", note=True):
    """place a library icon (index id such as 'bioicons:cc-0/Lab_apparatus/…/pipette' or a local .svg path)
    fitted into the box, cleaned into plain editable paths. recolor: palette key or hex for monochrome icons.
    Credits are collected in fig.asset_credits; write them with write_credits(fig, stem)."""
    import svgclean
    meta = asset_meta(ref)
    path = (asset_root() / meta["path"]) if meta else _pl.Path(ref)
    if not path.exists():
        raise FileNotFoundError(f"asset {ref!r} not found at {path}; run `python scripts/assets.py fetch` or set PAPER_FIGURE_ASSETS")
    frag, (vx, vy, vw, vh), notes = svgclean.clean(path.read_text(encoding="utf-8", errors="ignore"),
                                                   recolor=_c(fig, recolor) if recolor else None)
    k = min(w / vw, h / vh)
    ox = x + (w - vw * k) / 2 if align == "center" else x
    oy = y + (h - vh * k) / 2
    _raw(fig, f'<g transform="translate({ox - vx * k:.3f},{oy - vy * k:.3f}) scale({k:.5f})">{frag}</g>', x, y, w, h)
    if not hasattr(fig, "asset_credits"):
        fig.asset_credits = []
    fig.asset_credits.append({"id": ref, "path": str(path), "license": (meta or {}).get("license", "unknown — check before use"),
                              "attribution": (meta or {}).get("attribution", ""), "notes": notes})
    if note and notes:
        print(f"[asset] {ref}: " + "; ".join(notes))
    return _node(fig, x, y, w, h, "asset:" + (meta or {}).get("name", path.stem))


def write_credits(fig, stem) -> _pl.Path | None:
    """write <stem>.credits.md listing every placed asset, its licence and the attribution line to put in the caption
    or acknowledgements (CC BY / BY-SA need it; CC0 does not but provenance is still recorded)."""
    cr = getattr(fig, "asset_credits", [])
    if not cr:
        return None
    out = _pl.Path(str(stem) + ".credits.md")
    seen, lines = set(), ["# Asset credits", "", "| asset | licence | attribution | cleaning notes |", "|---|---|---|---|"]
    for c in cr:
        if c["id"] in seen:
            continue
        seen.add(c["id"])
        lines.append(f"| {c['id']} | {c['license']} | {c['attribution'] or '—'} | {'; '.join(c['notes']) or '—'} |")
    need = sorted({c["attribution"] for c in cr if c["attribution"] and not c["license"].lower().startswith("cc0")})
    if need:
        lines += ["", "Attribution to include (caption or acknowledgements):", ""] + [f"- {a}" for a in need]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


# ------------------------------------------------------------------------------------------
# registry: catalog id -> (function, family)
# ------------------------------------------------------------------------------------------
UNITS = {
    "scalar": (scalar, "math"), "vector": (vector_col, "math"), "matrix": (matrix_heat, "math"),
    "sparse-matrix": (sparse_matrix, "math"), "block-matrix": (block_matrix, "math"), "tensor": (tensor3d, "math"),
    "low-rank": (factor_bars, "math"), "convolution-kernel": (kernel_slide, "math"), "interval": (number_line_interval, "math"),
    "function-curve": (function_curve, "math"), "vector-field": (vector_field, "math"), "surface": (surface3d, "math"),
    "hyperplane": (hyperplane, "math"), "norm-balls": (norm_balls, "math"), "simplex": (simplex, "math"),
    "subspace-projection": (projection, "math"), "angle": (angle_between, "math"), "set-partition": (set_regions, "math"),
    "manifold": (manifold, "math"),
    "histogram": (histogram, "stats"), "cdf": (cdf_curve, "stats"), "box-plot": (box_plot, "stats"), "violin": (violin, "stats"),
    "error-bars": (error_bars, "stats"), "confidence-band": (confidence_band, "stats"), "scatter-clusters": (scatter_clusters, "stats"),
    "line-series": (line_series, "stats"), "grouped-bars": (grouped_bars, "stats"), "stacked-bars": (stacked_bars, "stats"),
    "confusion-matrix": (confusion_matrix, "stats"), "radar": (radar, "stats"), "parallel-coordinates": (parallel_coords, "stats"),
    "flow-sankey": (flow_sankey, "stats"), "timeline": (timeline, "stats"),
    "neuron": (neuron, "nn"), "mlp": (mlp, "nn"), "feature-maps": (feature_maps, "nn"), "pooling": (pooling, "nn"),
    "attention-matrix": (attention_matrix, "nn"), "attention-head": (qkv_head, "nn"), "transformer-block": (transformer_block, "nn"),
    "residual": (residual_add, "nn"), "gate-sigmoid": (gate_sigmoid, "nn"), "router": (router_bars, "nn"),
    "embedding-lookup": (embedding_table, "nn"), "codebook": (codebook, "nn"), "latent-gaussian": (latent_gaussian, "nn"),
    "diffusion-chain": (noise_chain, "nn"), "loss-landscape": (loss_contour, "nn"), "rnn-unrolled": (recurrent_unrolled, "nn"),
    "stem-samples": (stem_samples, "signal"), "spectrum": (spectrum, "signal"), "spectrogram": (spectrogram, "signal"),
    "fir-filter": (fir_tapped_delay, "signal"), "bode": (bode_magnitude, "signal"), "constellation": (constellation, "signal"),
    "window": (window_function, "signal"), "beam-pattern": (beam_pattern, "signal"), "phasor": (phasor, "signal"),
    "timing-diagram": (timing_diagram, "signal"),
    "rc-circuit": (resistor_circuit, "physics"), "op-amp": (opamp, "physics"), "logic-gate": (logic_gate_and, "physics"),
    "thin-lens": (thin_lens, "physics"), "spring-mass": (spring_mass, "physics"), "coordinate-frame": (coord_frame3d, "physics"),
    "camera": (camera_frustum, "physics"), "point-cloud": (point_cloud3d, "physics"), "field-lines": (dipole_field, "physics"),
    "molecule": (molecule_ballstick, "chembio"), "dna": (dna_helix, "chembio"), "cell": (cell_schematic, "chembio"),
    "genetic-parts": (genetic_parts, "chembio"), "neuron-bio": (neuron_bio, "chembio"),
    "tree-hierarchy": (tree_layout, "structure"), "dag": (dag_layers, "structure"), "bipartite": (bipartite, "structure"),
    "state-machine": (state_machine, "structure"),
    "arrow-kinds": (arrow_kinds, "annotation"), "callout": (callout, "annotation"), "zoom-inset": (zoom_inset, "annotation"),
    "scale-bar": (scale_bar, "annotation"), "significance": (significance_bracket, "annotation"), "axis-break": (axis_break, "annotation"),
    "highlight-band": (highlight_band, "annotation"),
}

_P = partial
UNITS.update({
    # math (computed)
    "linear-map": (linear_map, "math"), "roots-of-unity": (roots_of_unity, "math"), "gaussian-2d": (gaussian_2d, "math"),
    "voronoi": (voronoi, "math"), "triangle-mesh": (triangle_mesh, "math"), "convex-hull": (convex_hull, "math"),
    "lp-feasible-region": (lp_region, "math"), "fourier-series": (fourier_series, "math"), "probability-tree": (probability_tree, "math"),
    # statistics
    "roc": (roc_curve, "stats"), "pr-curve": (pr_curve, "stats"), "qq-plot": (qq_plot, "stats"), "density": (density_kde, "stats"),
    "regression": (regression_fit, "stats"), "forest-plot": (forest_plot, "stats"), "clustered-heatmap": (clustered_heatmap, "stats"),
    "donut": (pie_donut, "stats"), "venn3": (venn3, "stats"), "bland-altman": (bland_altman, "stats"), "calibration": (calibration, "stats"),
    "pareto-front": (pareto_front, "stats"), "waterfall": (waterfall, "stats"), "ridgeline": (ridgeline, "stats"),
    "slope-chart": (slope_chart, "stats"), "dumbbell": (dumbbell, "stats"),
    # neural networks / learning
    "lstm-cell": (lstm_cell, "nn"), "dropout": (dropout, "nn"), "autoencoder": (autoencoder, "nn"), "vae": (vae, "nn"), "gan": (gan, "nn"),
    "rl-loop": (rl_loop, "nn"), "graph-attention": (graph_attention, "nn"), "hmm": (hmm, "nn"), "patch-embedding": (patch_embedding, "nn"),
    "mixture-of-experts": (mixture_of_experts, "nn"), "kv-cache": (kv_cache, "nn"), "layer-norm": (_P(normalization_axes, kind="layer"), "nn"),
    "batch-norm": (_P(normalization_axes, kind="batch"), "nn"), "contrastive": (contrastive, "nn"), "distillation": (distillation, "nn"),
    "unet": (unet, "nn"), "multi-head": (multi_head, "nn"),
    # systems / computing
    "memory-hierarchy": (memory_hierarchy, "systems"), "pipeline-parallel": (pipeline_parallel, "systems"),
    "ring-allreduce": (_P(network_topology, kind="ring"), "systems"), "parameter-server": (_P(network_topology, kind="star"), "systems"),
    "queue": (queue_fifo, "systems"), "database": (database, "systems"), "processor": (processor, "systems"),
    "matrix-tiling": (matrix_tiling, "systems"), "sequence-diagram": (sequence_diagram, "systems"), "flowchart": (flowchart, "systems"),
    "bit-field": (bit_field, "systems"),
    # vision / imaging geometry
    "bounding-boxes": (bounding_boxes, "vision"), "segmentation-mask": (segmentation_mask, "vision"),
    "pinhole-projection": (pinhole_projection, "vision"), "epipolar": (epipolar, "vision"), "optical-flow": (optical_flow, "vision"),
    "image-pyramid": (image_pyramid, "vision"),
    # circuits, logic, DSP and control blocks
    "resistor": (_P(two_terminal, kind="resistor"), "circuits"), "resistor-iec": (_P(two_terminal, kind="resistor-iec"), "circuits"),
    "capacitor": (_P(two_terminal, kind="capacitor"), "circuits"), "inductor": (_P(two_terminal, kind="inductor"), "circuits"),
    "diode": (_P(two_terminal, kind="diode"), "circuits"), "led": (_P(two_terminal, kind="led"), "circuits"),
    "battery": (_P(two_terminal, kind="battery"), "circuits"), "voltage-source": (_P(two_terminal, kind="source-v"), "circuits"),
    "current-source": (_P(two_terminal, kind="source-i"), "circuits"), "switch": (_P(two_terminal, kind="switch"), "circuits"),
    "fuse": (_P(two_terminal, kind="fuse"), "circuits"), "ground": (_P(two_terminal, kind="ground"), "circuits"),
    "transistor-npn": (transistor_npn, "circuits"), "logic-or": (_P(logic_gate, kind="or"), "circuits"),
    "logic-xor": (_P(logic_gate, kind="xor"), "circuits"), "logic-not": (_P(logic_gate, kind="not"), "circuits"),
    "logic-nand": (_P(logic_gate, kind="nand"), "circuits"), "flip-flop": (flip_flop, "circuits"), "mux": (mux, "circuits"),
    "summing-junction": (_P(dsp_block, kind="sum"), "circuits"), "multiplier": (_P(dsp_block, kind="mult"), "circuits"),
    "mixer": (_P(dsp_block, kind="mixer"), "circuits"), "unit-delay": (_P(dsp_block, kind="delay"), "circuits"),
    "integrator": (_P(dsp_block, kind="integrator"), "circuits"), "filter-block": (_P(dsp_block, kind="filter"), "circuits"),
    "amplifier": (_P(dsp_block, kind="amp"), "circuits"), "adc": (_P(dsp_block, kind="adc"), "circuits"),
    "dac": (_P(dsp_block, kind="dac"), "circuits"), "antenna": (_P(dsp_block, kind="antenna"), "circuits"),
    "oscillator": (_P(dsp_block, kind="oscillator"), "circuits"), "feedback-loop": (feedback_loop, "circuits"),
    # physics
    "refraction": (snell_refraction, "physics"), "double-slit": (double_slit, "physics"), "em-wave": (em_wave, "physics"),
    "pendulum": (pendulum, "physics"), "energy-levels": (energy_levels, "physics"), "quantum-well": (quantum_well, "physics"),
    "bloch-sphere": (bloch_sphere, "physics"), "quantum-circuit": (quantum_circuit, "physics"), "lattice": (lattice, "physics"),
    "feynman": (feynman, "physics"), "propagators": (propagators, "physics"), "band-diagram": (band_diagram, "physics"),
    # chemistry & biology
    "reaction-profile": (reaction_profile, "chembio"), "orbitals": (orbitals, "chembio"), "equilibrium": (equilibrium, "chembio"),
    "titration": (titration_curve, "chembio"), "dose-response": (dose_response, "chembio"), "phylogeny": (phylogeny, "chembio"),
    "membrane": (membrane, "chembio"), "protein-cartoon": (protein_cartoon, "chembio"), "gel": (gel, "chembio"),
    "sequence-logo": (sequence_logo, "chembio"), "survival-curve": (survival_curve, "chembio"), "well-plate": (well_plate, "chembio"),
    "plasmid": (plasmid, "chembio"), "regulation-arrows": (regulation_arrows, "chembio"),
    # relations & annotations
    "colorbar": (colorbar, "annotation"), "step-badges": (step_badges, "annotation"), "ablation-cross": (ablation_cross, "annotation"),
    "legend-keys": (legend_keys, "annotation"), "before-after": (before_after, "annotation"),
})
