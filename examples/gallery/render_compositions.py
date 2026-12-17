"""Render eight fully detailed compositions built from glyphs.py units (vocabulary/compositions.json lists all 24).

Each figure is drawn at its venue's exact column width, with every quantity computed from a formula or a seeded
synthetic model (labelled 'synthetic' in the figure where a reader could mistake it for data), and exported as
PDF / SVG / PNG and editable PowerPoint. compositions/README.md pairs each figure with a caption and the sentence
in the body text that cites it. Run:  python render_compositions.py   (composition 4 needs the icon libraries: python scripts/assets.py fetch)
"""
import math
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "compositions"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from figkit import Figure, brace, contrast, mix, zone  # noqa: E402
import glyphs as G  # noqa: E402


# ------------------------------------------------------------------ small helpers
def badge(fig, cx, cy, k, color="a", r=4.2):
    G._raw(fig, G._circle(cx, cy, r, G._c(fig, color), "none"), cx - r, cy - r, 2 * r, 2 * r, z=0.6)
    fig.text(cx, cy, str(k), size=fig.floor, bold=True, color="#FFFFFF", anchor="middle", valign="middle", bg=G._c(fig, color))


def arrow(fig, x1, y1, x2, y2, color="ink", w=0.6, dash=None):
    G._raw(fig, G._arrow(x1, y1, x2, y2, G._c(fig, color), w, 2.6, dash), min(x1, x2), min(y1, y2), abs(x2 - x1) + 1, abs(y2 - y1) + 1)


def line(fig, x1, y1, x2, y2, color="hair", w=0.5, dash=None):
    G._raw(fig, G._line(x1, y1, x2, y2, G._c(fig, color), w, dash), min(x1, x2), min(y1, y2), abs(x2 - x1) + 1, abs(y2 - y1) + 1)


def curve(fig, x, y, w, h, f, lo, hi, ylo, yhi, color="a", width=0.8, n=200, dash=None):
    G._raw(fig, G._stroke(G._poly_from_fn(f, x, y, w, h, lo, hi, ylo, yhi, n), G._c(fig, color), width, dash=dash), x, y, w, h)


def lab(fig, x, y, s, **kw):
    # type tiers (principles.md 5.10): labels at body size, notes (muted) one step down; headers use head()
    kw.setdefault("size", "note" if kw.get("color") == "muted" else "label")
    if kw.get("color") in ("a", "b", "c", "d"):   # coloured words: same hue, darkened to 4.5:1 on white
        kw["color"] += ".text"
    fig.text(x, y, s, **kw)


def panel(fig, x, y, k):
    fig.text(x, y, k, size="panel", bold=True, valign="top")


def axes(fig, x, y, w, h):
    """frame tier: axes recede behind the data"""
    G._raw(fig, G._axes(x, y, w, h, G._c(fig, "line"), arrow=False, lw=fig.lw["frame"]), x, y, w, h)


def export(fig, name):
    info = fig.export(OUT / name, strict=False, office=("pptx",))
    G.write_credits(fig, OUT / name)
    print(name, "lint_errors =", info["lint_errors"])


# ================================================================== 1. method overview with tensor shapes (ML)
def c1_method_overview():
    fig = Figure("ieee-2col", height_in=1.72)
    y0 = 40
    # input image
    G._raw(fig, G._scene(fig, 8, y0, 62, 50), 8, y0, 62, 50)
    lab(fig, 39, y0 + 56, "input image", anchor="middle", valign="top")
    lab(fig, 39, y0 + 64, "3×224×224", anchor="middle", valign="top", fam="mono", color="muted")
    # patchify (frozen)
    arrow(fig, 72, y0 + 25, 86, y0 + 25, w=fig.lw["main"])
    G.patch_embedding(fig, 88, y0 + 5, 92, 40, color="frozen")
    lab(fig, 134, y0 + 56, "patchify + project (frozen)", anchor="middle", valign="top")
    lab(fig, 134, y0 + 64, "196×768", anchor="middle", valign="top", fam="mono", color="muted")
    badge(fig, 92, y0 - 2, 1)
    # encoder: L x transformer block
    arrow(fig, 182, y0 + 25, 198, y0 + 25, w=fig.lw["main"])
    G._raw(fig, G._rect(200, y0 - 8, 70, 74, "none", G._c(fig, "a"), 0.5, 3).replace("/>", ' stroke-dasharray="2 1.2"/>'), 200, y0 - 8, 70, 74)
    G.transformer_block(fig, 204, y0 - 2, 62, 62, highlight="MLP")
    lab(fig, 235, y0 + 72, "encoder block × 12", anchor="middle", valign="top")
    badge(fig, 204, y0 - 12, 2)
    # zoom: the MLP sub-layer is replaced by a mixture of experts
    zx, zy, zw, zh = 300, 14, 128, 92
    G._raw(fig, G._rect(zx, zy, zw, zh, G._fill(fig, "a", 0.95), G._c(fig, "a"), fig.lw["focus"], 3), zx, zy, zw, zh, z=0.1)
    mx, mt, mb = 204 + 62 * 0.82, y0 - 2 + 62 * 0.18, y0 - 2 + 62 * 0.32   # corners of the MLP sub-layer being zoomed
    line(fig, mx, mt, zx, zy, "a", fig.lw["hair"], "1.5 1")
    line(fig, mx, mb, zx, zy + zh, "a", fig.lw["hair"], "1.5 1")
    G.mixture_of_experts(fig, zx + 8, zy + 12, zw - 16, zh - 30, router_color="a")
    lab(fig, zx + 6, zy + 4, "MLP → sparse experts (top-2 of 4)", valign="top", bold=True)
    ucy, uh = zy + 12 + (zh - 30) / 2, zh - 30                          # centre line and height of the unit
    lab(fig, zx + 12, ucy + 5, "token", anchor="middle", valign="top", color="muted")
    lab(fig, zx + 8 + (zw - 16) * 0.23, ucy + uh * 0.18 + 2, "router", anchor="middle", valign="top", color="muted")
    lab(fig, zx + zw / 2, zy + zh - 10, "width = gate weight; dashed = idle", anchor="middle", valign="top", color="muted")
    badge(fig, zx + zw - 6, zy - 6, 3)
    # head and output
    arrow(fig, 430, y0 + 25, 444, y0 + 25, w=fig.lw["main"])
    G.bounding_boxes(fig, 446, y0, 64, 50, gt=False)
    lab(fig, 478, y0 + 56, "detections", anchor="middle", valign="top")
    lab(fig, 478, y0 + 64, "N×(4+C)", anchor="middle", valign="top", fam="mono", color="muted")
    badge(fig, 450, y0 - 2, 4)
    # legend for frozen vs trainable
    G._raw(fig, G._rect(8, 6, 8, 5, G._fill(fig, "frozen", 0.6), G._c(fig, "frozen"), 0.4) + G._rect(78, 6, 8, 5, G._fill(fig, "a", 0.6), G._c(fig, "a"), 0.4), 8, 6, 90, 6)
    lab(fig, 19, 8.5, "frozen", valign="middle")
    lab(fig, 89, 8.5, "trained", valign="middle")
    export(fig, "c01_method_overview")


# ================================================================== 2. signal chain with the signal at every stage
def c2_signal_chain():
    fig = Figure("ieee-2col", height_in=2.07)
    fc, f1, f2 = 40.0, 3.0, 5.0
    m = lambda t: math.cos(2 * math.pi * f1 * t) + 0.5 * math.cos(2 * math.pi * f2 * t)
    rf = lambda t: m(t) * math.cos(2 * math.pi * fc * t)
    mixd = lambda t: rf(t) * math.cos(2 * math.pi * fc * t)            # = m/2 + m/2 cos(2π·2fc·t)
    lp = lambda t: m(t) / 2                                             # ideal low-pass keeps the baseband term
    stages = [("antenna", "received RF (×0.25)", lambda t: 0.25 * rf(t), 1.6), ("amplifier", "amplified ×4", rf, 1.6),
              ("mixer", "mixed to baseband", mixd, 1.6), ("filter-block", "low-pass", lp, 0.9), ("adc", "sampled", None, 0.9)]
    cw, x0, by, wy = 92.0, 12.0, 24.0, 64.0
    # focal region: mixing and low-pass filtering are the claim of the caption (down-conversion), so they get the
    # only wash in the figure; everything else stays on white
    zone(fig, x0 + 2 * (cw + 8) - 4, 2, 2 * cw + 8 + 8, wy + 56 + 11, color="a", title="down-conversion")
    # one spine wire at the heaviest tier, from the antenna foot to the output; blocks are drawn without leads and
    # sit on it, with an arrowhead only where the signal enters a block
    wire_y = by + 13
    ink = G._c(fig, "ink")
    G._raw(fig, G._line(x0 + cw / 2, wire_y, x0 + 4 * (cw + 8) + cw - 8, wire_y, ink, fig.lw["main"]), x0, wire_y - 1, 4 * (cw + 8) + cw, 2)
    G._raw(fig, G._arrowhead(x0 + 4 * (cw + 8) + cw - 12, wire_y, x0 + 4 * (cw + 8) + cw - 6, wire_y, ink, 3.4), x0 + 4 * (cw + 8) + cw - 12, wire_y - 2, 6, 4)
    entry = {"amplifier": 0.5 - 0.22 * 1.4 * 26 / (cw - 32), "mixer": 0.5 - 0.22 * 26 / (cw - 32),
             "filter-block": 0.5 - min(0.45, 26 * 0.9 / (cw - 32)) / 2, "adc": 0.5 - min(0.45, 26 * 0.9 / (cw - 32)) / 2}
    # the five scopes are equivalent views of one signal, so they share one strip with hairline dividers
    # (principles.md 5.13: a unified panel instead of a row of separate cards)
    sw = 4 * (cw + 8) + cw
    G._raw(fig, G._rect(x0, wy, sw, 56, "none", G._c(fig, "border"), fig.lw["frame"]), x0, wy, sw, 56)   # no fill: the zone wash runs through
    line(fig, x0, wy + 28, x0 + sw, wy + 28, "hair", fig.lw["hair"])
    for k in range(4):
        line(fig, x0 + k * (cw + 8) + cw + 4, wy + 3, x0 + k * (cw + 8) + cw + 4, wy + 53, "hair", fig.lw["hair"])
    for k, (uid, name, f, lim) in enumerate(stages):
        x = x0 + k * (cw + 8)
        if uid == "antenna":   # mast foot sits on the wire; arcs on the incoming side
            G.dsp_block(fig, x + 16, by - 13 - 1, cw - 32, 28, kind="antenna", waves="in")
        else:
            G.UNITS[uid][0](fig, x + 16, by, cw - 32, 26, leads=False)
            ex = x + 16 + (cw - 32) * entry[uid]
            G._raw(fig, G._arrowhead(ex - 5, wire_y, ex, wire_y, ink, 3.4), ex - 5, wire_y - 2, 5, 4, z=0.6)
        line(fig, x + cw / 2, by + 30, x + cw / 2, wy - 2, "hair", fig.lw["hair"], "1 1")
        if f is not None:
            curve(fig, x + 2, wy + 2, cw - 4, 52, f, 0, 0.5, -lim, lim, "a" if k != 3 else "b", fig.lw["module"], 600)
        else:  # ADC: 16 samples of the filtered signal, Fs = 32 Hz
            s = ""
            for i in range(17):
                t = i / 32
                px, py = x + 2 + (cw - 4) * t / 0.5, wy + 28 - 26 * lp(t) / lim
                s += G._line(px, wy + 28, px, py, G._c(fig, "b"), fig.lw["module"]) + G._circle(px, py, 1.3, G._c(fig, "b"), "none")
            G._raw(fig, s, x, wy, cw, 56)
        lab(fig, x + cw / 2, wy + 59, name, anchor="middle", valign="top")
    lab(fig, x0 + 2 * (cw + 8) + cw / 2 + 5, by + 23, f"LO {fc:.0f} Hz", valign="middle", color="muted")
    lab(fig, x0 + 4 * (cw + 8) + cw - 4, wire_y - 3, "to DSP", anchor="end", valign="bottom", color="muted")
    lab(fig, x0, wy + 72, f"synthetic two-tone message ({f1:.0f} + {f2:.0f} Hz) on a {fc:.0f} Hz carrier; 0–0.5 s shown; sampling 32 Hz; "
        "blue = carrier present, orange = baseband",
        valign="top", color="muted")
    export(fig, "c02_signal_chain")


# ================================================================== 3. ablation ladder: one change per row, result aligned
def c3_ablation():
    fig = Figure("ieee-1col", height_in=2.45)
    comps = ["enc", "mem", "gate", "aux"]
    rows = [("full model", set(), 71.4), ("− memory", {"mem"}, 66.2), ("− gate", {"gate"}, 68.9),
            ("− aux loss", {"aux"}, 70.1), ("baseline", {"mem", "gate", "aux"}, 63.0)]
    sd = [0.3, 0.5, 0.4, 0.3, 0.6]          # synthetic SD over 3 seeds
    # a truncated axis is fine for dots (position encodes the value) but not for bars (length would exaggerate)
    rh, y0 = 25.0, 34.0
    lab(fig, 6, 2, "components (dashed + cross = removed)", valign="top", color="muted")
    lab(fig, 140, 12, "accuracy (%), mean ± SD, 3 seeds", valign="top", color="muted")
    lab(fig, 140, 12 + fig.floor * 1.2, "synthetic", valign="top", color="muted")
    lo, hi = 60.0, 73.0
    X = lambda v: 140 + 58 * (v - lo) / (hi - lo)
    for i, (name, off, acc) in enumerate(rows):
        y = y0 + i * rh
        lab(fig, 6, y + 10, name, valign="middle", bold=(i == 0))
        for j, c in enumerate(comps):
            bx = 50 + j * 22
            if c in off:
                G.ablation_cross(fig, bx - 2, y + 1, 22, 18)
            else:
                G._raw(fig, G._rect(bx + 2, y + 4, 16, 12, G._fill(fig, "a", 0.6), G._c(fig, "a"), 0.5, 1.5), bx, y, 20, 18)
            if i == 0:
                lab(fig, bx + 10, y0 - 3, c, anchor="middle", valign="bottom", fam="mono", color="muted")
        col = "a" if i == 0 else ("frozen" if name == "baseline" else "b")
        cy, ref = y + 10, X(rows[0][2])
        g = G._line(X(lo), cy, X(hi), cy, G._c(fig, "hair"), fig.lw["hair"], "0.6 1.2")  # row guide
        if i:
            g += G._line(X(acc), cy, ref, cy, G._c(fig, col), 1.2)                       # drop from the full model
        e0, e1 = X(acc - sd[i]), X(acc + sd[i])
        g += G._circle(X(acc), cy, 1.9, G._c(fig, col), "#FFFFFF", 0.3)                  # dot first, SD bar on top
        g += G._line(e0, cy, e1, cy, G._c(fig, "ink"), 0.5) + G._line(e0, cy - 2.6, e0, cy + 2.6, G._c(fig, "ink"), 0.5) + G._line(e1, cy - 2.6, e1, cy + 2.6, G._c(fig, "ink"), 0.5)
        G._raw(fig, g, X(lo), y + 4, X(hi) - X(lo), 12)
        delta = "" if i == 0 else " (" + f"{acc - rows[0][2]:+.1f}".replace("-", "−") + ")"
        lab(fig, X(hi) + 3, y + 10, f"{acc:.1f}{delta}", valign="middle")
    line(fig, X(rows[0][2]), y0, X(rows[0][2]), y0 + 5 * rh, "a", 0.5, "1.5 1")
    line(fig, X(lo), y0 + 5 * rh + 2, X(hi), y0 + 5 * rh + 2, "line", fig.lw["frame"])
    for v in (60, 65, 70):  # axis starts at 60: dots, not bars
        line(fig, X(v), y0 + 5 * rh + 2, X(v), y0 + 5 * rh + 4, "line", fig.lw["frame"])
        lab(fig, X(v), y0 + 5 * rh + 5, str(v), anchor="middle", valign="top", size="note")
    export(fig, "c03_ablation_ladder")


# ================================================================== 4. wet-lab protocol to readout (licensed icons + computed curve)
def c4_assay():
    fig = Figure("ieee-2col", height_in=1.75)
    ids = ["bioicons:cc-0/Cell_culture/Marcel_Tisch/CC_dish", "bioicons:cc-by-3.0/Chemistry/Servier/micropipette-multi",
           None, "bioicons:cc-by-3.0/Lab_apparatus/Servier/incubator", None]
    names = ["culture cells", "dose 8 concentrations", "plate: 8 doses × 3 wells", "incubate 48 h", "viability readout"]
    # plate design: rows A–H = dose rank (light → dark); columns 1–3 test compound, 4–6 reference, 12 vehicle control
    def design(i, j):
        if j < 3:
            return ((7 - i) / 7, "a")
        if j < 6:
            return ((7 - i) / 7, "frozen")
        return (0.55, "c") if j == 11 else None
    x, y, cw = 10.0, 26.0, 84.0
    for k, (ref, name) in enumerate(zip(ids, names)):
        cx = x + k * (cw + 18)
        if ref:
            G.asset(fig, cx + 12, y, cw - 24, 56, ref)
        elif k == 2:
            G.well_plate(fig, cx + 2, y + 8, cw - 4, 42, layout=design)
        else:
            G.dose_response(fig, cx + 6, y + 2, cw - 8, 52, inhibit=True)
            lab(fig, cx + 6 + (cw - 8) * 2 / 4.5, y + 56, "IC₅₀", anchor="middle", valign="top", color="a")
            lab(fig, cx + 12, y - 6, "viability", valign="middle", color="muted")
            lab(fig, cx + cw - 2, y + 56, "log dose", anchor="end", valign="top", color="muted")
        badge(fig, cx + 4, y - 6, k + 1)
        lab(fig, cx + cw / 2, y + 66, name, anchor="middle", valign="top")
        if k < 4:
            arrow(fig, cx + cw + 2, y + 28, cx + cw + 16, y + 28, w=fig.lw["main"])
    lab(fig, x, y + 82, "synthetic Hill curves (slope 1.2); blue = test compound, grey = reference; plate columns 1–3 test, 4–6 reference, 12 vehicle (green)", valign="top", color="muted")
    export(fig, "c04_assay_protocol")


# ================================================================== 5. physical setup + theory vs measurement
def c5_double_slit():
    fig = Figure("ieee-1col", height_in=2.53)
    lam, d, a, L = 633e-9, 0.25e-3, 0.06e-3, 1.0     # metres
    # setup geometry (not to scale; labelled)
    sx, sy = 10.0, 20.0
    G._raw(fig, G._rect(sx, sy + 14, 16, 12, G._fill(fig, "b", 0.6), G._c(fig, "b"), 0.5, 1.5), sx, sy + 14, 16, 12)
    lab(fig, sx + 8, sy + 30, "laser", anchor="middle", valign="top")
    line(fig, sx + 16, sy + 20, 62, sy + 20, "b", 0.6)
    G._raw(fig, G._line(62, sy, 62, sy + 40, G._c(fig, "ink"), 1.2), 60, sy, 4, 40)
    for dy in (-3, 3):
        G._raw(fig, G._line(62, sy + 20 + dy - 0.8, 62, sy + 20 + dy + 0.8, "#FFFFFF", 1.6), 60, sy, 4, 40, z=0.4)
    G._raw(fig, G._line(150, sy - 2, 150, sy + 42, G._c(fig, "ink"), 0.8), 148, sy, 4, 44)
    for yy in (sy + 4, sy + 36):
        line(fig, 62, sy + 20, 150, yy, "b", 0.3, "1 1")
    brace(fig, (64, sy + 46), (150, sy + 46), side="below", label="L = 1 m", depth=3)
    lab(fig, 66, sy - 2, "d", valign="bottom", italic=True)
    lab(fig, 152, sy + 20, "screen", valign="middle")
    lab(fig, sx, sy - 10, "setup (not to scale)", valign="top", color="muted")
    # intensity on the screen: theory and a seeded noisy 'measurement'
    px, py, pw, ph = 30.0, 92.0, 210.0, 70.0
    ymax = 12e-3
    def I(yy):
        th = math.atan2(yy, L)
        u = math.pi * a * math.sin(th) / lam
        sinc = 1.0 if abs(u) < 1e-12 else math.sin(u) / u
        return math.cos(math.pi * d * math.sin(th) / lam) ** 2 * sinc ** 2
    env = lambda yy: (lambda u: 1.0 if abs(u) < 1e-12 else (math.sin(u) / u) ** 2)(math.pi * a * math.sin(math.atan2(yy, L)) / lam)
    axes(fig, px, py, pw, ph)
    curve(fig, px, py, pw, ph, env, -ymax, ymax, 0, 1.08, "muted", fig.lw["frame"], 400, "1.5 1")
    curve(fig, px, py, pw, ph, I, -ymax, ymax, 0, 1.08, "a", fig.lw["focus"], 1200)
    rng = random.Random(3)
    s = ""
    for i in range(61):
        yy = -ymax + 2 * ymax * i / 60
        v = I(yy) + rng.gauss(0, 0.03)
        s += G._circle(px + pw * i / 60, py + ph - ph * max(v, 0) / 1.08, 0.9, G._c(fig, "b"), "none")
    G._raw(fig, s, px, py, pw, ph)
    dy = lam * L / d
    x0p = px + pw / 2
    x1p = px + pw * (dy + ymax) / (2 * ymax)
    brace(fig, (x0p, py - 3), (x1p, py - 3), side="above", label=f"Δy = λL/d = {dy * 1e3:.2f} mm", depth=3)
    for k, t in enumerate(("λ = 633 nm, d = 0.25 mm", "a = 0.06 mm (slit width)")):   # parameters in the free space of the setup panel
        lab(fig, 156, sy + 30 + k * 9, t, valign="top", color="muted")
    for v in (-10, -5, 0, 5, 10):
        xv = px + pw * (v * 1e-3 + ymax) / (2 * ymax)
        line(fig, xv, py + ph, xv, py + ph + 2, "line", fig.lw["frame"])
        lab(fig, xv, py + ph + 3, str(v), anchor="middle", valign="top", size="note")
    lab(fig, px + pw / 2, py + ph + 11, "position on screen (mm)", anchor="middle", valign="top")
    lab(fig, px - 3, py, "I/I₀", anchor="end", valign="top")
    for k, (t, col) in enumerate((("theory", "a"), ("single-slit envelope", "muted"), ("measured (synthetic)", "b"))):
        lab(fig, px + pw - 2, py + 4 + k * 10, t, anchor="end", valign="top", color=col, size="label")
    export(fig, "c05_theory_vs_measurement")


# ================================================================== 6. schedules on one shared time axis
def c6_schedules():
    fig = Figure("ieee-2col", height_in=1.75)
    S, unit = 4, 7.0                         # stages; pt per time slot (shared by both rows)
    x0 = 88.0
    for r, M in enumerate((4, 8)):
        y = 14 + r * 46
        T = 2 * (S + M - 1)
        G.pipeline_parallel(fig, x0, y, T * unit, S * 8, stages=S, micro=M)
        bub = (S - 1) / (M + S - 1)
        lab(fig, 6, y + 10, f"M = {M} micro-batches", valign="middle", bold=True)
        lab(fig, 6, y + 20, f"bubble {(S - 1) / (M + S - 1):.0%}", valign="middle", color="b")
        lab(fig, x0 + T * unit + 4, y + 16, f"{T} slots", valign="middle", color="muted")
    lab(fig, x0, 108, "time →  (one slot = one micro-batch pass, forward and backward assumed equal; light = forward, dark = backward; rows = 4 stages)",
        valign="top", color="muted")
    # bubble fraction vs M (closed form) as a small chart on the right
    cx, cy, cw, ch = 330.0, 16.0, 150.0, 66.0
    axes(fig, cx, cy, cw, ch)
    curve(fig, cx, cy, cw, ch, lambda m: (S - 1) / (m + S - 1), 1, 32, 0, 0.8, "b", fig.lw["focus"], 200)
    for M in (4, 8):
        v = (S - 1) / (M + S - 1)
        G._raw(fig, G._circle(cx + cw * (M - 1) / 31, cy + ch - ch * v / 0.8, 1.6, G._c(fig, "b"), "none"), cx, cy, cw, ch)
        lab(fig, cx + cw * (M - 1) / 31 + 3, cy + ch - ch * v / 0.8 - 1, f"M = {M}: {v:.0%}", valign="bottom", color="b")
    for M in (1, 8, 16, 24, 32):
        line(fig, cx + cw * (M - 1) / 31, cy + ch, cx + cw * (M - 1) / 31, cy + ch + 2, "line", fig.lw["frame"])
        lab(fig, cx + cw * (M - 1) / 31, cy + ch + 3, str(M), anchor="middle", valign="top", size="note")
    for v in (0, 0.4, 0.8):
        lab(fig, cx - 3, cy + ch - ch * v / 0.8, f"{v:.1f}", anchor="end", valign="middle", size="note")
    lab(fig, cx + cw / 2, cy + ch + 11, "micro-batches M (S = 4 stages)", anchor="middle", valign="top")
    lab(fig, cx + cw, cy, "bubble = (S−1)/(M+S−1)", anchor="end", valign="top", color="b")
    export(fig, "c06_schedule_comparison")


# ================================================================== 7. one threshold linked across three panels
def c7_threshold():
    fig = Figure("ieee-2col", height_in=2.05)
    dprime, prev, N, tau = 1.5, 0.3, 1000, 0.9
    phi = G._phi
    pdf = lambda z, mu: math.exp(-0.5 * (z - mu) ** 2) / math.sqrt(2 * math.pi)
    # a: score densities with the threshold
    ax, ay, aw, ah = 22.0, 18.0, 170.0, 90.0
    panel(fig, 4, 4, "a")
    axes(fig, ax, ay, aw, ah)
    X = lambda z: ax + aw * (z + 3) / 7.5
    for mu, col in ((0.0, "frozen"), (dprime, "a")):
        pts = G._poly_from_fn(lambda z, mu=mu: pdf(z, mu), ax, ay, aw, ah, -3, 4.5, 0, 0.45, 160)
        G._raw(fig, G._stroke(pts, G._c(fig, col), fig.lw["focus"]), ax, ay, aw, ah)
        tail = [p for p in pts if p[0] >= X(tau)]
        # TP mass (blue) below, FP mass on top. τ lies right of the density crossing, so the FP region sits wholly
        # inside the blue one: its fill is grey composited over that blue, written opaque so PDF and PowerPoint agree
        fp = mix(G._c(fig, "frozen"), G._fill(fig, "a", 0.6), 0.45)
        poly = G._stroke(tail + [(tail[-1][0], ay + ah), (tail[0][0], ay + ah)], "none", 0, True,
                         G._fill(fig, col, 0.6) if col == "a" else fp)
        G._raw(fig, poly, ax, ay, aw, ah, z=0.2 if col == "a" else 0.25)
    line(fig, X(tau), ay, X(tau), ay + ah, "b", fig.lw["main"])
    lab(fig, X(tau) + 2, ay + 2, "τ", valign="top", color="b", italic=True)
    lab(fig, ax + 4, ay + 2, "negatives", valign="top", color="muted")
    lab(fig, ax + aw - 2, ay + 2, "positives", anchor="end", valign="top", color="a")
    lab(fig, ax + aw / 2, ay + ah + 3, "detector score", anchor="middle", valign="top")
    # b: ROC with the operating point of tau
    bx, by, bw = 230.0, 18.0, 90.0
    panel(fig, 208, 4, "b")
    G.roc_curve(fig, bx, by, bw, bw, dprimes=(dprime,), colors=("a",))
    fpr, tpr = 1 - phi(tau), 1 - phi(tau - dprime)
    G._raw(fig, G._circle(bx + bw * fpr, by + bw - bw * tpr, 2.2, G._c(fig, "b"), "#FFFFFF", 0.8), bx, by, bw, bw, z=0.5)
    # two short lines right of the point stay above the chance diagonal (TPR > FPR there)
    for k, t in enumerate((f"τ: TPR {tpr:.2f}", f"FPR {fpr:.2f}")):
        lab(fig, bx + bw * fpr + 4, by + bw - bw * tpr - 4 + k * fig.floor * 1.2, t, valign="top", color="b")
    lab(fig, bx + bw / 2, by + bw + 3, "FPR", anchor="middle", valign="top")
    lab(fig, bx - 3, by + bw / 2, "TPR", anchor="end", valign="middle")
    lab(fig, bx + bw - 3, by + bw - 4, f"AUC {phi(dprime / math.sqrt(2)):.2f}", anchor="end", valign="bottom", color="muted")
    # c: confusion counts at tau (N = 1000, prevalence 0.3)
    P, Nn = N * prev, N * (1 - prev)
    cm = [[round(tpr * P), round((1 - tpr) * P)], [round(fpr * Nn), round((1 - fpr) * Nn)]]
    cx, cy, cs = 404.0, 26.0, 42.0
    panel(fig, 372, 4, "c")
    for i in range(2):
        for j in range(2):
            v = cm[i][j] / max(max(r) for r in cm)
            cell = fig.seq("a", v)   # OKLab sequential ramp: equal count steps read as equal lightness steps
            G._raw(fig, G._rect(cx + j * cs, cy + i * cs, cs, cs, cell, "#FFFFFF", 1.0), cx, cy, 2 * cs, 2 * cs)
            fig.text(cx + j * cs + cs / 2, cy + i * cs + cs / 2, str(cm[i][j]), size="label", anchor="middle", valign="middle",
                     color="#FFFFFF" if contrast("#FFFFFF", cell) >= 4.5 else "ink", bg=cell)
    for k, t in enumerate(("pos", "neg")):
        lab(fig, cx - 3, cy + k * cs + cs / 2, t, anchor="end", valign="middle")
        lab(fig, cx + k * cs + cs / 2, cy - 2, t, anchor="middle", valign="bottom")
    lab(fig, cx + cs, cy + 2 * cs + 3, "predicted at τ", anchor="middle", valign="top")
    lab(fig, cx - 18, cy + cs, "true", anchor="end", valign="middle", color="muted")
    lab(fig, cx + cs, cy + 2 * cs + 12, f"N = {N}, prevalence {prev}", anchor="middle", valign="top", color="muted")
    lab(fig, 4, 136, f"equal-variance Gaussian scores, d′ = {dprime} (synthetic); one τ (orange) sets the cut in a, the point in b and the counts in c",
        valign="top", color="muted")
    export(fig, "c07_threshold_linked_panels")


# ================================================================== 8. block diagram + computed closed-loop response
def c8_control():
    fig = Figure("ieee-1col", height_in=2.45)
    G.feedback_loop(fig, 18, 8, 200, 52, plant_color="frozen")   # orange is taken by ζ = 0.3 below
    for x, y, t in ((14, 26, "r"), (60, 26, "e"), (128, 26, "u"), (212, 26, "y")):
        lab(fig, x, y, t, italic=True, valign="bottom")
    lab(fig, 18 + 200 * 0.4, 8 + 52 * 0.38, "C(s)", anchor="middle", valign="middle")
    lab(fig, 18 + 200 * 0.7, 8 + 52 * 0.38, "P(s)", anchor="middle", valign="middle")
    # step response of a second-order closed loop for two damping ratios (closed form)
    px, py, pw, ph = 28.0, 74.0, 205.0, 80.0
    wn, Tm = 2 * math.pi, 3.0
    axes(fig, px, py, pw, ph)
    for z, col in ((0.3, "b"), (0.7, "a")):
        wd = wn * math.sqrt(1 - z * z)
        f = lambda t, z=z, wd=wd: 1 - math.exp(-z * wn * t) * (math.cos(wd * t) + z / math.sqrt(1 - z * z) * math.sin(wd * t))
        curve(fig, px, py, pw, ph, f, 0, Tm, 0, 1.5, col, fig.lw["focus"], 300)
        os_ = math.exp(-z * math.pi / math.sqrt(1 - z * z))
        tp = math.pi / wd
        xx, yy = px + pw * tp / Tm, py + ph - ph * (1 + os_) / 1.5
        G._raw(fig, G._circle(xx, yy, 1.4, G._c(fig, col), "none"), px, py, pw, ph)
        if z < 0.5:
            lab(fig, xx + 3, yy - 1, f"ζ = {z}: overshoot {os_:.0%}", valign="bottom", color=col)
        else:
            lab(fig, px + pw * 0.45, py + ph - ph * 0.62 / 1.5, f"ζ = {z}: overshoot {os_:.0%}", valign="top", color=col)
    for v in (0.98, 1.02):
        line(fig, px, py + ph - ph * v / 1.5, px + pw, py + ph - ph * v / 1.5, "muted", fig.lw["hair"], "1.2 1")
    lab(fig, px + pw, py + ph - ph * 0.98 / 1.5 + 2, "±2% band", anchor="end", valign="top", color="muted")
    for v in (0, 1, 2, 3):
        line(fig, px + pw * v / Tm, py + ph, px + pw * v / Tm, py + ph + 2, "line", fig.lw["frame"])
        lab(fig, px + pw * v / Tm, py + ph + 3, str(v), anchor="middle", valign="top", size="note")
    lab(fig, px + pw / 2, py + ph + 11, "time (s), ωₙ = 2π rad/s", anchor="middle", valign="top")
    lab(fig, px - 3, py + ph - ph / 1.5, "1", anchor="end", valign="middle")
    lab(fig, px - 3, py, "y(t)", anchor="end", valign="top")
    export(fig, "c08_control_loop_response")


def board(path=HERE / "compositions_board.png", width=2150, gap=40):
    """stack the eight PNGs (at their own print proportions) into one overview image for browsing"""
    from PIL import Image, ImageDraw
    ims = [Image.open(q).convert("RGB") for q in sorted(OUT.glob("c0*.png"))]
    ims = [im.resize((width if im.width > width * 0.6 else im.width * width // 2150,
                      round(im.height * (width if im.width > width * 0.6 else im.width * width // 2150) / im.width))) for im in ims]
    H = sum(im.height for im in ims) + gap * (len(ims) + 1)
    out = Image.new("RGB", (width + 2 * gap, H), "white")
    y, d = gap, ImageDraw.Draw(out)
    for im in ims:
        out.paste(im, (gap, y))
        y += im.height
        d.line([(gap, y + gap // 2), (gap + width, y + gap // 2)], fill=(220, 220, 220), width=2)
        y += gap
    out.save(path)
    print(f"board: {path} ({len(ims)} figures)")


if __name__ == "__main__":
    for fn in (c1_method_overview, c2_signal_chain, c3_ablation, c4_assay, c5_double_slit, c6_schedules, c7_threshold, c8_control):
        fn()
    board()
