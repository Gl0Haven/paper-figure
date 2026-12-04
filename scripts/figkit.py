#!/usr/bin/env python
"""figkit: retained-mode, pure-vector diagram kit for paper figures.

Design choices (each one fixes a failure seen in earlier hand-coordinate SVG scripts):

* Units are printed points. ``size=7`` is 7 pt in the paper, the canvas width is the venue
  column width, so nothing needs a mental x2 conversion.
* Text is measured with real font metrics (Windows font files, else PDF base-14 metrics),
  so boxes can auto-size and the linter can see overflow before export.
* Elements are kept in a scene graph and rendered at the end. Connectors reference node
  ports, so moving or aligning a node after connecting it keeps every arrow attached.
* Connectors end exactly on the node border, route orthogonally (or as one smooth curve), round their corners and
  hop over crossing vertical wires automatically.
* ``fig.lint()`` checks the scene before export: font floors, text overflow, overlaps,
  wires through unrelated boxes, near-misalignment, colour contrast, colour count.
* Inline math uses a small TeX subset: ``"$\\Delta_{pack}(x)$"``, ``"$s_k = w_k^{\\top} h_t$"``.

Export goes SVG -> headless Chrome/Edge -> single-page PDF. No filters, no shadows, so the
PDF stays vector. Keep the .svg: it opens in Inkscape / Illustrator, and PowerPoint can
insert it and "Convert to Shape" for hand tweaks.
"""
from __future__ import annotations

import base64
import colorsys
import html
import math
import os
import pathlib
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Iterable, Sequence

import fitz  # PyMuPDF
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

# --------------------------------------------------------------------------------------
# Venues: (column width in, two-column/full width in, body pt, floor pt, script floor pt)
# Widths are the LaTeX \columnwidth / \textwidth of the official templates. Font numbers
# are working defaults, not publisher rules except where noted in references/venues.md.
# --------------------------------------------------------------------------------------
VENUES: dict[str, dict] = {
    "acl-1col":     dict(width=3.03,  body=7.0, floor=6.0, script=4.5),
    "acl-2col":     dict(width=6.30,  body=7.0, floor=6.0, script=4.5),
    "neurips":      dict(width=5.50,  body=7.0, floor=6.0, script=4.5),
    "iclr":         dict(width=5.50,  body=7.0, floor=6.0, script=4.5),
    "icml-1col":    dict(width=3.25,  body=7.0, floor=6.0, script=4.5),
    "icml-2col":    dict(width=6.75,  body=7.0, floor=6.0, script=4.5),
    "cvpr-1col":    dict(width=3.25,  body=7.0, floor=6.0, script=4.5),
    "cvpr-2col":    dict(width=6.875, body=7.0, floor=6.0, script=4.5),
    "ieee-1col":    dict(width=3.50,  body=8.0, floor=7.0, script=5.5),
    "ieee-2col":    dict(width=7.16,  body=8.0, floor=7.0, script=5.5),
    "nature-1col":  dict(width=3.50,  body=6.5, floor=5.0, script=4.5, text_font="sans"),
    "nature-2col":  dict(width=7.20,  body=6.5, floor=5.0, script=4.5, text_font="sans"),
    "elsevier-1col": dict(width=3.54, body=7.0, floor=6.0, script=4.5),
    "elsevier-2col": dict(width=7.48, body=7.0, floor=6.0, script=4.5),
    "slide-16x9":   dict(width=13.33, body=18.0, floor=14.0, script=11.0),
}

# --------------------------------------------------------------------------------------
# Colour
# --------------------------------------------------------------------------------------

def _hex(c: str) -> tuple[float, float, float]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


def _to_hex(rgb: Sequence[float]) -> str:
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in rgb)


def mix(c1: str, c2: str, t: float) -> str:
    """Linear mix, t=0 -> c1, t=1 -> c2."""
    a, b = _hex(c1), _hex(c2)
    return _to_hex([x + (y - x) * t for x, y in zip(a, b)])


def luminance(c: str) -> float:
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in _hex(c))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(c1: str, c2: str) -> float:
    l1, l2 = sorted((luminance(c1), luminance(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _oklab(c: str) -> tuple[float, float, float]:
    """sRGB hex -> OKLab (Ottosson 2020)."""
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in _hex(c))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s_,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s_,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s_)


def _oklab_rgb(L: float, a: float, b: float) -> tuple[float, float, float]:
    """OKLab -> sRGB in [0,1] (may fall outside the gamut; caller checks)."""
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    lin = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s_,
           -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s_,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s_)
    def enc(v: float) -> float:
        return 12.92 * v if v <= 0.0031308 else 1.055 * max(v, 0.0) ** (1 / 2.4) - 0.055
    return tuple(enc(v) for v in lin)  # type: ignore[return-value]


def seq(color: str, t: float, *, light: float = 0.965, dark: float | None = None) -> str:
    """Perceptually even sequential tint of one hue (principles.md 5.12): t=0 near-white, t=1 the full step.

    Interpolates in OKLCh with the hue fixed: lightness goes linearly from `light` to `dark` (default: the
    colour's own lightness, capped at 0.55 so the top step carries marks at >= 3:1 on white); chroma rises from
    12% of the colour's chroma near white to 100%, so light steps are not neon. Out-of-gamut steps lose chroma
    until they fit, never lightness, so equal t-steps stay equal lightness steps."""
    t = min(max(float(t), 0.0), 1.0)
    L1, a1, b1 = _oklab(color)
    C1, H = math.hypot(a1, b1), math.atan2(b1, a1)
    L_end = min(L1, 0.55) if dark is None else dark
    L = light + (L_end - light) * t
    C = C1 * (0.12 + 0.88 * t ** 0.8)
    for _ in range(40):
        rgb = _oklab_rgb(L, C * math.cos(H), C * math.sin(H))
        if all(-1e-4 <= v <= 1 + 1e-4 for v in rgb):
            return _to_hex(rgb)
        C *= 0.92
    return _to_hex(_oklab_rgb(L, 0.0, 0.0))


def ramp(color: str, n: int, **kw) -> list[str]:
    """n equal steps of seq() from the lightest to the full step (n >= 2)."""
    return [seq(color, i / (n - 1), **kw) for i in range(n)]


def _text_shade(edge: str, target: float = 4.5) -> str:
    """the lightest darkening of `edge` that reaches `target` contrast on white (same hue), for small coloured text"""
    for k in range(0, 41):
        c = mix(edge, "#000000", k / 100)
        if contrast(c, "#FFFFFF") >= target:
            return c
    return mix(edge, "#000000", 0.4)


def _accent(edge: str) -> dict[str, str]:
    # the edge draws meaning-bearing marks, so it must reach 3:1 on white (WCAG 1.4.11; principles.md 5.12);
    # a lighter source colour (Tol orange #EE7733 is 2.87:1) is darkened just enough, hue unchanged
    edge = _text_shade(edge, 3.0) if contrast(edge, "#FFFFFF") < 3.0 else edge
    return {"edge": edge, "fill": mix(edge, "#FFFFFF", 0.80), "soft": mix(edge, "#FFFFFF", 0.91),
            "dark": mix(edge, "#000000", 0.38), "text": _text_shade(edge)}


_NEUTRAL = {
    "ink": "#1A1A1A", "body": "#3A3A3A", "muted": "#6B6B6B", "line": "#404040",
    "border": "#8F8F8F", "hair": "#C8C8C8", "frozen_fill": "#EDEDED", "frozen_edge": "#949494",
    "panel_fill": "#FAFAFA", "panel_edge": "#D2D2D2", "white": "#FFFFFF",
}

# Accent edges come from colour-blind-safe schemes (Paul Tol vibrant/bright, Okabe-Ito).
# ok/err are reserved for verdicts and never reused as category colours.
_PALETTE_EDGES = {
    "tol":   {"a": "#0077BB", "b": "#EE7733", "c": "#009988", "d": "#AA3377"},
    "okabe": {"a": "#0072B2", "b": "#D55E00", "c": "#009E73", "d": "#CC79A7"},
    "mono":  {"a": "#2F5D8C", "b": "#2F5D8C", "c": "#7A7A7A", "d": "#7A7A7A"},
    "warm":  {"a": "#3B6E8F", "b": "#C8553D", "c": "#5B8C5A", "d": "#8E6C8A"},
}


def make_palette(name: str = "tol", **override: str) -> dict:
    if name not in _PALETTE_EDGES:
        raise KeyError(f"unknown palette {name!r}; choose from {sorted(_PALETTE_EDGES)}")
    edges = {**_PALETTE_EDGES[name], **{k: v for k, v in override.items() if k in "abcd"}}
    pal: dict = dict(_NEUTRAL)
    for k, e in edges.items():
        pal[k] = _accent(e)
    pal["ok"] = _accent(override.get("ok", "#1B7837"))
    pal["err"] = _accent(override.get("err", "#B2182B"))
    pal["name"] = name
    return pal


# --------------------------------------------------------------------------------------
# Fonts and measurement
# --------------------------------------------------------------------------------------
FAMILY_CSS = {
    "sans": "Arial, Helvetica, 'Liberation Sans', sans-serif",
    "serif": "'Times New Roman', Times, 'Liberation Serif', serif",
    "mono": "Consolas, 'DejaVu Sans Mono', 'Courier New', monospace",
}
_FONT_FILES = {
    ("sans", 0, 0): "arial.ttf", ("sans", 1, 0): "arialbd.ttf", ("sans", 0, 1): "ariali.ttf", ("sans", 1, 1): "arialbi.ttf",
    ("serif", 0, 0): "times.ttf", ("serif", 1, 0): "timesbd.ttf", ("serif", 0, 1): "timesi.ttf", ("serif", 1, 1): "timesbi.ttf",
    ("mono", 0, 0): "consola.ttf", ("mono", 1, 0): "consolab.ttf", ("mono", 0, 1): "consolai.ttf", ("mono", 1, 1): "consolaz.ttf",
}
_BASE14 = {
    ("sans", 0, 0): "helv", ("sans", 1, 0): "hebo", ("sans", 0, 1): "heit", ("sans", 1, 1): "hebi",
    ("serif", 0, 0): "tiro", ("serif", 1, 0): "tibo", ("serif", 0, 1): "tiit", ("serif", 1, 1): "tibi",
    ("mono", 0, 0): "cour", ("mono", 1, 0): "cobo", ("mono", 0, 1): "coit", ("mono", 1, 1): "cobi",
}
_FONT_DIRS = [pathlib.Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
              pathlib.Path("/usr/share/fonts/truetype/msttcorefonts"), pathlib.Path("/Library/Fonts")]
_font_cache: dict = {}

# House style: label text ("sans" in the API) maps to each Figure's text_font ("serif" Times by
# default, or "sans" Arial for Nature presets). Passed per Figure instance rather than mutated globally
# so creating multiple Figures in one process never changes an earlier Figure or standalone measurement.


def _font(fam: str, bold: bool, italic: bool) -> fitz.Font:
    key = (fam, int(bold), int(italic))
    if key not in _font_cache:
        f = None
        for d in _FONT_DIRS:
            p = d / _FONT_FILES[key]
            if p.is_file():
                try:
                    f = fitz.Font(fontfile=str(p))
                    break
                except Exception:
                    f = None
        _font_cache[key] = f or fitz.Font(_BASE14[key])
    return _font_cache[key]


# --------------------------------------------------------------------------------------
# Rich text: plain text with $...$ TeX-subset math
# --------------------------------------------------------------------------------------
_SYMBOLS = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "eta": "η",
    "theta": "θ", "lambda": "λ", "mu": "μ", "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ",
    "varphi": "φ", "psi": "ψ", "omega": "ω", "xi": "ξ", "zeta": "ζ", "kappa": "κ", "nu": "ν", "chi": "χ",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ",
    "Omega": "Ω", "ell": "ℓ", "sum": "∑", "prod": "∏", "times": "×", "cdot": "·", "top": "⊤", "intercal": "⊤",
    "to": "→", "rightarrow": "→", "leftarrow": "←", "mapsto": "↦", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥",
    "neq": "≠", "approx": "≈", "sim": "∼", "in": "∈", "oplus": "⊕", "otimes": "⊗", "odot": "⊙", "infty": "∞",
    "partial": "∂", "nabla": "∇", "circ": "∘", "pm": "±", "dots": "…", "ldots": "…", "cdots": "⋯",
    "lVert": "‖", "rVert": "‖", "|": "‖", "star": "⋆", "dagger": "†", "checkmark": "✓",
}
_UPRIGHT_GREEK = set("ΓΔΘΛΠΣΦΨΩ∑∏")
_REL = set("=<>≤≥≠≈∼∈→←↦")
_BIN = set("+−×·⊕⊗⊙±∘")
_ACCENTS = {"hat": "̂", "bar": "̄", "tilde": "̃", "dot": "̇", "vec": "⃗",
            "widehat": "̂", "overline": "̅"}
_SPACES = {",": "\u2009", " ": " ", ";": "\u2005", "quad": "\u2003", "!": ""}
SCRIPT_SCALE = 0.72


@dataclass
class Run:
    text: str
    fam: str = "sans"
    bold: bool = False
    italic: bool = False
    scale: float = 1.0
    shift: float = 0.0  # in units of base size, + is down
    back: int = 0       # 1: this script group stacks under/over the previous script group


def _parse_math(src: str, i: int, scale: float, shift: float, bold: bool, stop: str | None,
                force: str | None = None) -> tuple[list[Run], int]:
    """Parse TeX-subset from src[i:] until `stop` char. force: None|'rm'|'text'|'bf'."""
    runs: list[Run] = []
    last_script: list = []   # [kind, end_index] of the script group just parsed

    def atom(ch: str, italic: bool) -> None:
        fam = "sans" if force == "text" else "serif"
        it = italic and force is None
        if scale > 0.9 and force != "text" and (ch in _REL or (ch in _BIN and runs)):
            pad = " " if ch in _REL else " "   # TeX-like thick / thin space
            runs.append(Run(pad + ch + pad, fam, bold or force == "bf", False, scale, shift))
            return
        runs.append(Run(ch, fam, bold or force == "bf", it, scale, shift))

    while i < len(src):
        ch = src[i]
        if stop and ch == stop:
            return runs, i + 1
        if ch == "\\":
            j = i + 1
            if j < len(src) and not src[j].isalpha():
                name = src[j]
                i = j + 1
            else:
                while j < len(src) and src[j].isalpha():
                    j += 1
                name = src[i + 1:j]
                i = j
            if name in ("mathrm", "text", "mathbf", "operatorname", "mathit"):
                if i < len(src) and src[i] == "{":
                    mode = {"mathrm": "rm", "operatorname": "rm", "text": "text", "mathbf": "bf", "mathit": None}[name]
                    inner, i = _parse_math(src, i + 1, scale, shift, bold, "}", mode)
                    runs += inner
                continue
            if name in _ACCENTS and i < len(src):
                while i < len(src) and src[i] == " ":
                    i += 1
                if src[i] == "{":
                    j = src.index("}", i)
                    base, i = src[i + 1:j], j + 1
                else:
                    base, i = src[i], i + 1
                inner, _ = _parse_math(base, 0, scale, shift, bold, None, force)
                if inner:
                    inner[-1].text += _ACCENTS[name]
                runs += inner
                continue
            if name in _SPACES:
                runs.append(Run(_SPACES[name], "serif", False, False, scale, shift))
                continue
            sym = _SYMBOLS.get(name)
            if sym is None:
                sym = "\\" + name  # unknown: show literally so the linter/reader notices
            atom(sym, italic=(sym not in _UPRIGHT_GREEK and sym.isalpha()))
            continue
        if ch in "_^":
            prev_kind = last_script[0] if last_script else None
            prev_end = last_script[1] if last_script else -1
            group_start = len(runs)
            i += 1
            sub_shift = shift + (0.22 if ch == "_" else -0.36) * scale / 1.0
            if i < len(src) and src[i] == "{":
                j, depth = i + 1, 1
                while j < len(src) and depth:
                    depth += {"{": 1, "}": -1}.get(src[j], 0)
                    j += 1
                body = src[i + 1:j - 1]
                mode = force
                if mode is None and body.isalpha() and len(body) > 1:
                    mode = "rm"  # multi-letter labels in scripts are upright (w_{pack})
                inner, _ = _parse_math(body, 0, scale * SCRIPT_SCALE, sub_shift, bold, None, mode)
                runs += inner
                i = j
            elif i < len(src):
                if src[i] == "\\":  # single command as script, e.g. x_lpha
                    j = i + 1
                    while j < len(src) and src[j].isalpha():
                        j += 1
                    name = src[i + 1:j] or src[i + 1:i + 2]
                    j = max(j, i + 2)
                    sym = _SYMBOLS.get(name, "\\" + name)
                    runs.append(Run(sym, "serif", bold, sym.isalpha() and sym not in _UPRIGHT_GREEK and force is None,
                                    scale * SCRIPT_SCALE, sub_shift))
                    i = j
                else:
                    atom_ch = src[i]
                    runs.append(Run(atom_ch, "serif", bold, atom_ch.isalpha() and force is None,
                                    scale * SCRIPT_SCALE, sub_shift))
                    i += 1
            if prev_kind and prev_kind != ch and prev_end == group_start and len(runs) > group_start:
                runs[group_start].back = 1
                last_script.clear()
            else:
                last_script[:] = [ch, len(runs)]
            continue
        last_script.clear()
        if ch in "{}":
            i += 1
            continue
        if ch == " ":
            i += 1
            continue
        if ch == "-":
            ch = "−"
        if ch == "'":
            ch = "′"
        if force == "text" or force == "rm":
            atom(ch, italic=False)
        else:
            atom(ch, italic=ch.isalpha())
        i += 1
    return runs, i


def parse_rich(text: str, *, fam: str = "sans", bold: bool = False, italic: bool = False,
               text_font: str = "serif") -> list[Run]:
    runs: list[Run] = []
    parts = text.replace("\\$", "\x00").split("$")
    for k, part in enumerate(parts):
        part = part.replace("\x00", "$")
        if not part:
            continue
        if k % 2 == 0:
            runs.append(Run(part, fam, bold, italic))
        else:
            mr, _ = _parse_math(part, 0, 1.0, 0.0, bold, None)
            runs += mr
    for r in runs:
        if r.fam == "sans":
            r.fam = text_font
    merged: list[Run] = []
    for r in runs:
        if merged and not r.back and (merged[-1].fam, merged[-1].bold, merged[-1].italic, merged[-1].scale, merged[-1].shift) == \
                (r.fam, r.bold, r.italic, r.scale, r.shift):
            merged[-1].text += r.text
        else:
            merged.append(r)
    return merged


def _w(r: Run, size: float) -> float:
    return _font(r.fam, r.bold, r.italic).text_length(r.text, fontsize=size * r.scale)


def layout_runs(runs: Sequence[Run], size: float) -> tuple[list[float], float]:
    """x offset of every run and the total advance; stacked scripts share an x range."""
    xs: list[float] = []
    x = 0.0
    grp: tuple[float, float, float] | None = None   # (start_x, width, shift) of the current script group
    for r in runs:
        wr = _w(r, size)
        if r.back and grp:
            gx, gw, _ = grp
            xs.append(gx)
            x = max(gx + gw, gx + wr)
            grp = (gx, max(gw, wr), r.shift)
            continue
        xs.append(x)
        if r.scale < 0.99:
            if grp and abs(grp[0] + grp[1] - x) < 1e-6 and grp[2] == r.shift:
                grp = (grp[0], grp[1] + wr, r.shift)
            else:
                grp = (x, wr, r.shift)
        else:
            grp = None
        x += wr
    return xs, x


def runs_width(runs: Sequence[Run], size: float) -> float:
    return layout_runs(runs, size)[1]


def text_width(text: str, size: float, *, fam: str = "sans", bold: bool = False, italic: bool = False,
               text_font: str = "serif") -> float:
    return max((runs_width(parse_rich(line, fam=fam, bold=bold, italic=italic, text_font=text_font), size)
                for line in text.split("\n")), default=0.0)


# --------------------------------------------------------------------------------------
# Scene elements
# --------------------------------------------------------------------------------------
BBox = tuple[float, float, float, float]  # x0, y0, x1, y1

_DIRS = {"n": (0, -1), "s": (0, 1), "e": (1, 0), "w": (-1, 0)}


@dataclass
class Port:
    x: float
    y: float
    side: str | None = None  # n/s/e/w or None for free points
    node: "Node | None" = None


@dataclass
class TextItem:
    x: float            # left of the measured text
    y: float            # baseline
    runs: list
    size: float
    color: str
    weight_role: str = ""
    owner: "Node | None" = None
    halo: bool | str = False   # True = white knockout, or a fill colour
    z: float = 2.0
    bg: str = ""               # known background for the contrast check (text on a raw shape, e.g. a badge)
    width: float = 0.0
    name: str = ""

    @property
    def bbox(self) -> BBox:
        s = self.size
        top = min([-0.74 * s] + [(r.shift - 0.74 * r.scale) * s for r in self.runs])
        bot = max([0.22 * s] + [(r.shift + 0.22 * r.scale) * s for r in self.runs])
        return (self.x, self.y + top, self.x + self.width, self.y + bot)


@dataclass
class Node:
    x: float
    y: float
    w: float
    h: float
    fill: str | None
    stroke: str | None
    stroke_w: float = 0.6
    rx: float = 2.0
    dashed: str | None = None
    shape: str = "rect"   # rect | circle | none
    name: str = ""
    z: float = 0.0
    container: bool = False      # panels/groups: may contain other nodes, wires may pass
    allow_overlap: bool = False
    texts: list = field(default_factory=list)
    extra_svg: list = field(default_factory=list)   # (z, svg) drawn with the node, relative coords baked in

    # geometry -------------------------------------------------------------
    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def bbox(self) -> BBox:
        return (self.x, self.y, self.x + self.w, self.y + self.h)

    def port(self, side: str, frac: float = 0.5) -> Port:
        """Point on the border. side in n/s/e/w; frac runs left->right (n/s) or top->bottom (e/w)."""
        if self.shape == "circle":
            r = self.w / 2
            if side in ("e", "w"):
                dy = (frac - 0.5) * 2 * r
                dx = math.sqrt(max(r * r - dy * dy, 0))
                return Port(self.cx + (dx if side == "e" else -dx), self.cy + dy, side, self)
            dx = (frac - 0.5) * 2 * r
            dy = math.sqrt(max(r * r - dx * dx, 0))
            return Port(self.cx + dx, self.cy + (dy if side == "s" else -dy), side, self)
        if side == "n":
            return Port(self.x + frac * self.w, self.y, side, self)
        if side == "s":
            return Port(self.x + frac * self.w, self.bottom, side, self)
        if side == "e":
            return Port(self.right, self.y + frac * self.h, side, self)
        if side == "w":
            return Port(self.x, self.y + frac * self.h, side, self)
        raise ValueError(side)

    def move(self, dx: float = 0.0, dy: float = 0.0) -> "Node":
        self.x += dx
        self.y += dy
        for t in self.texts:
            t.x += dx
            t.y += dy
        self.extra_svg = [(z, f'<g transform="translate({dx:.2f},{dy:.2f})">{s}</g>') for z, s in self.extra_svg]
        return self

    def move_to(self, x: float | None = None, y: float | None = None) -> "Node":
        return self.move((x - self.x) if x is not None else 0.0, (y - self.y) if y is not None else 0.0)


@dataclass
class Connector:
    src: Port | Node | tuple
    dst: Port | Node | tuple
    src_side: str | None
    dst_side: str | None
    route: str
    via: list
    color: str
    width: float
    dash: str | None
    arrow: str
    hop: bool
    corner: float
    label: str | None
    label_at: float
    label_side: str
    label_size: float
    label_color: str
    src_frac: float
    dst_frac: float
    mid: float | None
    snap: str | None = None
    name: str = ""
    z: float = 1.0
    bend: float = 0.45
    pts: list = field(default_factory=list)
    ctrl: tuple | None = None      # cubic control points (a, c1, c2, b) when route == "curve"
    kind: str = "data"


# --------------------------------------------------------------------------------------
# Figure
# --------------------------------------------------------------------------------------

class Figure:
    """A single figure at final print size. Coordinates in pt, origin top-left."""

    def __init__(self, venue: str | None = None, *, width_in: float | None = None, height_in: float | None = None,
                 palette: str = "tol", body: float | None = None, floor: float | None = None,
                 corner: float = 2.0, margin: float = 1.5, text_font: str | None = None,
                 **palette_override: str) -> None:
        spec = dict(VENUES.get(venue, {})) if venue else {}
        if venue and venue not in VENUES:
            raise KeyError(f"unknown venue {venue!r}; choose from {sorted(VENUES)} or pass width_in")
        if width_in is None:
            width_in = spec.get("width")
        if width_in is None:
            raise ValueError("pass venue= or width_in=")
        self.venue = venue
        # text_font: "serif" (Times, default) or "sans" (Arial; Nature presets). Math stays serif, code mono.
        self.text_font = text_font or spec.get("text_font", "serif")
        if self.text_font not in ("serif", "sans"):
            raise ValueError("text_font must be 'serif' or 'sans'")
        self.W = float(width_in) * 72.0
        self.H = float(height_in) * 72.0 if height_in else None
        self.body = float(body or spec.get("body", 7.0))
        self.floor = float(floor or spec.get("floor", 6.0))
        self.script_floor = float(spec.get("script", 4.5))
        self.pal = make_palette(palette, **palette_override)
        self.corner = corner
        self.margin = margin
        self.nodes: list[Node] = []
        self.texts: list[TextItem] = []
        self.conns: list[Connector] = []
        self.raws: list[tuple[float, str, BBox | None]] = []
        self.images: list[dict] = []
        self.size = {"panel": self.body + 1.0, "title": self.body, "label": self.body,
                     "small": max(self.floor, self.body - 1.0), "code": self.body - 0.5, "tiny": self.floor,
                     # three-tier type scale (principles.md 5.10): header (set bold) > label > note (set muted)
                     "head": round(self.body * 1.25 * 2) / 2, "note": max(self.floor, self.body - 1.0)}
        # line-weight tiers in pt (principles.md 5.10): neighbouring tiers differ by >= 1.6x so they read apart
        # at print size; ISO 128 drawing practice uses the same idea with a 2:1 thick:thin ratio
        self.lw = {"main": 1.1, "focus": 0.9, "module": 0.6, "frame": 0.4, "hair": 0.3}
        # spacing scale in pt (principles.md 5.13): within a group <= m, between groups >= l
        self.sp = {"xs": 2.0, "s": 4.0, "m": 8.0, "l": 12.0, "xl": 20.0}

    def text_width(self, text: str, size: float, *, fam: str = "sans", bold: bool = False,
                   italic: bool = False) -> float:
        return text_width(text, size, fam=fam, bold=bold, italic=italic, text_font=self.text_font)

    # ---- helpers ----------------------------------------------------------------
    def seq(self, color: str, t: float, **kw) -> str:
        """OKLab sequential tint of a palette colour or hex (see module-level seq)."""
        return seq(self.color(color), t, **kw)

    def ramp(self, color: str, n: int, **kw) -> list[str]:
        return ramp(self.color(color), n, **kw)

    def _sz(self, size: float | str) -> float:
        return self.size[size] if isinstance(size, str) else float(size)

    def style(self, name: str) -> dict:
        """Named box styles. accents: a b c d ok err; add '!' for solid emphasis (a!)."""
        p = self.pal
        if name == "plain":
            return dict(fill=p["white"], stroke=p["border"], text=p["ink"])
        if name == "frozen":
            return dict(fill=p["frozen_fill"], stroke=p["frozen_edge"], text=p["body"])
        if name == "panel":
            return dict(fill=p["panel_fill"], stroke=p["panel_edge"], text=p["ink"])
        if name == "ghost":
            return dict(fill=None, stroke=p["border"], text=p["muted"], dashed="2.2 1.6")
        if name == "none":
            return dict(fill=None, stroke=None, text=p["ink"])
        solid = name.endswith("!")
        key = name.rstrip("!")
        if key in ("a", "b", "c", "d", "ok", "err"):
            acc = p[key]
            if solid:
                return dict(fill=acc["edge"], stroke=acc["edge"], text="#FFFFFF")
            return dict(fill=acc["fill"], stroke=acc["edge"], text=acc["dark"])
        if key.endswith("-soft") and key[:-5] in ("a", "b", "c", "d", "ok", "err"):
            acc = p[key[:-5]]
            return dict(fill=acc["soft"], stroke=acc["edge"], text=acc["dark"])
        raise KeyError(f"unknown style {name!r}")

    def color(self, key: str) -> str:
        """'a' -> accent edge, 'a.fill', 'a.dark', 'muted', '#hex'."""
        if key.startswith("#"):
            return key
        if "." in key:
            k, part = key.split(".")
            return self.pal[k][part]
        v = self.pal[key]
        return v["edge"] if isinstance(v, dict) else v

    # ---- text -------------------------------------------------------------------
    def text(self, x: float, y: float, content: str, *, size: float | str = "label", color: str = "ink",
             bold: bool = False, italic: bool = False, fam: str = "sans", anchor: str = "start",
             valign: str = "baseline", line_gap: float = 1.18, halo: bool = False, owner: Node | None = None,
             name: str = "", bg: str | None = None) -> list[TextItem]:
        """Free text. anchor: start|middle|end. valign: baseline|middle|top (of the whole block).
        bg: the colour actually behind the text when it sits on a raw shape (only used by the contrast check)."""
        sz = self._sz(size)
        col = self.color(color)
        lines = content.split("\n")
        block_h = sz * (1 + line_gap * (len(lines) - 1))
        if valign == "middle":
            y0 = y - block_h / 2 + 0.74 * sz - 0.04 * sz
        elif valign == "top":
            y0 = y + 0.74 * sz
        else:
            y0 = y
        items = []
        for k, line in enumerate(lines):
            runs = parse_rich(line, fam=fam, bold=bold, italic=italic, text_font=self.text_font)
            w = runs_width(runs, sz)
            lx = x - (w / 2 if anchor == "middle" else w if anchor == "end" else 0)
            it = TextItem(lx, y0 + k * line_gap * sz, runs, sz, col, owner=owner, halo=halo, width=w, name=name,
                          bg=self.color(bg) if bg else "")
            items.append(it)
            self.texts.append(it)
        if owner is not None:
            owner.texts.extend(items)
        return items

    # ---- nodes ------------------------------------------------------------------
    def box(self, x: float | None = None, y: float | None = None, w: float | None = None, h: float | None = None, *,
            text: str = "", title: str = "", style: str = "plain", size: float | str = "label",
            title_size: float | str | None = None, sub_color: str | None = None, align: str = "center",
            pad: tuple[float, float] = (4.0, 3.0), fam: str = "sans", cx: float | None = None,
            cy: float | None = None, rx: float | None = None, stroke_w: float = 0.6, name: str = "",
            min_w: float = 0.0, z: float = 0.0, fill: str | None = None, stroke: str | None = None,
            text_color: str | None = None, dashed: str | None = None, allow_overlap: bool = False) -> Node:
        """Box with optional bold `title` line and normal `text` lines. Missing w/h are auto-sized.

        Position with (x, y) top-left or (cx, cy) centre. `fam='mono'` for code text.
        """
        st = self.style(style)
        tsz = self._sz(title_size or size)
        bsz = self._sz(size)
        lines_t = title.split("\n") if title else []
        lines_b = text.split("\n") if text else []
        tw = max([self.text_width(l, tsz, bold=True, fam=fam if not title else "sans") for l in lines_t] +
                 [self.text_width(l, bsz, fam=fam) for l in lines_b] + [0.0])
        th = (len(lines_t) * tsz + len(lines_b) * bsz) * 1.18 - (0.18 * (tsz if lines_t else bsz) if (lines_t or lines_b) else 0)
        if w is None:
            w = max(tw + 2 * pad[0], min_w)
        if h is None:
            h = th + 2 * pad[1] + 0.3
        # unplaced boxes start at 0 and are positioned later by hstack / vstack / align / move_to
        x = x if x is not None else (cx - w / 2 if cx is not None else 0.0)
        y = y if y is not None else (cy - h / 2 if cy is not None else 0.0)
        node = Node(x, y, w, h, fill if fill is not None else st["fill"], stroke if stroke is not None else st["stroke"],
                    stroke_w, self.corner if rx is None else rx, dashed or st.get("dashed"), name=name, z=z,
                    allow_overlap=allow_overlap)
        self.nodes.append(node)
        tcol = text_color or st["text"]
        if lines_t or lines_b:
            cur = y + h / 2 - th / 2
            tx = {"center": x + w / 2, "left": x + pad[0], "right": x + w - pad[0]}[align]
            anchor = {"center": "middle", "left": "start", "right": "end"}[align]
            for l in lines_t:
                self.text(tx, cur + 0.74 * tsz, l, size=tsz, color=tcol, bold=True, anchor=anchor, owner=node)
                cur += tsz * 1.18
            for l in lines_b:
                col = sub_color or (tcol if not lines_t else (st["text"] if style not in ("plain", "frozen", "none", "panel") else self.pal["muted"]))
                self.text(tx, cur + 0.74 * bsz, l, size=bsz, color=col, fam=fam, anchor=anchor, owner=node)
                cur += bsz * 1.18
        return node

    def label(self, x: float | None = None, y: float | None = None, content: str = "", **kw) -> Node:
        """Borderless text node (can be a connector endpoint)."""
        kw.setdefault("pad", (1.0, 0.5))
        return self.box(x, y, text=content, style="none", **kw)

    def panel(self, x: float, y: float, w: float, h: float, tag: str = "", title: str = "", *,
              style: str = "panel", note: str = "", name: str = "") -> Node:
        """Panel frame with '(a) Title' heading at top-left. Returns the frame node (container)."""
        st = self.style(style)
        node = Node(x, y, w, h, st["fill"], st["stroke"], 0.5, self.corner + 1, st.get("dashed"), name=name or tag,
                    z=-1.0, container=True)
        self.nodes.append(node)
        psz = self.size["panel"]
        head = (f"{tag} " if tag else "") + title
        if head.strip():
            self.text(x + 4.0, y + 3.0 + 0.74 * psz, head, size=psz, bold=True, color="ink", owner=node)
        if note:
            self.text(x + w - 4.0, y + 3.0 + 0.74 * psz, note, size="small", color="muted", anchor="end", owner=node)
        return node

    def frame_title_height(self) -> float:
        """Vertical space a panel heading takes; place content below y + this."""
        return 3.0 + self.size["panel"] * 1.25 + 2.0

    def op(self, cx: float, cy: float, sym: str = "+", *, r: float | None = None, style: str = "plain",
           name: str = "") -> Node:
        """Circled operator (+, ×, ⊕ ...). A circle node whose ports sit on the circle."""
        r = r or max(3.6, self.body * 0.62)
        st = self.style(style)
        node = Node(cx - r, cy - r, 2 * r, 2 * r, st["fill"] or "#FFFFFF", st["stroke"] or self.pal["line"], 0.6,
                    0, None, shape="circle", name=name or sym)
        self.nodes.append(node)
        glyph = {"+": "+", "x": "×", "*": "×", "o+": "⊕", "o*": "⊗"}.get(sym, sym)
        self.text(cx, cy, glyph, size=r * 1.55, color=st["text"], anchor="middle", valign="middle", owner=node)
        return node

    def raw(self, svg: str, *, z: float = 0.5, bbox: BBox | None = None) -> None:
        self.raws.append((z, svg, bbox))

    def image(self, x: float, y: float, w: float, h: float, path: str | pathlib.Path, *,
              preserve: str = "xMidYMid meet", border: str | None = None, stroke_w: float = 0.5,
              rx: float = 0.0, z: float = 0.0, name: str = "", allow_overlap: bool = False) -> Node:
        """Embed a visual asset (PNG/JPG/WebP) as a Node so connectors, move(), and vector overlays attach cleanly."""
        p = pathlib.Path(path).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"image not found: {p}")
        ext = p.suffix.lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(ext)
        if mime is None:
            raise ValueError(f"unsupported raster image extension {ext!r}; use .png/.jpg/.webp")
        pix = fitz.Pixmap(str(p))
        px_w, px_h = int(pix.width), int(pix.height)
        pix = None
        eff_dpi = min(px_w / max(w / 72.0, 1e-6), px_h / max(h / 72.0, 1e-6))
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        stroke_col = self.color(border) if border else None
        nd = Node(x, y, w, h, None, stroke_col, stroke_w, rx, None, shape="rect",
                  name=name or p.stem, z=z, allow_overlap=allow_overlap)
        nd.extra_svg.append((-0.01, (
            f'<image x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
            f'preserveAspectRatio="{html.escape(preserve)}" href="data:{mime};base64,{b64}"/>'
        )))
        self.nodes.append(nd)
        self.images.append({"node": nd, "path": str(p), "px_w": px_w, "px_h": px_h,
                            "eff_dpi": eff_dpi, "z": z - 0.01})
        return nd

    # ---- connectors ---------------------------------------------------------------
    def connect(self, src, dst, *, src_side: str | None = None, dst_side: str | None = None, route: str = "auto",
                via: Sequence[tuple[float, float]] = (), kind: str = "data", color: str | None = None,
                width: float | None = None, arrow: str = "end", hop: bool = True, corner: float = 1.6,
                label: str | None = None, label_at: float = 0.5, label_side: str = "above",
                label_size: float | str = "small", label_color: str | None = None, src_frac: float = 0.5,
                dst_frac: float = 0.5, mid: float | None = None, snap: str | None = None,
                bend: float = 0.45, name: str = "") -> Connector:
        """Wire from src to dst. src/dst: Node, Port, or (x, y).

        kind: main (the spine: ink, heaviest tier), data (solid), control (dashed), aux (dotted, muted),
              write (dashed, accent colour), leader (hairline, muted: label or inset pointers; pass arrow='none')
        route: auto | straight | hv | vh | hvh | vhv | curve. `mid` sets the middle coordinate of hvh/vhv.
               curve: one smooth cubic that leaves and enters along the port normals (the look of
               hand-drawn architecture figures for wires into (+)/(x) junctions); `bend` scales the
               control-arm length relative to the endpoint distance.
        arrow: end | start | both | none.
        snap: 'src' moves the source port to line up with the destination port (straight wire),
              'dst' the reverse. Use it instead of hand-computing src_frac/dst_frac.
        """
        defaults = {"main": (self.pal["ink"], self.lw["main"], None), "leader": (self.pal["muted"], self.lw["hair"], None),
                    "data": (self.pal["line"], 0.75, None), "control": (self.pal["line"], 0.75, "2.4 1.6"),
                    "aux": (self.pal["muted"], 0.6, "0.9 1.3"), "write": (self.pal["a"]["edge"], 0.75, "2.4 1.6")}
        col0, w0, dash = defaults[kind]
        col = self.color(color) if color else col0
        if label_color is None and contrast(col, "#FFFFFF") < 4.5:
            label_color = mix(col, "#000000", 0.35)   # accent wires get a darker label for legibility
        c = Connector(src, dst, src_side, dst_side, route, list(via), col, width or w0, dash, arrow, hop, corner,
                      label, label_at, label_side, self._sz(label_size), self.color(label_color) if label_color else col,
                      src_frac, dst_frac, mid, snap=snap, name=name, bend=bend, kind=kind)
        self.conns.append(c)
        return c

    # ---- layout helpers -------------------------------------------------------------
    @staticmethod
    def hstack(nodes: Sequence[Node], x: float, gap: float, *, cy: float | None = None) -> float:
        """Place nodes left->right starting at x; optionally centre them on cy. Returns right edge."""
        for nd in nodes:
            nd.move_to(x=x)
            if cy is not None:
                nd.move_to(y=cy - nd.h / 2)
            x = nd.right + gap
        return x - gap

    @staticmethod
    def vstack(nodes: Sequence[Node], y: float, gap: float, *, cx: float | None = None) -> float:
        for nd in nodes:
            nd.move_to(y=y)
            if cx is not None:
                nd.move_to(x=cx - nd.w / 2)
            y = nd.bottom + gap
        return y - gap

    @staticmethod
    def align(nodes: Sequence[Node], how: str, value: float | None = None) -> None:
        """how: cx | cy | left | right | top | bottom. value defaults to the first node's."""
        get = {"cx": lambda n: n.cx, "cy": lambda n: n.cy, "left": lambda n: n.x, "right": lambda n: n.right,
               "top": lambda n: n.y, "bottom": lambda n: n.bottom}[how]
        v = get(nodes[0]) if value is None else value
        for nd in nodes:
            d = v - get(nd)
            nd.move(d, 0) if how in ("cx", "left", "right") else nd.move(0, d)

    @staticmethod
    def same_size(nodes: Sequence[Node], *, w: bool = True, h: bool = True) -> None:
        """Equalise sizes (keeps centres). Use for sibling boxes in a row."""
        mw = max(n.w for n in nodes)
        mh = max(n.h for n in nodes)
        for nd in nodes:
            dx = (mw - nd.w) / 2 if w else 0
            dy = (mh - nd.h) / 2 if h else 0
            for t in nd.texts:
                t.x += dx
                t.y += dy
            if w:
                nd.w = mw
            if h:
                nd.h = mh

    @staticmethod
    def columns(x0: float, x1: float, fracs: Sequence[float], gap: float) -> list[tuple[float, float]]:
        """Split [x0, x1] into columns by relative widths. Returns (x, w) pairs."""
        total = x1 - x0 - gap * (len(fracs) - 1)
        s = sum(fracs)
        out, x = [], x0
        for f in fracs:
            w = total * f / s
            out.append((x, w))
            x += w + gap
        return out

    # ---- routing ----------------------------------------------------------------------
    def _resolve(self, end, side, frac, other_center) -> Port:
        if isinstance(end, Port):
            return end
        if isinstance(end, Node):
            if side is None:
                dx, dy = other_center[0] - end.cx, other_center[1] - end.cy
                side = ("e" if dx > 0 else "w") if abs(dx) * end.h >= abs(dy) * end.w * 0.6 else ("s" if dy > 0 else "n")
            return end.port(side, frac)
        return Port(float(end[0]), float(end[1]), side, None)

    @staticmethod
    def _center(end) -> tuple[float, float]:
        if isinstance(end, Node):
            return (end.cx, end.cy)
        if isinstance(end, Port):
            return (end.x, end.y)
        return (float(end[0]), float(end[1]))

    def _route(self, c: Connector) -> list[tuple[float, float]]:
        cs, cd = self._center(c.src), self._center(c.dst)
        p0 = self._resolve(c.src, c.src_side, c.src_frac, cd)
        p1 = self._resolve(c.dst, c.dst_side, c.dst_frac, cs)
        if c.snap in ("src", "dst"):
            mover, fixed = (p0, p1) if c.snap == "src" else (p1, p0)
            nd = mover.node
            if nd is not None and mover.side in ("n", "s") and nd.x < fixed.x < nd.right:
                mover.x = fixed.x
                if nd.shape == "circle":
                    mover.y = nd.port(mover.side, (fixed.x - nd.x) / nd.w).y
            elif nd is not None and mover.side in ("e", "w") and nd.y < fixed.y < nd.bottom:
                mover.y = fixed.y
                if nd.shape == "circle":
                    mover.x = nd.port(mover.side, (fixed.y - nd.y) / nd.h).x
        # straighten tiny jogs when the far side span allows it
        if p0.side in ("e", "w") and p1.side in ("e", "w") and abs(p0.y - p1.y) < 2.5 and not c.via:
            if p1.node is not None and p1.node.y + 1 < p0.y < p1.node.bottom - 1 and p1.node.shape == "rect":
                p1 = Port(p1.x, p0.y, p1.side, p1.node)
        if p0.side in ("n", "s") and p1.side in ("n", "s") and abs(p0.x - p1.x) < 2.5 and not c.via:
            if p1.node is not None and p1.node.x + 1 < p0.x < p1.node.right - 1 and p1.node.shape == "rect":
                p1 = Port(p0.x, p1.y, p1.side, p1.node)
        a, b = (p0.x, p0.y), (p1.x, p1.y)
        c.ctrl = None
        if c.route == "curve" and not c.via:
            return self._curve(c, p0, p1)
        if c.via:
            return [a, *[(float(x), float(y)) for x, y in c.via], b]
        r = c.route
        hs = lambda s: s in ("e", "w")
        if r == "auto":
            if p0.side is None and p1.side is None:
                r = "straight"
            elif hs(p0.side or "") and hs(p1.side or ""):
                r = "hvh"
            elif (p0.side in ("n", "s")) and (p1.side in ("n", "s")):
                r = "vhv"
            elif hs(p0.side or ""):
                r = "hv"
            else:
                r = "vh"
        if r == "straight" or abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6:
            return [a, b]
        if r == "hv":
            return [a, (b[0], a[1]), b]
        if r == "vh":
            return [a, (a[0], b[1]), b]
        if r == "hvh":
            m = c.mid if c.mid is not None else (a[0] + b[0]) / 2
            return [a, (m, a[1]), (m, b[1]), b]
        if r == "vhv":
            m = c.mid if c.mid is not None else (a[1] + b[1]) / 2
            return [a, (a[0], m), (b[0], m), b]
        return [a, b]

    _NORMAL = {"e": (1.0, 0.0), "w": (-1.0, 0.0), "n": (0.0, -1.0), "s": (0.0, 1.0)}

    def _curve(self, c: Connector, p0: Port, p1: Port) -> list[tuple[float, float]]:
        a, b = (p0.x, p0.y), (p1.x, p1.y)
        d = math.dist(a, b)
        if d < 1e-6:
            return [a, b]
        u = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
        n0 = self._NORMAL.get(p0.side or "", u)
        n1 = self._NORMAL.get(p1.side or "", (-u[0], -u[1]))
        k = max(4.0, c.bend * d)
        c1 = (a[0] + n0[0] * k, a[1] + n0[1] * k)
        c2 = (b[0] + n1[0] * k, b[1] + n1[1] * k)
        c.ctrl = (a, c1, c2, b)
        return [self._bez(c.ctrl, i / 24) for i in range(25)]

    @staticmethod
    def _bez(q, t: float) -> tuple[float, float]:
        m = 1 - t
        return (m ** 3 * q[0][0] + 3 * m * m * t * q[1][0] + 3 * m * t * t * q[2][0] + t ** 3 * q[3][0],
                m ** 3 * q[0][1] + 3 * m * m * t * q[1][1] + 3 * m * t * t * q[2][1] + t ** 3 * q[3][1])

    @staticmethod
    def _split(q, t: float):
        """de Casteljau: return (left, right) cubic halves at t."""
        lerp = lambda p, r: (p[0] + (r[0] - p[0]) * t, p[1] + (r[1] - p[1]) * t)
        p01, p12, p23 = lerp(q[0], q[1]), lerp(q[1], q[2]), lerp(q[2], q[3])
        p012, p123 = lerp(p01, p12), lerp(p12, p23)
        m = lerp(p012, p123)
        return (q[0], p01, p012, m), (m, p123, p23, q[3])

    def _curve_d(self, c: Connector) -> str:
        q = c.ctrl
        L = 0.62 * self._head_len(c.width)
        ts = [i / 400 for i in range(401)]
        t0, t1 = 0.0, 1.0
        if c.arrow in ("end", "both"):     # leave room for the arrowhead, measured along the curve end
            t1 = next((t for t in reversed(ts) if math.dist(self._bez(q, t), q[3]) >= L), 0.5)
        if c.arrow in ("start", "both"):
            t0 = next((t for t in ts if math.dist(self._bez(q, t), q[0]) >= L), 0.5)
        if t1 < 1.0:
            q = self._split(q, t1)[0]
        if t0 > 0.0:
            q = self._split(q, min(0.999, t0 / max(t1, 1e-6)))[1]
        f = lambda p: f"{p[0]:.2f} {p[1]:.2f}"
        return f"M {f(q[0])} C {f(q[1])} {f(q[2])} {f(q[3])}"

    def _resolve_all(self) -> None:
        for c in self.conns:
            pts = self._route(c)
            # drop zero-length segments
            clean = [pts[0]]
            for p in pts[1:]:
                if abs(p[0] - clean[-1][0]) > 1e-6 or abs(p[1] - clean[-1][1]) > 1e-6:
                    clean.append(p)
            c.pts = clean

    # ---- path emission ------------------------------------------------------------------
    @staticmethod
    def _head_len(width: float) -> float:
        return 2.6 + 1.6 * width

    def _hops_for(self, c: Connector, seg: tuple, r: float) -> list[float]:
        (x0, y0), (x1, y1) = seg
        if abs(y0 - y1) > 1e-6:
            return []
        lo, hi = sorted((x0, x1))
        xs = []
        for o in self.conns:
            if o is c or o.ctrl is not None:
                continue
            for (u0, v0), (u1, v1) in zip(o.pts, o.pts[1:]):
                if abs(u0 - u1) > 1e-6:
                    continue
                vlo, vhi = sorted((v0, v1))
                if lo + r + 0.8 < u0 < hi - r - 0.8 and vlo + 0.8 < y0 < vhi - 0.8:
                    xs.append(u0)
        return sorted(set(round(x, 2) for x in xs), reverse=x1 < x0)

    def _path_d(self, c: Connector) -> str:
        if c.ctrl is not None:
            return self._curve_d(c)
        pts = [list(p) for p in c.pts]
        L = self._head_len(c.width)
        if c.arrow in ("end", "both") and len(pts) >= 2:
            pts[-1] = self._shorten(pts[-2], pts[-1], 0.62 * L)
        if c.arrow in ("start", "both") and len(pts) >= 2:
            pts[0] = self._shorten(pts[1], pts[0], 0.62 * L)
        hop_r = 2.0
        d = [f"M {pts[0][0]:.2f} {pts[0][1]:.2f}"]
        n = len(pts)
        for i in range(1, n):
            a, b = pts[i - 1], pts[i]
            seg_len = math.dist(a, b)
            # corner trimming
            rad_in = min(c.corner, seg_len / 2) if i < n - 1 else 0.0
            if i < n - 1:
                nxt = pts[i + 1]
                rad_in = min(rad_in, math.dist(b, nxt) / 2)
            # hops along a horizontal segment
            if c.hop:
                for hx in self._hops_for(c, (tuple(c.pts[i - 1]), tuple(c.pts[i])), hop_r):
                    s = 1 if b[0] > a[0] else -1
                    d.append(f"L {hx - s * hop_r:.2f} {a[1]:.2f}")
                    d.append(f"A {hop_r:.2f} {hop_r:.2f} 0 0 {1 if s > 0 else 0} {hx + s * hop_r:.2f} {a[1]:.2f}")
            if rad_in > 0.05:
                ux, uy = (b[0] - a[0]) / seg_len, (b[1] - a[1]) / seg_len
                q0 = (b[0] - ux * rad_in, b[1] - uy * rad_in)
                nxt = pts[i + 1]
                l2 = math.dist(b, nxt)
                vx, vy = (nxt[0] - b[0]) / l2, (nxt[1] - b[1]) / l2
                q1 = (b[0] + vx * rad_in, b[1] + vy * rad_in)
                d.append(f"L {q0[0]:.2f} {q0[1]:.2f} Q {b[0]:.2f} {b[1]:.2f} {q1[0]:.2f} {q1[1]:.2f}")
            else:
                d.append(f"L {b[0]:.2f} {b[1]:.2f}")
        return " ".join(d)

    @staticmethod
    def _shorten(a, b, by: float) -> list[float]:
        L = math.dist(a, b)
        if L < 1e-6:
            return list(b)
        t = max(0.0, (L - by) / L)
        return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]

    def _marker(self, color: str, width: float) -> tuple[str, str]:
        L = self._head_len(width)
        mid = f"ah-{color.lstrip('#').lower()}-{int(width * 100)}"
        svg = (f'<marker id="{mid}" markerUnits="userSpaceOnUse" viewBox="0 0 10 8" refX="3.8" refY="4" '
               f'markerWidth="{L:.2f}" markerHeight="{L * 0.8:.2f}" orient="auto-start-reverse">'
               f'<path d="M0,0 L10,4 L0,8 L2.2,4 z" fill="{color}"/></marker>')
        return mid, svg

    def _label_pos(self, c: Connector) -> tuple[float, float, tuple[float, float]]:
        segs = list(zip(c.pts, c.pts[1:]))
        total = sum(math.dist(a, b) for a, b in segs) or 1.0
        target = total * c.label_at
        acc = 0.0
        for a, b in segs:
            L = math.dist(a, b)
            if acc + L >= target and L > 0:
                t = (target - acc) / L
                return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            acc += L
        a, b = segs[-1]
        return b[0], b[1], (1.0, 0.0)

    def _place_labels(self) -> None:
        for c in self.conns:
            if not c.label:
                continue
            x, y, (ux, uy) = self._label_pos(c)
            sz = c.label_size
            gap = 1.6 if abs(uy) < 0.5 else 2.6
            if c.label_side == "on":
                self.text(x, y, c.label, size=sz, color=c.label_color, anchor="middle", valign="middle", halo=True)
            elif abs(uy) < 0.5:  # horizontal segment
                if c.label_side == "below":
                    self.text(x, y + gap, c.label, size=sz, color=c.label_color, anchor="middle", valign="top")
                else:
                    self.text(x, y - gap - 0.22 * sz, c.label, size=sz, color=c.label_color, anchor="middle")
            else:
                if c.label_side in ("left", "above"):
                    self.text(x - gap - 0.5, y, c.label, size=sz, color=c.label_color, anchor="end", valign="middle")
                else:
                    self.text(x + gap + 0.5, y, c.label, size=sz, color=c.label_color, anchor="start", valign="middle")

    # ---- rendering ------------------------------------------------------------------------
    def _text_svg(self, t: TextItem) -> str:
        out = []
        prev_shift = 0.0
        xs, _ = layout_runs(t.runs, t.size)
        stacked = any(r.back for r in t.runs)
        for r, rx in zip(t.runs, xs):
            attrs = [f'font-family="{FAMILY_CSS[r.fam]}"']
            if stacked:
                attrs.append(f'x="{t.x + rx:.2f}"')
            if r.bold:
                attrs.append('font-weight="bold"')
            if r.italic:
                attrs.append('font-style="italic"')
            if abs(r.scale - 1.0) > 1e-6:
                attrs.append(f'font-size="{t.size * r.scale:.2f}"')
            dy = (r.shift - prev_shift) * t.size
            if abs(dy) > 1e-6:
                attrs.append(f'dy="{dy:.2f}"')
            prev_shift = r.shift
            out.append(f'<tspan {" ".join(attrs)}>{html.escape(r.text)}</tspan>')
        halo = ""
        if t.halo:
            x0, y0, x1, y1 = t.bbox
            hc = t.halo if isinstance(t.halo, str) else "#FFFFFF"
            halo = (f'<rect x="{x0 - 1.0:.2f}" y="{y0 - 0.4:.2f}" width="{x1 - x0 + 2.0:.2f}" '
                    f'height="{y1 - y0 + 0.8:.2f}" fill="{hc}"/>')
        return (f'{halo}<text x="{t.x:.2f}" y="{t.y:.2f}" font-size="{t.size:.2f}" fill="{t.color}" '
                f'xml:space="preserve" style="white-space:pre">{"".join(out)}</text>')

    def _node_svg(self, nd: Node) -> str:
        if nd.shape == "none" or (nd.fill is None and nd.stroke is None):
            return ""
        fill = nd.fill or "none"
        st = f'stroke="{nd.stroke}" stroke-width="{nd.stroke_w:.2f}"' if nd.stroke else 'stroke="none"'
        da = f' stroke-dasharray="{nd.dashed}"' if nd.dashed else ""
        if nd.shape == "circle":
            return f'<circle cx="{nd.cx:.2f}" cy="{nd.cy:.2f}" r="{nd.w / 2:.2f}" fill="{fill}" {st}{da}/>'
        return (f'<rect x="{nd.x:.2f}" y="{nd.y:.2f}" width="{nd.w:.2f}" height="{nd.h:.2f}" rx="{nd.rx:.2f}" '
                f'fill="{fill}" {st}{da}/>')

    def content_bbox(self) -> BBox:
        xs, ys = [], []
        for nd in self.nodes:
            if nd.shape != "none" or nd.texts:
                xs += [nd.x, nd.right]
                ys += [nd.y, nd.bottom]
        for t in self.texts:
            b = t.bbox
            xs += [b[0], b[2]]
            ys += [b[1], b[3]]
        for c in self.conns:
            for p in c.pts:
                xs.append(p[0])
                ys.append(p[1])
        for _, _, bb in self.raws:
            if bb:
                xs += [bb[0], bb[2]]
                ys += [bb[1], bb[3]]
        if not xs:
            return (0, 0, self.W, self.H or 0)
        return (min(xs), min(ys), max(xs), max(ys))

    def _finalize(self) -> None:
        if getattr(self, "_final", False):
            return
        self._resolve_all()
        self._place_labels()
        if self.H is None:
            self.H = self.content_bbox()[3] + self.margin
        self._final = True

    def to_svg(self) -> str:
        self._finalize()
        layers: list[tuple[float, int, str]] = []
        k = 0
        for nd in self.nodes:
            s = self._node_svg(nd)
            if s:
                layers.append((nd.z, k, s)); k += 1
            for z, extra in nd.extra_svg:
                layers.append((nd.z + z, k, extra)); k += 1
        markers: dict[str, str] = {}
        for c in self.conns:
            if len(c.pts) < 2:
                continue
            mk = ""
            if c.arrow != "none":
                mid, msvg = self._marker(c.color, c.width)
                markers[mid] = msvg
                if c.arrow in ("end", "both"):
                    mk += f' marker-end="url(#{mid})"'
                if c.arrow in ("start", "both"):
                    mk += f' marker-start="url(#{mid})"'
            da = f' stroke-dasharray="{c.dash}"' if c.dash else ""
            layers.append((c.z, k, f'<path d="{self._path_d(c)}" fill="none" stroke="{c.color}" '
                                   f'stroke-width="{c.width:.2f}" stroke-linejoin="round"{da}{mk}/>')); k += 1
        for z, s, _ in self.raws:
            layers.append((z, k, s)); k += 1
        for t in self.texts:
            layers.append((t.z, k, self._text_svg(t))); k += 1
        layers.sort(key=lambda x: (x[0], x[1]))
        W, H = self.W, self.H
        return "\n".join([
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.2f} {H:.2f}" width="{W:.2f}pt" height="{H:.2f}pt">',
            "<defs>", *markers.values(), "</defs>",
            f'<rect x="0" y="0" width="{W:.2f}" height="{H:.2f}" fill="#FFFFFF"/>',
            *[s for _, _, s in layers],
            "</svg>",
        ])

    # ---- lint -----------------------------------------------------------------------------
    def lint(self, *, quiet: bool = False) -> list[tuple[str, str]]:
        """Scene-level checks. Returns [(level, message)], level in ERROR/WARN/INFO."""
        self._finalize()
        out: list[tuple[str, str]] = []
        E = lambda m: out.append(("ERROR", m))
        Wn = lambda m: out.append(("WARN", m))
        I = lambda m: out.append(("INFO", m))
        txt = lambda t: "".join(r.text for r in t.runs)[:40]

        def inter(a: BBox, b: BBox, tol: float = 0.0) -> float:
            w = min(a[2], b[2]) - max(a[0], b[0]) - tol
            h = min(a[3], b[3]) - max(a[1], b[1]) - tol
            return max(0.0, w) * max(0.0, h)

        def inside(a: BBox, b: BBox, tol: float = 0.3) -> bool:
            return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[2] <= b[2] + tol and a[3] <= b[3] + tol

        # 1 font floors
        for t in self.texts:
            for r in t.runs:
                eff = t.size * r.scale
                lim = self.floor if r.scale >= 0.99 else self.script_floor
                if r.text.strip() and eff < lim - 1e-6:
                    E(f"font {eff:.2f}pt < floor {lim}pt: {txt(t)!r}")
                    break
        # 1a unsupported TeX commands are shown literally
        for t in self.texts:
            raw = "".join(r.text for r in t.runs if r.fam == "serif")   # math runs only; code may hold '\'
            if "\\" in raw:
                E(f"unsupported TeX command shown literally: {raw[:40]!r} (see _SYMBOLS / _ACCENTS in figkit)")
        # 1b glyphs the chosen font lacks -> browser falls back, often to a Type 3 emoji font
        missing = set()
        for t in self.texts:
            for r in t.runs:
                f = _font(r.fam, r.bold, r.italic)
                for ch in r.text:
                    if ch.strip() and not f.has_glyph(ord(ch)):
                        missing.add(ch)
        if missing:
            Wn(f"glyphs not in the font, will fall back (check for Type 3 in qa_figure): {''.join(sorted(missing))}")
        # 2 text overflow from owner box
        for nd in self.nodes:
            if nd.shape == "none" or nd.container:
                continue
            for t in nd.texts:
                if not inside(t.bbox, nd.bbox, tol=-0.6 if nd.shape == "rect" else 0.5):
                    E(f"text overflows its box {nd.name or ''}: {txt(t)!r}")
        # 2b free text straddling a box/panel border
        for t in self.texts:
            for nd in self.nodes:
                if nd.shape == "none" or (nd.fill is None and nd.stroke is None) or t.owner is nd:
                    continue
                if nd.allow_overlap or (t.owner is not None and t.owner.allow_overlap):
                    continue  # deliberate corner badges, stacked cards
                tb = t.bbox
                if inter(tb, nd.bbox, tol=0.3) > 0 and not inside(tb, nd.bbox, tol=0.3):
                    E(f"text straddles the border of {nd.name or nd.bbox}: {txt(t)!r}")
        # 3 partial overlaps between boxes
        solid = [n for n in self.nodes if n.shape != "none" and not n.allow_overlap]
        for i, a in enumerate(solid):
            for b in solid[i + 1:]:
                if inside(a.bbox, b.bbox) or inside(b.bbox, a.bbox):
                    continue
                if inter(a.bbox, b.bbox, tol=0.4) > 0:
                    E(f"boxes overlap: {a.name or a.bbox} / {b.name or b.bbox}")
        # 4 text-text overlaps
        for i, a in enumerate(self.texts):
            for b in self.texts[i + 1:]:
                if inter(a.bbox, b.bbox, tol=0.3) > 0.5:
                    E(f"text overlaps text: {txt(a)!r} / {txt(b)!r}")
        # 5 text crossed by a wire, wire through unrelated box
        for c in self.conns:
            ends = [e.node if isinstance(e, Port) else e for e in (c.src, c.dst)]
            ends = [e for e in ends if isinstance(e, Node)]
            for (x0, y0), (x1, y1) in zip(c.pts, c.pts[1:]):
                seg = (min(x0, x1) - 0.2, min(y0, y1) - 0.2, max(x0, x1) + 0.2, max(y0, y1) + 0.2)
                for t in self.texts:
                    if t.halo:
                        continue
                    if inter(seg, t.bbox, tol=0.6) > 0:
                        E(f"wire crosses text {txt(t)!r}")
                for nd in solid:
                    if nd in ends or nd.container:
                        continue
                    if any(inside(e.bbox, nd.bbox) for e in ends):
                        continue  # nd is a group containing an endpoint
                    inner = (nd.x + 0.8, nd.y + 0.8, nd.right - 0.8, nd.bottom - 0.8)
                    if inter(seg, inner) > 0 or (seg[2] - seg[0] < 0.5 and inner[0] < seg[0] < inner[2] and seg[1] < inner[3] and seg[3] > inner[1]) \
                            or (seg[3] - seg[1] < 0.5 and inner[1] < seg[1] < inner[3] and seg[0] < inner[2] and seg[2] > inner[0]):
                        Wn(f"wire passes through box {nd.name or nd.bbox}")
        # 6 near-misalignment
        keys = {"left": lambda n: n.x, "right": lambda n: n.right, "cx": lambda n: n.cx,
                "top": lambda n: n.y, "bottom": lambda n: n.bottom, "cy": lambda n: n.cy}
        boxes = [n for n in self.nodes if n.shape == "rect" and not n.container]
        seen = set()
        cand = [n for n in boxes if not n.allow_overlap and n.stroke]
        for i, a in enumerate(cand):
            for b in cand[i + 1:]:
                same_col = min(a.right, b.right) - max(a.x, b.x) > 0
                same_row = min(a.bottom, b.bottom) - max(a.y, b.y) > 0
                for k, f in keys.items():
                    if (k in ("left", "right", "cx") and not same_col) or (k in ("top", "bottom", "cy") and not same_row):
                        continue
                    d = abs(f(a) - f(b))
                    if 0.05 < d < 1.5 and (a.name, b.name, k) not in seen:
                        seen.add((a.name, b.name, k))
                        Wn(f"near-aligned {k} ({d:.2f}pt): {a.name or a.bbox} / {b.name or b.bbox} - snap or offset clearly")
        # 6b rhythm: siblings in one row (or column) whose gaps are nearly but not exactly equal
        for axis in ("x", "y"):
            lanes: list[list[Node]] = []
            for n in sorted(cand, key=(lambda n: n.cy) if axis == "x" else (lambda n: n.cx)):
                key = n.cy if axis == "x" else n.cx
                if lanes and abs((lanes[-1][0].cy if axis == "x" else lanes[-1][0].cx) - key) < 0.6:
                    lanes[-1].append(n)
                else:
                    lanes.append([n])
            for lane in lanes:
                if len(lane) < 3:
                    continue
                lane.sort(key=(lambda n: n.x) if axis == "x" else (lambda n: n.y))
                gaps = [(b.x - a.right) if axis == "x" else (b.y - a.bottom) for a, b in zip(lane, lane[1:])]
                gaps = [g for g in gaps if g > 0]
                odd = [(g1, g2) for g1, g2 in zip(gaps, gaps[1:]) if 0.05 < abs(g1 - g2) < 1.5]
                if odd:
                    Wn(f"uneven rhythm in a {'row' if axis == 'x' else 'column'} of {len(lane)} ({', '.join(n.name or '?' for n in lane[:4])}): "
                       f"gaps {', '.join(f'{g:.1f}' for g in gaps)}pt nearly equal - make them equal (fig.sp) or clearly different")
        # 6c radius tiers
        radii = {round(n.rx, 1) for n in boxes if (n.stroke or n.fill) and n.w > 4 and n.h > 4}
        if len(radii) > 2:
            Wn(f"{len(radii)} corner radii {sorted(radii)}pt; keep to two tiers (principles.md 5.13)")
        # 7b non-text contrast: meaning-bearing wires >= 3:1 on white (WCAG 1.4.11)
        faint = [c for c in self.conns if c.kind in ("main", "data", "control", "write") and contrast(c.color, "#FFFFFF") < 3.0]
        if faint:
            Wn(f"{len(faint)} meaning-bearing wire(s) below 3:1 on white (e.g. {faint[0].color} "
               f"{contrast(faint[0].color, '#FFFFFF'):.1f}:1); use the palette's edge or dark step, or kind='aux'/'leader'")
        # 7 contrast
        for t in self.texts:
            cont = [n for n in self.nodes if n.fill and inside(t.bbox, n.bbox, tol=0.5)]
            bg = t.bg or (t.halo if isinstance(t.halo, str) else "") or                 (min(cont, key=lambda n: n.w * n.h).fill if cont else "#FFFFFF")
            cr = contrast(t.color, bg)
            if cr < 4.5:
                Wn(f"low contrast {cr:.1f}:1 for {txt(t)!r} on {bg}")
        # 8 canvas bounds and wasted margins
        bx = self.content_bbox()
        if bx[0] < -0.01 or bx[1] < -0.01 or bx[2] > self.W + 0.01 or bx[3] > (self.H or 1e9) + 0.01:
            E(f"content {tuple(round(v, 1) for v in bx)} outside canvas {self.W:.1f}x{self.H:.1f}pt")
        if bx[0] > 6 or self.W - bx[2] > 6:
            Wn(f"side whitespace {bx[0]:.1f}/{self.W - bx[2]:.1f}pt wastes column width")
        # 9 colour budget, box fills, hybrid image resolution, and text budget
        hues = set()
        for col in [n.stroke for n in self.nodes if n.stroke] + [n.fill for n in self.nodes if n.fill] + \
                   [c.color for c in self.conns] + [t.color for t in self.texts]:
            h, l, s = colorsys.rgb_to_hls(*_hex(col))
            if s > 0.25 and 0.12 < l < 0.95:
                hues.add(round(h * 12) % 12)
        if len(hues) > 4:
            Wn(f"{len(hues)} hue families in use; keep to <= 3 accents + verdict colours")
        node_fills = {n.fill.upper() for n in self.nodes if n.fill}
        if len(node_fills) > 8:
            Wn(f"{len(node_fills)} distinct node fill colours; keep <= 8 (white ground + focal accents)")
        for im in self.images:
            nd = im["node"]
            eff_dpi = min(im["px_w"] / max(nd.w / 72.0, 1e-6), im["px_h"] / max(nd.h / 72.0, 1e-6))
            im["eff_dpi"] = eff_dpi
            if eff_dpi < 200.0:
                E(f"hybrid image {nd.name!r} effective resolution {eff_dpi:.0f} dpi < 200 dpi at print size")
            elif eff_dpi < 300.0:
                Wn(f"hybrid image {nd.name!r} effective resolution {eff_dpi:.0f} dpi < 300 dpi (recommended >= 300 dpi)")
        words = sum(len("".join(r.text for r in t.runs).split()) for t in self.texts)
        area = self.W * (self.H or 1) / 5184.0
        extra_im = f", hybrid images {len(self.images)}" if self.images else ""
        I(f"size {self.W / 72:.2f}x{(self.H or 0) / 72:.2f} in, {len(self.texts)} text lines, {words} words "
          f"({words / max(area, 1e-6):.1f}/in^2), {len(boxes)} boxes, {len(self.conns)} wires, "
          f"hue families {len(hues)}, node fills {len(node_fills)}{extra_im}")
        if not quiet:
            for lv, m in out:
                print(f"  {lv}: {m}")
        return out

    # ---- export -------------------------------------------------------------------------------
    def export(self, stem: str | pathlib.Path, *, preview_dpi: int = 300, strict: bool = True,
               office: Sequence[str] = (), allow_raster: bool | None = None) -> dict:
        """Write <stem>.svg, <stem>.pdf, <stem>.png. strict: refuse to export when lint has ERRORs.

        office: also write editable Office files, any of "pptx" (python-pptx) and "vsdx" (needs Visio).
        allow_raster: permit embedded hybrid/photo raster images (defaults to True when fig.image() was used).
        """
        issues = self.lint(quiet=True)
        errs = [m for lv, m in issues if lv == "ERROR"]
        for lv, m in issues:
            print(f"  {lv}: {m}")
        if errs and strict:
            raise RuntimeError(f"{len(errs)} lint error(s); fix them or export(strict=False) for a draft")
        stem = pathlib.Path(stem)
        stem.parent.mkdir(parents=True, exist_ok=True)
        svg = self.to_svg()
        svg_p, pdf_p, png_p = stem.with_suffix(".svg"), stem.with_suffix(".pdf"), stem.with_suffix(".png")
        svg_p.write_text(svg, encoding="utf-8")
        svg_to_pdf(svg_p, pdf_p, self.W / 72.0, self.H / 72.0)
        doc = fitz.open(pdf_p)
        page = doc[0]
        info = {"pages": len(doc), "width_pt": round(page.rect.width, 2), "height_pt": round(page.rect.height, 2),
                "raster_images": len(page.get_images(full=True)), "hybrid_images": len(self.images),
                "lint_errors": len(errs), "lint_warnings": sum(lv == "WARN" for lv, _ in issues)}
        page.get_pixmap(dpi=preview_dpi, alpha=False).save(png_p)
        doc.close()
        raster_ok = bool(self.images) if allow_raster is None else bool(allow_raster)
        if info["pages"] != 1 or (info["raster_images"] and not raster_ok):
            raise RuntimeError(f"export not single-page vector: {info}")
        if office:
            import office_export  # same directory
            for fmt in office:
                if fmt == "pptx":
                    info["pptx"] = str(office_export.to_pptx(self, stem.with_suffix(".pptx")))
                elif fmt == "vsdx":
                    info["vsdx"] = str(office_export.to_vsdx(self, stem.with_suffix(".vsdx")))
                else:
                    raise ValueError(f"unknown office format {fmt!r}")
        print(f"exported {pdf_p} {info}")
        return info


# --------------------------------------------------------------------------------------
# SVG -> PDF through headless Chromium
# --------------------------------------------------------------------------------------

def find_browser() -> pathlib.Path:
    cands = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
    for c in cands:
        if pathlib.Path(c).exists():
            return pathlib.Path(c)
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        f = shutil.which(name)
        if f:
            return pathlib.Path(f)
    raise FileNotFoundError("no Chrome/Edge found for SVG->PDF export")


def svg_to_pdf(svg_path: pathlib.Path, pdf_path: pathlib.Path, w_in: float, h_in: float) -> None:
    svg = pathlib.Path(svg_path).read_text(encoding="utf-8")
    svg = svg.split("?>", 1)[-1]
    page = (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>@page {{ size: {w_in:.4f}in {h_in:.4f}in; margin: 0; }}"
            f"html,body {{ margin:0; padding:0; width:{w_in:.4f}in; height:{h_in:.4f}in; overflow:hidden; }}"
            f"svg {{ display:block; width:{w_in:.4f}in; height:{h_in:.4f}in; }}</style></head><body>{svg}</body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = pathlib.Path(tmp)
        hp = tmp_p / "fig.html"
        hp.write_text(page, encoding="utf-8")
        cmd = [str(find_browser()), "--headless=new", "--disable-gpu", "--no-sandbox", f"--user-data-dir={tmp_p / 'prof'}",
               "--no-pdf-header-footer", f"--print-to-pdf={pathlib.Path(pdf_path).resolve()}", hp.as_uri()]
        subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=120)


# --------------------------------------------------------------------------------------
# Domain primitives (ML / signal-processing method figures)
# --------------------------------------------------------------------------------------

def icon(fig: Figure, kind: str, cx: float, cy: float, size: float = 6.0, color: str | None = None) -> None:
    """Small vector icons: snowflake (frozen), flame (trainable), key, lock, check, cross, db, doc."""
    r = size / 2
    p = fig.pal
    col = fig.color(color) if color else None
    s = []
    if kind == "snowflake":
        c = col or p["muted"]
        for k in range(3):
            a = math.radians(k * 60 + 30)
            dx, dy = r * math.cos(a), r * math.sin(a)
            s.append(f'<line x1="{cx - dx:.2f}" y1="{cy - dy:.2f}" x2="{cx + dx:.2f}" y2="{cy + dy:.2f}" stroke="{c}" stroke-width="{size * 0.09:.2f}" stroke-linecap="round"/>')
        for k in range(6):
            a = math.radians(k * 60 + 30)
            px, py = cx + r * 0.6 * math.cos(a), cy + r * 0.6 * math.sin(a)
            for sg in (-1, 1):
                t = a + sg * math.radians(50)
                s.append(f'<line x1="{px:.2f}" y1="{py:.2f}" x2="{px + r * 0.32 * math.cos(t):.2f}" y2="{py + r * 0.32 * math.sin(t):.2f}" stroke="{c}" stroke-width="{size * 0.075:.2f}" stroke-linecap="round"/>')
    elif kind == "flame":
        c = col or p["b"]["edge"]
        k = size / 12
        s.append(f'<g transform="translate({cx - 5 * k:.2f},{cy - 6 * k:.2f}) scale({k:.3f})"><path d="M5.5 0.5 C7.5 3.2 9.5 4.8 9.2 8.0 C9.0 10.2 7.2 11.6 5.0 11.6 C2.8 11.6 1.0 10.1 1.0 7.9 C1.0 5.9 2.2 4.4 3.2 3.4 C3.0 5.0 4.0 5.6 4.5 5.6 C4.0 3.7 4.7 1.8 5.5 0.5 Z" fill="{mix(c, "#FFFFFF", 0.45)}" stroke="{c}" stroke-width="1.0" stroke-linejoin="round"/></g>')
    elif kind == "key":
        c = col or p["a"]["edge"]
        k = size / 11
        s.append(f'<g transform="translate({cx - 7 * k:.2f},{cy - 5.5 * k:.2f}) scale({k:.3f})" stroke="{c}" fill="none" stroke-linecap="round" stroke-width="1.5"><circle cx="4.2" cy="5.5" r="3.1"/><path d="M7.3 5.5 H14 M11.2 5.5 V8.3 M13.5 5.5 V8"/></g>')
    elif kind == "lock":
        c = col or p["muted"]
        k = size / 12
        s.append(f'<g transform="translate({cx - 5 * k:.2f},{cy - 6 * k:.2f}) scale({k:.3f})" stroke="{c}" stroke-width="1.3"><path d="M2.5 5.2 V3.6 A2.5 2.5 0 0 1 7.5 3.6 V5.2" fill="none"/><rect x="1.4" y="5.2" width="7.2" height="5.6" rx="1.2" fill="#FFFFFF"/></g>')
    elif kind in ("check", "cross"):
        acc = p["ok"] if kind == "check" else p["err"]
        c = col or acc["edge"]
        s.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{acc["fill"]}" stroke="{c}" stroke-width="{size * 0.08:.2f}"/>')
        if kind == "check":
            s.append(f'<path d="M {cx - r * .45:.2f} {cy:.2f} L {cx - r * .1:.2f} {cy + r * .38:.2f} L {cx + r * .5:.2f} {cy - r * .36:.2f}" fill="none" stroke="{c}" stroke-width="{size * 0.12:.2f}" stroke-linecap="round" stroke-linejoin="round"/>')
        else:
            d = r * 0.4
            s.append(f'<path d="M {cx - d:.2f} {cy - d:.2f} L {cx + d:.2f} {cy + d:.2f} M {cx + d:.2f} {cy - d:.2f} L {cx - d:.2f} {cy + d:.2f}" stroke="{c}" stroke-width="{size * 0.12:.2f}" stroke-linecap="round"/>')
    elif kind == "db":
        c = col or p["border"]
        w, h = size * 0.8, size
        e = h * 0.16
        s.append(f'<path d="M {cx - w / 2:.2f} {cy - h / 2 + e:.2f} V {cy + h / 2 - e:.2f} A {w / 2:.2f} {e:.2f} 0 0 0 {cx + w / 2:.2f} {cy + h / 2 - e:.2f} V {cy - h / 2 + e:.2f}" fill="#FFFFFF" stroke="{c}" stroke-width="0.6"/>'
                 f'<ellipse cx="{cx:.2f}" cy="{cy - h / 2 + e:.2f}" rx="{w / 2:.2f}" ry="{e:.2f}" fill="#FFFFFF" stroke="{c}" stroke-width="0.6"/>')
    elif kind == "doc":
        c = col or p["border"]
        w, h = size * 0.78, size
        f = w * 0.3
        x0, y0 = cx - w / 2, cy - h / 2
        s.append(f'<path d="M {x0:.2f} {y0:.2f} H {x0 + w - f:.2f} L {x0 + w:.2f} {y0 + f:.2f} V {y0 + h:.2f} H {x0:.2f} Z" fill="#FFFFFF" stroke="{c}" stroke-width="0.6" stroke-linejoin="round"/>'
                 + "".join(f'<line x1="{x0 + w * .2:.2f}" y1="{y0 + h * t:.2f}" x2="{x0 + w * .8:.2f}" y2="{y0 + h * t:.2f}" stroke="{c}" stroke-width="0.45"/>' for t in (0.45, 0.6, 0.75)))
    else:
        raise ValueError(f"unknown icon {kind!r}")
    fig.raw("".join(s), z=2.5, bbox=(cx - r, cy - r, cx + r, cy + r))


def badge(fig: Figure, cx: float, cy: float, num: int | str, *, color: str = "ink", r: float | None = None) -> Node:
    """Filled circled step number (1, 2, 3)."""
    r = r or fig.body * 0.62
    col = fig.color(color)
    node = Node(cx - r, cy - r, 2 * r, 2 * r, col, None, 0, 0, None, shape="circle", name=f"badge{num}", allow_overlap=True)
    fig.nodes.append(node)
    fig.text(cx, cy, str(num), size=max(fig.floor, r * 1.3), color="#FFFFFF", bold=True, anchor="middle", valign="middle", owner=node)
    return node


def layer_stack(fig: Figure, x: float, y: float, w: float, labels: Sequence[str], *, row_h: float | None = None,
                gap: float = 3.0, highlight: dict[int, str] | None = None, frozen_icon: bool = True,
                horizontal: bool = False) -> list[Node]:
    """Stack of layer blocks (vertical by default). highlight: {index: style} e.g. {2: 'a'}."""
    highlight = highlight or {}
    row_h = row_h or fig.body * 2.0
    nodes = []
    for i, lb in enumerate(labels):
        st = highlight.get(i, "frozen")
        if horizontal:
            nd = fig.box(x + i * (w + gap), y, w, row_h, text=lb, style=st, name=f"layer{i}")
        else:
            nd = fig.box(x, y + i * (row_h + gap), w, row_h, text=lb, style=st, name=f"layer{i}")
        if frozen_icon and st == "frozen":
            for t in nd.texts:
                t.x -= fig.body * 0.45
            icon(fig, "snowflake", nd.right - fig.body * 0.75, nd.cy, size=fig.body * 0.85)
        nodes.append(nd)
    for a, b in zip(nodes, nodes[1:]):
        fig.connect(a, b, src_side="e" if horizontal else "s", dst_side="w" if horizontal else "n", arrow="none",
                    kind="data", hop=False)
    return nodes


def zoom_cone(fig: Figure, src: Node, dst: Node, *, side: str = "e", color: str = "a") -> None:
    """Translucent dashed wedge from a small node to its zoomed-in panel."""
    edge = fig.color(color)
    fill = mix(edge, "#FFFFFF", 0.9)
    if side == "e":
        pts = [(src.right, src.y), (dst.x, dst.y), (dst.x, dst.bottom), (src.right, src.bottom)]
    elif side == "s":
        pts = [(src.x, src.bottom), (dst.x, dst.y), (dst.right, dst.y), (src.right, src.bottom)]
    else:
        raise ValueError("side must be e or s")
    poly = " ".join(f"{a:.2f},{b:.2f}" for a, b in pts)
    fig.raw(f'<polygon points="{poly}" fill="{fill}" stroke="none"/>'
            f'<path d="M {pts[0][0]:.2f} {pts[0][1]:.2f} L {pts[1][0]:.2f} {pts[1][1]:.2f} M {pts[3][0]:.2f} {pts[3][1]:.2f} L {pts[2][0]:.2f} {pts[2][1]:.2f}" '
            f'stroke="{edge}" stroke-width="0.5" stroke-dasharray="2 1.5" fill="none"/>', z=-0.5)


def stacked_cards(fig: Figure, x: float, y: float, w: float, h: float, *, count: int = 3, offset: float = 2.2,
                  styles: Sequence[str] = ("frozen", "b", "a"), title: str = "", text: str = "") -> Node:
    """Pile of cards (slot bank, memory, dataset). Returns the front card."""
    for i in range(count - 1, 0, -1):
        st = fig.style(styles[i] if i < len(styles) else "frozen")
        nd = Node(x + i * offset, y - i * offset, w, h, st["fill"], st["stroke"], 0.6, fig.corner, None,
                  name=f"card{i}", allow_overlap=True, z=-0.2)
        fig.nodes.append(nd)
    front = fig.box(x, y, w, h, title=title, text=text, style=styles[0] if styles else "plain", name="card0",
                    allow_overlap=True)
    return front


def matrix_grid(fig: Figure, x: float, y: float, w: float, h: float, *, rows: int = 3, cols: int = 4,
                label: str = "$W$", active: Sequence[tuple[int, int, str]] = (), style: str = "frozen",
                name: str = "") -> Node:
    """Weight-matrix block with grid lines; active=[(r, c, style)] tints cells."""
    nd = fig.box(x, y, w, h, style=style, name=name or "matrix")
    cw, ch = w / cols, h / rows
    s = []
    for r, c, st in active:
        s.append(f'<rect x="{x + c * cw + .5:.2f}" y="{y + r * ch + .5:.2f}" width="{cw - 1:.2f}" height="{ch - 1:.2f}" fill="{fig.style(st)["fill"]}"/>')
    hair = fig.pal["hair"]
    for c in range(1, cols):
        s.append(f'<line x1="{x + c * cw:.2f}" y1="{y + .5:.2f}" x2="{x + c * cw:.2f}" y2="{y + h - .5:.2f}" stroke="{hair}" stroke-width="0.35"/>')
    for r in range(1, rows):
        s.append(f'<line x1="{x + .5:.2f}" y1="{y + r * ch:.2f}" x2="{x + w - .5:.2f}" y2="{y + r * ch:.2f}" stroke="{hair}" stroke-width="0.35"/>')
    nd.extra_svg.append((0.1, "".join(s)))
    if label:
        fig.text(x + w / 2, y + h / 2, label, size=fig.body + 0.5, anchor="middle", valign="middle", owner=nd,
                 halo=nd.fill or True)
    return nd


def lora(fig: Figure, x: float, cy: float, w: float, h: float, *, neck: float | None = None, rank: str = "r",
         label: str = "", style: str = "a", name: str = "") -> Node:
    """Low-rank adapter drawn as two trapezoids (A down, B up) with a rank neck. Returns bbox node."""
    st = fig.style(style)
    # neck must hold the rank digit at the floor size (2026-11-27: h*0.38 let "4" stick out of a 4.2 pt neck)
    neck = max(neck or h * 0.50, fig.floor + 2.4)
    nw = max(fig.body * 1.4, fig.text_width(rank, fig.floor) + 2)
    tw = (w - nw) / 2
    x1, x2, x3 = x + tw, x + tw + nw, x + w
    ho, hn = h / 2, neck / 2
    nd = Node(x, cy - ho, w, h, None, None, 0, 0, None, shape="rect", name=name or "lora")
    fig.nodes.append(nd)
    poly = lambda pts: " ".join(f"{a:.2f},{b:.2f}" for a, b in pts)
    nd.extra_svg.append((0.0,
        f'<polygon points="{poly([(x, cy - ho), (x1, cy - hn), (x1, cy + hn), (x, cy + ho)])}" fill="{st["fill"]}" stroke="{st["stroke"]}" stroke-width="0.6" stroke-linejoin="round"/>'
        f'<polygon points="{poly([(x2, cy - hn), (x3, cy - ho), (x3, cy + ho), (x2, cy + hn)])}" fill="{st["fill"]}" stroke="{st["stroke"]}" stroke-width="0.6" stroke-linejoin="round"/>'
        f'<rect x="{x1:.2f}" y="{cy - hn:.2f}" width="{nw:.2f}" height="{neck:.2f}" fill="#FFFFFF" stroke="{st["stroke"]}" stroke-width="0.5"/>'))
    fig.text((x1 + x2) / 2, cy, rank, size=fig.floor, color=st["text"], anchor="middle", valign="middle", owner=nd)
    # A/B at the floor size, set toward the wide outer end so the slanted edges never touch the glyphs
    fig.text(x + 0.42 * tw, cy, "$A$", size=fig.floor, color=st["text"], anchor="middle", valign="middle", owner=nd)
    fig.text(x3 - 0.42 * tw, cy, "$B$", size=fig.floor, color=st["text"], anchor="middle", valign="middle", owner=nd)
    if label:
        fig.text(x + w / 2, cy + ho + 1.5, label, size=fig.body, color=st["text"], anchor="middle", valign="top")
    return nd


def gate_track(fig: Figure, x: float, y: float, w: float, h: float, spans: Sequence[tuple[float, float]], *,
               color: str = "a", label: str = "", ticks: Sequence[tuple[float, str]] = ()) -> Node:
    """Binary gate over time/tokens: baseline with raised spans [(u0, u1)] in [0, 1]."""
    edge = fig.color(color)
    fill = mix(edge, "#FFFFFF", 0.82)
    lo, hi = y + h, y
    pts = [(x, lo)]
    s = []
    for u0, u1 in spans:
        a0, a1 = x + u0 * w, x + u1 * w
        s.append(f'<rect x="{a0:.2f}" y="{hi:.2f}" width="{a1 - a0:.2f}" height="{h:.2f}" fill="{fill}"/>')
        pts += [(a0, lo), (a0, hi), (a1, hi), (a1, lo)]
    pts.append((x + w, lo))
    s.append(f'<polyline points="{" ".join(f"{a:.2f},{b:.2f}" for a, b in pts)}" fill="none" stroke="{edge}" stroke-width="0.8"/>')
    nd = Node(x, y, w, h, None, None, 0, 0, None, name=label or "gate", allow_overlap=True)
    nd.extra_svg.append((0.0, "".join(s)))
    fig.nodes.append(nd)
    if label:
        fig.text(x - 2.0, y + h / 2, label, size=fig.body, color=edge, anchor="end", valign="middle")
    for u, t in ticks:
        fig.text(x + u * w, lo + 1.2, t, size="small", color="muted", anchor="middle", valign="top", fam="mono")
    return nd


def code_card(fig: Figure, x: float, y: float, w: float, lines: Sequence[dict | str], *, title: str = "",
              size: float | str = "code", style: str = "plain", name: str = "") -> Node:
    """Monospace box. lines: str or {'text', 'color', 'marks': [(c0, c1, style, dashed?)]} with char columns."""
    sz = fig._sz(size)
    lh = sz * 1.32
    pad = 3.0
    top = (fig.size["title"] * 1.3 + pad) if title else pad
    h = top + lh * len(lines) + pad - (lh - sz) * 0.5
    nd = fig.box(x, y, w, h, style=style, name=name or "code")
    if title:
        fig.text(x + pad, y + pad + 0.74 * fig.size["title"], title, size="title", bold=True, owner=nd)
    f = _font("mono", False, False)
    s = []
    for i, spec in enumerate(lines):
        spec = {"text": spec} if isinstance(spec, str) else spec
        base = y + top + i * lh + 0.74 * sz
        txt = spec["text"]
        for m in spec.get("marks", ()):
            c0, c1, st = m[0], m[1], m[2]
            dashed = m[3] if len(m) > 3 else None
            x0 = x + pad + f.text_length(txt[:c0], fontsize=sz) - 0.8
            x1 = x + pad + f.text_length(txt[:c1], fontsize=sz) + 0.8
            sty = fig.style(st)
            da = f' stroke-dasharray="{dashed}"' if dashed else ""
            s.append(f'<rect x="{x0:.2f}" y="{base - 0.8 * sz:.2f}" width="{x1 - x0:.2f}" height="{sz * 1.08:.2f}" rx="0.8" '
                     f'fill="{sty["fill"]}" stroke="{sty["stroke"] if dashed else "none"}" stroke-width="0.45"{da}/>')
        fig.text(x + pad, base, txt, size=sz, fam="mono", color=spec.get("color", "ink"), owner=nd)
    nd.extra_svg.append((0.05, "".join(s)))
    return nd


def legend(fig: Figure, x: float, y: float, items: Sequence[tuple[str, str, str]], *, gap: float = 6.0,
           horizontal: bool = True) -> float:
    """items: (kind, style_or_color, label); kind in box|line|dash|dot|icon:<name>. Returns end coordinate."""
    sw = fig.body * 1.6
    cx, cy = x, y
    for kind, st, lb in items:
        if kind == "box":
            sty = fig.style(st)
            fig.nodes.append(Node(cx, cy - fig.body * 0.45, sw * 0.7, fig.body * 0.9, sty["fill"], sty["stroke"], 0.6, 1.0,
                                  sty.get("dashed"), name=f"lg-{lb}", allow_overlap=True))
            tx = cx + sw * 0.7 + 2
        elif kind in ("line", "dash", "dot"):
            col = fig.color(st)
            da = {"line": "", "dash": ' stroke-dasharray="2.4 1.6"', "dot": ' stroke-dasharray="0.9 1.3"'}[kind]
            fig.raw(f'<line x1="{cx:.2f}" y1="{cy:.2f}" x2="{cx + sw:.2f}" y2="{cy:.2f}" stroke="{col}" stroke-width="0.75"{da}/>',
                    bbox=(cx, cy - 1, cx + sw, cy + 1))
            tx = cx + sw + 2
        elif kind.startswith("icon:"):
            icon(fig, kind[5:], cx + fig.body * 0.5, cy, size=fig.body, color=st or None)
            tx = cx + fig.body + 2
        else:
            raise ValueError(kind)
        t = fig.text(tx, cy, lb, size="small", color="body", valign="middle")[0]
        if horizontal:
            cx = t.x + t.width + gap
        else:
            cy += fig.body * 1.5
    return cx if horizontal else cy



# --------------------------------------------------------------------------------------
# Scientific-object and relation primitives (2026-11-28). Use them when the Design Spec says an
# object has this form; they are not a starting point for composition.
# --------------------------------------------------------------------------------------
def group(fig: Figure, nodes: Sequence[Node], *, pad: float = 3.0, label: str = "", name: str = "",
          label_size: float | str = "label") -> Node:
    """Borderless logical group: an invisible container around `nodes` (for connectors, lint and layout).
    Grouping is shown by alignment and spacing, not by a frame. `label` (e.g. "(a) write") goes centred below."""
    boxes = [(n.x, n.y, n.right, n.bottom) for n in nodes]
    # include labels sitting right next to the members (e.g. a vector's caption), so the group label clears them
    near = fig.body * 1.6
    for t in fig.texts:
        bx = t.bbox
        if any(bx[0] < b[2] + near and bx[2] > b[0] - near and bx[1] < b[3] + near and bx[3] > b[1] - near for b in boxes[:len(nodes)]):
            boxes.append(bx)
    x0 = min(b[0] for b in boxes) - pad
    y0 = min(b[1] for b in boxes) - pad
    x1 = max(b[2] for b in boxes) + pad
    y1 = max(b[3] for b in boxes) + pad
    nd = Node(x0, y0, x1 - x0, y1 - y0, None, None, 0.0, 0.0, None, shape="none", name=name or label or "group",
              z=-1.0, container=True)
    fig.nodes.append(nd)
    if label:
        fig.text((x0 + x1) / 2, y1 + 1.0, label, size=label_size, anchor="middle", valign="top", owner=nd)
    return nd


def zone(fig: Figure, x: float, y: float, w: float, h: float, *, color: str = "frozen", title: str = "",
         depth: float = 0.5, edge: bool = False, name: str = "") -> Node:
    """Figure-ground wash behind a real group (a stage, the focal mechanism, a train-only region): an opaque very
    light tint (white mixed with the accent's soft shade; depth 0..1, default 0.5 stays near-white) with no frame
    unless edge=True. `title` is set in the header tier (bold, coloured text shade) at the top-left. Opaque, so PDF
    and PowerPoint agree. Use at most about three per figure and only where membership is real (principles.md 5.10)."""
    acc = fig.pal[color] if isinstance(fig.pal.get(color), dict) else None
    base = acc["soft"] if acc else (fig.pal["frozen_fill"] if color in ("frozen", "grey", "gray") else fig.color(color))
    fill = mix("#FFFFFF", base, max(0.0, min(1.0, depth)))
    stroke = (acc["edge"] if acc else fig.pal["border"]) if edge else None
    nd = Node(x, y, w, h, fill, stroke, fig.lw["hair"], fig.corner + 1, None, name=name or title or "zone", z=-1.5,
              container=True)
    fig.nodes.append(nd)
    if title:
        tc = acc["text"] if acc else "ink"
        fig.text(x + 4.0, y + 3.0, title, size="head", bold=True, color=tc, valign="top", owner=nd)
    return nd


def brace(fig: Figure, a: tuple[float, float], b: tuple[float, float], *, side: str = "above", depth: float = 4.0,
          label: str = "", color: str = "muted", width: float = 0.6, name: str = "") -> Node:
    """Curly brace spanning a->b (horizontal or vertical) that opens towards `side`
    (above/below for horizontal spans, left/right for vertical ones). Labels what the span is."""
    (xa, ya), (xb, yb) = a, b
    col = fig.color(color)
    horiz = abs(xb - xa) >= abs(yb - ya)
    sgn = {"above": -1, "below": 1, "left": -1, "right": 1}[side]
    d = depth * sgn
    if horiz:
        x0, x1 = sorted((xa, xb)); y = ya; m = (x0 + x1) / 2
        path = (f"M {x0:.2f} {y:.2f} C {x0:.2f} {y + d * .55:.2f} {x0 + 2:.2f} {y + d * .5:.2f} {m - 2:.2f} {y + d * .5:.2f} "
                f"C {m - .6:.2f} {y + d * .5:.2f} {m:.2f} {y + d * .7:.2f} {m:.2f} {y + d:.2f} "
                f"C {m:.2f} {y + d * .7:.2f} {m + .6:.2f} {y + d * .5:.2f} {m + 2:.2f} {y + d * .5:.2f} "
                f"C {x1 - 2:.2f} {y + d * .5:.2f} {x1:.2f} {y + d * .55:.2f} {x1:.2f} {y:.2f}")
        tip = (m, y + d)
        bb = (x0, min(y, y + d), x1, max(y, y + d))
    else:
        y0, y1 = sorted((ya, yb)); x = xa; m = (y0 + y1) / 2
        path = (f"M {x:.2f} {y0:.2f} C {x + d * .55:.2f} {y0:.2f} {x + d * .5:.2f} {y0 + 2:.2f} {x + d * .5:.2f} {m - 2:.2f} "
                f"C {x + d * .5:.2f} {m - .6:.2f} {x + d * .7:.2f} {m:.2f} {x + d:.2f} {m:.2f} "
                f"C {x + d * .7:.2f} {m:.2f} {x + d * .5:.2f} {m + .6:.2f} {x + d * .5:.2f} {m + 2:.2f} "
                f"C {x + d * .5:.2f} {y1 - 2:.2f} {x + d * .55:.2f} {y1:.2f} {x:.2f} {y1:.2f}")
        tip = (x + d, m)
        bb = (min(x, x + d), y0, max(x, x + d), y1)
    fig.raw(f'<path d="{path}" fill="none" stroke="{col}" stroke-width="{width:.2f}" stroke-linecap="round"/>', bbox=bb)
    nd = Node(bb[0], bb[1], bb[2] - bb[0], bb[3] - bb[1], None, None, 0.0, 0.0, None, shape="none",
              name=name or label or "brace", allow_overlap=True)
    fig.nodes.append(nd)
    if label:
        if horiz:
            fig.text(tip[0], tip[1] + (-1.2 if sgn < 0 else 1.2), label, size="small", color="body", anchor="middle",
                     valign="baseline" if sgn < 0 else "top")
        else:
            fig.text(tip[0] + (-1.5 if sgn < 0 else 1.5), tip[1], label, size="small", color="body",
                     anchor="end" if sgn < 0 else "start", valign="middle")
    return nd


def vector(fig: Figure, x: float, y: float, n: int, *, cell: float = 5.0, values: Sequence[float] | None = None,
           horizontal: bool = False, style: str = "a", label: str = "", name: str = "") -> Node:
    """A vector drawn as n cells (column by default). values in [0, 1] shade each cell from white to the
    style's edge colour (use it when the entries matter, e.g. a sparse or one-hot vector)."""
    w, h = (cell * n, cell) if horizontal else (cell, cell * n)
    st = fig.style(style)
    edge = st["stroke"] or fig.pal["border"]
    nd = Node(x, y, w, h, "#FFFFFF", edge, 0.5, 0.0, None, name=name or label or "vector")
    fig.nodes.append(nd)
    s = []
    for i in range(n):
        cx0, cy0 = (x + i * cell, y) if horizontal else (x, y + i * cell)
        v = values[i] if values is not None and i < len(values) else None
        fill = mix("#FFFFFF", edge, max(0.0, min(1.0, v)) * 0.85) if v is not None else (st["fill"] or "#FFFFFF")
        s.append(f'<rect x="{cx0:.2f}" y="{cy0:.2f}" width="{cell:.2f}" height="{cell:.2f}" fill="{fill}" '
                 f'stroke="{edge}" stroke-width="0.35"/>')
    nd.extra_svg.append((0.1, "".join(s)))
    if label:
        if horizontal:
            fig.text(x - 1.5, y + h / 2, label, anchor="end", valign="middle")
        else:
            fig.text(x + w / 2, y + h + 1.2, label, anchor="middle", valign="top")
    return nd


def token_strip(fig: Figure, x: float, y: float, tokens: Sequence[str], *, highlight: dict | None = None,
                size: float | str = "code", gap: float = 1.2, pad: float = 1.2, name: str = "") -> list[Node]:
    """A sequence of literal tokens (monospace). highlight={index: style} tints those tokens only; the rest stay
    unframed. Returns one node per token so wires and braces can attach to individual positions."""
    sz = fig._sz(size)
    hl = highlight or {}
    nodes, cx = [], x
    for i, tok in enumerate(tokens):
        tw = text_width(tok, sz, fam="mono")
        st = fig.style(hl[i]) if i in hl else None
        nd = Node(cx, y, tw + 2 * pad, sz * 1.35, st["fill"] if st else None, None, 0.0, 1.0, None,
                  name=f"{name or 'tok'}{i}", allow_overlap=True)
        fig.nodes.append(nd)
        fig.text(cx + pad, y + sz * 1.35 / 2, tok, size=sz, fam="mono", valign="middle",
                 color=st["text"] if st else "ink", owner=nd)
        nodes.append(nd)
        cx += tw + 2 * pad + gap
    return nodes


def distribution(fig: Figure, x: float, y: float, w: float, h: float, *, mu: float = 0.5, sigma: float = 0.15,
                 style: str = "a", filled: bool = True, baseline: bool = True, name: str = "") -> Node:
    """A 1-D density (Gaussian with mean mu and std sigma, both as fractions of w) sitting on a baseline.
    For 'distribution shifts / narrows' relations; draw two in the same axes to compare."""
    st = fig.style(style)
    edge = st["stroke"] or fig.pal["line"]
    pts = []
    for i in range(61):
        t = i / 60
        val = math.exp(-0.5 * ((t - mu) / max(sigma, 1e-3)) ** 2)
        pts.append((x + t * w, y + h - val * h * 0.95))
    d = "M " + " L ".join(f"{px:.2f} {py:.2f}" for px, py in pts)
    s = []
    if filled:
        s.append(f'<path d="{d} L {x + w:.2f} {y + h:.2f} L {x:.2f} {y + h:.2f} Z" fill="{st["fill"] or mix(edge, "#FFFFFF", .8)}" stroke="none"/>')
    s.append(f'<path d="{d}" fill="none" stroke="{edge}" stroke-width="0.75"/>')
    if baseline:
        s.append(f'<line x1="{x:.2f}" y1="{y + h:.2f}" x2="{x + w:.2f}" y2="{y + h:.2f}" stroke="{fig.pal["line"]}" stroke-width="0.5"/>')
    fig.raw("".join(s), z=0.2, bbox=(x, y, x + w, y + h))
    nd = Node(x, y, w, h, None, None, 0.0, 0.0, None, shape="none", name=name or "distribution", allow_overlap=True)
    fig.nodes.append(nd)
    return nd



# --------------------------------------------------------------------------------------
# Equation- and data-driven glyphs (2026-12-02; vocabulary/catalog.json). Geometry is computed from the inputs.
# --------------------------------------------------------------------------------------
def _eig2(S):
    """eigen-decomposition of a symmetric 2x2 matrix -> (l1 >= l2, angle of the l1 eigenvector in radians)."""
    a, b, d = float(S[0][0]), float(S[0][1]), float(S[1][1])
    tr, det = a + d, a * d - b * b
    disc = math.sqrt(max(tr * tr / 4 - det, 0.0))
    l1, l2 = tr / 2 + disc, tr / 2 - disc
    ang = 0.5 * math.atan2(2 * b, a - d)
    return l1, l2, ang


def cov_ellipse(fig: Figure, cx: float, cy: float, Sigma, *, scale: float = 10.0, n_sigma: float = 1.0,
                style: str = "frozen", axes: bool = False, name: str = "") -> Node:
    """n-sigma contour of a 2x2 covariance Sigma (computed, not hand-drawn). scale = pt per unit; y points up.
    To show a linear map M, pass M @ Sigma @ M.T with the same scale."""
    l1, l2, ang = _eig2(Sigma)
    if l2 < -1e-12:
        raise ValueError("Sigma must be positive semi-definite")
    rx, ry = n_sigma * math.sqrt(max(l1, 0)) * scale, n_sigma * math.sqrt(max(l2, 0)) * scale
    st = fig.style(style)
    # emit the rotated contour as an explicit path (Office export ignores transform= on <ellipse>)
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(96):
        t = 2 * math.pi * i / 96
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * ca - ey * sa, cy - (ex * sa + ey * ca)))
    d = "M " + " L ".join(f"{px:.2f} {py:.2f}" for px, py in pts) + " Z"
    svg = (f'<path d="{d}" fill="{st["fill"] or "none"}" stroke="{st["stroke"] or fig.pal["line"]}" stroke-width="0.6" '
           f'stroke-linejoin="round"/>')
    if axes:
        for r, a in ((rx, ang), (ry, ang + math.pi / 2)):
            dx, dy = r * math.cos(a), -r * math.sin(a)
            svg += (f'<line x1="{cx - dx:.2f}" y1="{cy - dy:.2f}" x2="{cx + dx:.2f}" y2="{cy + dy:.2f}" '
                    f'stroke="{st["stroke"] or fig.pal["line"]}" stroke-width="0.4" stroke-dasharray="1.2 1.2"/>')
    ext = max(rx, ry)
    fig.raw(svg, z=0.2, bbox=(cx - ext, cy - ext, cx + ext, cy + ext))
    nd = Node(cx - ext, cy - ext, 2 * ext, 2 * ext, None, None, 0.0, 0.0, None, shape="none",
              name=name or "cov_ellipse", allow_overlap=True)
    fig.nodes.append(nd)
    return nd


def prob_bars(fig: Figure, x: float, y: float, w: float, h: float, probs: Sequence[float], *,
              labels: Sequence[str] = (), compare: Sequence[float] | None = None, style: str = "a",
              compare_style: str = "frozen", name: str = "") -> Node:
    """Discrete distribution as bars on a zero baseline (probabilities share one vertical scale, 1.0 = full height
    unless the largest value is smaller, in which case the axis tops at the largest value and says so via bar length).
    compare: a second distribution drawn as outlined bars side by side (e.g. frozen vs edited)."""
    n = len(probs)
    top = max(list(probs) + list(compare or []) + [1e-9])
    slot = w / n
    st, cs = fig.style(style), fig.style(compare_style)
    s = [f'<line x1="{x:.2f}" y1="{y + h:.2f}" x2="{x + w:.2f}" y2="{y + h:.2f}" stroke="{fig.pal["line"]}" stroke-width="0.5"/>']
    for i, p in enumerate(probs):
        bw = slot * (0.36 if compare is not None else 0.6)
        bx = x + i * slot + slot * (0.12 if compare is not None else 0.2)
        bh = h * p / top
        s.append(f'<rect x="{bx:.2f}" y="{y + h - bh:.2f}" width="{bw:.2f}" height="{bh:.2f}" fill="{st["stroke"]}"/>')
        if compare is not None:
            ch = h * compare[i] / top
            s.append(f'<rect x="{bx + bw + slot * 0.04:.2f}" y="{y + h - ch:.2f}" width="{bw:.2f}" height="{ch:.2f}" '
                     f'fill="{cs["fill"] or "#FFFFFF"}" stroke="{cs["stroke"] or fig.pal["line"]}" stroke-width="0.5"/>')
    fig.raw("".join(s), z=0.2, bbox=(x, y, x + w, y + h))
    for i, lab in enumerate(labels):
        fig.text(x + (i + 0.5) * slot, y + h + 1.5, lab, size="small", fam="mono", anchor="middle", valign="top")
    nd = Node(x, y, w, h, None, None, 0.0, 0.0, None, shape="none", name=name or "prob_bars", allow_overlap=True)
    fig.nodes.append(nd)
    return nd


def waveform(fig: Figure, x: float, y: float, w: float, h: float, samples: Sequence[float], *,
             color: str = "line", vmin: float | None = None, vmax: float | None = None, width: float = 0.6,
             baseline: bool = False, name: str = "") -> Node:
    """Polyline of real or formula-generated samples across [x, x+w]. Pass shared vmin/vmax for traces that are
    compared on one amplitude scale."""
    lo = min(samples) if vmin is None else vmin
    hi = max(samples) if vmax is None else vmax
    span = (hi - lo) or 1.0
    n = len(samples)
    pts = " ".join(f"{x + w * i / max(n - 1, 1):.2f},{y + h - h * (v - lo) / span:.2f}" for i, v in enumerate(samples))
    svg = f'<polyline points="{pts}" fill="none" stroke="{fig.color(color)}" stroke-width="{width:.2f}" stroke-linejoin="round"/>'
    if baseline and lo < 0 < hi:
        y0 = y + h - h * (0 - lo) / span
        svg = (f'<line x1="{x:.2f}" y1="{y0:.2f}" x2="{x + w:.2f}" y2="{y0:.2f}" stroke="{fig.pal["hair"]}" '
               f'stroke-width="0.4"/>') + svg
    fig.raw(svg, z=0.3, bbox=(x, y, x + w, y + h))
    nd = Node(x, y, w, h, None, None, 0.0, 0.0, None, shape="none", name=name or "waveform", allow_overlap=True)
    fig.nodes.append(nd)
    return nd


def graph(fig: Figure, pos: dict, edges: Sequence[tuple], *, r: float = 3.2, node_style: dict | None = None,
          edge_color: str = "line", directed: Sequence[tuple] = (), arrow_color: str = "a", name: str = "") -> dict:
    """Nodes at given positions (pt) and straight edges between them. node_style={id: style}; `directed` lists edges
    drawn with an arrowhead pointing at the second node (e.g. messages to a centre node). Returns {id: Node}."""
    out = {}
    lines = []
    for a, b in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        d = math.hypot(x2 - x1, y2 - y1) or 1.0
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        lines.append(f'<line x1="{x1 + ux * r:.2f}" y1="{y1 + uy * r:.2f}" x2="{x2 - ux * r:.2f}" y2="{y2 - uy * r:.2f}" '
                     f'stroke="{fig.color(edge_color)}" stroke-width="0.6"/>')
    for a, b in directed:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        d = math.hypot(x2 - x1, y2 - y1) or 1.0
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        tx, ty = x2 - ux * (r + 0.8), y2 - uy * (r + 0.8)
        L = 3.4
        bx, by = tx - ux * L, ty - uy * L
        col = fig.color(arrow_color)
        lines.append(f'<line x1="{x1 + ux * (r + 2):.2f}" y1="{y1 + uy * (r + 2):.2f}" x2="{bx:.2f}" y2="{by:.2f}" '
                     f'stroke="{col}" stroke-width="0.9"/>')
        lines.append(f'<path d="M {tx:.2f} {ty:.2f} L {bx - uy * L * 0.45:.2f} {by + ux * L * 0.45:.2f} '
                     f'L {bx + uy * L * 0.45:.2f} {by - ux * L * 0.45:.2f} Z" fill="{col}"/>')
    xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
    fig.raw("".join(lines), z=0.2, bbox=(min(xs), min(ys), max(xs), max(ys)))
    for k, (cx, cy) in pos.items():
        st = fig.style((node_style or {}).get(k, "plain"))
        nd = Node(cx - r, cy - r, 2 * r, 2 * r, st["fill"] or "#FFFFFF", st["stroke"] or fig.pal["line"], 0.6, r, None,
                  shape="circle", name=f"{name or 'g'}:{k}", allow_overlap=True)
        fig.nodes.append(nd)
        out[k] = nd
    return out


__all__ = ["Figure", "Node", "Port", "VENUES", "make_palette", "mix", "contrast", "text_width", "parse_rich",
           "icon", "badge", "layer_stack", "zoom_cone", "stacked_cards", "matrix_grid", "lora", "gate_track",
           "code_card", "legend", "group", "brace", "vector", "token_strip", "distribution",
           "cov_ellipse", "prob_bars", "waveform", "graph",
           "svg_to_pdf", "find_browser"]
