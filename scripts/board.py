#!/usr/bin/env python
"""board.py: tile concept thumbnails into one comparison board (PNG + PDF) for the author to choose from.

    python board.py board.png A.png B.png C.png --labels "A 序列高亮" "B 目标即图" "C 极简结构" [--cols 3]
Inputs may be PNG/JPG or single-page PDFs (rendered at 200 dpi). Labels are drawn above each tile.

    python board.py cmp.png ../overview.pdf crops/ref_a_fig1.png crops/ref_b_fig2.png --true-size --labels 本文 ref_a ref_b
--true-size keeps every tile at its printed size relative to the others (PDF: page width; PNG: pixel width
divided by its dpi metadata, default 220), one tile per row unless --cols is given. Use it to judge our figure
against neighbour figures as a reader sees them on the page; the fingerprint numbers cannot capture that.
"""
from __future__ import annotations

import argparse
import math
import pathlib

import fitz


def load(p: pathlib.Path) -> tuple[fitz.Pixmap, float]:
    """Return the pixmap and its printed width in pt."""
    if p.suffix.lower() == ".pdf":
        with fitz.open(p) as d:
            return d[0].get_pixmap(dpi=200, alpha=False), d[0].rect.width
    pix = fitz.Pixmap(str(p))
    dpi = pix.xres if pix.xres and pix.xres > 72 else 220
    w_pt = pix.width / dpi * 72
    return (fitz.Pixmap(fitz.csRGB, pix) if pix.alpha or pix.n < 3 else pix), w_pt


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=pathlib.Path)
    ap.add_argument("tiles", type=pathlib.Path, nargs="+")
    ap.add_argument("--labels", nargs="*", default=[])
    ap.add_argument("--cols", type=int, default=0)
    ap.add_argument("--tile-w", type=float, default=300.0, help="tile width in pt (widest tile with --true-size)")
    ap.add_argument("--true-size", action="store_true", help="keep relative printed sizes")
    a = ap.parse_args()
    loaded = [load(p) for p in a.tiles]
    pix = [x[0] for x in loaded]
    cols = a.cols or (1 if a.true_size else min(3, len(pix)))
    rows = math.ceil(len(pix) / cols)
    gap, head = 14.0, 16.0
    if a.true_size:
        scale = a.tile_w / max(x[1] for x in loaded)
        tws = [x[1] * scale for x in loaded]
    else:
        tws = [a.tile_w] * len(pix)
    tw = max(tws)
    hs = [tws[k] * p.height / p.width for k, p in enumerate(pix)]
    row_h = [max(hs[r * cols:(r + 1) * cols]) for r in range(rows)]
    W = cols * tw + (cols + 1) * gap
    H = sum(row_h) + rows * (head + gap) + gap
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    font = fitz.Font(fontfile=r"C:\Windows\Fonts\msyh.ttc") if pathlib.Path(r"C:\Windows\Fonts\msyh.ttc").exists() \
        else fitz.Font("helv")
    page.insert_font(fontname="lab", fontbuffer=font.buffer)
    y = gap
    for r in range(rows):
        for c in range(cols):
            k = r * cols + c
            if k >= len(pix):
                break
            x = gap + c * (tw + gap)
            lab = a.labels[k] if k < len(a.labels) else a.tiles[k].stem
            page.insert_text((x, y + 11), lab, fontname="lab", fontsize=10)
            rect = fitz.Rect(x, y + head, x + tws[k], y + head + hs[k])
            page.insert_image(rect, pixmap=pix[k])
            page.draw_rect(rect, color=(0.8, 0.8, 0.8), width=0.5)
        y += row_h[r] + head + gap
    a.out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(a.out.with_suffix(".pdf"))
    page.get_pixmap(dpi=150, alpha=False).save(a.out.with_suffix(".png"))
    print(f"board -> {a.out.with_suffix('.png')}")


if __name__ == "__main__":
    main()
