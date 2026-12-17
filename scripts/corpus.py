#!/usr/bin/env python
"""corpus.py: learn how a field uses figures from a batch of papers, not from one or two exemplars.

One reference figure teaches a look; a corpus teaches the field's conventions: which jobs figures do
(teaser, method, mechanism, results, analysis, qualitative), what each kind carries (words, panels,
data vs schematic, raster), and how figures and text divide the work (caption form, how often and
where the text cites a figure, which panels it cites, how much the caption repeats the citing
sentences). The input is a folder of PDFs, usually the open-access full texts that lit-scout fetched
for a confirmed corpus (`fetch_fulltext.py --keep-pdf`).

    python corpus.py build   <pdf dir> --out <dir> [--meta corpus.json|sample.csv] [--crops] [--fingerprint 2]
    python corpus.py profile <dir>/figures.jsonl [--codes codes.tsv] [--out <dir>]
    python corpus.py context <dir>/figures.jsonl --id <paper id> --fig N

build   : one record per figure in figures.jsonl, one per paper in papers.jsonl. Roles are guessed from
          caption words, position and content (`role_auto`); they are a starting point for coding, not a
          result. `--crops` renders each figure region to crops/ for contact sheets and reading.
profile : field-level figure programme (profile.md + profile.json): figures per paper, role order,
          per-role content and caption statistics, figure-text interplay, and a reading list of
          exemplars per role for reference-study.md section 0. `--codes` (TSV: id, fig, role[, note])
          overrides role_auto with hand or agent coding.
context : caption + every citing sentence of one figure, for deep reading.

PDFs are untrusted downloads: keep them in their own folder and run this script from elsewhere.
Measurements are heuristic text-layer reads (PyMuPDF); scanned PDFs and unusual caption styles are
reported as missing, not guessed.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import pathlib
import re
import statistics
import sys

import fitz

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fingerprint as fp  # noqa: E402

CAP = re.compile(r"^\s*(Figure|Fig\.?)\s*(\d+)\s*[:.|]", re.I)
TAB = re.compile(r"^\s*Table\s*(\d+)\s*[:.|]", re.I)
REF = re.compile(r"^\s*(\d+\.?\s*)?(References|REFERENCES|Bibliography|BIBLIOGRAPHY)\s*$")
APPX = re.compile(r"^\s*([A-H](\.\d+)*\.?\s+[A-Z]|Appendix|APPENDIX|Supplementary)")
ABS = re.compile(r"^\s*(Abstract|ABSTRACT)\b")
HEAD = re.compile(r"^\s*((\d+(\.\d+)*\.?)|([IVX]+\.)|([A-H](\.\d+)+\.?))\s+([A-Z][^\n]{2,80})$")
MENTION = re.compile(r"\b(?:Figures?|Figs?\.?)\s*~?(\d+)\s*(?:\(([a-h])\)|([a-h])(?![a-z]))?"
                     r"(?:\s*(?:,|and|&|–|-|to)\s*(\d+))?", re.I)
NUM = re.compile(r"^[-+−]?\(?\d+([.,]\d+)?%?\)?$")
QUANT = re.compile(r"\d+(\.\d+)?\s*(%|×|x\b|pp\b|points?\b)|\d+\.\d+")
CLAIM_VERB = re.compile(
    r"\b(improves?|outperforms?|reduces?|increases?|decreases?|achieves?|leads?|enables?|yields?|fails?|"
    r"remains?|scales?|degrades?|preserves?|recovers?|matches|exceeds?|captures?|separates?|collapses?|"
    r"converges?|drops?|rises?|grows?|shrinks?|compute|computes|is|are|can|cannot|does not|do not|shows? that|indicates?|suggests?)\b", re.I)
CUE = re.compile(r"\b(left|right|top|bottom|middle|dashed|solid|dotted|arrows?|shaded|colou?red|red|blue|green|"
                 r"orange|purple|grey|gray|black|x-axis|y-axis|axis|legend|inset|row|column|circles?|squares?|"
                 r"triangles?|markers?|lines?)\b", re.I)
STOP = set("the a an of and or to in on for with by from as at is are be this that these those we our it its "
           "which their than then also each both into over under between using used use via per shows show "
           "figure fig".split())

ROLE_RULES = [  # checked in order on the caption's first sentence, then on the whole caption
    ("teaser", None),  # decided by position, see guess_role
    ("method", r"\b(overview|framework|pipeline|architecture|proposed|workflow|"
               r"system|training (procedure|process)|model structure)\b"),
    ("data", r"\b(data ?set (statistics|composition|overview|construction|examples?)|data (statistics|composition|"
             r"distribution|collection|sources?)|statistics of|annotation|benchmark (overview|construction|statistics)|"
             r"category distribution)\b"),
    ("qualitative", r"\b(qualitative|visual(i[sz]ations?)? (comparison|results|examples)|examples? of|(generated|random|qualitative) samples|"
                    r"generated|reconstructions?|renderings?|failure cases?)\b"),
    ("analysis", r"\b(ablation|analysis|effect of|impact of|sensitivity|correlation|distribution|attention maps?|"
                 r"t-sne|tsne|umap|histogram|landscape|probing|interpret|breakdown|trade-?off|vs\.? (number|size)|"
                 r"varying|as a function of|with different|w\.r\.t\.?|across (layers|models|sizes|scales))\b"),
    ("results", r"\b(results?|performance|accuracy|comparison|compared|scaling|curves?|benchmark|error|"
                r"win rate|success rate|speed|latency|throughput|over (training|time|steps))\b"),
    ("concept", r"\b(illustration|intuition|example|toy|motivat|conceptual|schematic|problem|setting|"
                r"definition|we (consider|study))\b"),
]


# ------------------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------------------

def first_line(b: dict) -> str:
    return "".join(s["text"] for l in b["lines"][:1] for s in l["spans"]).strip()


def text_of(b: dict) -> str:
    return re.sub(r"\s+", " ", re.sub(r"-\n(?=[a-z])", "", "\n".join(
        "".join(s["text"] for s in l["spans"]) for l in b["lines"]))).strip()


def content_words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z\-]{3,}", s.lower()) if w not in STOP}


def sentences(s: str) -> list[str]:
    return [x for x in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", s) if x.strip()]


def canon_section(title: str) -> str:
    t = title.lower()
    for key, rx in [("intro", r"introduc"), ("related", r"related|background|prior work|preliminar"),
                    ("method", r"method|approach|model|framework|our |propos|design|algorithm|formulat|theor"),
                    ("experiments", r"experiment|evaluat|result|benchmark|setup|empirical"),
                    ("analysis", r"analys|ablation|discuss|understanding|why|limitation|insight"),
                    ("conclusion", r"conclu|summary|future")]:
        if re.search(rx, t):
            return key
    return "other"


def strip_arxiv_stamp(pdf: pathlib.Path, tmpdir: pathlib.Path) -> pathlib.Path:
    """arXiv adds a rotated 'arXiv:NNNN.NNNNN' stamp in the left margin; it would widen the clip."""
    doc = fitz.open(pdf)
    hit = False
    for page in doc:
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                t = "".join(s["text"] for s in l["spans"])
                if abs(l["dir"][0]) < 0.5 and re.search(r"arXiv:\s*\d{4}\.\d{4,5}", t):
                    page.add_redact_annot(fitz.Rect(l["bbox"]), fill=False)
                    hit = True
        if hit:
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
    if not hit:
        doc.close()
        return pdf
    tmpdir.mkdir(parents=True, exist_ok=True)
    out = tmpdir / pdf.name
    doc.save(out)
    doc.close()
    return out


def load_meta(path: pathlib.Path | None) -> dict[str, dict]:
    """id -> metadata. corpus.json (lit-scout: papers[].slug), a JSON list, .jsonl, or a CSV with an id column."""
    if not path:
        return {}
    if path.suffix.lower() == ".csv":
        return {r["id"]: r for r in csv.DictReader(open(path, encoding="utf-8"))}
    if path.suffix.lower() == ".jsonl":
        rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    else:
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = raw.get("papers", raw) if isinstance(raw, dict) else raw
    out = {}
    for r in rows:
        key = r.get("slug") or r.get("id")
        if key:
            out[str(key)] = {k: r.get(k) for k in ("title", "year", "venue", "doi", "arxiv", "set", "tier",
                                                   "pattern", "award", "cited") if r.get(k) not in (None, "")}
    return out


# ------------------------------------------------------------------------------------------
# build
# ------------------------------------------------------------------------------------------

def scan_doc(doc: fitz.Document) -> dict:
    """Captions, tables, section headings, reference / appendix pages, abstract position, body blocks."""
    refpage, appx_page, absy = len(doc), None, None
    caps, tabs, heads, blocks = {}, set(), [], []
    for pi, page in enumerate(doc):
        half = page.rect.width / 2
        for b in page.get_text("dict")["blocks"]:
            if b.get("type") != 0:
                continue
            fl = first_line(b)
            key = (pi, 1 if b["bbox"][0] > half - 10 else 0, b["bbox"][1])  # reading order in two columns
            if REF.match(fl) and pi > 1 and refpage == len(doc):
                refpage = pi
            if pi == 0 and absy is None and ABS.match(fl):
                absy = b["bbox"][1]
            m = CAP.match(fl)
            if m:
                n = int(m.group(2))
                if n not in caps:  # first caption with this number; later ones are usually cross-references
                    caps[n] = dict(page=pi, label=fl[:m.end()].strip(), bbox=list(b["bbox"]), text=text_of(b),
                                   pw=page.rect.width, ph=page.rect.height)
                    continue
            if TAB.match(fl):
                tabs.add(int(TAB.match(fl).group(1)))
                continue
            if len(b["lines"]) <= 2 and len(fl) < 90:
                h = HEAD.match(text_of(b))
                if h:
                    top = bool(h.group(2)) and "." not in h.group(2).rstrip(".") or bool(h.group(4))
                    heads.append((key, h.group(7).strip(), top))
                elif re.match(r"^\s*(Introduction|Related Work|Conclusions?|Experiments?|Discussion|Limitations|"
                              r"Background|Results)\s*$", fl, re.I):
                    heads.append((key, fl, True))
            if pi > refpage and appx_page is None and APPX.match(fl) and len(b["lines"]) <= 2:
                appx_page = pi
            blocks.append((key, text_of(b)))
    return dict(refpage=refpage, appx_page=appx_page, absy=absy, caps=caps, tabs=tabs, heads=heads, blocks=blocks)


def section_at(heads: list, key: tuple) -> tuple[str, str]:
    """(nearest heading, its top-level section) for a block at reading-order key."""
    cur, top = "front", "front"
    for hk, title, is_top in heads:
        if hk > key:
            break
        cur = title
        if is_top:
            top = title
    return cur, top


def find_mentions(scan: dict) -> dict[int, list[dict]]:
    """Body mentions of each figure number (captions excluded), with page, section, panel and sentence."""
    out: dict[int, list[dict]] = collections.defaultdict(list)
    heads = sorted(scan["heads"])
    for key, txt in scan["blocks"]:
        pi = key[0]
        for m in MENTION.finditer(txt):
            nums = [int(m.group(1))]
            if m.group(4):
                a, b = int(m.group(1)), int(m.group(4))
                nums = list(range(a, b + 1)) if 0 < b - a <= 6 else [a, b]
            s0 = max(txt.rfind(". ", 0, m.start()), txt.rfind("? ", 0, m.start())) + 1
            ends = [x for x in (txt.find(". ", m.end()), txt.find("? ", m.end())) if x > 0]
            sent = txt[s0:(min(ends) + 1 if ends else len(txt))].strip()
            before = txt[max(0, m.start() - 60):m.start()]
            paren = before.rfind("(") > before.rfind(")")
            sec, top = section_at(heads, key)
            for n in nums:
                out[n].append(dict(page=pi, section=sec, section_kind=canon_section(top) if pi < scan["refpage"]
                                   else "appendix", panel=(m.group(2) or m.group(3) or "").lower(),
                                   parenthetical=paren, quantitative=bool(QUANT.search(sent)), sentence=sent[:600]))
    return out


def figure_content(page: fitz.Page, clip: fitz.Rect, cap_bbox: list) -> dict:
    cap = fitz.Rect(cap_bbox)
    words = [w for w in page.get_text("words", clip=clip) if not fitz.Rect(w[:4]).intersects(cap)]
    toks = [w[4] for w in words]
    nums = sum(bool(NUM.match(t)) for t in toks)
    area = max(clip.width * clip.height, 1.0)
    raster = 0.0
    for img in page.get_image_info():
        r = fitz.Rect(img["bbox"]) & clip
        if not r.is_empty:
            raster += r.width * r.height
    draws = sum(1 for d in page.get_drawings() if not (fitz.Rect(d["rect"]) & clip).is_empty)
    tags = {t.strip("()").lower() for t in toks if re.fullmatch(r"\(?[a-h]\)", t) or re.fullmatch(r"\([a-h]\)?", t)}
    raster_frac = min(raster / area, 1.0)
    num_frac = nums / len(toks) if toks else 0.0
    if raster_frac > 0.6:
        kind = "raster"
    elif num_frac >= 0.25 and len(toks) >= 8:
        kind = "plot"
    elif raster_frac > 0.15:
        kind = "mixed"
    else:
        kind = "diagram"
    return dict(words_in_fig=len(toks), numeric_frac=round(num_frac, 2), raster_frac=round(raster_frac, 2),
                n_drawings=draws, panel_tags=sorted(tags), kind=kind)


LABEL_HEAD = re.compile(r"^\s*(\(?[a-h]\)\s*)?(overview|illustration|comparison|architecture|results?|examples?|"
                        r"visuali[sz]ation|schematic|pipeline|framework|qualitative|quantitative|performance|effect|"
                        r"impact|distribution|analysis|ablation|samples?|left|right|top|bottom)\b", re.I)
THIRD_PERSON = re.compile(r"(?<=\w)\s+([a-z]{3,}(?<!ss)(?<!ous)(?<!sis)(?<!ics)s)\s+(the|a|an|for|to|by|with|over|while|"
                          r"that|its|their|more|less|both|from|in|on|up|down|out|only)\b")


def is_claim(first: str) -> bool:
    """Caption first sentence states a finding or an action ('DPO optimizes for ...') rather than naming the figure."""
    if LABEL_HEAD.match(first):
        return bool(CLAIM_VERB.search(first))
    head = " ".join(first.split()[:7])  # a verb right after a short subject; later '-s' words are mostly plural nouns
    return bool(CLAIM_VERB.search(first) or THIRD_PERSON.search(head))


def caption_features(text: str, label: str) -> dict:
    body = text[len(label):].strip() if text.startswith(label) else text
    sents = sentences(body)
    first = sents[0] if sents else body
    return dict(cap_words=len(body.split()), cap_sentences=len(sents),
                cap_first_words=len(first.split()),
                cap_title_form="claim" if is_claim(first) else "label",
                cap_reading_cues=len(CUE.findall(body)),
                cap_panels=sorted(set(re.findall(r"\(([a-h])\)", body))),
                cap_has_math=bool(re.search(r"[α-ωΑ-Ω∑∏∫≤≥≈∈ℓ]|\b[a-z]_\{?\w", body)),
                cap_first_sentence=first[:300])


def guess_role(n: int, page: int, in_appendix: bool, cap_text: str, kind: str, pages_main: int) -> str:
    """Heuristic role from caption words, position and content kind. ~70% agreement with a by-eye check of
    24 random figures (2026-12 survey); treat as a starting point for coding. Note kind 'raster' means the
    figure is stored as an embedded bitmap, which includes many plots."""
    if in_appendix:
        return "appendix"
    body = re.sub(r"^\s*(figure|fig\.?)\s*\d+\s*[:.|]\s*", "", cap_text, flags=re.I)
    first = (sentences(body) or [body])[0].lower()  # split before lowercasing: sentences() needs capitals
    label = body.lower()
    if n == 1 and page <= 1:
        if not re.search(ROLE_RULES[1][1], first) or page == 0:
            return "teaser"
    for text in (first, label):  # the title sentence decides first; the rest only breaks ties
        for role, rx in ROLE_RULES[1:]:
            if re.search(rx, text):
                if role in ("results", "analysis") and kind == "diagram" and not re.search(
                        r"\b(results?|accuracy|performance|rates?|scores?)\b", text):
                    continue
                return role
    if kind == "plot":
        return "results" if page / max(pages_main, 1) > 0.4 else "concept"
    if kind == "raster":
        return "qualitative"
    return "method" if page / max(pages_main, 1) < 0.5 else "analysis"


def build(a: argparse.Namespace) -> None:
    pdfdir, out = pathlib.Path(a.pdfs), pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    crops = out / "crops"
    if a.crops:
        crops.mkdir(exist_ok=True)
    meta = load_meta(pathlib.Path(a.meta) if a.meta else None)
    fig_path, pap_path = out / "figures.jsonl", out / "papers.jsonl"
    done = {json.loads(l)["id"] for l in open(pap_path, encoding="utf-8")} if pap_path.exists() and not a.fresh else set()
    mode = "w" if a.fresh else "a"
    ff, pf = open(fig_path, mode, encoding="utf-8"), open(pap_path, mode, encoding="utf-8")
    pdfs = sorted(p for p in pdfdir.glob("*.pdf"))
    if a.limit:
        pdfs = pdfs[:a.limit]
    for pdf in pdfs:
        pid = pdf.stem
        if pid in done:
            continue
        prec = {**meta.get(pid, {}), "id": pid}
        try:
            src = strip_arxiv_stamp(pdf, out / "_clean")
            doc = fitz.open(src)
            scan = scan_doc(doc)
            ments = find_mentions(scan)
            caps = scan["caps"]
            main = sorted(n for n, c in caps.items() if c["page"] < scan["refpage"])
            prec.update(pages=len(doc), pages_main=scan["refpage"], n_figs_main=len(main),
                        n_figs_appendix=len(caps) - len(main), n_tables=len(scan["tabs"]))
            roles = []
            for n in sorted(caps):
                c = caps[n]
                page = doc[c["page"]]
                rec = dict(id=pid, fig=n, page=c["page"], pos_frac=round(c["page"] / max(scan["refpage"], 1), 2),
                           in_appendix=c["page"] >= scan["refpage"],
                           cap_width_frac=round((c["bbox"][2] - c["bbox"][0]) / c["pw"], 2))
                rec.update(caption_features(c["text"], c["label"]))
                rec["caption"] = c["text"][:2000]
                try:
                    clip = fp.find_caption_clip(page, c["label"])
                    rec.update(width_frac=round(clip.width / c["pw"], 2), height_frac=round(clip.height / c["ph"], 2),
                               full_width=clip.width / c["pw"] > 0.6, clip=[round(v, 1) for v in clip])
                    rec.update(figure_content(page, clip, c["bbox"]))
                    if n == 1 and c["page"] == 0 and scan["absy"] is not None:
                        rec["above_abstract"] = clip.y1 < scan["absy"] + 5
                    if a.crops:
                        page.get_pixmap(clip=clip, dpi=a.dpi).save(crops / f"{pid}_f{n}.png")
                        rec["crop"] = f"crops/{pid}_f{n}.png"
                    if a.fingerprint and n <= a.fingerprint:
                        m = fp.measure_pdf(src, c["page"] + 1, None, c["label"], None, None)
                        rec["fp"] = {k: m.get(k) for k, _, _ in fp.METRICS}
                except SystemExit as e:
                    rec["clip_error"] = str(e)[:120]
                except Exception as e:  # one bad figure must not lose the paper
                    rec["clip_error"] = repr(e)[:120]
                ms = ments.get(n, [])
                body_ms = [m for m in ms if m["section_kind"] != "appendix"] if not rec["in_appendix"] else ms
                rec.update(n_mentions=len(body_ms),
                           mention_sections=sorted({m["section_kind"] for m in body_ms}),
                           first_mention_delta=(min(m["page"] for m in body_ms) - c["page"]) if body_ms else None,
                           mention_parenthetical=round(sum(m["parenthetical"] for m in body_ms) / len(body_ms), 2)
                           if body_ms else None,
                           mention_quantitative=round(sum(m["quantitative"] for m in body_ms) / len(body_ms), 2)
                           if body_ms else None,
                           panels_cited=sorted({m["panel"] for m in body_ms if m["panel"]}),
                           mentions=body_ms[:12])
                cw = content_words(rec["caption"])
                mw = set().union(*(content_words(m["sentence"]) for m in body_ms)) if body_ms else set()
                rec["cap_mention_overlap"] = round(len(cw & mw) / len(cw), 2) if cw and body_ms else None
                rec["pages_main"] = scan["refpage"]
                rec["role_auto"] = guess_role(n, c["page"], rec["in_appendix"], rec["caption"], rec.get("kind", ""),
                                              scan["refpage"])
                roles.append(rec["role_auto"])
                ff.write(json.dumps(rec, ensure_ascii=False) + "\n")
            prec["role_sequence_auto"] = roles
            doc.close()
        except Exception as e:
            prec["error"] = repr(e)[:200]
        pf.write(json.dumps(prec, ensure_ascii=False) + "\n")
        ff.flush()
        pf.flush()
        print(pid, "error: " + prec["error"][:60] if "error" in prec else f"{prec.get('n_figs_main', 0)} main figs",
              flush=True)
    ff.close()
    pf.close()


# ------------------------------------------------------------------------------------------
# profile
# ------------------------------------------------------------------------------------------

def _med(xs: list) -> str:
    xs = [x for x in xs if x is not None]
    if not xs:
        return "—"
    if len(xs) < 4:
        return f"{statistics.median(xs):g}"
    q = statistics.quantiles(xs, n=4)
    return f"{statistics.median(xs):g} ({q[0]:g}–{q[2]:g})"


def _share(xs: list) -> str:
    xs = [x for x in xs if x is not None]
    return f"{100 * sum(bool(x) for x in xs) / len(xs):.0f}%" if xs else "—"


def read_jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def profile(a: argparse.Namespace) -> None:
    fpth = pathlib.Path(a.figures)
    out = pathlib.Path(a.out) if a.out else fpth.parent
    figs = read_jsonl(fpth)
    papers = read_jsonl(fpth.parent / "papers.jsonl") if (fpth.parent / "papers.jsonl").exists() else []
    papers = [p for p in papers if "error" not in p]
    codes = {}
    if a.codes:
        for r in csv.reader(open(a.codes, encoding="utf-8"), delimiter="\t"):
            if len(r) >= 3 and r[1].isdigit():
                codes[(r[0], int(r[1]))] = r[2].strip()
    pmain = {p["id"]: p.get("pages_main") for p in papers}
    for f in figs:  # re-guess from stored fields so heuristic fixes apply without re-extracting PDFs
        f["role_auto"] = guess_role(f["fig"], f["page"], f["in_appendix"], f["caption"], f.get("kind", ""),
                                    f.get("pages_main") or pmain.get(f["id"]) or 1)
        f["role"] = codes.get((f["id"], f["fig"]), f["role_auto"])
        f["role_src"] = "coded" if (f["id"], f["fig"]) in codes else "auto"
    main = [f for f in figs if not f["in_appendix"]]
    L = [f"# 图语料画像：{fpth.parent.name}", ""]
    L += [f"论文 {len(papers)} 篇，正文图 {len(main)} 张，附录图 {len(figs) - len(main)} 张。"
          f"角色来源：人工 / 代理编码 {sum(f['role_src'] == 'coded' for f in main)} 张，其余为启发式猜测（`role_auto`，未校准）。", ""]
    venues = collections.Counter(str(p.get("venue", "?")) for p in papers)
    if len(venues) > 1:
        L += ["来源：" + "，".join(f"{k} {v}" for k, v in venues.most_common()), ""]

    # 1 figure programme
    L += ["## 1. 一篇论文的图怎么排（图的编排）", "",
          f"- 每篇正文图数：{_med([p.get('n_figs_main') for p in papers])}；表数：{_med([p.get('n_tables') for p in papers])}；"
          f"正文页数：{_med([p.get('pages_main') for p in papers])}",
          f"- 图 1 在第 1 页：{_share([f['page'] == 0 for f in main if f['fig'] == 1])}；"
          f"在摘要之上：{_share([f.get('above_abstract') for f in main if f['fig'] == 1 and f['page'] == 0])}；"
          f"图 1 通栏：{_share([f.get('full_width') for f in main if f['fig'] == 1])}"]
    for role in ("method", "results"):
        pos = []
        for p in papers:
            fs = [f for f in main if f["id"] == p["id"] and f["role"] == role]
            if fs:
                pos.append(min(f["pos_frac"] for f in fs))
        L.append(f"- 第一张 {role} 图在正文中的位置（0 = 开头，1 = 参考文献处）：{_med(pos)}，有这种图的论文 {len(pos)} 篇")
    seqs = collections.Counter()
    for p in papers:
        seq = [f["role"] for f in sorted((f for f in main if f["id"] == p["id"]), key=lambda f: f["fig"])]
        if seq:
            seqs[" → ".join(seq[:4])] += 1
    L += ["", "前四张图的角色顺序（最常见 8 种）：", ""] + [f"- {k}：{v} 篇" for k, v in seqs.most_common(8)] + [""]

    # 2 per-role content and caption
    roles = [r for r, _ in collections.Counter(f["role"] for f in main).most_common()]
    L += ["## 2. 各类图装什么、图注怎么写", "",
          "| 角色 | 张数 | 通栏 | 图内词数 | 面板数 | 类型（图示/曲线/位图/混合） | 图注词数 | 首句是结论 | 读图提示词 | 图注有符号 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in roles:
        fs = [f for f in main if f["role"] == r]
        kinds = collections.Counter(f.get("kind", "?") for f in fs)
        kstr = "/".join(str(kinds.get(k, 0)) for k in ("diagram", "plot", "raster", "mixed"))
        L.append(f"| {r} | {len(fs)} | {_share([f.get('full_width') for f in fs])} | {_med([f.get('words_in_fig') for f in fs])} | "
                 f"{_med([max(len(f.get('panel_tags', [])), len(f.get('cap_panels', []))) or 1 for f in fs])} | {kstr} | "
                 f"{_med([f['cap_words'] for f in fs])} | {_share([f['cap_title_form'] == 'claim' for f in fs])} | "
                 f"{_med([f['cap_reading_cues'] for f in fs])} | {_share([f['cap_has_math'] for f in fs])} |")
    L.append("")

    # 3 figure-text interplay
    L += ["## 3. 图和正文怎么分工", "",
          "| 角色 | 正文提及次数 | 零提及 | 先提后见（提及页 ≤ 图页） | 括号式引用 | 引用句带数值 | 正文点到面板 | 图注与引用句重合词 | 引用所在节 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in roles:
        fs = [f for f in main if f["role"] == r]
        secs = collections.Counter(s for f in fs for s in f.get("mention_sections", []))
        L.append(f"| {r} | {_med([f['n_mentions'] for f in fs])} | {_share([f['n_mentions'] == 0 for f in fs])} | "
                 f"{_share([f['first_mention_delta'] <= 0 for f in fs if f['first_mention_delta'] is not None])} | "
                 f"{_med([f['mention_parenthetical'] for f in fs])} | {_med([f['mention_quantitative'] for f in fs])} | "
                 f"{_share([bool(f['panels_cited']) for f in fs if f.get('cap_panels') or f.get('panel_tags')])} | "
                 f"{_med([f['cap_mention_overlap'] for f in fs])} | "
                 + "，".join(f"{k} {v}" for k, v in secs.most_common(3)) + " |")
    L += ["", "读法：图注与引用句重合词 = 图注实词里也出现在引用句中的比例；高说明图注复述正文，低说明两处分工。"
          "先提后见按页算，同页算先提。", ""]

    # 4 reading list
    L += ["## 4. 精读候选（按 reference-study.md 第 0 节读，不是质量排名）", "",
          "每个角色取正文提及最多、来自不同论文的 3 张；读时把裁切图、图注、全部引用句放在一起："
          "`python corpus.py context figures.jsonl --id <id> --fig N`。", ""]
    for r in roles:
        fs = sorted((f for f in main if f["role"] == r), key=lambda f: (-f["n_mentions"], -f["cap_words"]))
        seen, pick = set(), []
        for f in fs:
            if f["id"] not in seen:
                pick.append(f)
                seen.add(f["id"])
            if len(pick) == 3:
                break
        L.append(f"- {r}：" + "；".join(f"`{f['id']}` 图 {f['fig']}（提及 {f['n_mentions']}，{f.get('crop', '无裁切')}）" for f in pick))
    L += ["", "## 5. 边界", "",
          "- 角色、图类型、首句是否结论都是启发式判断；没有 `--codes` 时只能当分布的粗估，结论要用人工编码的子集核对。",
          "- 图区域靠图注上方的空白定界，跨页图、侧边图注和扫描版会量错或缺失（缺失记在 `clip_error`）。",
          f"- 未抽到区域的图：{sum('clip_error' in f for f in figs)} 张；抽不到文字层的论文：{sum(1 for p in read_jsonl(fpth.parent / 'papers.jsonl') if 'error' in p) if (fpth.parent / 'papers.jsonl').exists() else '?'} 篇。",
          "- 样本由检索决定，画像描述的是这批论文，不是整个领域；按会议、年份、获奖分层时在 `--meta` 里带上这些字段。", ""]
    (out / "profile.md").write_text("\n".join(L), encoding="utf-8")
    agg = {r: dict(n=len([f for f in main if f["role"] == r])) for r in roles}
    (out / "profile.json").write_text(json.dumps(dict(papers=len(papers), figures_main=len(main), roles=agg,
                                                      sequences=seqs.most_common(20)), ensure_ascii=False, indent=1),
                                      encoding="utf-8")
    print(f"wrote {out / 'profile.md'}")


def context(a: argparse.Namespace) -> None:
    for f in read_jsonl(pathlib.Path(a.figures)):
        if f["id"] == a.id and f["fig"] == a.fig:
            print(f"# {f['id']} 图 {f['fig']}（第 {f['page'] + 1} 页，{f['role_auto']}，{f.get('kind', '?')}）\n")
            print(f"裁切：{f.get('crop', '（build 时加 --crops）')}\n\n## 图注\n{f['caption']}\n\n## 正文引用（{f['n_mentions']}）")
            for i, m in enumerate(f["mentions"], 1):
                print(f"{i}. 第 {m['page'] + 1} 页 · {m['section'][:40]}{' · 面板 ' + m['panel'] if m['panel'] else ''}："
                      f"{m['sentence']}")
            return
    raise SystemExit("not found")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("pdfs")
    b.add_argument("--out", required=True)
    b.add_argument("--meta")
    b.add_argument("--crops", action="store_true")
    b.add_argument("--dpi", type=int, default=110)
    b.add_argument("--fingerprint", type=int, default=0, help="also fingerprint figures 1..N of each paper")
    b.add_argument("--limit", type=int, default=0)
    b.add_argument("--fresh", action="store_true", help="overwrite instead of resuming")
    p = sub.add_parser("profile")
    p.add_argument("figures")
    p.add_argument("--codes")
    p.add_argument("--out")
    c = sub.add_parser("context")
    c.add_argument("figures")
    c.add_argument("--id", required=True)
    c.add_argument("--fig", type=int, required=True)
    a = ap.parse_args()
    {"build": build, "profile": profile, "context": context}[a.cmd](a)


if __name__ == "__main__":
    main()
