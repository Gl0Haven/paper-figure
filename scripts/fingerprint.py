#!/usr/bin/env python
"""fingerprint.py: measure the visual style of a figure so "look like the good ones" becomes numbers.

Imitating reference figures by eye tends to copy their components (icons, cones, cards) and miss
what actually makes them read well: text size relative to the body text, how much text there is,
how many colours, how much ink. This tool measures those, for our figure and for references,
then shows where ours falls outside the reference range.

    # a figure PDF on its own (ours)
    python fingerprint.py measure fig.pdf --out ours.json
    # a figure inside a paper PDF: give the page and the caption label, or an explicit clip in pt
    python fingerprint.py measure paper.pdf --page 3 --caption "Figure 2" --out ref_a.json --crop ref_a.png
    python fingerprint.py measure paper.pdf --page 3 --clip 72,90,540,330 --out ref_a.json
    # a raster crop (fewer metrics: ink, colour)
    python fingerprint.py measure crop.png --out ref_b.json
    # compare
    python fingerprint.py compare ours.json refs/*.json

Always open the --crop image to confirm the automatic figure region before trusting the numbers.
"""
from __future__ import annotations

import argparse
import collections
import colorsys
import json
import math
import pathlib
import statistics
import sys

import fitz

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from qa_figure import _seg_len  # noqa: E402

METRICS = [  # key, label, direction hint when ours is outside the range
    ("width_in", "width (in)", ""),
    ("text_rel_median", "median text / body text", "text too small" ),
    ("text_rel_min", "min text / body text", "smallest text too small"),
    ("text_pt_median", "median text (pt, as printed)", ""),
    ("words", "words", "too much text"),
    ("words_per_in2", "words per in^2", "too dense"),
    ("text_lines", "text lines", ""),
    ("font_families", "font families", "too many typefaces"),
    ("hue_families", "accent hue families", "too many colours"),
    ("fill_colors", "distinct fill colours", ""),
    ("ink_coverage", "ink coverage (non-white share)", ""),
    ("chroma_share", "saturated-pixel share", "too colourful"),
    ("stroke_pt_median", "median stroke (pt)", ""),
    ("stroke_tiers", "line-weight tiers (>=4% of length)", ""),
    ("stroke_ratio", "heaviest / lightest tier", ""),
    ("type_tiers", "type tiers (size x weight x tone)", ""),
    ("text_size_ratio", "largest / median text", ""),
    ("raster_share", "raster area share", ""),
]


def _family(font: str) -> str:
    f = font.split("+")[-1]
    for cut in ("-", ","):
        f = f.split(cut)[0]
    for suf in ("PSMT", "MT", "PS", "Bold", "Italic", "Semibold", "Regular"):
        f = f.replace(suf, "")
    return f.lower()


def body_size(page: fitz.Page) -> float:
    """Most common span size on the page weighted by characters = the paper's body text size."""
    cnt: collections.Counter = collections.Counter()
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l.get("spans", []):
                cnt[round(s["size"] * 2) / 2] += len(s["text"].strip())
    return cnt.most_common(1)[0][0] if cnt else 10.0


def find_caption_clip(page: fitz.Page, label: str) -> fitz.Rect:
    """Region between the body text above and the caption starting with `label`."""
    blocks = [b for b in page.get_text("dict")["blocks"] if b.get("type") == 0]
    cap = None
    for b in blocks:
        first = "".join(s["text"] for l in b["lines"][:1] for s in l["spans"]).strip()
        if first.lower().startswith(label.lower()):
            cap = b
            break
    if cap is None:
        raise SystemExit(f"caption {label!r} not found on this page; pass --clip x0,y0,x1,y1")
    cy0 = cap["bbox"][1]
    bs = body_size(page)
    top = 0.0
    for b in blocks:
        if b is cap or b["bbox"][3] > cy0:
            continue
        sizes = [s["size"] for l in b["lines"] for s in l["spans"]]
        width = b["bbox"][2] - b["bbox"][0]
        same_col = b["bbox"][2] > cap["bbox"][0] and b["bbox"][0] < cap["bbox"][2]
        if same_col and len(b["lines"]) >= 2 and sizes and statistics.median(sizes) >= bs - 0.6 and width > page.rect.width * 0.35:
            top = max(top, b["bbox"][3])
    # running header ("Preprint. Under review", venue line) sits in the top margin; never part of a figure
    for b in blocks:
        if len(b["lines"]) <= 2 and b["bbox"][3] < page.rect.height * 0.085 and b["bbox"][3] < cy0:
            top = max(top, b["bbox"][3] + 2)
    band = fitz.Rect(0, top + 1, page.rect.width, cy0 - 1)
    cx0, cx1 = cap["bbox"][0], cap["bbox"][2]
    if cx1 - cx0 < page.rect.width * 0.5:           # one-column figure: stay inside the caption's column
        band = fitz.Rect(max(cx0 - 6, 0), band.y0, min(cx1 + 6, page.rect.width), band.y1)
    rs = []
    for d in page.get_drawings():
        if d.get("color") is None and d.get("fill") is not None and min(d["fill"][:3]) > 0.985:
            continue  # invisible white backing rectangles would stretch the region to the page edge
        r = d["rect"] & band
        if not r.is_empty and r.width * r.height < band.width * band.height * 0.98:  # skip page-size backgrounds
            rs.append(r)
    for img in page.get_image_info():
        r = fitz.Rect(img["bbox"]) & band
        if not r.is_empty:
            rs.append(r)
    for b in page.get_text("dict", clip=band)["blocks"]:
        r = fitz.Rect(b["bbox"]) & band
        if not r.is_empty:
            rs.append(r)
    if not rs:
        return band
    u = rs[0]
    for r in rs[1:]:
        u |= r
    u = fitz.Rect(max(u.x0 - 1, 0), max(u.y0 - 1, band.y0), min(u.x1 + 1, page.rect.width), min(u.y1 + 1, band.y1))
    return _ink_bbox(page, u)


def _ink_bbox(page: fitz.Page, r: fitz.Rect, dpi: int = 72) -> fitz.Rect:
    """Shrink r to the rendered non-white pixels: drawing rects are reported before clipping, so a clipped
    background shape can claim the whole page width."""
    pix = page.get_pixmap(dpi=dpi, clip=r, alpha=False, colorspace=fitz.csGRAY)
    w, h, buf = pix.width, pix.height, pix.samples
    cols = [x for x in range(w) if any(buf[y * w + x] < 245 for y in range(0, h))]
    rows = [y for y in range(h) if any(buf[y * w + x] < 245 for x in range(0, w))]
    if not cols or not rows:
        return r
    k = 72.0 / dpi
    return fitz.Rect(max(r.x0 + cols[0] * k - 1, r.x0), max(r.y0 + rows[0] * k - 1, r.y0),
                     min(r.x0 + (cols[-1] + 1) * k + 1, r.x1), min(r.y0 + (rows[-1] + 1) * k + 1, r.y1))


def pixel_stats(pix: fitz.Pixmap) -> dict:
    n = pix.width * pix.height
    s = pix.samples
    ch = pix.n
    ink = chroma = 0
    step = max(1, int(math.sqrt(n / 250000)))  # subsample big renders
    total = 0
    for yy in range(0, pix.height, step):
        row = yy * pix.width * ch
        for xx in range(0, pix.width, step):
            i = row + xx * ch
            r, g, b = s[i], s[i + 1], s[i + 2]
            total += 1
            if min(r, g, b) < 242:
                ink += 1
                h, l, sat = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
                if sat > 0.35 and 0.15 < l < 0.9:
                    chroma += 1
    return {"ink_coverage": round(ink / total, 3), "chroma_share": round(chroma / total, 3)}


def measure_pdf(path: pathlib.Path, page_no: int, clip: fitz.Rect | None, caption: str | None,
                crop: pathlib.Path | None, body: float | None) -> dict:
    doc = fitz.open(path)
    page = doc[page_no - 1]
    if caption:
        clip = find_caption_clip(page, caption)
    region = clip or page.rect
    bs = body or (body_size(page) if clip is not None else None)
    spans, lines = [], set()
    for bi, b in enumerate(page.get_text("dict", clip=region)["blocks"]):
        if b.get("type") != 0:
            continue
        for li, l in enumerate(b["lines"]):
            for s in l["spans"]:
                if s["text"].strip() and fitz.Rect(s["bbox"]).intersects(region):
                    spans.append(s)
                    lines.add((bi, li))
    sizes = [s["size"] for s in spans]
    words = sum(len(s["text"].split()) for s in spans)
    area = (region.width / 72) * (region.height / 72)
    fills, hues, widths, wlen, wcnt = set(), set(), [], {}, {}
    for d in page.get_drawings():
        if not (d["rect"] + (-0.5, -0.5, 0.5, 0.5)).intersects(region):   # zero-height rect of a straight line never "intersects"
            continue
        for key in ("fill", "color"):
            c = d.get(key)
            if c is None:
                continue
            if key == "fill":
                fills.add(tuple(round(v, 2) for v in c[:3]))
            h, l, sat = colorsys.rgb_to_hls(*c[:3])
            if sat > 0.25 and 0.12 < l < 0.95:
                hues.add(round(h * 12) % 12)
        if d.get("color") is not None and d.get("width"):
            widths.append(d["width"])
            w = round(d["width"], 2)
            wlen[w] = wlen.get(w, 0.0) + sum(_seg_len(it) for it in d["items"])
            wcnt[w] = wcnt.get(w, 0) + 1
    raster_area = 0.0
    for img in page.get_image_info():
        r = fitz.Rect(img["bbox"]) & region
        if not r.is_empty:
            raster_area += r.width * r.height
    pix = page.get_pixmap(dpi=100, clip=region, alpha=False)
    out = {
        "source": str(path), "page": page_no, "clip": [round(v, 1) for v in region],
        "width_in": round(region.width / 72, 2), "height_in": round(region.height / 72, 2),
        "body_pt": bs,
        "text_pt_median": round(statistics.median(sizes), 2) if sizes else None,
        "text_pt_min": round(min(sizes), 2) if sizes else None,
        "text_rel_median": round(statistics.median(sizes) / bs, 3) if sizes and bs else None,
        "text_rel_min": round(min(sizes) / bs, 3) if sizes and bs else None,
        "words": words, "words_per_in2": round(words / max(area, 1e-6), 1), "text_lines": len(lines),
        "font_families": len({_family(s["font"]) for s in spans}),
        "hue_families": len(hues), "fill_colors": len(fills),
        "stroke_pt_median": round(statistics.median(widths), 2) if widths else None,
        **_tier_stats(wlen, wcnt, spans),
        "raster_share": round(raster_area / max(region.width * region.height, 1e-6), 3),
        **pixel_stats(pix),
    }
    if crop:
        page.get_pixmap(dpi=200, clip=region, alpha=False).save(crop)
        out["crop"] = str(crop)
    doc.close()
    return out


def _tier_stats(wlen: dict, wcnt: dict, spans: list) -> dict:
    """hierarchy fingerprint: how many line-weight and type tiers carry real weight (qa_figure.hierarchy, same rules)"""
    from qa_figure import _tiers
    st = _tiers({w: l for w, l in wlen.items() if w > 0.05}, 1.3, 0.04, wcnt)
    tw: dict = {}
    for s in spans:
        c = s.get("color", 0)
        lum = (0.2126 * ((c >> 16) & 255) + 0.7152 * ((c >> 8) & 255) + 0.0722 * (c & 255)) / 255
        key = (round(s["size"] * 2) / 2, "bold" in s["font"].lower(), lum < 0.3)
        tw[key] = tw.get(key, 0) + len(s["text"])
    tot = sum(tw.values()) or 1
    sizes = [s["size"] for s in spans]
    return {"stroke_tiers": len(st),
            "stroke_ratio": round(max(w for w, _ in st) / min(w for w, _ in st), 2) if st else None,
            "type_tiers": sum(1 for v in tw.values() if v / tot >= 0.03),
            "text_size_ratio": round(max(sizes) / statistics.median(sizes), 2) if sizes else None}


def measure_png(path: pathlib.Path, dpi_hint: float | None) -> dict:
    pix = fitz.Pixmap(str(path))
    if pix.alpha or pix.n < 3:
        pix = fitz.Pixmap(fitz.csRGB, pix)
    out = {"source": str(path), "raster_only": True, **pixel_stats(pix)}
    if dpi_hint:
        out["width_in"] = round(pix.width / dpi_hint, 2)
    return out


def compare(ours: dict, refs: list[dict]) -> None:
    print(f"{'metric':34s} {'ours':>8s}   {'refs min / median / max':>26s}  note")
    for key, label, hint in METRICS:
        vals = [r[key] for r in refs if r.get(key) is not None]
        o = ours.get(key)
        if o is None or not vals:
            continue
        lo, md, hi = min(vals), statistics.median(vals), max(vals)
        flag = ""
        if o < lo:
            flag = "BELOW refs" + (f" ({hint})" if hint and "small" in hint else "")
        elif o > hi:
            flag = "ABOVE refs" + (f" ({hint})" if hint and "small" not in hint else "")
        print(f"{label:34s} {o:8.3g}   {lo:8.3g} / {md:7.3g} / {hi:7.3g}  {flag}")
    print(f"\n{len(refs)} reference(s). A flag is a question to look into, not a verdict: "
          "a reference set of 3-6 close neighbours from the target venue is the useful size.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("file", type=pathlib.Path)
    m.add_argument("--page", type=int, default=1)
    m.add_argument("--clip", help="x0,y0,x1,y1 in pt")
    m.add_argument("--caption", help='caption label, e.g. "Figure 2" or "Fig. 3"')
    m.add_argument("--body", type=float, help="body text size in pt (for a standalone figure PDF)")
    m.add_argument("--dpi-hint", type=float, help="for PNG input: render dpi, to report width")
    m.add_argument("--crop", type=pathlib.Path, help="save the measured region as PNG")
    m.add_argument("--out", type=pathlib.Path)
    c = sub.add_parser("compare")
    c.add_argument("ours", type=pathlib.Path)
    c.add_argument("refs", type=pathlib.Path, nargs="+")
    a = ap.parse_args()
    if a.cmd == "measure":
        if a.file.suffix.lower() in (".png", ".jpg", ".jpeg"):
            res = measure_png(a.file, a.dpi_hint)
        else:
            clip = fitz.Rect(*map(float, a.clip.split(","))) if a.clip else None
            res = measure_pdf(a.file, a.page, clip, a.caption, a.crop, a.body)
        txt = json.dumps(res, ensure_ascii=False, indent=1)
        if a.out:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(txt, encoding="utf-8")
        print(txt)
    else:
        ours = json.loads(a.ours.read_text(encoding="utf-8"))
        refs = []
        for p in a.refs:                      # a reference file may hold one fingerprint or a list of them
            r = json.loads(p.read_text(encoding="utf-8"))
            refs.extend(r if isinstance(r, list) else [r])
        compare(ours, refs)


if __name__ == "__main__":
    main()
