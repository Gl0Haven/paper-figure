#!/usr/bin/env python
"""assets.py: licensed, editable SVG icon libraries for figures (Bioicons, Health Icons, SBOL Visual).

    python assets.py fetch [--dest DIR]          shallow-clone the libraries (default: $PAPER_FIGURE_ASSETS or ~/.cache/paper-figure/assets)
    python assets.py index [--root DIR]          rebuild vocabulary/assets_index.json from the clones (metadata only)
    python assets.py search pipette [--license cc0|by|any] [--grade ok|approx] [--source bioicons] [-n 30]
    python assets.py show <id>                   licence, author, attribution line, Office grade, file path
    python assets.py sheet <terms…> -o out      render matching icons on one contact sheet (PDF/PNG) to choose by eye
    python assets.py check                       every indexed file exists under the root

Place an icon in a figure with glyphs.asset(fig, x, y, w, h, "<id>", recolor="a") and write the credits with
glyphs.write_credits(fig, stem). Office grade: ok = exact editable paths after cleaning; approx = gradients
flattened / clip paths ignored / text kept (check by eye); raster / unsafe = avoid in an editable figure.
Icons are for things a reader should recognise (an instrument, an organism, a cell type), never for the method's
own computed objects, which glyphs.py draws from equations or data.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
INDEX = HERE.parent / "vocabulary" / "assets_index.json"
sys.path.insert(0, str(HERE))
import svgclean  # noqa: E402

SOURCES = {
    "bioicons": {"repo": "https://github.com/duerrsimon/bioicons.git", "home": "https://bioicons.com",
                 "note": "licence per icon (folder): cc-0, cc-by-3.0, cc-by-4.0, cc-by-sa-3.0, cc-by-sa-4.0, bsd, mit"},
    "healthicons": {"repo": "https://github.com/resolvetosavelives/healthicons.git", "home": "https://healthicons.org",
                    "note": "icons CC0 1.0"},
    "SBOL-visual": {"repo": "https://github.com/SynBioDex/SBOL-visual.git", "home": "https://sbolstandard.org/visual-about/",
                    "note": "glyph specification CC BY 4.0"},
}
LOGOS = {"colab", "keras", "python logo notext", "julia", "rust", "pytorch", "tensorflow", "jupyter", "github", "docker",
         "galaxy", "conda", "anaconda", "r logo", "nextflow", "snakemake", "facebook", "google", "twitter", "linkedin"}
LICENSE_NAMES = {"cc-0": "CC0 1.0", "cc-by-3.0": "CC BY 3.0", "cc-by-4.0": "CC BY 4.0", "cc-by-sa-3.0": "CC BY-SA 3.0",
                 "cc-by-sa-4.0": "CC BY-SA 4.0", "bsd": "BSD", "mit": "MIT"}


def default_root() -> pathlib.Path:
    return pathlib.Path(os.environ.get("PAPER_FIGURE_ASSETS") or (pathlib.Path.home() / ".cache" / "paper-figure" / "assets"))


def fetch(dest: pathlib.Path):
    dest.mkdir(parents=True, exist_ok=True)
    for name, s in SOURCES.items():
        tgt = dest / name
        if tgt.exists():
            print(f"{name}: present ({tgt})")
            continue
        print(f"{name}: cloning {s['repo']} …")
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:limit=2m", s["repo"], str(tgt)], check=True)
    print(f"done. set PAPER_FIGURE_ASSETS={dest} if this is not the default location, then run: python assets.py index")


def _entry(src, rel, license_, author, category, name, kb, grade, feats, style="", short=""):
    lic = LICENSE_NAMES.get(license_, license_)
    if name.lower() in LOGOS or author.lower() in ("google", "facebook", "python", "julia", "rust", "francois chollet"):
        feats = feats + ["logo"]
    attribution = "" if lic.startswith("CC0") else f"{name} by {author} ({SOURCES[src]['home']}), {lic}"
    return {"id": f"{src}:{short or rel.rsplit('.', 1)[0]}", "source": src, "name": name, "category": category, "style": style,
            "author": author, "license": lic, "attribution": attribution, "grade": grade, "features": feats,
            "kb": round(kb, 1), "path": f"{src}/{rel}"}


def build_index(root: pathlib.Path) -> list[dict]:
    out = []

    def scan(p: pathlib.Path):
        t = p.read_text(encoding="utf-8", errors="ignore")
        kb = p.stat().st_size / 1024
        f = svgclean.features(t)
        return kb, svgclean.office_grade(f, kb), f

    b = root / "bioicons" / "static" / "icons"
    if b.exists():
        for p in sorted(b.rglob("*.svg")):
            parts = p.relative_to(b).parts  # license / category / author / file
            if len(parts) < 4:
                continue
            kb, g, f = scan(p)
            out.append(_entry("bioicons", "static/icons/" + "/".join(parts), parts[0], parts[2].replace("_", " "),
                              parts[1].replace("_", " "), p.stem.replace("_", " ").replace("-", " "), kb, g, f,
                              short="/".join(parts).rsplit(".", 1)[0]))
    hroot = root / "healthicons" / "public" / "icons" / "svg"
    if hroot.exists():
        for style in ("outline", "filled"):
            for p in sorted((hroot / style).rglob("*.svg")):
                rel = p.relative_to(root / "healthicons").as_posix()
                kb, g, f = scan(p)
                out.append(_entry("healthicons", rel, "cc-0", "Health Icons", p.parent.name, p.stem.replace("-", " ").replace("_", " "), kb, g, f,
                                  style, short=f"{style}/{p.parent.name}/{p.stem}"))
    s = root / "SBOL-visual" / "Glyphs"
    if s.exists():
        for d in sorted(x for x in s.glob("*/*") if x.is_dir()):
            if d.parent.name == "Deprecated":
                continue
            for p in sorted(d.glob("*.svg")):
                if "specification" in p.stem:
                    continue
                rel = p.relative_to(root / "SBOL-visual").as_posix()
                kb, g, f = scan(p)
                out.append(_entry("SBOL-visual", rel, "CC BY 4.0", "SBOL Visual", d.parent.name, p.stem.replace("-", " "), kb, g, f,
                                  short=f"{d.parent.name}/{p.stem}"))
    return out


def load():
    if not INDEX.exists():
        sys.exit("no index: run `python assets.py fetch` then `python assets.py index`")
    return json.loads(INDEX.read_text(encoding="utf-8"))["assets"]


def search(cat, terms, lic="any", grade=None, source=None, logos=False):
    terms = [t.lower() for t in terms]
    hits = []
    for e in cat:
        hay = " ".join([e["name"], e["category"], e["source"], e["author"], e["style"]]).lower()
        if terms and not all(t in hay for t in terms):
            continue
        if lic == "cc0" and not e["license"].startswith("CC0"):
            continue
        if lic == "by" and ("SA" in e["license"]):
            continue
        if grade and e["grade"] != grade and not (grade == "approx" and e["grade"] == "ok"):
            continue
        if source and e["source"] != source:
            continue
        if "logo" in e["features"] and not logos:  # trademarks: never in a paper figure unless the paper is about the product
            continue
        hits.append(e)
    rank = {"ok": 0, "approx": 1, "unsafe": 2, "raster": 3}
    return sorted(hits, key=lambda e: (rank[e["grade"]], e["kb"]))


def sheet(hits, out):
    from figkit import Figure
    import glyphs
    cols, cw, ch = 8, 54.0, 40.0
    rows = (len(hits) + cols - 1) // cols
    fig = Figure(width_in=7.2, height_in=max(1.0, (rows * (ch + 22) + 8) / 72))
    for k, e in enumerate(hits):
        r, c = divmod(k, cols)
        x, y = 6 + c * (cw + 10), 6 + r * (ch + 22)
        try:
            glyphs.asset(fig, x, y, cw, ch, e["id"], note=False)
        except Exception as ex:  # keep the sheet going; show the failure in place
            fig.text(x + cw / 2, y + ch / 2, "fail", size=fig.floor, anchor="middle", color="b")
            print(f"[sheet] {e['id']}: {ex}")
        fig.text(x + cw / 2, y + ch + 2, f"{k + 1}. {e['name'][:16]}", size=fig.floor, anchor="middle", valign="top", color="muted")
        fig.text(x + cw / 2, y + ch + 2 + fig.floor * 1.15, f"{e['license']} · {e['grade']}", size=fig.floor, anchor="middle", valign="top", color="muted")
    fig.export(out, strict=False)
    glyphs.write_credits(fig, out)
    for k, e in enumerate(hits):
        print(f"{k + 1:>3}. {e['id']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch"); f.add_argument("--dest", type=pathlib.Path, default=None)
    i = sub.add_parser("index"); i.add_argument("--root", type=pathlib.Path, default=None)
    s = sub.add_parser("search"); s.add_argument("terms", nargs="*"); s.add_argument("--license", default="any", choices=("any", "cc0", "by"))
    s.add_argument("--grade", choices=("ok", "approx")); s.add_argument("--source"); s.add_argument("-n", type=int, default=30)
    sh = sub.add_parser("show"); sh.add_argument("id")
    sp = sub.add_parser("sheet"); sp.add_argument("terms", nargs="+"); sp.add_argument("-o", "--out", required=True)
    sp.add_argument("--license", default="any", choices=("any", "cc0", "by")); sp.add_argument("--grade", default="approx"); sp.add_argument("-n", type=int, default=24)
    sub.add_parser("check")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a.dest or default_root())
    elif a.cmd == "index":
        root = a.root or default_root()
        cat = build_index(root)
        INDEX.write_text(json.dumps({"root_hint": "PAPER_FIGURE_ASSETS or ~/.cache/paper-figure/assets",
                                     "sources": SOURCES, "assets": cat}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        by = {}
        for e in cat:
            by.setdefault((e["source"], e["grade"]), 0)
            by[(e["source"], e["grade"])] += 1
        print(f"{len(cat)} assets indexed from {root}")
        for k, v in sorted(by.items()):
            print(f"  {k[0]:<12} {k[1]:<7} {v}")
    elif a.cmd == "search":
        hits = search(load(), a.terms, a.license, a.grade, a.source)
        for e in hits[:a.n]:
            print(f"{e['id']:<72} {e['license']:<13} {e['grade']:<6} {e['kb']:>7.1f} KB")
        print(f"({len(hits)} matches)")
    elif a.cmd == "show":
        e = next((e for e in load() if e["id"] == a.id), None)
        if not e:
            sys.exit("not found; use search")
        print(json.dumps(e, ensure_ascii=False, indent=1))
    elif a.cmd == "sheet":
        hits = search(load(), a.terms, a.license, a.grade)[:a.n]
        if not hits:
            sys.exit("no matches")
        sheet(hits, pathlib.Path(a.out))
    else:
        root = default_root()
        miss = [e["id"] for e in load() if not (root / e["path"]).exists()]
        print(f"{len(miss)} missing under {root}" + ("" if not miss else ": " + ", ".join(miss[:10])))
        sys.exit(1 if miss else 0)


if __name__ == "__main__":
    main()
