"""Render every basic unit in scripts/glyphs.py into one gallery page (units_gallery.{svg,pdf,png}).

Each cell is drawn by its unit function at a small, realistic size with default parameters, and labelled with its
catalog id. Run:  python render_units.py
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from figkit import Figure  # noqa: E402
import glyphs  # noqa: E402

FAMILY = {"math": "Linear algebra & mathematical objects", "stats": "Statistical / data marks",
          "nn": "Neural networks & ML", "signal": "Signal processing", "circuits": "Circuits, logic, DSP & control blocks",
          "physics": "Physics & engineering", "chembio": "Chemistry & biology", "systems": "Systems & computing",
          "vision": "Vision & imaging geometry", "structure": "Structures", "annotation": "Relations & annotations"}
COLS, CW, CH, GAP, HEAD = 7, 62.0, 44.0, 20.0, 14.0

order = []
for fam in FAMILY:
    order.append(("head", fam))
    order += [("unit", uid) for uid, (fn, f) in glyphs.UNITS.items() if f == fam]

# layout pass
rows_y, y, col = [], 6.0, 0
for kind, item in order:
    if kind == "head":
        if col:
            y += CH + GAP
        rows_y.append((kind, item, 6.0, y))
        y += HEAD
        col = 0
    else:
        rows_y.append((kind, item, 6.0 + col * (CW + 8.6), y))
        col += 1
        if col == COLS:
            col = 0
            y += CH + GAP
H = y + (CH + GAP if col else 0) + 4

fig = Figure(width_in=7.2, height_in=H / 72)
for kind, item, x, yy in rows_y:
    if kind == "head":
        fig.text(x, yy + 1, FAMILY[item], size="label", bold=True, valign="top")
    else:
        fn, _ = glyphs.UNITS[item]
        fn(fig, x, yy, CW, CH)
        fig.text(x + CW / 2, yy + CH + 3, item, size=fig.floor, fam="mono", anchor="middle", valign="top", color="muted")
fig.export(HERE / "units_gallery", strict=False)
print(len(glyphs.UNITS), "units rendered")
