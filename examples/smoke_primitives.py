#!/usr/bin/env python
"""Smoke test: every figkit primitive once, at IEEE single-column width. python smoke_primitives.py <out_dir>"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from figkit import Figure, badge, code_card, gate_track, icon, matrix_grid, stacked_cards  # noqa: E402

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "smoke_primitives"
fig = Figure("ieee-1col", palette="okabe")
p = fig.panel(0, 0, fig.W, 10, "(a)", "Primitives")
y = fig.frame_title_height()

row = [fig.box(text="Encoder", style="frozen", name="enc"), fig.box(text="Adapter", style="a", name="ad"),
       fig.box(title="Decoder", text="$\\hat{y} = f(x)$", style="b-soft", name="dec")]
fig.same_size(row)
fig.hstack(row, 6, gap=18, cy=y + 12)
fig.connect(row[0], row[1])
fig.connect(row[1], row[2], kind="control", color="a", label="$g$")
for i, nd in enumerate(row, 1):
    badge(fig, nd.x + 1, nd.y + 1, i, color="b" if i == 2 else "ink")

y2 = row[0].bottom + 12
m = matrix_grid(fig, 6, y2, 44, 24, label="$W$", active=[(0, 1, "a"), (2, 3, "b")], name="W")
cards = stacked_cards(fig, 70, y2 + 4, 52, 20, title="Bank", styles=("plain", "frozen", "frozen"))
gate_track(fig, 160, y2 + 4, 80, 10, [(0.2, 0.5)], color="a", label="$g_1$", ticks=[(0.2, "="), (0.5, "\\n")])
for k, kind in enumerate(["snowflake", "flame", "key", "lock", "check", "cross", "db", "doc"]):
    icon(fig, kind, 10 + k * 14, y2 + 40, size=8)
code = code_card(fig, 130, y2 + 32, 110, ["x = pack(a, b)", {"text": "y = trim(x)", "marks": [(4, 8, "b", "2 1")]}],
                 name="code")
fig.connect(m, cards, src_side="e", dst_side="w")
p.h = code.bottom + 6

if __name__ == "__main__":
    fig.export(out, strict=False)
