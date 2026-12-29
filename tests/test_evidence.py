"""Offline checks of saved evidence; not tests of an Eidos implementation."""
import hashlib
import itertools
import json
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "eidos_note"
LOOP = NOTE / "java-loop"
FIXTURES = ROOT / "tests/fixtures"
SCHEMA = ROOT / "spec/testera-output-v02.schema.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_xml(path):
    instances = ET.parse(path).getroot().findall("instance")
    if len(instances) != 1:
        raise ValueError("reference tests support one static instance")
    elem = instances[0]
    sigs = {s.attrib["ID"]: s for s in elem.findall("sig")}

    def sig_name(label):
        return label.removeprefix("this/")

    atoms = {}
    memberships = {}
    for sig in sigs.values():
        if sig.attrib["label"] == "univ":
            continue
        name = sig_name(sig.attrib["label"])
        for atom in sig.findall("atom"):
            key = atom.attrib["label"]
            memberships.setdefault(key, set()).add(name)
            if name == "Int":
                atoms[key] = int(key)

    def tuples(node):
        return {
            tuple(a.attrib["label"] for a in t.findall("atom"))
            for t in node.findall("tuple")
        }

    relations = {
        f'{sig_name(sigs[f.attrib["parentID"]].attrib["label"])}.{f.attrib["label"]}': tuples(f)
        for f in elem.findall("field")
    }
    witnesses = {
        (s.attrib["label"], t)
        for s in elem.findall("skolem") for t in tuples(s)
    }
    # The recorded static examples have only flat user sigs and Int.
    # This is an independent fixture oracle, not a general Alloy extractor.
    for rel_tuples in relations.values():
        for t in rel_tuples:
            for key in t:
                if key not in memberships:
                    value = int(key)
                    if str(value) != key:
                        raise ValueError("noncanonical Int")
                    atoms[key] = value
                    memberships[key] = {"Int"}
    return {
        "command": elem.attrib["command"],
        "bitwidth": int(elem.attrib["bitwidth"]),
        "sigs": memberships,
        "int_values": atoms,
        "relations": relations,
        "witnesses": witnesses,
    }


def relations_of(case):
    return {r["field"]: {tuple(t) for t in r["tuples"]} for r in case["relations"]}


def witnesses_of(case):
    return {(w["name"], tuple(w["atoms"])) for w in case.get("witnesses", [])}


def shape(nodes, relations):
    # Exact only for these tiny Node-only fixtures. The node count retains
    # isolated nodes; labels left/right and tuple positions are significant.
    return (
        len(nodes),
        min(
            tuple(sorted((field, *(mapping[x] for x in t))
                         for field, tuples in relations.items() for t in tuples))
            for order in itertools.permutations(nodes)
            for mapping in [{node: i for i, node in enumerate(order)}]
        ),
    )


class EvidenceTests(unittest.TestCase):
    def assert_case_integrity(self, case, bitwidth=None):
        atoms = case["atoms"]
        ids = {a["id"] for a in atoms}
        self.assertEqual(len(atoms), len(ids), "duplicate atom ID")
        self.assertEqual(len({r["field"] for r in case["relations"]}), len(case["relations"]))
        for a in atoms:
            self.assertTrue(a["sigs"])
            self.assertEqual(len(set(a["sigs"])), len(a["sigs"]))
            if "Int" in a["sigs"]:
                self.assertIs(type(a["value"]), int)
                self.assertEqual(a["id"], str(a["value"]))
                if bitwidth is not None:
                    self.assertGreaterEqual(a["value"], -(2 ** (bitwidth - 1)))
                    self.assertLess(a["value"], 2 ** (bitwidth - 1))
        for rel in case["relations"]:
            tuples = [tuple(t) for t in rel["tuples"]]
            self.assertEqual(len(set(tuples)), len(tuples))
            self.assertLessEqual(len({len(t) for t in tuples}), 1)
            for t in tuples:
                self.assertGreaterEqual(len(t), 2)
                self.assertTrue(set(t) <= ids, "dangling field reference")
        witnesses = case.get("witnesses", [])
        self.assertEqual(len(witnesses_of(case)), len(witnesses))
        for w in witnesses:
            self.assertTrue(w["name"].startswith("$"))
            self.assertTrue(w["atoms"])
            self.assertTrue(set(w["atoms"]) <= ids, "dangling witness reference")
        if case["kind"] == "instance":
            self.assertNotIn("witnesses", case)

    def assert_doc_integrity(self, doc):
        self.assertEqual(doc["format"], "testera-output")
        self.assertEqual(doc["version"], "0.2")
        self.assertEqual(len({c["id"] for c in doc["cases"]}), len(doc["cases"]))
        for case in doc["cases"]:
            self.assertIn(case["kind"], {"instance", "counterexample"})
            self.assert_case_integrity(case, doc.get("model", {}).get("intBitwidth"))

    def assert_matches_xml(self, case, xml, bitwidth):
        self.assert_case_integrity(case, bitwidth)
        self.assertEqual(
            {a["id"]: set(a["sigs"]) for a in case["atoms"]}, xml["sigs"]
        )
        self.assertEqual(
            {a["id"]: a["value"] for a in case["atoms"] if "Int" in a["sigs"]},
            xml["int_values"],
        )
        self.assertEqual(relations_of(case), xml["relations"])
        self.assertEqual(case["command"], xml["command"])
        self.assertEqual(bitwidth, xml["bitwidth"])
        if case["kind"] == "counterexample":
            self.assertEqual(witnesses_of(case), xml["witnesses"])

    def assert_tree_facts(self, nodes, relations):
        nodes = set(nodes)
        self.assertEqual(set(relations), {"Node.left", "Node.right"})
        parents = {n: set() for n in nodes}
        children = {n: set() for n in nodes}
        for tuples in relations.values():
            self.assertEqual(len({a for a, _ in tuples}), len(tuples), "not lone")
            for a, b in tuples:
                self.assertIn(a, nodes)
                self.assertIn(b, nodes)
                parents[b].add(a)
                children[a].add(b)
        self.assertTrue(all(len(p) <= 1 for p in parents.values()))
        roots = [n for n, p in parents.items() if not p]
        self.assertEqual(len(roots), 1)

        seen, active = set(), set()

        def visit(n):
            self.assertNotIn(n, active, "cycle")
            if n in seen:
                return
            active.add(n)
            for child in children[n]:
                visit(child)
            active.remove(n)
            seen.add(n)

        visit(roots[0])
        self.assertEqual(seen, nodes, "not all nodes are reachable")

    def test_schema_identical_to_approved_original(self):
        self.assertEqual(SCHEMA.read_bytes(),
                         (NOTE / "spec/testera-output-v02.schema.json").read_bytes())
        self.assertEqual(hashlib.sha256(SCHEMA.read_bytes()).hexdigest(),
                         "7c0d32e83626adb48b20d8fd8f02b9980b270e81ac62f0ea8c98986905167052")

    def test_derived_fixtures_provenance(self):
        pairs = [
            (LOOP / "int-output.json", FIXTURES / "int-v02.json"),
            (NOTE / "spec/eidos-example-shared-cyclic.json", FIXTURES / "shared-cyclic-v02.json"),
            (NOTE / "spec/eidos-example-binary-tree.json", FIXTURES / "binary-tree-example-v02.json"),
        ]
        for original, derived in pairs:
            with self.subTest(derived=derived.name):
                source = read_json(original)
                self.assertEqual(source["version"], "0.1")
                source["version"] = "0.2"
                self.assertEqual(source, read_json(derived))
                self.assert_doc_integrity(read_json(derived))

    def test_binary_tree_v02_matches_xml_and_model(self):
        doc = read_json(LOOP / "binary-tree-output-v02.json")
        self.assert_doc_integrity(doc)
        self.assertEqual(doc["model"]["sourceHash"], "sha256:" +
                         hashlib.sha256((LOOP / "binary-tree.als").read_bytes()).hexdigest())
        self.assertEqual(len(doc["cases"]), 2)
        for i, case in enumerate(doc["cases"]):
            with self.subTest(case=case["id"]):
                xml = read_xml(LOOP / f"out/solution-{i}.xml")
                self.assert_matches_xml(case, xml, doc["model"]["intBitwidth"])
                self.assert_tree_facts(xml["sigs"], xml["relations"])
                with_left = {src for src, _ in xml["relations"]["Node.left"]}
                if i == 0:
                    self.assertEqual(case["kind"], "instance")
                    self.assertEqual(len(xml["sigs"]), 3)
                    self.assertTrue(case["command"].startswith("Run "))
                else:
                    self.assertEqual(case["kind"], "counterexample")
                    self.assertTrue(case["command"].startswith("Check "))
                    violations = set(xml["sigs"]) - with_left
                    self.assertTrue(violations)
                    self.assertTrue(witnesses_of(case))
                    self.assertTrue(all(t[0] in violations for _, t in witnesses_of(case)))

    def test_int_v02_matches_xml_and_model(self):
        doc = read_json(FIXTURES / "int-v02.json")
        self.assert_doc_integrity(doc)
        self.assertEqual(doc["model"]["sourceHash"], "sha256:" +
                         hashlib.sha256((LOOP / "int-model.als").read_bytes()).hexdigest())
        case, = doc["cases"]
        xml = read_xml(LOOP / "out-int/solution-0.xml")
        self.assert_matches_xml(case, xml, 4)
        items = {a["id"] for a in case["atoms"] if "Item" in a["sigs"]}
        tuples = relations_of(case)["Item.v"]
        self.assertEqual({item for item, _ in tuples}, items)
        self.assertEqual(len(tuples), len(items))  # v: one Int
        self.assertTrue(any(int(v) > 2 for _, v in tuples))
        self.assertEqual(xml["int_values"], {"7": 7})
        self.assertTrue(xml["witnesses"], "run has a Skolem in this recording")

    def test_shared_and_cyclic_example(self):
        case, = read_json(FIXTURES / "shared-cyclic-v02.json")["cases"]
        self.assert_case_integrity(case)
        rel = relations_of(case)
        self.assertEqual(rel["Node.next"], {("Node$0", "Node$1"), ("Node$1", "Node$0")})
        self.assertEqual(rel["Node.parent"], {("Node$0", "Node$1"), ("Node$1", "Node$1")})

    def test_same_parent_can_use_both_fields(self):
        self.assert_tree_facts({"A", "B"}, {"Node.left": {("A", "B")},
                                            "Node.right": {("A", "B")}})

    def test_tree_validator_rejects_invalid_graph(self):
        with self.assertRaises(AssertionError):
            self.assert_tree_facts({"A", "B", "C"},
                                   {"Node.left": {("A", "C")},
                                    "Node.right": {("B", "C")}})
        with self.assertRaises(AssertionError):
            self.assert_tree_facts({"A", "B"}, {"Node.left": {("A", "B"), ("B", "A")},
                                                "Node.right": set()})

    def test_integrity_rejects_dangling_reference_and_bad_int(self):
        case = {"id": "bad", "kind": "instance",
                "atoms": [{"id": "A", "sigs": ["N"]}],
                "relations": [{"field": "N.next", "tuples": [["A", "B"]]}]}
        with self.assertRaises(AssertionError):
            self.assert_case_integrity(case)
        case["relations"] = []
        case["atoms"].append({"id": "8", "sigs": ["Int"], "value": 8})
        with self.assertRaises(AssertionError):
            self.assert_case_integrity(case, 4)

    def test_saved_enumeration_counts_shapes_and_witnesses(self):
        for cmd_index, count, shapes in [(0, 15, 10), (1, 22, 14)]:
            with self.subTest(command=cmd_index):
                files = sorted((LOOP / "out-enum").glob(f"enum-{cmd_index}-*.xml"))
                self.assertEqual(len(files), count)
                raw = set()
                canonical = set()
                witnesses = Counter()
                for path in files:
                    xml = read_xml(path)
                    nodes, rel = set(xml["sigs"]), xml["relations"]
                    self.assert_tree_facts(nodes, rel)
                    key = (tuple(sorted(nodes)),
                           tuple(sorted((name, tuple(sorted(ts))) for name, ts in rel.items())))
                    self.assertNotIn(key, raw)
                    raw.add(key)
                    canonical.add(shape(nodes, rel))
                    if cmd_index == 0:
                        self.assertEqual(len(nodes), 3)
                        self.assertTrue(xml["command"].startswith("Run "))
                    else:
                        self.assertTrue(xml["command"].startswith("Check "))
                        violations = nodes - {src for src, _ in rel["Node.left"]}
                        self.assertTrue(violations)
                        self.assertEqual(len(xml["witnesses"]), 1)
                        for name, tup in xml["witnesses"]:
                            self.assertEqual(name, "$EveryNodeHasLeft_n")
                            self.assertEqual(len(tup), 1)
                            self.assertIn(tup[0], violations)
                            witnesses[tup[0]] += 1
                self.assertEqual(len(canonical), shapes)
                if cmd_index == 1:
                    self.assertEqual(witnesses, {"Node$0": 1, "Node$1": 4, "Node$2": 17})


if __name__ == "__main__":
    unittest.main()
