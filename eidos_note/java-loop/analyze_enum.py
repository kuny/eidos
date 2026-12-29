import xml.etree.ElementTree as ET, itertools, json
from pathlib import Path
from collections import Counter

def parse(p):
    root = ET.parse(p).getroot()
    inst = root.find("instance")
    edges = {"left": [], "right": []}
    sigs = {s.get("ID"): s.get("label") for s in inst.findall("sig")}
    for f in inst.findall("field"):
        parent = sigs[f.get("parentID")]
        if parent != "this/Node": continue
        lab = f.get("label")
        for tup in f.findall("tuple"):
            atoms = [a.get("label") for a in tup.findall("atom")]
            edges[lab].append(tuple(atoms))
    skolems = [(sk.get("label"), tuple(a.get("label") for t in sk.findall("tuple") for a in t.findall("atom"))) for sk in inst.findall("skolem")]
    nodes = sorted({a for es in edges.values() for t in es for a in t} | {a for _, tup in skolems for a in tup})
    # atoms present even if isolated: from sig atoms
    for s in inst.findall("sig"):
        if s.get("label") == "this/Node":
            for a in s.findall("atom"):
                if a.get("label") not in nodes: nodes.append(a.get("label"))
    return sorted(nodes), edges, skolems

def canon(nodes, edges):
    best = None
    for perm in itertools.permutations(nodes):
        m = {old: f"N{i}" for i, old in enumerate(perm)}
        enc = tuple(sorted((k, m[a], m[b]) for k, es in edges.items() for a, b in es))
        if best is None or enc < best: best = enc
    return best

def describe(nodes, edges):
    # root = node with no parent; render tree textually
    children = {}
    parents = set()
    for k, es in edges.items():
        for a, b in es:
            children.setdefault(a, []).append((k, b)); parents.add(b)
    roots = [n for n in nodes if n not in parents]
    def show(n, d=0):
        s = "  "*d + n + "\n"
        for k, c in sorted(children.get(n, [])):
            s += "  "*d + f" -{k}-> " + c + "\n" + show(c, d+1) if False else ""
        return s
    # simple: list edges sorted
    return "; ".join(f"{a}-{k}->{b}" for k, es in sorted(edges.items()) for a, b in sorted(es)) or "(no edges)"

for cmd in (0, 1):
    files = sorted(Path("out-enum").glob(f"enum-{cmd}-*.xml"), key=lambda p: int(p.stem.split("-")[2]))
    print(f"=== CMD {cmd} ({'run' if cmd==0 else 'check'}) n={len(files)} ===")
    c = Counter(); first = {}; raw_seen = set(); wit = Counter()
    for idx, f in enumerate(files):
        nodes, edges, skolems = parse(f)
        raw = tuple(sorted((k, a, b) for k, es in edges.items() for a, b in es))
        assert raw not in raw_seen, f"duplicate raw solution {f}"
        raw_seen.add(raw)
        cn = canon(nodes, edges)
        c[cn] += 1
        if cn not in first: first[cn] = (idx, describe(nodes, edges))
        for name, tup in skolems: wit[(name, tup)] += 1
    print(f"distinct shapes up to node relabelling: {len(c)} of {len(files)}")
    for cn, n in c.most_common():
        idx, desc = first[cn]
        print(f"  shape x{n}  first at #{idx}: {desc}  canon={cn}")
    if wit:
        print(f"  skolem witnesses: {dict(wit)}")
