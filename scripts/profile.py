#!/usr/bin/env python
"""profile.py: the per-author learning store for the paper-figure skill.

Lives outside the skill (default ~/.figure-profile; an existing ~/.claude/figure-profile
is used if present; override with FIGURE_PROFILE_DIR)
so personal preferences never ship with the skill. Plain Markdown / JSON the author can edit.

Commands
    init                                   create the profile from the bundled template
    context --type T [--venue V] [--domain D]
                                           print what applies before drawing (rules, defect
                                           checklist, venue card, exemplar fingerprints, samples,
                                           past composition decisions)
    observe --scope T/V/E[/D] --src SRC --pref TEXT [--example TEXT]
    observe --same O7 [--example TEXT]     one more occurrence of an observation
    promote O7 [--pref TEXT]               observation -> rule (only after the author agrees)
    retire R3 --reason TEXT                stop applying a rule, keep it as history
    defect --cls SLUG --desc TEXT [--example TEXT] [--auto qa|lint|critic|none]
    defect --same D4 [--example TEXT]      a defect class happened again
    exemplar NAME --json FP.json [--venue V] [--type T] [--note TEXT]
                                           register a reference figure's fingerprint
    composition --fig NAME --drive DRIVE --status accepted|rejected --reason TEXT [--scope T/V/E/D]
                                           record a composition the author accepted or rejected, and why
    list                                   counts, pending promotions, top defects

Scope is type/venue/element/domain, '*' = any; a 3-part scope means domain '*'.
type (the figure's role): method | teaser | mechanism | pipeline | data | ...
element: layout | text | color | line | math | icon | caption | concept | composition | * .
domain: research field or scientific object, e.g. imaging, signal-processing, graph.
SRC: user-edit, explicit, advisor, reviewer, exemplar, critic.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "profile-template"


def default_root():
    """A tool-neutral default; keep using a profile created by an earlier version."""
    legacy = Path.home() / ".claude" / "figure-profile"
    return legacy if (legacy / "rules.md").is_file() else Path.home() / ".figure-profile"


ROOT = Path(os.environ.get("FIGURE_PROFILE_DIR") or default_root())
RULE_RX = re.compile(r"^- \[(R\d+)\] scope=(\S+) \| (.+?) \| 依据 (.+?) \| (\d{4}-\d{2}-\d{2})\s*$")
OBS_RX = re.compile(r"^- \[(O\d+)\] scope=(\S+) n=(\d+) src=(\S+) \| (.+?) \| 例：(.*?) \| (\d{4}-\d{2}-\d{2})\s*$")
DEF_RX = re.compile(r"^- \[(D\d+)\] cls=(\S+) n=(\d+) auto=(\S+) \| (.+?) \| 例：(.*?) \| (\d{4}-\d{2}-\d{2})\s*$")
SOURCES = ("user-edit", "explicit", "advisor", "reviewer", "exemplar", "critic")
AUTOS = ("qa", "lint", "critic", "none")
PROMOTE_AT = 2


def today():
    return datetime.date.today().isoformat()


def need_root():
    if not (ROOT / "rules.md").is_file():
        sys.exit(f"档案不存在：{ROOT}。先运行 `python {Path(__file__).name} init`。")


def read_lines(name):
    f = ROOT / name
    return f.read_text(encoding="utf-8").splitlines() if f.is_file() else []


def write_lines(name, lines):
    path = ROOT / name
    if path.is_file():
        shutil.copyfile(path, path.with_suffix(".md.bak"))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def next_id(lines, prefix):
    nums = [int(n) for l in lines for n in re.findall(rf"[\[（]{prefix}(\d+)[\]）]", l)]
    return f"{prefix}{max(nums, default=0) + 1}"


def norm_scope(scope):
    raw = scope.split("/")
    parts = (raw + ["*", "*", "*", "*"])[:4]
    out = "/".join(p.strip() or "*" for p in parts)
    return out[:-2] if len(raw) <= 3 and out.endswith("/*") else out   # keep old 3-part scopes as written


def matches(scope, ftype, venue, domain=None):
    have = (norm_scope(scope).split("/") + ["*"])[:4]
    want = (ftype or "*", venue or "*")
    ok_type = have[0] == "*" or want[0] == "*" or have[0].lower() == want[0].lower()
    # venue matches exactly or by family prefix (acl matches acl-2col)
    hv, wv = have[1].lower(), want[1].lower()
    ok_venue = hv == "*" or wv == "*" or wv == hv or wv.startswith(hv + "-")
    hd, wd = have[3].lower(), (domain or "*").lower()
    ok_domain = hd == "*" or wd == "*" or hd == wd
    return ok_type and ok_venue and ok_domain


def specificity(scope):
    return sum(p != "*" for p in norm_scope(scope).split("/"))


def one_line(text):
    return re.sub(r"\s+", " ", (text or "").replace("|", "／")).strip()


def cmd_init(_):
    if (ROOT / "rules.md").is_file():
        print(f"档案已存在：{ROOT}（未改动）")
        return
    shutil.copytree(TEMPLATE, ROOT, dirs_exist_ok=True)
    print(f"已创建档案：{ROOT}")


def cmd_context(a):
    need_root()
    print(f"# 画图档案：{ROOT}\n")
    active = []
    for line in read_lines("rules.md"):
        if line.startswith("## 已停用"):
            break
        m = RULE_RX.match(line)
        if m and matches(m.group(2), a.type, a.venue, a.domain):
            active.append((specificity(m.group(2)), m.group(5), line))
    print("## 适用规则（照做；越具体越优先，同等具体时新的优先）")
    for _, _, line in sorted(active, key=lambda x: (x[0], x[1]), reverse=True):
        print(line)
    if not active:
        print("（无）")

    pending = [l for l in read_lines("observations.md")
               if (m := OBS_RX.match(l)) and (int(m.group(3)) >= PROMOTE_AT or m.group(4) == "explicit")
               and matches(m.group(2), a.type, a.venue, a.domain)]
    if pending:
        print("\n## 待确认（问作者是否升为规则）")
        print("\n".join(pending))

    defects = [(int(m.group(3)), l) for l in read_lines("defects.md") if (m := DEF_RX.match(l))]
    print("\n## 以前出过的毛病（出图前逐条自查，按次数排序）")
    for _, l in sorted(defects, key=lambda x: (-x[0], int(DEF_RX.match(x[1]).group(1)[1:])))[:12]:
        print(l)
    if not defects:
        print("（无）")

    if a.venue:
        fam = a.venue.split("-")[0]
        cards = [ROOT / "venues" / f"{a.venue}.md", ROOT / "venues" / f"{fam}.md"]
        card = next((c for c in cards if c.is_file()), None)
        print(f"\n## 会议/期刊卡片：{card or '（尚无，按 references/learning.md 第 4 节建立）'}")

    idx = ROOT / "exemplars" / "index.json"
    entries = json.loads(idx.read_text(encoding="utf-8")) if idx.is_file() else []
    sel = [e for e in entries if (not a.venue or not e.get("venue") or a.venue.lower().startswith(e["venue"].lower())
                                  or e["venue"].lower().startswith(a.venue.split("-")[0].lower()))
           and (not a.type or not e.get("type") or e["type"] == a.type)]
    print("\n## 参考图指纹（fingerprint.py compare 的对照组）")
    for e in sel[:8]:
        print(f"- {e['name']}  venue={e.get('venue') or '*'} type={e.get('type') or '*'}  {e['json']}  {e.get('note', '')}")
    if not sel:
        print("（无）")
    comp = [l for l in read_lines("compositions.md") if (m := COMP_RX.match(l)) and matches(m.group(2), a.type, a.venue, a.domain)]
    print("\n## 以前的构图决定（参考理由，不当作规则；不同领域、不同对象的图不要硬套）")
    print("\n".join(comp[-10:]) or "（无）")
    samples = sorted(p for p in (ROOT / "samples").glob("*") if p.name != "README.md") if (ROOT / "samples").is_dir() else []
    print("\n## 作者认可过的图（风格样本，可用 fingerprint 对比）")
    print("\n".join(f"- {p}" for p in samples[:8]) or "（无）")


def cmd_observe(a):
    need_root()
    lines = read_lines("observations.md")
    if a.same:
        for i, line in enumerate(lines):
            m = OBS_RX.match(line)
            if m and m.group(1) == a.same:
                n = int(m.group(3)) + 1
                ex = one_line(a.example) if a.example else m.group(6)
                lines[i] = f"- [{a.same}] scope={m.group(2)} n={n} src={m.group(4)} | {m.group(5)} | 例：{ex} | {today()}"
                write_lines("observations.md", lines)
                print(lines[i])
                if n >= PROMOTE_AT:
                    print(f"→ 已出现 {n} 次，交付时问作者是否升为规则（promote {a.same}）")
                return
        sys.exit(f"找不到 {a.same}")
    if not (a.scope and a.pref and a.src):
        sys.exit("新观察需要 --scope、--src 和 --pref")
    if a.src not in SOURCES:
        sys.exit(f"--src 只能是 {', '.join(SOURCES)}")
    oid = next_id(lines + read_lines("rules.md"), "O")   # promoted observations keep their numbers retired
    line = f"- [{oid}] scope={norm_scope(a.scope)} n=1 src={a.src} | {one_line(a.pref)} | 例：{one_line(a.example)} | {today()}"
    lines.append(line)
    write_lines("observations.md", lines)
    print(line)
    if a.src == "explicit":
        print(f"→ 作者明确要求，可直接升为规则（promote {oid}）")


def cmd_promote(a):
    need_root()
    obs = read_lines("observations.md")
    for i, line in enumerate(obs):
        m = OBS_RX.match(line)
        if m and m.group(1) == a.oid:
            rules = read_lines("rules.md")
            rid = next_id(rules, "R")
            pref = one_line(a.pref) if a.pref else m.group(5)
            rule = f"- [{rid}] scope={m.group(2)} | {pref} | 依据 {m.group(4)}×{m.group(3)}（{a.oid}） | {today()}"
            cut = next((j for j, l in enumerate(rules) if l.startswith("## 已停用")), len(rules))
            rules.insert(cut, rule)
            write_lines("rules.md", rules)
            del obs[i]
            write_lines("observations.md", obs)
            print(rule)
            return
    sys.exit(f"找不到 {a.oid}")


def cmd_retire(a):
    need_root()
    rules = read_lines("rules.md")
    for i, line in enumerate(rules):
        m = RULE_RX.match(line)
        if m and m.group(1) == a.rid:
            del rules[i]
            if not any(l.startswith("## 已停用") for l in rules):
                rules += ["", "## 已停用"]
            rules.append(f"{line}  〔停用 {today()}：{one_line(a.reason)}〕")
            write_lines("rules.md", rules)
            print(f"已停用 {a.rid}")
            return
    sys.exit(f"找不到 {a.rid}")


def cmd_defect(a):
    need_root()
    lines = read_lines("defects.md")
    if a.same:
        for i, line in enumerate(lines):
            m = DEF_RX.match(line)
            if m and m.group(1) == a.same:
                n = int(m.group(3)) + 1
                ex = one_line(a.example) if a.example else m.group(6)
                auto = a.auto or m.group(4)
                lines[i] = f"- [{a.same}] cls={m.group(2)} n={n} auto={auto} | {m.group(5)} | 例：{ex} | {today()}"
                write_lines("defects.md", lines)
                print(lines[i])
                if n >= PROMOTE_AT and auto in ("none", "critic"):
                    print("→ 复发且没有自动检查：考虑在 figkit.lint / qa_figure.py 加一条检查（见 learning.md 第 3 节）")
                return
        sys.exit(f"找不到 {a.same}")
    if not (a.cls and a.desc):
        sys.exit("新缺陷需要 --cls 和 --desc")
    for line in lines:
        m = DEF_RX.match(line)
        if m and m.group(2) == a.cls:
            sys.exit(f"已有同类 {m.group(1)}：{line}\n用 --same {m.group(1)} 记一次复发")
    did = next_id(lines, "D")
    auto = a.auto or "none"
    if auto not in AUTOS:
        sys.exit(f"--auto 只能是 {', '.join(AUTOS)}")
    line = f"- [{did}] cls={a.cls} n=1 auto={auto} | {one_line(a.desc)} | 例：{one_line(a.example)} | {today()}"
    lines.append(line)
    write_lines("defects.md", lines)
    print(line)


def cmd_exemplar(a):
    need_root()
    src = Path(a.json)
    if not src.is_file():
        sys.exit(f"找不到指纹文件 {src}（先用 fingerprint.py measure 生成）")
    dst_dir = ROOT / "exemplars"
    dst_dir.mkdir(exist_ok=True)
    dst = dst_dir / f"{a.name}.json"
    shutil.copyfile(src, dst)
    idx = dst_dir / "index.json"
    entries = json.loads(idx.read_text(encoding="utf-8")) if idx.is_file() else []
    entries = [e for e in entries if e["name"] != a.name]
    entries.append({"name": a.name, "json": str(dst), "venue": a.venue or "", "type": a.type or "",
                    "note": one_line(a.note), "added": today()})
    idx.write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"已登记参考图 {a.name} → {dst}")


COMP_RX = re.compile(r"^- \[(C\d+)\] scope=(\S+) \| (.+)$")


def cmd_composition(a):
    need_root()
    lines = read_lines("compositions.md")
    if not lines:
        lines = ["# 构图决定", "",
                 "格式：`- [C编号] scope=图的角色/会议/元素/领域 | 图 | 驱动 | accepted 或 rejected | 理由 | 日期`。",
                 "记录作者接受和否掉的构图及原因。这是一次任务的决定，不自动推广；同类决定在不同任务里反复出现，才考虑 observe。"]
    cid = next_id(lines, "C")
    line = (f"- [{cid}] scope={norm_scope(a.scope or 'method/*/composition')} | {one_line(a.fig)} | {one_line(a.drive)} | "
            f"{a.status} | {one_line(a.reason)} | {today()}")
    lines.append(line)
    write_lines("compositions.md", lines)
    print(line)


def cmd_list(_):
    need_root()
    rules = [l for l in read_lines("rules.md") if RULE_RX.match(l)]
    obs = [OBS_RX.match(l) for l in read_lines("observations.md")]
    obs = [m for m in obs if m]
    ready = [m.group(1) for m in obs if int(m.group(3)) >= PROMOTE_AT or m.group(4) == "explicit"]
    defs = [DEF_RX.match(l) for l in read_lines("defects.md")]
    defs = sorted((m for m in defs if m), key=lambda m: -int(m.group(3)))
    idx = ROOT / "exemplars" / "index.json"
    nex = len(json.loads(idx.read_text(encoding="utf-8"))) if idx.is_file() else 0
    print(f"档案 {ROOT}\n规则 {len(rules)} 条；观察 {len(obs)} 条（待确认 {', '.join(ready) or '无'}）；"
          f"缺陷类 {len(defs)} 类；参考图 {nex} 张")
    for m in defs[:5]:
        print(f"  {m.group(1)} {m.group(2)} ×{m.group(3)} auto={m.group(4)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    c = sub.add_parser("context")
    c.add_argument("--type")
    c.add_argument("--venue")
    c.add_argument("--domain")
    o = sub.add_parser("observe")
    o.add_argument("--scope")
    o.add_argument("--src")
    o.add_argument("--pref")
    o.add_argument("--example")
    o.add_argument("--same")
    p = sub.add_parser("promote")
    p.add_argument("oid")
    p.add_argument("--pref")
    r = sub.add_parser("retire")
    r.add_argument("rid")
    r.add_argument("--reason", required=True)
    d = sub.add_parser("defect")
    d.add_argument("--cls")
    d.add_argument("--desc")
    d.add_argument("--example")
    d.add_argument("--auto")
    d.add_argument("--same")
    e = sub.add_parser("exemplar")
    e.add_argument("name")
    e.add_argument("--json", required=True)
    e.add_argument("--venue")
    e.add_argument("--type")
    e.add_argument("--note")
    k = sub.add_parser("composition")
    k.add_argument("--fig", required=True)
    k.add_argument("--drive", required=True, help="convention | object | mechanism | evidence | other text")
    k.add_argument("--status", required=True, choices=["accepted", "rejected"])
    k.add_argument("--reason", required=True)
    k.add_argument("--scope")
    sub.add_parser("list")
    a = ap.parse_args()
    {"init": cmd_init, "context": cmd_context, "observe": cmd_observe, "promote": cmd_promote,
     "retire": cmd_retire, "defect": cmd_defect, "exemplar": cmd_exemplar, "composition": cmd_composition,
     "list": cmd_list}[a.cmd](a)


if __name__ == "__main__":
    main()
