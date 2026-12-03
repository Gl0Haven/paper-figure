#!/usr/bin/env python
"""paper_context.py: pull a figure's real requirements out of the paper before drawing it.

A figure's job is set by the text around it: the paragraphs that cite it say what the reader is
supposed to see there (SciCap found most caption words trace back to those paragraphs), and the
caption says its scope. This tool collects that evidence so the figure brief is built from the paper,
not from memory.

    python paper_context.py scan  Paper/main.tex --label fig:overview [--out brief_context.md]
    python paper_context.py scan  paper.pdf --fig 1                  # PDF / Markdown / text: "Figure 1", "Fig. 1", "图1"
    python paper_context.py list  Paper/main.tex                     # all figures, their mentions and placement
    python paper_context.py check Paper/main.tex --label fig:overview --figure figures/overview.pdf

scan  : paper skeleton (abstract, intro paragraph leads, section titles), the figure environment
        (file:line, width, caption and its length), every mention with its paragraph, section, file:line
        and panel letter (Figure~\\ref{x}a), first-mention vs definition order, symbols in caption/mentions,
        user macros.
check : panels the text cites vs panel tags drawn in the figure; panel citation order; first citation
        after the figure; caption symbols / code terms missing from the figure; numbers drawn in the figure
        that the text never states (references/figure-text.md section 7).
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

LATEX_MENTION = r"\\(?:ref|cref|Cref|autoref|subref)\{([^}]*)\}"
SEC_RX = r"\\(section|subsection)\*?\{((?:[^{}]|\{[^{}]*\})*)\}"


# ------------------------------------------------------------------------------------------
# LaTeX flattening with provenance
# ------------------------------------------------------------------------------------------

def flatten_tex(main: pathlib.Path) -> list[tuple[str, int, str]]:
    """Follow \\input/\\include; return [(file, line_no, text)] with comments stripped."""
    root = main.parent
    out: list[tuple[str, int, str]] = []
    seen = set()

    def resolve(name: str) -> pathlib.Path | None:
        p = (root / name)
        for cand in (p, p.with_suffix(".tex") if p.suffix != ".tex" else p):
            if cand.is_file():
                return cand
        return None

    def walk(path: pathlib.Path) -> None:
        if path in seen:
            return
        seen.add(path)
        for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            line = re.sub(r"(?<!\\)%.*$", "", line)
            m = re.search(r"\\(?:input|include)\{([^}]*)\}", line)
            if m and not re.search(r"\\includegraphics", line):
                before = line[:m.start()]
                if before.strip():
                    out.append((str(path.relative_to(root)), i, before))
                sub = resolve(m.group(1))
                if sub:
                    walk(sub)
                rest = line[m.end():]
                if rest.strip():
                    out.append((str(path.relative_to(root)), i, rest))
                continue
            out.append((str(path.relative_to(root)), i, line))
    walk(main)
    return out


def braced(s: str, start: int) -> tuple[str, int]:
    """Content of the balanced {...} starting at s[start] == '{'."""
    depth, i = 0, start
    while i < len(s):
        if s[i] == "{" and (i == 0 or s[i - 1] != "\\"):
            depth += 1
        elif s[i] == "}" and s[i - 1] != "\\":
            depth -= 1
            if depth == 0:
                return s[start + 1:i], i + 1
        i += 1
    return s[start + 1:], len(s)


def detex(s: str) -> str:
    s = re.sub(r"\\(?:begin|end)\{[^}]*\}|\\item\b", " ", s)
    s = re.sub(r"\\(\w+)\{\}", r"\\\1", s)   # \privlib{} -> \privlib
    s = re.sub(r"\\(?:emph|textbf|textit|texttt|textsc|mathrm|text)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\(?:cite[tp]?|citep|citet)\{[^}]*\}", "[cite]", s)
    s = s.replace("~", " ")
    return re.sub(r"\s+", " ", s).strip()


class TexDoc:
    def __init__(self, main: pathlib.Path):
        self.lines = flatten_tex(main)
        self.text = "\n".join(t for _, _, t in self.lines)
        # map char offset -> (file, line)
        self.offsets = []
        pos = 0
        for f, n, t in self.lines:
            self.offsets.append((pos, f, n))
            pos += len(t) + 1
        self.macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}(?:\[\d\])?\{((?:[^{}]|\{[^{}]*\})*)\}", self.text))

    def where(self, off: int) -> tuple[str, int]:
        lo, hi = 0, len(self.offsets) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.offsets[mid][0] <= off:
                lo = mid
            else:
                hi = mid - 1
        return self.offsets[lo][1], self.offsets[lo][2]

    def section_at(self, off: int) -> str:
        secs = [(m.start(), detex(m.group(2))) for m in re.finditer(SEC_RX, self.text)]
        cur = "(front matter)"
        for p, name in secs:
            if p <= off:
                cur = name
        return cur

    def paragraph_at(self, off: int) -> str:
        a = self.text.rfind("\n\n", 0, off)
        b = self.text.find("\n\n", off)
        para = self.text[a + 2 if a >= 0 else 0: b if b >= 0 else len(self.text)]
        para = re.sub(r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}", "", para, flags=re.S)
        return detex(para)

    def figures(self) -> list[dict]:
        figs = []
        for m in re.finditer(r"\\begin\{(figure\*?)\}(.*?)\\end\{\1\}", self.text, flags=re.S):
            body = m.group(2)
            labels = re.findall(r"\\label\{([^}]*)\}", body)
            cap = ""
            c = body.find("\\caption")
            if c >= 0:
                b = body.find("{", c)
                cap, _ = braced(body, b)
            g = re.search(r"\\includegraphics(?:\[([^\]]*)\])?\{([^}]*)\}", body)
            f, n = self.where(m.start())
            figs.append({"env": m.group(1), "labels": labels, "caption": cap, "file": f, "line": n, "offset": m.start(),
                         "graphic": g.group(2) if g else None, "width": g.group(1) if g else None,
                         "section": self.section_at(m.start())})
        return figs

    def mentions(self, label: str) -> list[dict]:
        out = []
        for m in re.finditer(LATEX_MENTION, self.text):
            if label not in [x.strip() for x in m.group(1).split(",")]:
                continue
            tail = self.text[m.end():m.end() + 6]
            pm = re.match(r"\s*\(?([a-h])\)?(?![a-zA-Z])", tail)
            f, n = self.where(m.start())
            out.append({"offset": m.start(), "file": f, "line": n, "panel": pm.group(1) if pm else "",
                        "section": self.section_at(m.start()), "paragraph": self.paragraph_at(m.start())})
        return out

    def skeleton(self) -> dict:
        abs_m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", self.text, flags=re.S)
        sections = [detex(m.group(2)) for m in re.finditer(SEC_RX, self.text) if m.group(1) == "section"]
        intro = ""
        im = re.search(r"\\section\*?\{Introduction\}(.*?)(?=\\section)", self.text, flags=re.S | re.I)
        if im:
            intro = im.group(1)
        leads = []
        for para in re.split(r"\n\s*\n", intro):
            p = detex(re.sub(r"\\label\{[^}]*\}", "", para))
            if len(p) > 40:
                leads.append(re.split(r"(?<=[.!?])\s", p)[0])
        return {"abstract": detex(abs_m.group(1)) if abs_m else "", "sections": sections, "intro_leads": leads}


def math_terms(s: str) -> list[str]:
    terms = []
    for t in re.findall(r"\$([^$]+)\$", s):
        terms += re.split(r",\s*", t)
    terms += re.findall(r"\\texttt\{([^}]*)\}", s)
    return sorted(set(t.strip() for t in terms if t.strip()))


def tex_to_glyphs(t: str) -> str:
    r"""\Delta_{\text{pack}} -> Δpack, comparable with text extracted from the figure PDF."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from figkit import _SYMBOLS
    t = re.sub(r"\\(?:text|mathrm|mathbf|operatorname)\{([^}]*)\}", r"\1", t)
    return re.sub(r"\\([A-Za-z]+)", lambda m: _SYMBOLS.get(m.group(1), ""), t)


# ------------------------------------------------------------------------------------------
# PDF / Markdown / plain text
# ------------------------------------------------------------------------------------------

def plain_blocks(path: pathlib.Path) -> list[tuple[int, list[str]]]:
    """[(page, [text block, ...])]; PDF blocks come from PyMuPDF, text files split on blank lines."""
    if path.suffix.lower() == ".pdf":
        import fitz
        with fitz.open(path) as d:
            return [(i + 1, [b[4] for b in p.get_text("blocks") if b[6] == 0]) for i, p in enumerate(d)]
    return [(1, re.split(r"\n\s*\n", path.read_text(encoding="utf-8", errors="replace")))]


def scan_plain(path: pathlib.Path, fig: str) -> str:
    pages = plain_blocks(path)
    num = re.escape(fig)
    cap_rx = re.compile(rf"^\s*(?:Figure|Fig\.|图)\s*{num}\s*[:.：]")
    men_rx = re.compile(rf"(?:Figure|Fig\.|Figs\.|图)\s*~?{num}(?!\d)\s*\(?([a-h])?\)?(?!\s*[:：])")
    clean = lambda s: re.sub(r"\s+", " ", re.sub(r"-\n(?=[a-z])", "", s)).strip()
    lines = [f"# 图 {fig} 的上下文：{path}", ""]
    for pg, blocks in pages:
        for b in blocks:
            if cap_rx.match(b):
                lines += [f"## 图注（第 {pg} 页）", clean(b)[:1500], ""]
    lines.append("## 正文提及")
    k = 0
    for pg, blocks in pages:
        flat = " ".join(clean(b) for b in blocks if not cap_rx.match(b))
        for m in men_rx.finditer(flat):
            k += 1
            s0 = max(flat.rfind(". ", 0, m.start()), flat.rfind("。", 0, m.start())) + 1
            e0 = min([x for x in (flat.find(". ", m.end()), flat.find("。", m.end())) if x > 0] or [len(flat)]) + 1
            lines.append(f"{k}. 第 {pg} 页{'，面板 ' + m.group(1) if m.group(1) else ''}：{flat[s0:e0].strip()}")
    if k == 0:
        lines.append("（没找到提及；检查编号或换用 LaTeX 源）")
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------
# Reports
# ------------------------------------------------------------------------------------------

def scan_tex(main: pathlib.Path, label: str) -> str:
    doc = TexDoc(main)
    figs = doc.figures()
    fig = next((f for f in figs if label in f["labels"]), None)
    men = doc.mentions(label)
    sk = doc.skeleton()
    L = [f"# 图 `{label}` 的上下文：{main}", ""]
    L += ["## 论文骨架", f"- 章节顺序：{' → '.join(sk['sections'])}"]
    if sk["abstract"]:
        L.append(f"- 摘要：{sk['abstract']}")
    if sk["intro_leads"]:
        L.append("- 引言各段首句：")
        L += [f"  {i}. {s}" for i, s in enumerate(sk["intro_leads"], 1)]
    L.append("")
    if fig:
        cap = detex(fig["caption"])
        width = fig["width"] or ""
        span = "通栏（figure*）" if fig["env"].endswith("*") else "单栏"
        L += ["## 图环境",
              f"- 定义位置：{fig['file']}:{fig['line']}（{fig['section']}），{span}，`{fig['graphic']}` [{width}]",
              f"- 图注（{len(cap.split())} 词）：{cap}", ""]
    else:
        L += [f"## 图环境\n（没找到带 \\label{{{label}}} 的 figure 环境）", ""]
    L.append(f"## 正文提及（{len(men)} 处，按出现顺序）")
    for i, m in enumerate(men, 1):
        panel = f" 面板 **{m['panel']}**" if m["panel"] else ""
        L.append(f"{i}. {m['file']}:{m['line']}（{m['section']}）{panel}")
        L.append(f"   > {m['paragraph'][:900]}")
    if fig and men:
        first = men[0]
        if first["offset"] < fig["offset"] and first["section"] != fig["section"]:
            L.append(f"\n- 注意：第一次提及在「{first['section']}」，图定义在「{fig['section']}」。读者第一次读到它时图可能还在后面几页；"
                     "主图若在引言被引用，考虑把 figure 环境移到引言附近（这是排版决定，交作者确认）。")
    panels = sorted({m["panel"] for m in men if m["panel"]})
    if panels:
        L.append(f"- 正文点名的面板：{', '.join(panels)}。图里必须有这些面板，且每个面板展示正文对应句子说的内容。")
    L.append("")
    terms = math_terms((fig or {}).get("caption", "") + " ".join(m["paragraph"] for m in men))
    if terms:
        L += ["## 图注与提及段里的符号和代码词（图中出现时必须同名同形）", ", ".join(terms[:60]), ""]
    if doc.macros:
        L += ["## 用户宏（图里写名称时用展开后的形式）",
              ", ".join(f"\\{k} → {detex(v)}" for k, v in list(doc.macros.items())[:30]), ""]
    L += ["## 下一步",
          "把以上材料整理成需求简报（references/requirements.md 第 4 节模板）：每条需求注明来自哪一处提及或哪句图注。"]
    return "\n".join(L)


def list_tex(main: pathlib.Path) -> str:
    """Manuscript-level figure inventory with a cross-reference view (references/manuscript.md section 1)."""
    doc = TexDoc(main)
    figs = doc.figures()
    labels = [lab for f in figs for lab in f["labels"]]
    L = [f"# 全部图：{main}", ""]
    co = {}
    for f in figs:
        for lab in f["labels"] or ["(无 label)"]:
            men = doc.mentions(lab) if f["labels"] else []
            cap = detex(f["caption"])
            first = min(men, key=lambda m: m["offset"]) if men else None
            where = f"首次引用 {first['file']}:{first['line']}（{first['section']}）" if first else "**正文没有引用**"
            secs = sorted({m["section"] for m in men})
            L.append(f"- `{lab}` {f['env']} @ {f['file']}:{f['line']}（{f['section']}）：图注 {len(cap.split())} 词，"
                     f"提及 {len(men)} 处，面板 {''.join(sorted({m['panel'] for m in men if m['panel']})) or '-'}；"
                     f"{where}；引用所在节：{'、'.join(secs) or '-'}")
            for m in men:                         # figures cited in the same paragraph
                start = doc.text.rfind("\n\n", 0, m["offset"]) + 1
                end = doc.text.find("\n\n", m["offset"])
                para = doc.text[start:end if end > 0 else len(doc.text)]
                for other in labels:
                    if other != lab and re.search(r"\\(?:auto|c|C|)ref\{[^}]*\b" + re.escape(other) + r"\b", para):
                        co.setdefault(tuple(sorted((lab, other))), set()).add(m["section"])
    if co:
        L += ["", "## 同一段落里一起被引用的图（检查分工与重复）"]
        L += [f"- `{a}` + `{b}`（{'、'.join(sorted(s))}）" for (a, b), s in sorted(co.items())]
    return "\n".join(L)


def check(main: pathlib.Path, label: str, figure: pathlib.Path) -> int:
    import fitz
    doc = TexDoc(main)
    fig = next((f for f in doc.figures() if label in f["labels"]), None)
    men = doc.mentions(label)
    with fitz.open(figure) as d:
        ftext = d[0].get_text()
    norm = lambda s: re.sub(r"[\s{}\\$_^~]", "", s).lower()
    ft = norm(ftext)
    issues, notes = [], []
    drawn = set(re.findall(r"\(([a-h])\)", ftext)) | {ln.strip() for ln in ftext.splitlines() if re.fullmatch(r"\s*[a-h]\s*", ln)}
    cited = {m["panel"] for m in men if m["panel"]}
    cap_panels = set(re.findall(r"\(([a-h])\)", (fig or {}).get("caption", "")))
    for p in sorted(cited | cap_panels):
        if p not in drawn:
            issues.append(f"正文或图注引用了面板 ({p})，图里没有画出 ({p}) 标签")
    for p in sorted(drawn - cited - cap_panels):
        notes.append(f"图里有面板 ({p})，正文和图注都没提到它")
    order = []                                   # first-citation order of panels (references/figure-text.md section 4)
    for m in sorted(men, key=lambda m: m["offset"]):
        if m["panel"] and m["panel"] not in order:
            order.append(m["panel"])
    if order != sorted(order):
        notes.append(f"正文首次引用面板的顺序是 {'、'.join(order)}，与面板字母顺序不一致：调整面板顺序或引用顺序")
    if fig and men and min(m["offset"] for m in men) > fig["offset"] and men[0]["section"] != fig["section"]:
        notes.append(f"图定义在「{fig['section']}」，第一次被引用却在后面的「{men[0]['section']}」：图可能出现在读者需要它之前")
    if not men:
        issues.append("正文没有引用这张图")
    for t in math_terms((fig or {}).get("caption", "")):
        plain = tex_to_glyphs(t)
        if len(norm(plain)) >= 2 and norm(plain) not in ft:
            notes.append(f"图注里的 `{t}` 在图中找不到（若图里画了它，检查写法是否一致；没画就在图注里解释或删去）")
    paper_nums = set(re.findall(r"\d+(?:\.\d+)?", doc.text))
    for n in sorted(set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", ftext))):
        if len(n) >= 2 and n not in paper_nums:
            issues.append(f"图里的数字 {n} 在论文正文里没有出现：核对来源，或者它不该进图")
    print(f"check {label} ↔ {figure}")
    for x in issues:
        print(f"  ERROR: {x}")
    for x in notes:
        print(f"  WARN: {x}")
    if not issues and not notes:
        print("  与正文、图注一致（面板、符号、数字）")
    return 1 if issues else 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("paper", type=pathlib.Path)
    s.add_argument("--label", help="LaTeX label, e.g. fig:overview")
    s.add_argument("--fig", help="figure number for PDF/Markdown/text input")
    s.add_argument("--out", type=pathlib.Path)
    l = sub.add_parser("list")
    l.add_argument("paper", type=pathlib.Path)
    c = sub.add_parser("check")
    c.add_argument("paper", type=pathlib.Path)
    c.add_argument("--label", required=True)
    c.add_argument("--figure", type=pathlib.Path, required=True)
    a = ap.parse_args()
    if a.cmd == "scan":
        if a.paper.suffix == ".tex":
            if not a.label:
                sys.exit("LaTeX 输入需要 --label")
            rep = scan_tex(a.paper, a.label)
        else:
            if not a.fig:
                sys.exit("PDF/文本输入需要 --fig 编号")
            rep = scan_plain(a.paper, a.fig)
        if a.out:
            a.out.write_text(rep, encoding="utf-8")
        print(rep)
    elif a.cmd == "list":
        print(list_tex(a.paper))
    else:
        sys.exit(check(a.paper, a.label, a.figure))


if __name__ == "__main__":
    main()
