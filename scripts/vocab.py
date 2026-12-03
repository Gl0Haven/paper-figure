#!/usr/bin/env python
"""vocab.py: search the scientific visual primitive catalog (vocabulary/catalog.json).

    python vocab.py list [--family nn]         one line per primitive (families: math stats nn signal circuits physics
                                               chembio systems vision structure annotation misc)
    python vocab.py search 协方差 projection    match id, name, domains, semantics, use_when (any term, case-insensitive)
    python vocab.py show covariance-ellipse    full entry: semantics, encodings, constraints, detail levels, misrepresentations
    python vocab.py comp [id]                  composition library (vocabulary/compositions.json): list, or one entry with
                                               units, layout, reading order, details, pitfalls and figure-text pairing
    python vocab.py check                      validate the catalog (required fields, unique ids, 3 detail levels) and that
                                               every computed unit in glyphs.UNITS has an entry whose implementation exists

The catalog is optional guidance, not a template: pick a primitive because the scientific object has that form.
All computed units are drawn in examples/gallery/units_gallery.png; licensed icon assets are searched with assets.py.
"""
import argparse
import json
import pathlib
import sys

CAT = pathlib.Path(__file__).resolve().parent.parent / "vocabulary" / "catalog.json"
COMP = CAT.with_name("compositions.json")
REQUIRED = ["id", "name", "domains", "semantics", "encodings", "geometry_constraints", "lod", "permitted_abstractions",
            "variants", "misrepresentations", "typical_layer", "implementation", "use_when"]


def load():
    return json.loads(CAT.read_text(encoding="utf-8"))


def line(e):
    return f"{e['id']:<22} {e['name']:<16} [{', '.join(e['domains'])}] {e['use_when']}"


def show(e):
    out = [f"# {e['id']}：{e['name']}", f"族：{e.get('family', '-')}　　领域：{', '.join(e['domains'])}　　典型语义层：{e['typical_layer']}",
           f"\n含义：{e['semantics']}", f"适用：{e['use_when']}", "\n编码："]
    out += [f"- {x}" for x in e["encodings"]]
    out += ["\n几何约束："] + [f"- {x}" for x in e["geometry_constraints"]]
    out += ["\n细节层级："] + [f"- L{k}：{v}" for k, v in sorted(e["lod"].items())]
    out += ["\n允许的抽象：" + "；".join(e["permitted_abstractions"]), "变体：" + "；".join(e["variants"])]
    out += ["\n常见误画："] + [f"- {x}" for x in e["misrepresentations"]]
    out += ["\n实现：" + "；".join(f"{k}: {v}" for k, v in e["implementation"].items())]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--family")
    s = sub.add_parser("search"); s.add_argument("terms", nargs="+")
    sh = sub.add_parser("show"); sh.add_argument("id")
    cp = sub.add_parser("comp"); cp.add_argument("id", nargs="?")
    sub.add_parser("check")
    a = ap.parse_args()
    cat = load()
    if a.cmd == "list":
        print("\n".join(line(e) for e in cat if not a.family or e.get("family") == a.family))
    elif a.cmd == "search":
        terms = [t.lower() for t in a.terms]
        hits = [e for e in cat if any(t in " ".join([e["id"], e["name"], " ".join(e["domains"]), e["semantics"],
                                                          e["use_when"], " ".join(e["variants"])]).lower() for t in terms)]
        print("\n".join(line(e) for e in hits) or "（无匹配；用 list 看全部）")
    elif a.cmd == "comp":
        comps = json.loads(COMP.read_text(encoding="utf-8"))["compositions"]
        if not a.id:
            for c in comps:
                print(f"{c['id']:<28} {c['name']}{'  [已渲染]' if c['rendered'] else ''}  ← {c['use_when']}")
        else:
            c = next((c for c in comps if c["id"] == a.id), None)
            if c is None:
                sys.exit(f"没有组合 {a.id}；用 comp 看全部")
            print(json.dumps(c, ensure_ascii=False, indent=1))
    elif a.cmd == "show":
        e = next((e for e in cat if e["id"] == a.id), None)
        if e is None:
            sys.exit(f"没有 {a.id}；用 list 看全部")
        print(show(e))
    else:
        ids = [e["id"] for e in cat]
        bad = [f"{e.get('id', '?')}: 缺 {k}" for e in cat for k in REQUIRED if k not in e]
        bad += [f"{e['id']}: 细节层级应为 0/1/2" for e in cat if sorted(e.get("lod", {})) != ["0", "1", "2"]]
        bad += [f"重复 id {i}" for i in set(ids) if ids.count(i) > 1]
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        import glyphs
        bad += [f"glyphs.UNITS 中的 {u} 没有目录条目" for u in glyphs.UNITS if u not in ids]
        for e in cat:
            call = e.get("implementation", {}).get("glyphs")
            if call and not hasattr(glyphs, call.split("(")[0].replace("glyphs.", "")):
                bad.append(f"{e['id']}: 实现 {call} 不存在")
        comps = json.loads(COMP.read_text(encoding="utf-8"))["compositions"] if COMP.exists() else []
        root = CAT.parent.parent
        unrendered = []
        for c in comps:
            bad += [f"组合 {c['id']}: 单元 {u} 未注册" for u in c["units"] if u not in glyphs.UNITS]
            if c.get("rendered") and not (root / (c["rendered"] + ".pdf")).exists():
                unrendered.append(c["id"])  # outputs are regenerated, not versioned: a note, not an error
        print("\n".join(bad) or f"OK：{len(cat)} 个图元，{len(comps)} 个组合")
        if unrendered:
            print(f"提示：{len(unrendered)} 个组合的成品还没生成，运行 examples/gallery/render_compositions.py")
        sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
