"""Independent, fixed-corpus XML comparison. No Scala conversion code shared."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from jsonschema import Draft202012Validator

if not __debug__:
    raise RuntimeError("requires assertions")
OUT = Path("target/m2cases")
OLD = Path("eidos_note/java-loop")
SCHEMA = Draft202012Validator(json.loads(Path("spec/testera-output-v02.schema.json").read_text()))
GOOD = "Tree-0 Tree-1 Items-0 Graph-0 Numbers-0 Isolated-0 Mixed-1 Multi-0 Nested-0 WitnessInt-0 Plain-0".split()
BAD = "Empty-0 EmptyMixed-0 Predicate-0 Mixed-0".split()


def rows(node):
    return sorted(tuple(a.attrib["label"] for a in t.findall("atom")) for t in node.findall("tuple"))


def unique(pairs):
    result = {}
    for k, v in pairs:
        assert k not in result, k
        result[k] = v
    return result


def compare(key, data):
    xml = ET.parse(OUT / (key+".xml")).findall("instance")
    assert len(xml) == 1
    x = xml[0]
    digest, index, check, command, depth, width, overall, exact, success, roles = (
        OUT / (key+".tsv")).read_text().split("\t")
    assert roles == ("$N_y:argument=x,value=y" if key == "Nested-0" else "-")
    assert index == key[-1] and depth == "1"
    assert command == x.attrib["command"]
    assert width == x.attrib["bitwidth"] == ("5" if key == "Isolated-0" else "4")
    assert x.attrib["mintrace"] == x.attrib["maxtrace"] == "-1"
    assert (check == "true") == command.startswith("Check ")
    assert overall == {"Numbers-0":"3","Isolated-0":"3","WitnessInt-0":"3","Plain-0":"2"}.get(key,"-")
    scopes = {"Tree-0":{"Node":3},"Tree-1":{"Node":3},"Items-0":{"Item":3},"Graph-0":{"V":4}}
    for k in BAD + ["Mixed-1","Multi-0","Nested-0"]:
        scopes[k] = {"A":2}
    assert exact == ("V" if key == "Graph-0" else "A" if scopes.get(key) == {"A":2} else "")
    if key.startswith(("Tree","Items")):
        tree = key.startswith("Tree")
        model = "binary-tree.als" if tree else "int-model.als"
        assert digest == sha256((OLD/model).read_bytes()).hexdigest()
        folder = OLD/("out" if tree else "out-int")
        old = ET.parse(folder/f"solution-{index}.xml").find("instance")
        assert old.attrib["command"] == command
        assert (folder/"manifest.txt").read_text().splitlines()[int(index)].endswith("cmd="+command)
        if tree:
            legacy = json.loads((OLD/"binary-tree-output-v02.json").read_text())
            assert legacy["cases"][int(index)]["command"] == command
    skolems = unique((s.attrib["label"], rows(s)) for s in x.findall("skolem"))
    if key in BAD:
        assert success == "false" and data is None and skolems
        if key.startswith("Empty"):
            assert skolems["$EmptySet_g"] == []
        if key == "Mixed-0":
            assert set(skolems) == {"$Mixed_av","$Mixed_fv"}
        return
    assert success == "true"
    SCHEMA.validate(data)
    meta = {"command": command, "intBitwidth": int(width)}
    if key in scopes:
        meta["scope"] = scopes[key]
    assert data["model"] == meta
    c, = data["cases"]
    assert c["kind"] == ("counterexample" if check == "true" else "instance")
    assert "scope" not in c and "command" not in c
    names = unique((s.attrib["ID"], s.attrib["label"].removeprefix("this/")) for s in x.findall("sig"))
    atoms = unique((a.attrib["label"], {"id":a.attrib["label"],"sigs":[names[s.attrib["ID"]]]})
                   for s in x.findall("sig") if "builtin" not in s.attrib for a in s.findall("atom"))
    for t in x.findall("field") + (x.findall("skolem") if check == "true" else []):
        pattern, = t.findall("types")
        types = [names[p.attrib["ID"]] for p in pattern]
        for row in rows(t):
            for ref, sig in zip(row,types,strict=True):
                if sig == "Int":
                    n = int(ref)
                    assert str(n) == ref and -(1 << (int(width)-1)) <= n < (1 << (int(width)-1))
                    atoms[ref] = {"id":ref,"sigs":["Int"],"value":n}
                assert atoms[ref]["sigs"] == [sig]
    assert unique((a["id"],a) for a in c["atoms"]) == atoms
    assert all(type(a["value"]) is int for a in c["atoms"] if "value" in a)
    fields = unique((names[f.attrib["parentID"]]+"."+f.attrib["label"],rows(f)) for f in x.findall("field"))
    assert unique((f["field"],sorted(map(tuple,f["tuples"]))) for f in c["relations"]) == fields
    if check == "false":
        assert "witnesses" not in c
    else:
        witnesses = defaultdict(list)
        for w in c.get("witnesses",[]):
            witnesses[w["name"]].append(tuple(w["atoms"]))
        assert {k:sorted(v) for k,v in witnesses.items()} == skolems


if __name__ == "__main__":
    assert {p.stem for p in OUT.glob("*.json")} == set(GOOD)
    assert {p.stem for p in OUT.glob("*.xml")} == set(GOOD + BAD)
    for key in GOOD + BAD:
        data = json.loads((OUT/(key+".json")).read_text(),object_pairs_hook=unique) if key in GOOD else None
        compare(key,data)
    print("PASS XML/Schema 11 documents, 4 unsupported checks")
