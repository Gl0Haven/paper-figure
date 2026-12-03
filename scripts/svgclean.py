"""svgclean.py: turn a third-party SVG icon into a plain, Office-exportable SVG fragment.

What it does (the figkit Office exporter understands only plain shapes with presentation attributes):
- inlines <style> class / element rules and style="" declarations into attributes;
- replaces gradient paints with the mean of their stop colours (flat, editable fill);
- expands <use href="#id"> references; drops metadata, editor namespaces, clipPath / mask / filter / pattern / script;
- folds `opacity` into fill-opacity, removes display:none elements;
- reports what was approximated so the caller can warn (clip paths dropped, text kept, raster images dropped).

Nothing here fetches anything; input is a local file path.
"""
from __future__ import annotations

import copy
import re
import xml.etree.ElementTree as ET

PAINT_KEYS = ("fill", "stroke", "stroke-width", "stroke-dasharray", "stroke-linecap", "stroke-linejoin",
              "fill-opacity", "stroke-opacity", "opacity", "fill-rule", "display", "visibility", "stop-color", "stop-opacity")
DROP = {"metadata", "title", "desc", "script", "foreignObject", "clipPath", "mask", "filter", "pattern", "style",
        "namedview", "sodipodi:namedview", "symbol", "marker"}
_HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
NAMED = {"black": "#000000", "white": "#FFFFFF", "red": "#FF0000", "green": "#008000", "blue": "#0000FF",
         "gray": "#808080", "grey": "#808080", "none": "none", "yellow": "#FFFF00", "orange": "#FFA500"}


def _local(tag: str) -> str:
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def _norm_color(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    if v.lower() in NAMED:
        return NAMED[v.lower()]
    m = re.match(r"rgba?\(\s*([\d.]+%?)\s*,\s*([\d.]+%?)\s*,\s*([\d.]+%?)", v)
    if m:
        ch = [float(c[:-1]) * 2.55 if c.endswith("%") else float(c) for c in m.groups()]
        return "#" + "".join(f"{int(max(0, min(255, round(c)))):02X}" for c in ch)
    if _HEX.match(v):
        h = v[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return "#" + h.upper()
    return v


def _decls(text: str) -> dict:
    out = {}
    for part in text.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip().replace("!important", "").strip()
    return out


def _css_rules(root) -> list[tuple[str, dict]]:
    rules = []
    for el in root.iter():
        if _local(el.tag) == "style" and el.text:
            css = re.sub(r"/\*.*?\*/", "", el.text, flags=re.S)
            for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
                d = _decls(body)
                for one in sel.split(","):
                    rules.append((one.strip(), d))
    return rules


def _mean_hex(cols: list[str]) -> str | None:
    rgb = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in cols if c and _HEX.match(c) and len(c) == 7]
    if not rgb:
        return None
    return "#" + "".join(f"{round(sum(c[i] for c in rgb) / len(rgb)):02X}" for i in range(3))


def _num(v, default=0.0) -> float:
    m = re.match(r"\s*([-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?)", str(v or ""))
    return float(m.group(1)) if m else default


def viewbox(root) -> tuple[float, float, float, float]:
    vb = root.get("viewBox")
    if vb:
        a = [float(t) for t in re.split(r"[\s,]+", vb.strip()) if t]
        if len(a) == 4 and a[2] > 0 and a[3] > 0:
            return tuple(a)
    w, h = _num(root.get("width"), 100), _num(root.get("height"), 100)
    return (0.0, 0.0, w or 100.0, h or 100.0)


def features(text: str) -> list[str]:
    f = []
    for key, name in (("<image", "raster"), ("Gradient", "gradient"), ("<filter", "filter"), ("<mask", "mask"),
                      ("clipPath", "clip"), ("<text", "text"), ("<use", "use"), ("<style", "css")):
        if key in text:
            f.append(name)
    return f


def office_grade(feats: list[str], kb: float) -> str:
    """ok: exact after cleaning; approx: cleaned with visible approximations; raster / unsafe: avoid"""
    if "raster" in feats:
        return "raster"
    if "filter" in feats or "mask" in feats or kb > 600:
        return "unsafe"
    if "clip" in feats or "gradient" in feats or "text" in feats:
        return "approx"
    return "ok"


def clean(text: str, *, recolor: str | None = None) -> tuple[str, tuple, list[str]]:
    """returns (inner_svg_fragment, viewBox, notes). recolor: replace every non-white paint by this colour."""
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text, flags=re.S)
    text = re.sub(r"<!ENTITY[^>]*>", "", text, flags=re.S)
    root = ET.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    vb = viewbox(root)
    notes: list[str] = []
    rules = _css_rules(root)
    ids = {el.get("id"): el for el in root.iter() if el.get("id")}

    grad: dict[str, str] = {}
    for gid, el in ids.items():
        if _local(el.tag) in ("linearGradient", "radialGradient"):
            src = el
            href = el.get("{http://www.w3.org/1999/xlink}href") or el.get("href")
            if href and href.startswith("#") and href[1:] in ids and not list(el):
                src = ids[href[1:]]
            cols = []
            for st in src:
                d = _decls(st.get("style", ""))
                cols.append(_norm_color(d.get("stop-color") or st.get("stop-color") or "#000000"))
            grad[gid] = _mean_hex(cols) or "#808080"
    if grad:
        notes.append(f"{len(grad)} gradient(s) flattened to mean colour")

    def resolve_paint(v):
        if v is None:
            return None
        m = re.match(r"url\(\s*#([^)\s]+)\s*\)", v)
        if m:
            return grad.get(m.group(1), "none")
        return _norm_color(v)

    def matches(sel: str, el) -> bool:
        tag = _local(el.tag)
        classes = (el.get("class") or "").split()
        if sel.startswith("."):
            return all(c in classes for c in sel[1:].split("."))
        if sel.startswith("#"):
            return el.get("id") == sel[1:]
        if "." in sel:
            t, *cs = sel.split(".")
            return t == tag and all(c in classes for c in cs)
        return sel == tag

    out_root = ET.Element("g")
    dropped = {"clip": 0, "image": 0, "use_missing": 0, "text": 0}

    def convert(el, parent_out, depth=0):
        tag = _local(el.tag)
        if tag in DROP or tag in ("linearGradient", "radialGradient", "defs") or ":" in tag:
            return
        if tag == "image":
            dropped["image"] += 1
            return
        if tag == "use":
            href = el.get("{http://www.w3.org/1999/xlink}href") or el.get("href") or ""
            ref = ids.get(href[1:]) if href.startswith("#") else None
            if ref is None or depth > 8:
                dropped["use_missing"] += 1
                return
            g = ET.SubElement(parent_out, "g")
            tr = el.get("transform", "")
            ux, uy = _num(el.get("x")), _num(el.get("y"))
            g.set("transform", (tr + f" translate({ux},{uy})").strip())
            for k in PAINT_KEYS:
                if el.get(k) is not None:
                    g.set(k, el.get(k))
            clone = copy.deepcopy(ref)
            clone.attrib.pop("id", None)
            if _local(clone.tag) == "symbol":
                for ch in clone:
                    convert(ch, g, depth + 1)
            else:
                convert(clone, g, depth + 1)
            return
        if el.get("clip-path") or el.get("mask"):
            dropped["clip"] += 1
        if tag == "text":
            dropped["text"] += 1
        props = {}
        for k in PAINT_KEYS:
            if el.get(k) is not None:
                props[k] = el.get(k)
        for sel, d in rules:
            if matches(sel, el):
                props.update({k: v for k, v in d.items() if k in PAINT_KEYS})
        props.update({k: v for k, v in _decls(el.get("style", "")).items() if k in PAINT_KEYS})
        if props.get("display") == "none" or props.get("visibility") == "hidden":
            return
        node = ET.SubElement(parent_out, "g" if tag in ("svg", "g", "a", "switch") else tag)
        for k, v in el.attrib.items():
            lk = _local(k)
            if lk in ("style", "class", "id", "clip-path", "mask", "filter") or lk in PAINT_KEYS or ":" in k and "}" not in k:
                continue
            if "}" in k:
                continue
            if tag == "svg" and lk in ("x", "y", "width", "height", "viewBox", "version", "preserveAspectRatio", "enable-background"):
                continue
            node.set(lk, v)
        op = props.pop("opacity", None)
        for k in ("fill", "stroke"):
            if k in props:
                props[k] = resolve_paint(props[k])
        if op is not None and _num(op, 1) < 0.999:
            props["fill-opacity"] = str(_num(props.get("fill-opacity", 1), 1) * _num(op, 1))
        if recolor:
            for k in ("fill", "stroke"):
                v = props.get(k)
                if v not in (None, "none") and str(v).upper() not in ("#FFFFFF", "#FFF"):
                    props[k] = recolor
            if tag in ("path", "rect", "circle", "ellipse", "polygon") and "fill" not in props and not _inherits_fill(parent_out):
                props["fill"] = recolor
        for k, v in props.items():
            if k in ("display", "visibility", "stop-color", "stop-opacity"):
                continue
            if k in ("stroke-width", "fill-opacity", "stroke-opacity"):  # strip units such as '0.64px'
                v = f"{_num(v, 1.0):g}"
            node.set(k, str(v))
        if tag == "text":
            node.text = "".join(el.itertext())
        for ch in el:
            convert(ch, node, depth)

    def _inherits_fill(p):
        return p is not None and p.get("fill") is not None

    convert(root, out_root)
    if dropped["clip"]:
        notes.append(f"{dropped['clip']} clip-path / mask reference(s) ignored (content may extend past its crop)")
    if dropped["image"]:
        notes.append(f"{dropped['image']} embedded raster image(s) dropped")
    if dropped["use_missing"]:
        notes.append(f"{dropped['use_missing']} unresolved <use> reference(s) dropped")
    if dropped["text"]:
        notes.append(f"{dropped['text']} <text> element(s) kept: they are not exported to PowerPoint; retype as figure text")
    frag = "".join(ET.tostring(ch, encoding="unicode") for ch in out_root)
    return frag, vb, notes
