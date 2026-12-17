#!/usr/bin/env python
"""Two-panel synthetic method figure: three-point moving average.

Run: python demo_method.py <out_dir>
The input and output traces share the same time and amplitude scales.
"""
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from figkit import Figure, layer_stack, waveform  # noqa: E402

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "demo_method"
fig = Figure("acl-2col", palette="tol")
(ax, aw), (bx, bw) = fig.columns(0, fig.W, [0.32, 0.68], gap=10)
fig.panel(ax, 0, aw, 122, "(a)", "Moving average", name="panel-a")
fig.panel(bx, 0, bw, 122, "(b)", "Synthetic traces on shared scales", name="panel-b")
top = fig.frame_title_height()
stack = layer_stack(fig, ax + 8, top + 4, aw - 24,
                    ["Input samples", "Three-sample mean", "Smoothed signal"],
                    row_h=18, gap=9, highlight={1: "a-soft"}, frozen_icon=False)
fig.text(ax + aw / 2, stack[-1].bottom + 9, "Centered window", size="small",
         anchor="middle", color="muted", valign="top")

# A centered mean omits both end points, so inset the second trace by one sample.
n = 61
raw = [math.sin(i * math.pi / 15) + 0.32 * (-1) ** i for i in range(n)]
smooth = [sum(raw[i - 1:i + 2]) / 3 for i in range(1, n - 1)]
x, width = bx + 12, bw - 24
step = width / (n - 1)
for i, (label, values, color) in enumerate([("Input", raw, "line"), ("Output", smooth, "a")]):
    y = top + 1 + 46 * i
    fig.text(x, y, label, size="label", valign="top", color=color)
    waveform(fig, x + i * step, y + 13, width - 2 * i * step, 27, values,
             vmin=-1.4, vmax=1.4, baseline=True, color=color, width=1.0, name=label.lower())

if __name__ == "__main__":
    fig.export(out, strict=True)
