#!/usr/bin/env python
"""qa_figure.py: automated checks on a finished figure PDF, whatever produced it
(figkit, matplotlib, TikZ, PowerPoint, draw.io, Illustrator).

    python qa_figure.py fig.pdf --venue acl-2col [--out qa_dir] [--allow-raster] [--json]

What it checks
  ERROR  page count != 1, Type 3 or non-embedded fonts, text below the venue floor
         *after* scaling to the column width, overlapping text lines
  WARN   width differs from the column (fonts get rescaled), raster images, text crossed by
         a drawn line, text spilling out of the rectangle it sits in, > 4 accent hue families,
         a single line-weight or type tier, an empty block over 15% of the content area
  INFO   effective font range, word count and density, colour count, stroke widths, hierarchy, contrast
         (line-weight tiers, type tiers, largest empty block, occupied share)

Renders (when --out is given): preview.png (300 dpi), gray.png (grayscale), notext.png (text removed),
squint.png (blurred grayscale: where the visual mass sits), tiles/tile_rXcY.png
(450 dpi, overlapping) for close visual inspection. Look at the tiles, not only the preview:
a downsampled preview hides collisions and broken joints.
Exit code 1 when any ERROR is found.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import pathlib
import statistics
import sys

import fitz

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from figkit import VENUES  # noqa: E402


def _inter(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0.0, w), max(0.0, h)


def _seg_hits_box(p, q, box) -> bool:
    """Liang-Barsky clip of segment pq against box."""
    x0, y0, x1, y1 = box
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pp) < 1e-9:
            if qq < 0:
                return False
        else:
            t = qq / pp
            if pp < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return True


def spans_of(page, clip=None):
    out, line_id = [], 0
    for blk in page.get_text("dict", clip=clip).get("blocks", []):
        if blk.get("type") != 0:
            continue
        for ln in blk.get("lines", []):
            line_id += 1
            for sp in ln.get("spans", []):
                t = sp.get("text", "")
                if not t.strip():
                    continue
                out.append({"line": line_id, "text": t.strip(), "size": float(sp["size"]), "font": sp.get("font", ""),
                            "bbox": tuple(float(v) for v in sp["bbox"]), "color": sp.get("color", 0)})
    return out


def hue_families(colors) -> int:
    fams = set()
    for c in colors:
        if c is None:
            continue
        r, g, b = c[:3]
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        if s > 0.25 and 0.12 < l < 0.95:
            fams.add(round(h * 12) % 12)
    return len(fams)


def _rgb_hex(c) -> str:
    return "#" + "".join(f"{max(0, min(255, round(float(v) * 255))):02X}" for v in c[:3])


def _font_class(font_name: str) -> str:
    n = font_name.lower()
    if any(k in n for k in ("consola", "courier", "mono", "menlo", "fira", "dejavusansmono", "cour")):
        return "mono"
    if any(k in n for k in ("arial", "helvetica", "sans", "calibri", "verdana", "segoe", "inter", "helv")):
        return "sans"
    return "serif"


def _tiers(weighted: dict, ratio: float, min_share: float, counts: dict | None = None,
           min_count: int = 3) -> list[tuple[float, float]]:
    """Group sorted values that stay within `ratio` of their group's smallest value (anchored, so a run of
    close widths 0.35, 0.4, ... 1.2 cannot chain into one group); return (weighted mean, share %)
    for groups holding at least `min_share` of the total weight, or (with `counts`) at least `min_count`
    separate items: three short spine arrows are a tier even if their summed length is small."""
    total = sum(weighted.values()) or 1.0
    groups, cur = [], []
    for v in sorted(weighted):
        if cur and v > cur[0] * ratio:
            groups.append(cur)
            cur = []
        cur.append(v)
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        wsum = sum(weighted[v] for v in g)
        if wsum / total >= min_share or (counts is not None and sum(counts.get(v, 0) for v in g) >= min_count):
            out.append((round(sum(v * weighted[v] for v in g) / wsum, 2), round(100.0 * wsum / total, 1)))
    return out


def _seg_len(it) -> float:
    if it[0] == "l":
        return abs(it[2] - it[1])
    if it[0] == "c":
        return abs(it[2] - it[1]) + abs(it[3] - it[2]) + abs(it[4] - it[3])
    if it[0] == "re":
        r = it[1]
        return 2 * (r.width + r.height)
    if it[0] == "qu":
        q = it[1]
        return abs(q.ul - q.ur) + abs(q.ur - q.lr) + abs(q.lr - q.ll) + abs(q.ll - q.ul)
    return 0.0


def _largest_empty_rect(empty) -> tuple[int, int, int, int, int]:
    """Largest axis-aligned all-True rectangle in a boolean grid (histogram method): (area, row, col, h, w)."""
    import numpy as np
    rows, cols = empty.shape
    hist = np.zeros(cols, dtype=int)
    best = (0, 0, 0, 0, 0)
    for r in range(rows):
        hist = np.where(empty[r], hist + 1, 0)
        stack = []
        for c in range(cols + 1):
            h = hist[c] if c < cols else 0
            start = c
            while stack and stack[-1][1] >= h:
                s, sh = stack.pop()
                area = sh * (c - s)
                if area > best[0]:
                    best = (area, r - sh + 1, s, sh, c - s)
                start = s
            stack.append((start, h))
    return best


def hierarchy(page, spans, scale: float, out: pathlib.Path | None) -> dict:
    """Measures of visual hierarchy that a flat figure fails: how many line-weight tiers and type tiers carry
    real weight, where the biggest empty rectangle is, and (with --out) a blurred 'squint' render that shows
    where the visual mass sits. These are descriptions for the design review, not pass/fail gates."""
    import numpy as np
    from PIL import Image, ImageFilter

    # line-weight tiers, weighted by drawn length (dashed strokes exported as fills are not counted)
    wl: dict = {}
    wn: dict = {}
    for d in page.get_drawings():
        if d.get("color") is None or not d.get("width"):
            continue
        w = round(d["width"] * scale, 2)
        if w <= 0.05:
            continue
        wl[w] = wl.get(w, 0.0) + sum(_seg_len(it) for it in d["items"]) * scale
        wn[w] = wn.get(w, 0) + 1
    stroke_tiers = _tiers(wl, 1.3, 0.04, wn)

    # type tiers: size (0.5 pt bins), weight, and grey level (ink vs muted), weighted by characters
    tw: dict = {}
    for s in spans:
        size = round(s["size"] * scale * 2) / 2
        bold = "bold" in s["font"].lower() or s["font"].endswith(",B")
        c = s["color"]
        lum = (0.2126 * ((c >> 16) & 255) + 0.7152 * ((c >> 8) & 255) + 0.0722 * (c & 255)) / 255
        key = (size, bold, "ink" if lum < 0.3 else "muted")
        tw[key] = tw.get(key, 0) + len(s["text"])
    total = sum(tw.values()) or 1
    type_tiers = sorted(((k, round(100.0 * v / total, 1)) for k, v in tw.items() if v / total >= 0.03),
                        key=lambda kv: (-kv[0][0], not kv[0][1]))

    # whitespace: ink mask at 72 dpi (1 px = 1 pt), closed by a 6 pt radius so gaps inside a group count as
    # occupied; the largest empty rectangle inside the content hull is reported as a share of the hull
    pix = page.get_pixmap(dpi=72, alpha=False, colorspace=fitz.csGRAY)
    img = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    ink = np.asarray(img) < 235
    if ink.any():
        ys, xs = np.nonzero(ink)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        grown = np.asarray(Image.fromarray((ink * 255).astype("uint8")).filter(ImageFilter.MaxFilter(13))) > 0
        empty = ~grown[y0:y1, x0:x1]
        area, r, c, h, w = _largest_empty_rect(empty)
        hull = (y1 - y0) * (x1 - x0)
        cov = float(grown[y0:y1, x0:x1].mean())
        gap = {"largest_empty_pct_of_hull": round(100.0 * area / max(hull, 1), 1),
               "largest_empty_box_pt": [int(x0 + c), int(y0 + r), int(w), int(h)],
               "occupied_pct_of_hull": round(100.0 * cov, 1)}
    else:
        gap = {}

    res = {"stroke_tiers_pt": stroke_tiers, "type_tiers": [
        {"size": k[0], "bold": k[1], "tone": k[2], "share_pct": v} for k, v in type_tiers], **gap}
    if out:
        g = page.get_pixmap(dpi=60, alpha=False, colorspace=fitz.csGRAY)
        im = Image.frombytes("L", (g.width, g.height), g.samples)
        im.filter(ImageFilter.GaussianBlur(radius=max(2, round(g.width / 90)))).save(out / "squint.png")
    return res


def _rel_lum(rgb) -> float:
    def ch(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _ratio(c1, c2) -> float:
    a, b = sorted((_rel_lum(c1), _rel_lum(c2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def contrast_report(pdf: pathlib.Path, page, spans, scale: float) -> dict:
    """WCAG contrast at print scale (principles.md 5.12). Text: each span against the mean colour under it in a
    text-free render (so text on a tinted panel is judged on that panel); 4.5:1 for text (1.4.3). Strokes: drawn
    lines >= 0.7 pt at print size that are neither white separators nor near-white grid (contrast 1.3-3 on white),
    i.e. visible marks that fall short of 3:1 (1.4.11)."""
    doc = fitz.open(pdf)
    pg = doc[0]
    pg.add_redact_annot(pg.rect, fill=False)
    pg.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
    dpi = 100
    pix = pg.get_pixmap(dpi=dpi, alpha=False)
    doc.close()
    k = dpi / 72.0
    low, total, examples = 0, 0, {}
    for sp in spans:
        n = len(sp["text"].strip())
        if not n:
            continue
        total += n
        c = sp["color"]
        fg = (((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255)
        x0, y0, x1, y1 = sp["bbox"]
        acc, cnt = [0.0, 0.0, 0.0], 0
        for yy in range(max(0, int(y0 * k)), min(pix.height, int(y1 * k) + 1)):
            for xx in range(max(0, int(x0 * k)), min(pix.width, int(x1 * k) + 1)):
                px = pix.pixel(xx, yy)
                for i in range(3):
                    acc[i] += px[i] / 255
                cnt += 1
        bg = tuple(v / cnt for v in acc) if cnt else (1.0, 1.0, 1.0)
        r = _ratio(fg, bg)
        if r < 4.5:
            low += n
            key = f"#{c:06x}"
            if key not in examples or r < examples[key][0]:
                examples[key] = (round(r, 2), sp["text"].strip()[:24])
    faint = {}
    for d in page.get_drawings():
        col, w = d.get("color"), d.get("width")
        if col is None or not w or w * scale < 0.7:
            continue
        r = _ratio(col, (1.0, 1.0, 1.0))
        if 1.3 <= r < 3.0:
            key = "#%02x%02x%02x" % tuple(round(v * 255) for v in col[:3])
            faint[key] = (round(r, 2), faint.get(key, (0, 0))[1] + 1)
    worst = sorted(examples.items(), key=lambda kv: kv[1][0])[:4]
    return {"low_text_pct": round(100 * low / max(total, 1), 1),
            "low_text_examples": [f"{k} {v[0]}:1 {v[1]!r}" for k, v in worst],
            "faint_marks": [f"{k} {v[0]}:1 x{v[1]}" for k, v in sorted(faint.items(), key=lambda kv: kv[1][0])[:4]],
            "faint_mark_count": sum(v[1] for v in faint.values())}


def audit(pdf: pathlib.Path, venue: str | None, out: pathlib.Path | None, allow_raster: bool,
          floor: float | None, target_w_in: float | None) -> dict:
    doc = fitz.open(pdf)
    res: dict = {"file": str(pdf), "errors": [], "warnings": [], "info": {}}
    E, W = res["errors"].append, res["warnings"].append
    if len(doc) != 1:
        E(f"{len(doc)} pages (expected 1)")
    page = doc[0]
    pw, ph = page.rect.width, page.rect.height
    spec = VENUES.get(venue or "", {})
    tw = (target_w_in or spec.get("width") or pw / 72.0) * 72.0
    scale = tw / pw
    fl = floor if floor is not None else spec.get("floor", 5.0)
    sfl = spec.get("script", min(fl, 4.5))
    if abs(pw - tw) > 1.5:
        W(f"width {pw:.1f}pt but column is {tw:.1f}pt: LaTeX will scale everything by {scale:.2f}; "
          f"re-export at the final width instead")

    # fonts
    for f in page.get_fonts(full=True):
        xref, ext, ftype, basefont = f[0], f[1], f[2], f[3]
        if ftype == "Type3":
            E(f"Type 3 font {basefont} (IEEE PDF eXpress and some venues reject it; use TrueType/Type 1)")
        if ext in ("", "n/a") and ftype not in ("Type3",):
            W(f"font {basefont} may not be embedded")

    # images (hybrid visual modules / photos)
    imgs = page.get_images(full=True)
    min_raster_dpi = None
    if imgs:
        dpis = []
        for img in imgs:
            xref, iw, ih = img[0], img[2], img[3]
            rects_im = page.get_image_rects(xref)
            if not rects_im:
                continue
            for r_im in rects_im:
                w_in = max(r_im.width * scale / 72.0, 1e-6)
                h_in = max(r_im.height * scale / 72.0, 1e-6)
                dpis.append(min(iw / w_in, ih / h_in))
        if dpis:
            min_raster_dpi = min(dpis)
            if min_raster_dpi < 200.0:
                E(f"raster image effective resolution {min_raster_dpi:.0f} dpi < 200 dpi at print size")
            elif min_raster_dpi < 300.0:
                W(f"raster image effective resolution {min_raster_dpi:.0f} dpi < 300 dpi (recommended >= 300 dpi)")
    if imgs and not allow_raster:
        dpi_note = f" (min {min_raster_dpi:.0f} dpi)" if min_raster_dpi is not None else ""
        W(f"{len(imgs)} raster image(s) embedded{dpi_note}; pass --allow-raster for intentional hybrid visual modules or photos, "
          f"and confirm all text/arrows remain pure vector")

    spans = spans_of(page)
    sizes = [s["size"] * scale for s in spans]
    med = statistics.median(sizes) if sizes else 0.0
    small = []
    for s in spans:
        eff = s["size"] * scale
        is_script = len(s["text"]) <= 3 and eff < 0.85 * med
        if not is_script:
            # multi-letter subscripts (Delta_pack, g_trim): smaller span glued to the right of a larger one, off its baseline
            x0, y0, _, y1 = s["bbox"]
            for t in spans:
                if t is s or not (0.55 <= s["size"] / max(t["size"], 1e-6) <= 0.82):
                    continue
                tx0, ty0, tx1, ty1 = t["bbox"]
                if abs(tx1 - x0) < 1.6 and abs((y0 + y1) / 2 - (ty0 + ty1) / 2) > 0.08 * t["size"]:
                    is_script = True
                    break
        lim = sfl if is_script else fl
        if eff < lim - 0.05:
            small.append(f"{s['text'][:24]!r}@{eff:.2f}pt")
    if small:
        E(f"{len(small)} text span(s) below {fl}pt (scripts {sfl}pt) at final size: " + "; ".join(small[:6]))

    # text overlaps between lines
    ov = []
    for i, a in enumerate(spans):
        for b in spans[i + 1:]:
            if a["line"] == b["line"]:
                continue
            iw, ih = _inter(a["bbox"], b["bbox"])
            if iw > 0.8 and ih > 0.8:
                ar = min((a["bbox"][2] - a["bbox"][0]) * (a["bbox"][3] - a["bbox"][1]),
                         (b["bbox"][2] - b["bbox"][0]) * (b["bbox"][3] - b["bbox"][1]))
                short = max(len(a["text"]), len(b["text"])) <= 2
                both_scripts = short and max(a["size"], b["size"]) < 0.85 * med   # stacked x_k^T
                small_script = min(len(a["text"]), len(b["text"])) <= 3 and abs(a["size"] - b["size"]) > 0.15 * max(a["size"], b["size"])
                if both_scripts:
                    continue
                if iw * ih / max(ar, 1e-6) > (0.3 if small_script else 0.1):
                    ov.append(f"{a['text'][:20]!r}/{b['text'][:20]!r}")
    if ov:
        E(f"{len(ov)} overlapping text pair(s): " + "; ".join(ov[:6]))

    # drawings: lines through text, text spilling from rectangles, colours, fill count, fill area, stroke widths
    drawings = page.get_drawings()
    segs, rects, colors, widths = [], [], [], []
    all_fills, box_fills = set(), set()
    colored_area = 0.0
    page_area = max(pw * ph, 1e-6)
    for d in drawings:
        r = d["rect"]
        r_area = max(0.0, r.width) * max(0.0, r.height)
        is_bg = r_area >= 0.98 * page_area
        if d.get("color") is not None:
            colors.append(d["color"])
            if d.get("width"):
                widths.append(d["width"] * scale)
        if d.get("fill") is not None:
            fc = d["fill"]
            fhex = _rgb_hex(fc)
            items = d["items"]
            # Chromium PDF export decomposes dashed strokes into open multi-segment filled paths;
            # skip those when measuring real container/box fill count and chromatic fill area.
            is_stroke_decomp = (d.get("closePath") is False and len(items) > 20) or min(r.width, r.height) < 1.5
            if not (is_bg and fhex == "#FFFFFF") and not is_stroke_decomp:
                colors.append(fc)
                all_fills.add(fhex)
                if r_area >= 25.0 and fhex != "#FFFFFF":
                    box_fills.add(fhex)
                _, lum, sat = colorsys.rgb_to_hls(*fc[:3])
                if sat > 0.15 and 0.10 < lum < 0.97:
                    colored_area += min(r_area, page_area)
        for it in d["items"]:
            if it[0] == "l" and d.get("color") is not None:
                segs.append((it[1], it[2]))
            elif it[0] == "re":
                r_re = it[1]
                if r_re.width > 4 and r_re.height > 4:
                    rects.append((r_re.x0, r_re.y0, r_re.x1, r_re.y1))
        if d.get("fill") is not None and d.get("closePath", True) and r.width > 6 and r.height > 6 and not is_bg:
            rects.append((r.x0, r.y0, r.x1, r.y1))
    crossed = []
    for s in spans:
        x0, y0, x1, y1 = s["bbox"]
        hx, hy = (x1 - x0) * 0.12, (y1 - y0) * 0.25
        core = (x0 + hx, y0 + hy, x1 - hx, y1 - hy)
        for p, q in segs:
            if _seg_hits_box((p.x, p.y), (q.x, q.y), core):
                crossed.append(s["text"][:24])
                break
    if crossed:
        W(f"{len(crossed)} text span(s) crossed by a drawn line: " + "; ".join(map(repr, crossed[:6])))
    spill = []
    for s in spans:
        b = s["bbox"]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        hosts = [r for r in rects if r[0] <= cx <= r[2] and r[1] <= cy <= r[3]]
        if not hosts:
            continue
        host = min(hosts, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
        if b[0] < host[0] - 0.5 or b[2] > host[2] + 0.5:
            spill.append(s["text"][:24])
    if spill:
        W(f"{len(spill)} text span(s) spill out of their rectangle: " + "; ".join(map(repr, spill[:6])))
    nh = hue_families(colors)
    if nh > 4:
        W(f"{nh} accent hue families; a method figure rarely needs more than 3 plus verdict colours")
    colored_area_pct = round(100.0 * colored_area / page_area, 1)
    if len(box_fills) > 8:
        W(f"{len(box_fills)} distinct box/surface fill colors (all fills: {len(all_fills)}); keep <= 8")
    if colored_area_pct > 20.0:
        W(f"chromatic fill area is {colored_area_pct:.1f}% of canvas; keep tinting restrained (white ground + focal accents)")

    font_chars = {"serif": 0, "sans": 0, "mono": 0}
    for s in spans:
        font_chars[_font_class(s["font"])] += len(s["text"].strip())
    non_mono = font_chars["serif"] + font_chars["sans"]
    if non_mono > 0 and font_chars["serif"] >= 20 and font_chars["sans"] >= 20:
        spct = 100.0 * font_chars["serif"] / non_mono
        npct = 100.0 * font_chars["sans"] / non_mono
        if spct >= 10.0 and npct >= 10.0:
            W(f"mixed label font families (serif {spct:.0f}% + sans {npct:.0f}%); use one text family across labels and math")

    words = sum(len(s["text"].split()) for s in spans)
    area_in2 = (pw * scale / 72) * (ph * scale / 72)
    res["info"] = {
        "final_size_in": [round(pw * scale / 72, 2), round(ph * scale / 72, 2)],
        "scale_to_column": round(scale, 3),
        "font_pt_final": [round(min(sizes), 2), round(med, 2), round(max(sizes), 2)] if sizes else None,
        "fonts": sorted({s["font"] for s in spans}),
        "font_classes": {k: v for k, v in font_chars.items() if v > 0},
        "text_spans": len(spans), "words": words, "words_per_in2": round(words / max(area_in2, 1e-6), 1),
        "hue_families": nh, "box_fill_colors": len(box_fills), "all_fill_colors": len(all_fills),
        "colored_area_pct": colored_area_pct, "raster_images": len(imgs),
        "stroke_pt_median": round(statistics.median(widths), 2) if widths else None,
    }
    if min_raster_dpi is not None:
        res["info"]["raster_min_dpi"] = round(min_raster_dpi, 0)

    if out:
        out.mkdir(parents=True, exist_ok=True)
    hier = hierarchy(page, spans, scale, out)
    res["info"]["hierarchy"] = hier
    n_strokes = len(hier["stroke_tiers_pt"])
    if n_strokes <= 1 and len(segs) >= 12:
        W("one line-weight tier carries the drawing: main path, module outlines and leaders read alike; "
          "give the main path a heavier tier and frames/leaders a lighter one (references/principles.md 5.10)")
    if len(hier["type_tiers"]) <= 1 and len(spans) >= 12:
        W("one type tier (same size, weight and tone) carries the labels: headers, labels and notes read alike "
          "(references/principles.md 5.10)")
    if hier.get("largest_empty_pct_of_hull", 0) > 15.0:
        x, y, w, h = hier["largest_empty_box_pt"]
        W(f"an empty block of {hier['largest_empty_pct_of_hull']}% of the content area at x={x} y={y} w={w} h={h} pt; "
          f"give the whitespace a job (separation, focal protection, connector lane) or recompose (principles.md 5.8)")

    con = contrast_report(pdf, page, spans, scale)
    res["info"]["contrast"] = con
    if con["low_text_pct"] >= 10.0:
        W(f"{con['low_text_pct']}% of characters below 4.5:1 against their background "
          f"({'; '.join(con['low_text_examples'])}); write coloured labels in the darker shade of their hue, "
          f"and no grey text on a tint (principles.md 5.12)")
    if con["faint_mark_count"]:
        W(f"{con['faint_mark_count']} drawn line(s) >= 0.7 pt below 3:1 on white ({'; '.join(con['faint_marks'])}); "
          f"meaning-bearing marks need 3:1, grid and frames should be thinner (principles.md 5.12)")

    if out:
        page.get_pixmap(dpi=300, alpha=False).save(out / "preview.png")
        page.get_pixmap(dpi=150, alpha=False, colorspace=fitz.csGRAY).save(out / "gray.png")
        nt_doc = fitz.open(pdf)
        nt_page = nt_doc[0]
        nt_page.add_redact_annot(nt_page.rect, fill=False)
        nt_page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
        nt_page.get_pixmap(dpi=200, alpha=False).save(out / "notext.png")
        nt_doc.close()
        tdir = out / "tiles"
        tdir.mkdir(exist_ok=True)
        tile_w = 1.6 * 72 / scale
        nx = max(1, round(pw / tile_w))
        ny = max(1, round(ph / tile_w))
        for i in range(nx):
            for j in range(ny):
                ox, oy = pw / nx * 0.08, ph / ny * 0.08
                clip = fitz.Rect(max(0, i * pw / nx - ox), max(0, j * ph / ny - oy),
                                 min(pw, (i + 1) * pw / nx + ox), min(ph, (j + 1) * ph / ny + oy))
                page.get_pixmap(dpi=450, clip=clip, alpha=False).save(tdir / f"tile_r{j}c{i}.png")
        res["info"]["renders"] = str(out)
    doc.close()
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", type=pathlib.Path)
    ap.add_argument("--venue", choices=sorted(VENUES))
    ap.add_argument("--width-in", type=float, help="final width in inches when not a venue preset")
    ap.add_argument("--floor", type=float, help="override the minimum font size (pt)")
    ap.add_argument("--out", type=pathlib.Path, help="directory for preview / gray / tiles")
    ap.add_argument("--allow-raster", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    res = audit(a.pdf, a.venue, a.out, a.allow_raster, a.floor, a.width_in)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(f"QA {a.pdf.name}: {json.dumps(res['info'], ensure_ascii=False)}")
        for m in res["errors"]:
            print(f"  ERROR: {m}")
        for m in res["warnings"]:
            print(f"  WARN: {m}")
        if not res["errors"]:
            print("  no blocking errors" + (" (see warnings)" if res["warnings"] else ""))
    sys.exit(1 if res["errors"] else 0)


if __name__ == "__main__":
    main()
