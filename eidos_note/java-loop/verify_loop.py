#!/usr/bin/env python3
"""Eidos loop, consumer side: read binary-tree-output.json (real solver
output, converted by convert.py) and verify, in plain Python and from
the JSON alone:

  0. the document validates against testera-output-v01.schema.json;
  1. no information was lost or invented in XML -> JSON conversion
     (atoms and per-field tuple sets match the solver's XML exactly);
  2. case-001 (kind=instance) rebuilds into a structure that
     independently satisfies the model's tree facts: exactly one root,
     all nodes reachable from it, acyclic, at most one parent per node,
     left/right are lone (at most one child per side);
  3. case-002 (kind=counterexample) rebuilds into a structure that
     still satisfies the tree facts but violates the checked assertion
     EveryNodeHasLeft (some node has no left child) — i.e. it really is
     a counterexample, not just a label.

Exit 0 = all checks pass.
"""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Node:
    def __init__(self, atom_id):
        self.id = atom_id
        self.left = None
        self.right = None

    def __repr__(self):
        return f"Node({self.id})"


def rebuild(case):
    nodes = {a["id"]: Node(a["id"]) for a in case["atoms"]}
    for rel in case["relations"]:
        field = rel["field"].split(".")[-1]
        for src, dst in rel["tuples"]:
            assert getattr(nodes[src], field) is None, f"{field} of {src} set twice (not lone)"
            setattr(nodes[src], field, nodes[dst])
    return nodes


def children(n):
    return [c for c in (n.left, n.right) if c is not None]


def check_tree_facts(nodes):
    """The IsTree fact from binary-tree.als, re-stated in Python."""
    # at most one parent
    parent_count = {i: 0 for i in nodes}
    for n in nodes.values():
        for c in children(n):
            parent_count[c.id] += 1
    assert all(v <= 1 for v in parent_count.values()), parent_count
    # exactly one root
    roots = [n for n in nodes.values() if parent_count[n.id] == 0]
    assert len(roots) == 1, roots
    root = roots[0]
    # all reachable from root, and acyclic (DFS with a visited set;
    # reaching a node twice would already break the parent count,
    # reaching the start again would be a cycle)
    seen, stack = set(), [root]
    while stack:
        n = stack.pop()
        assert n.id not in seen, f"cycle or re-visit at {n.id}"
        seen.add(n.id)
        stack.extend(children(n))
    assert seen == set(nodes), (seen, set(nodes))
    return root


def show_tree(n, indent=0):
    line = "  " * indent + n.id
    print(line)
    if n.left is not None:
        print("  " * indent + " L:")
        show_tree(n.left, indent + 2)
    if n.right is not None:
        print("  " * indent + " R:")
        show_tree(n.right, indent + 2)


def xml_ground_truth(xml_path):
    inst = ET.parse(xml_path).getroot().find("instance")
    sig_label = {}
    for sig in inst.findall("sig"):
        lab = sig.get("label")
        sig_label[sig.get("ID")] = lab[len("this/"):] if lab.startswith("this/") else lab
    atoms = set()
    for sig in inst.findall("sig"):
        if sig_label[sig.get("ID")] == "univ":
            continue
        atoms |= {a.get("label") for a in sig.findall("atom")}
    fields = {}
    for f in inst.findall("field"):
        name = f"{sig_label[f.get('parentID')]}.{f.get('label')}"
        fields[name] = {tuple(a.get("label") for a in t.findall("atom"))
                        for t in f.findall("tuple")}
    return atoms, fields


def main():
    doc = json.loads((HERE / "binary-tree-output.json").read_text(encoding="utf-8"))
    schema = json.loads((HERE.parent / "testera-output-v01.schema.json").read_text(encoding="utf-8"))
    import jsonschema
    jsonschema.validate(doc, schema)
    print("PASS 0: JSON Schema validation")

    for idx, case in enumerate(doc["cases"]):
        atoms_x, fields_x = xml_ground_truth(HERE / "out" / f"solution-{idx}.xml")
        atoms_j = {a["id"] for a in case["atoms"]}
        fields_j = {r["field"]: {tuple(t) for t in r["tuples"]} for r in case["relations"]}
        assert atoms_j == atoms_x, (atoms_j, atoms_x)
        assert fields_j == fields_x, (fields_j, fields_x)
        print(f"PASS 1: {case['id']} matches solver XML exactly "
              f"({len(atoms_j)} atoms, {sum(len(v) for v in fields_j.values())} tuples)")

    inst_case = next(c for c in doc["cases"] if c["kind"] == "instance")
    nodes = rebuild(inst_case)
    root = check_tree_facts(nodes)
    print(f"PASS 2: {inst_case['id']} rebuilds to a valid tree, root = {root.id}:")
    show_tree(root)

    cx_case = next(c for c in doc["cases"] if c["kind"] == "counterexample")
    nodes = rebuild(cx_case)
    root = check_tree_facts(nodes)
    violators = [n.id for n in nodes.values() if n.left is None]
    assert violators, "counterexample does not violate EveryNodeHasLeft"
    print(f"PASS 3: {cx_case['id']} is a valid tree (root = {root.id}) that violates "
          f"EveryNodeHasLeft; nodes with no left child: {violators}")

    print("All loop checks passed: Alloy -> XML -> v0.1 JSON -> rebuilt values, "
          "with tree facts and the counterexample condition re-verified in Python.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
