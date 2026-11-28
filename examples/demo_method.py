#!/usr/bin/env python
"""Demo: a two-panel method figure at ACL two-column width, built with figkit.

Run:  python demo_method.py <out_dir>
Shows the intended working style: column split -> stacks -> wires by port -> lint -> export.
The content is a generic "independently written modules composed at inference" story.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from figkit import Figure, code_card, icon, layer_stack, legend, lora, zoom_cone  # noqa: E402

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "demo_method"

fig = Figure("acl-2col", palette="tol")
(ax, aw), (bx, bw) = fig.columns(0, fig.W, [0.30, 0.70], gap=6)
top = fig.frame_title_height()

# ---------------- (a) each module is written alone ----------------
pa = fig.panel(ax, 0, aw, 10, "(a)", "Write one module", name="panel-a")
inner_x, inner_w = ax + 6, aw - 12
err = code_card(fig, inner_x, top, inner_w, [
    {"text": "f([a,h],[e,b]) = [a,h,e,b]", "marks": [(17, 26, "err")]},
], name="err")
cert = fig.box(inner_x, 0, inner_w, title="Certificate", text="verified prefix + value", style="ok-soft", name="cert")
mod = fig.box(inner_x, 0, inner_w, title="Module $m_k$", text="key $w_k$, value $\\Delta_k$", style="a", name="mod")
fig.vstack([err, cert, mod], top, gap=14)
fig.connect(err, cert, src_side="s", dst_side="n", label="verifier", label_side="right")
fig.connect(cert, mod, src_side="s", dst_side="n", label="fit once", label_side="right")
note = fig.text(ax + aw / 2, mod.bottom + 4, "no joint retraining", size="small", color="muted", anchor="middle",
                valign="top")

# ---------------- (b) modules composed inside the frozen model ----------------
pb = fig.panel(bx, 0, bw, 10, "(b)", "Compose modules at inference", name="panel-b")
stack = layer_stack(fig, bx + 6, top + 2, 38, ["Embed", "Layer $\\ell$", "Layer $\\ell'$", "Head"],
                    row_h=16, gap=7, highlight={1: "a-soft", 2: "b-soft"})
fx = bx + 62
focus = fig.box(fx, top, bx + bw - 6 - fx, 74, style="plain", name="focus")
focus.container = True
fig.text(focus.x + 4, focus.y + 3, "Layer $\\ell'$: frozen $W$ plus gated modules", size="title", bold=True,
         valign="top", owner=focus)
zoom_cone(fig, stack[2], focus, color="b")

row1, row2, row3 = focus.y + 26, focus.y + 45, focus.y + 62
Wb = fig.box(focus.x + 10, row1 - 7, 44, 14, text="$Wx$", style="frozen", name="W")
icon(fig, "snowflake", Wb.right - 6, Wb.cy, size=6)
l1 = lora(fig, focus.x + 10, row2, 44, 12, rank="r", style="a", name="lora1")
l2 = lora(fig, focus.x + 10, row3, 44, 12, rank="r", style="b", name="lora2")
g1 = fig.op(focus.x + 100, row2, "×", style="a", name="g1")
g2 = fig.op(focus.x + 128, row3, "×", style="b", name="g2")
plus = fig.op(focus.right - 40, row1, "+", name="plus")
fig.connect(Wb, plus)
fig.connect(l1, g1)
fig.connect(l2, g2)
fig.connect(g1, plus, src_side="e", dst_side="s", dst_frac=0.3, route="hv")
fig.connect(g2, plus, src_side="e", dst_side="s", dst_frac=0.7, route="hv")
fig.connect(plus, (focus.right, row1), src_side="e", label="to $\\ell'{+}1$", label_at=0.5)

gate = fig.box(focus.x + 60, focus.bottom + 12, 100, title="Key readout", text="$s_k = w_k^{\\top} h_t$",
               style="a-soft", name="gate")
fig.connect(stack[1], gate, src_side="e", dst_side="w", mid=fx - 6, label="$h_t$", label_at=0.8,
            label_size="label")
fig.connect(gate, g1, src_side="n", dst_side="s", snap="src", kind="control", color="a", label="$g_1$",
            label_at=0.2, label_side="left", label_size="label")
fig.connect(gate, g2, src_side="n", dst_side="s", snap="src", kind="control", color="b", label="$g_2$",
            label_at=0.2, label_side="right", label_size="label")

legend(fig, gate.right + 14, gate.y + 3, [("box", "frozen", "frozen"), ("box", "a", "module"),
                                       ("dash", "line", "gate")], horizontal=False)

# panels end where their content ends; both share the taller height
H = max(note[0].bbox[3], gate.bottom) + 6
pa.h = pb.h = H

if __name__ == "__main__":
    fig.export(out, strict=True)
