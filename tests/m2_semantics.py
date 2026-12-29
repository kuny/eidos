"""Model-specific consumer checks. The predicates below only consume JSON."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from m2_xml import compare, GOOD, OLD, OUT, SCHEMA


def meaning(key, c):
    ids = {a["id"] for a in c["atoms"]}
    assert len(ids) == len(c["atoms"])
    def sig(name):
        return {a["id"] for a in c["atoms"] if name in a["sigs"]}
    fields = {r["field"]: set(map(tuple, r["tuples"])) for r in c["relations"]}
    assert all(atom in ids for rows in fields.values() for row in rows for atom in row)
    ws = c.get("witnesses", [])
    check = key in {"Tree-1","Multi-0","Nested-0","WitnessInt-0","Plain-0"}
    assert c["kind"] == ("counterexample" if check else "instance")
    if not check:
        assert "witnesses" not in c
    def witness(name):
        assert ws and all(w["name"] == name for w in ws)
        rows = {tuple(w["atoms"]) for w in ws}
        assert len(rows) == len(ws) and all(i in ids for row in rows for i in row)
        return rows
    if key.startswith("Tree-"):
        nodes = sig("Node")
        assert ids == nodes and 1 <= len(nodes) <= 3
        left,right = fields["Node.left"],fields["Node.right"]
        for edges in (left,right):
            assert len({a for a,b in edges}) == len(edges)
        edges = left | right
        parents = {x:{a for a,b in edges if b == x} for x in nodes}
        assert all(len(p) <= 1 for p in parents.values())
        root, = [x for x in nodes if not parents[x]]
        visited = set()
        pending = [root]
        while pending:
            node = pending.pop()
            assert node not in visited
            visited.add(node)
            pending.extend(y for x,y in edges if x == node)
        assert visited == nodes
        if check:
            violators = nodes - {x for x,y in left}
            assert violators
            assert witness("$EveryNodeHasLeft_n") <= {(x,) for x in violators}
        else:
            assert len(nodes) == 3
    elif key == "Items-0":
        items = sig("Item")
        nums = {a["id"]: a["value"] for a in c["atoms"] if "Int" in a["sigs"]}
        assert all(type(v) is int and str(v) == k and -8 <= v <= 7 for k,v in nums.items())
        pairs = fields["Item.v"]
        assert 1 <= len(items) <= 3 and len(pairs) == len(items)
        assert {x for x,y in pairs} == items and {y for x,y in pairs} == set(nums)
        assert any(nums[y] > 2 for x,y in pairs)
    elif key == "Graph-0":
        assert len(sig("V")) == 4 and not fields["V.blank"]
        assert any(fields["V.edge"] == {(a,b),(b,a),(c,b)}
                   and fields["V.tri"] == {(a,b,c),(a,c,b)}
                   for a,b,c,d in permutations(sig("V")))
    elif key == "Numbers-0":
        box, = sig("Box")
        assert fields["Box.ns"] == {(box,n) for n in ("-8","0","7")}
    elif key == "Isolated-0":
        assert len(sig("P")) == 2 and not fields
    elif key == "WitnessInt-0":
        assert witness("$Negative_i") == {("-1",)} and sig("Int") == {"-1"}
    elif key == "Multi-0":
        assert len(sig("A")) == 2 and witness("$G_g") == {(x,) for x in sig("A")}
    elif key == "Nested-0":
        a = sig("A")
        assert len(a) == 2 and witness("$N_y") == {(x,y) for x in a for y in a if x != y}
    elif key == "Plain-0":
        assert 0 < len(sig("A")) <= 2 and not ws
    elif key == "Mixed-1":
        assert len(sig("A")) == 2
    else:
        raise ValueError(key)


def orientation():
    instance = ET.parse(OUT/"orientation.control").find("instance")
    def domain(name):
        return {a.attrib["label"] for a in instance.findall(f"sig[@label='this/{name}']/atom")}
    x,y = domain("X"),domain("Y")
    sk, = instance.findall("skolem")
    assert sk.attrib["label"] == "$MapXY_y"
    pairs = [tuple(a.attrib["label"] for a in t) for t in sk.findall("tuple")]
    assert len(x) == 2 and len(y) == 1 and len(pairs) == 2
    assert set(pairs) == {(i,j) for i in x for j in y}


def reject(fn,*args):
    try:
        fn(*args)
    except (AssertionError,ValueError):
        return
    raise AssertionError(f"accepted mutation: {args[0]}")


def main():
    docs = {k:json.loads((OUT/(k+".json")).read_text()) for k in GOOD}
    for k,d in docs.items():
        meaning(k,d["cases"][0])
    orientation()
    tree = json.loads((OLD/"binary-tree-output-v02.json").read_text())
    integer = json.loads(Path("tests/fixtures/int-v02.json").read_text())
    for index,c in enumerate(tree["cases"]):
        meaning(f"Tree-{index}",c)
    meaning("Items-0",integer["cases"][0])

    # Graph valid under the schema and referentially closed, but cyclic.
    bad = deepcopy(docs["Tree-0"]["cases"][0])
    node = bad["atoms"][0]["id"]
    bad["relations"][0]["tuples"] = [[node,node]]
    reject(meaning,"Tree-0",bad)
    bad = deepcopy(integer["cases"][0])
    for atom in bad["atoms"]:
        if "Int" in atom["sigs"]:
            atom.update(id="2",value=2)
    for x in bad["relations"][0]["tuples"]:
        x[1] = "2"
    reject(meaning,"Items-0",bad)
    bad = deepcopy(docs["Nested-0"]["cases"][0])
    x,y = bad["witnesses"][0]["atoms"]
    bad["witnesses"][0]["atoms"] = [x,x]
    reject(meaning,"Nested-0",bad)
    # Each mutated document still passes the approved structural schema.
    mutations = [
        ("Tree-1",lambda d,c:c.update(kind="instance")),
        ("Tree-1",lambda d,c:c.update(witnesses=[])),
        ("Tree-0",lambda d,c:c.update(witnesses=[])),
        ("Tree-0",lambda d,c:d.update(cases=[])),
        ("Mixed-1",lambda d,c:c.update(witnesses=[dict(name="$fv",atoms=[c["atoms"][0]["id"]])])),
        ("Graph-0",lambda d,c:c["relations"][1]["tuples"][0].__setitem__(1,"ghost")),
        ("Graph-0",lambda d,c:c["relations"][2]["tuples"][0].pop()),
        ("Graph-0",lambda d,c:c["relations"].pop(0)),
        ("Multi-0",lambda d,c:c["witnesses"].pop()),
        ("Isolated-0",lambda d,c:d["model"].update(command="run { #P = 2 } for 3 but 5 Int")),
        ("Tree-1",lambda d,c:d["model"].update(scope={"Node":0})),
        ("Numbers-0",lambda d,c:d["model"].update(intBitwidth=5)),
        ("WitnessInt-0",lambda d,c:c["atoms"][0].update(value="-1")),
    ]
    for k,change in mutations:
        d = deepcopy(docs[k])
        change(d,d["cases"][0])
        SCHEMA.validate(d)
        reject(compare,k,d)
    print(f"PASS semantic checks {len(docs)} live + 3 historical, orientation, 3 semantic + {len(mutations)} XML mutations")


if __name__ == "__main__":
    main()
