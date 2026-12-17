"""Render the three public design cases as editable vector figures (issues #1-#3 demonstrations).

1  matched filter (signal processing): three aligned traces computed from a synthetic chirp in white noise
   (fixed seed; the data are synthetic and labelled so), matched-filter output = correlation with the template.
2  message passing (graph learning): a fixed small graph; panel (a) one round of messages into a centre node,
   panel (b) the receptive field after k = 1, 2, 3 rounds computed by breadth-first search on the same graph.
3  low-rank update and whitening (linear algebra): (a) W (d x d) next to B (d x r) and A (r x d) at true area ratio
   for d = 64, r = 4; (b) a covariance Sigma and M Sigma M^T for M = (lam (Sigma + lam I)^-1)^(1/2), computed.
Each figure exports .svg / .pdf / .png and an editable .pptx. Run from any folder:  python render_cases.py
"""
import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from figkit import Figure, waveform, graph, cov_ellipse, group, brace  # noqa: E402

OUT = HERE / "rendered"
OUT.mkdir(exist_ok=True)


def case_matched_filter():
    rng = np.random.default_rng(7)
    n, L, t0 = 600, 90, 330
    t = np.arange(L)
    s = np.sin(2 * np.pi * (0.02 * t + 0.0009 * t ** 2)) * np.hanning(L)           # template (chirp)
    r = 0.45 * rng.standard_normal(n)
    r[t0:t0 + L] += s                                                                 # received = noise + pulse
    y = np.correlate(r, s, mode="full")[L - 1:L - 1 + n]                              # matched filter output
    thr = 0.6 * y.max()
    fig = Figure("ieee-1col", height_in=1.75)
    X, Wd, H = 66.0, fig.W - 70.0, 26.0
    rows = [("received $r(t)$", r, "line", 8.0), ("template $s(t)$", None, "a", 44.0), ("filter output $y(t)$", y, "line", 80.0)]
    for lab, data, col, y0 in rows:
        fig.text(X - 3, y0 + H / 2, lab, size="small", anchor="end", valign="middle")
    waveform(fig, X, 8.0, Wd, H, r, color="line", width=0.45, baseline=True)
    sx = X + Wd * t0 / n
    waveform(fig, sx, 44.0, Wd * L / n, H, s, color="a", width=0.7, vmin=-1.2, vmax=1.2)
    fig.raw(f'<rect x="{sx:.2f}" y="8" width="{Wd * L / n:.2f}" height="{H:.2f}" fill="{fig.pal["a"]["soft"]}"/>', z=0.1,
            bbox=(sx, 8, sx + Wd * L / n, 8 + H))
    waveform(fig, X, 80.0, Wd, H, y, color="line", width=0.55)
    ty = 80.0 + H - H * (thr - y.min()) / (y.max() - y.min())
    fig.raw(f'<line x1="{X:.2f}" y1="{ty:.2f}" x2="{X + Wd:.2f}" y2="{ty:.2f}" stroke="{fig.pal["err"]["edge"]}" '
            f'stroke-width="0.5" stroke-dasharray="2 1.5"/>', z=0.3, bbox=(X, ty - 1, X + Wd, ty + 1))
    peak = int(np.argmax(y))
    px = X + Wd * peak / n
    fig.raw(f'<line x1="{px:.2f}" y1="8" x2="{px:.2f}" y2="{80 + H:.2f}" stroke="{fig.pal["a"]["edge"]}" stroke-width="0.5" '
            f'stroke-dasharray="1 1.5"/>', z=0.25, bbox=(px - 1, 8, px + 1, 80 + H))
    fig.text(sx - 4, 44.0 + H / 2, "peak of y lines up with\nthe start of the pulse", size="small", color="a.dark",
             anchor="end", valign="middle")
    fig.text(X + Wd, ty - 1.5, "threshold", size="small", color="err.dark", anchor="end")
    fig.text(X, 112.0, "synthetic chirp in white noise (seed 7); y = correlation of r with s", size="small", color="muted", valign="top")
    fig.export(OUT / "case1_matched_filter", office=("pptx",))
    return dict(peak=peak, pulse_start=t0)


def case_message_passing():
    pos0 = {0: (0.0, 0.0)}                                  # three rings around the centre node
    edges = []
    for ring in (1, 2, 3):
        for j in range(4):
            k = 4 * (ring - 1) + j + 1
            ang = math.radians(45 + 90 * j + 18 * (ring - 1))
            pos0[k] = (ring * math.cos(ang), -ring * math.sin(ang))
            edges.append((0 if ring == 1 else k - 4, k))
    adj = {k: set() for k in pos0}
    for a, b in edges:
        adj[a].add(b); adj[b].add(a)

    def hops(src, k):
        seen, frontier = {src}, {src}
        for _ in range(k):
            frontier = {n for f in frontier for n in adj[f]} - seen
            seen |= frontier
        return seen

    fig = Figure("ieee-2col", height_in=1.55)
    S = 12.0

    def place(cx, cy, scale=S):
        return {k: (cx + scale * x, cy + scale * y) for k, (x, y) in pos0.items()}

    pa = place(70, 56)
    graph(fig, pa, edges, node_style={0: "a!"}, directed=[(1, 0), (2, 0), (3, 0), (4, 0)], name="msg")
    fig.text(6, 6, "(a) one round: messages into the centre", size="small", valign="top")
    for k, cx in zip((1, 2, 3), (240, 345, 450)):
        reach = hops(0, k)
        st = {n: ("a" if n in reach else "plain") for n in pos0}
        st[0] = "a!"
        graph(fig, place(cx, 56, 10.0), edges, node_style=st, r=2.6, name=f"k{k}")
        fig.text(cx, 96, f"$k = {k}$: {len(reach) - 1} nodes", size="small", anchor="middle", valign="top")
    fig.text(190, 6, "(b) receptive field after $k$ rounds (breadth-first search on this graph)", size="small", valign="top")
    fig.export(OUT / "case2_message_passing", office=("pptx",))
    return {k: len(hops(0, k)) - 1 for k in (1, 2, 3)}


def case_lowrank_whitening():
    fig = Figure("ieee-2col", height_in=1.6)
    d, r = 64, 4
    u = 1.1                                                   # pt per row/column
    x0, y0 = 30, 18
    fig.raw(f'<rect x="{x0}" y="{y0}" width="{d * u:.2f}" height="{d * u:.2f}" fill="{fig.pal["frozen_fill"]}" '
            f'stroke="{fig.pal["frozen_edge"]}" stroke-width="0.6"/>', bbox=(x0, y0, x0 + d * u, y0 + d * u))
    fig.text(x0 + d * u / 2, y0 + d * u / 2, "$W$", anchor="middle", valign="middle")
    fig.text(x0 + d * u + 9, y0 + d * u / 2, "+", anchor="middle", valign="middle")
    bx = x0 + d * u + 18
    fig.raw(f'<rect x="{bx}" y="{y0}" width="{r * u:.2f}" height="{d * u:.2f}" fill="{fig.pal["a"]["soft"]}" '
            f'stroke="{fig.pal["a"]["edge"]}" stroke-width="0.6"/>', bbox=(bx, y0, bx + r * u, y0 + d * u))
    ax = bx + r * u + 8
    fig.raw(f'<rect x="{ax}" y="{y0}" width="{d * u:.2f}" height="{r * u:.2f}" fill="{fig.pal["a"]["soft"]}" '
            f'stroke="{fig.pal["a"]["edge"]}" stroke-width="0.6"/>', bbox=(ax, y0, ax + d * u, y0 + r * u))
    fig.text(bx + r * u / 2, y0 + d * u + 3, "$B$", anchor="middle", valign="top")
    fig.text(ax + d * u / 2, y0 + r * u + 3, "$A$", anchor="middle", valign="top")
    brace(fig, (x0, y0 - 2.5), (x0 + d * u, y0 - 2.5), side="above", label=f"$d = {d}$")
    fig.text(ax, y0 + r * u + 14, f"drawn at true scale: B and A hold {2 * d * r} entries,\nW holds {d * d} ({2 * r / d:.1%})",
             size="small", color="muted", valign="top")
    fig.text(110, 102, "(a) low-rank update next to the frozen weight", size="small", anchor="middle", valign="top")

    th = math.radians(25)
    R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    Sigma = R @ np.diag([9.0, 1.0]) @ R.T
    lam = 0.1 * float(np.mean(np.linalg.eigvalsh(Sigma)))
    w, V = np.linalg.eigh(Sigma + lam * np.eye(2))
    M = V @ np.diag(np.sqrt(lam / w)) @ V.T
    cx, cy, sc = 360, 52, 9.0
    cov_ellipse(fig, cx, cy, Sigma, scale=sc, style="frozen", axes=True)
    cov_ellipse(fig, cx, cy, M @ Sigma @ M.T, scale=sc, style="a")
    fig.text(cx + 28, cy - 18, r"$\Sigma$", color="muted")
    fig.text(cx + 8, cy + 9, r"$M\Sigma M^{\top}$", color="a.dark", valign="top")
    fig.text(cx, 102, "(b) preconditioning: covariance before and after (2-D, schematic $\\Sigma$)", size="small",
             anchor="middle", valign="top")
    fig.export(OUT / "case3_lowrank_whitening", office=("pptx",))
    return dict(post_eigs=np.round(np.linalg.eigvalsh(M @ Sigma @ M.T), 3).tolist())


if __name__ == "__main__":
    print("matched filter:", case_matched_filter())
    print("message passing:", case_message_passing())
    print("low-rank / whitening:", case_lowrank_whitening())
