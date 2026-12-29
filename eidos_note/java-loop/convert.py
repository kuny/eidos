#!/usr/bin/env python3
"""Eidos loop: Alloy solution XML -> testera-output v0.1 JSON.

This is the extraction layer in miniature — the same job the Scala side
of Eidos will do through the Alloy API (reading the solution object
directly instead of the XML file; the XML is used here because it is a
durable artifact of the solver run).

Policies chosen for this loop (all flagged for the v0.2 discussion):
  - Fields present in the XML are emitted even when they have zero
    tuples, so a consumer can tell "field exists, currently empty"
    apart from "no such field".
  - <skolem> elements (witnesses of a check's negation) are NOT fields;
    they are reported on stdout but not written into the JSON, because
    v0.1 has no place for them. (Strong v0.2 candidate: a check
    counterexample's value is largely *which* atoms break the assert.)
  - Sig labels are de-qualified: "this/Node" -> "Node".
  - case.command keeps Alloy's own rendering ("Run Show for 3 Node"),
    which differs in case from the .als source text ("run Show ...").

Usage: python3 convert.py <outDir> <model.als> <output.json>
Reads outDir/manifest.txt and outDir/solution-<i>.xml.
"""

import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def norm_sig(label: str) -> str:
    # "this/Node" -> "Node"; builtins ("Int", "seq/Int", "univ") unchanged.
    return label[len("this/"):] if label.startswith("this/") else label


def parse_manifest(path: Path):
    cmds = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"CMD (\d+) kind=(\w+) sat=(\w+) solveMs=(\d+) cmd=(.*)", line)
        if m:
            i, kind, sat, ms, cmd = m.groups()
            cmds[int(i)] = {"kind": kind, "sat": sat == "true",
                            "solveMs": int(ms), "cmd": cmd}
    return cmds


def parse_scope(cmd_text: str):
    # "Run Show for 3 Node" / "... for exactly 3 Node, 4 Int" style.
    # Deliberately minimal: this loop's commands use the simple form.
    scope = {}
    m = re.search(r" for (.+)$", cmd_text)
    if m:
        for part in m.group(1).split(","):
            mm = re.match(r"\s*(?:exactly\s+)?(\d+)\s+(\S+)\s*$", part)
            if mm:
                scope[norm_sig(mm.group(2))] = int(mm.group(1))
    return scope


def convert_instance(xml_path: Path):
    root = ET.parse(xml_path).getroot()
    inst = root.find("instance")
    bitwidth = int(inst.get("bitwidth"))
    command_attr = inst.get("command")

    sigs = {}  # ID -> (label, parentID)
    for sig in inst.findall("sig"):
        sigs[sig.get("ID")] = (sig.get("label"), sig.get("parentID"))

    def sig_chain(sig_id):
        chain = []
        cur = sig_id
        while cur is not None:
            label, parent = sigs[cur]
            if norm_sig(label) == "univ":
                break
            chain.append(norm_sig(label))
            cur = parent
        return chain

    atoms = []
    for sig in inst.findall("sig"):
        label = norm_sig(sig.get("label"))
        if label == "univ":
            continue
        for atom in sig.findall("atom"):
            entry = {"id": atom.get("label"), "sigs": sig_chain(sig.get("ID"))}
            if label == "Int":
                entry["value"] = int(atom.get("label"))
            atoms.append(entry)

    relations = []
    for field in inst.findall("field"):
        parent_label = norm_sig(sigs[field.get("parentID")][0])
        tuples = [[a.get("label") for a in tup.findall("atom")]
                  for tup in field.findall("tuple")]
        relations.append({"field": f"{parent_label}.{field.get('label')}",
                          "tuples": tuples})

    # Alloy's XML does NOT enumerate Int atoms under the Int sig; they
    # appear only as bare numeric labels inside tuples ("7", "-2").
    # Synthesize their atom entries so no tuple reference dangles.
    # The id stays the numeric label itself — that is the identity the
    # solver emitted; renaming to the doc's assumed "Int$7" form would
    # mean rewriting every tuple (v0.2 decision point).
    known = {a["id"] for a in atoms}
    for rel in relations:
        for tup in rel["tuples"]:
            for label in tup:
                if label not in known and re.fullmatch(r"-?\d+", label):
                    value = int(label)
                    if -(2 ** (bitwidth - 1)) <= value <= 2 ** (bitwidth - 1) - 1:
                        atoms.append({"id": label, "sigs": ["Int"], "value": value})
                        known.add(label)

    skolems = [sk.get("label") for sk in inst.findall("skolem")]
    return bitwidth, command_attr, atoms, relations, skolems


def main():
    out_dir, model_path, out_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    manifest = parse_manifest(out_dir / "manifest.txt")

    cases = []
    model_command = None
    model_scope = {}
    bitwidth = None
    for i in sorted(manifest):
        info = manifest[i]
        if not info["sat"]:
            print(f"note: CMD {i} ({info['kind']}) was UNSAT, no case emitted")
            continue
        bw, cmd_attr, atoms, relations, skolems = convert_instance(out_dir / f"solution-{i}.xml")
        bitwidth = bw
        kind = "instance" if info["kind"] == "run" else "counterexample"
        case = {
            "id": f"case-{len(cases) + 1:03d}",
            "kind": kind,
            "command": cmd_attr,
            "scope": parse_scope(cmd_attr),
            "atoms": atoms,
            "relations": relations,
            "stats": {"solveMs": info["solveMs"]},
        }
        cases.append(case)
        if kind == "instance" and model_command is None:
            model_command, model_scope = cmd_attr, case["scope"]
        if skolems:
            print(f"note: CMD {i} skolem witnesses dropped (no place in v0.1): {skolems}")
        print(f"case {case['id']}: kind={kind} atoms={len(atoms)} "
              f"tuples={sum(len(r['tuples']) for r in relations)} cmd={cmd_attr!r}")

    doc = {
        "format": "testera-output",
        "version": "0.1",
        "model": {
            "command": model_command,
            "scope": model_scope,
            "intBitwidth": bitwidth,
            "sourceHash": "sha256:" + hashlib.sha256(model_path.read_bytes()).hexdigest(),
        },
        "cases": cases,
    }
    out_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out_path} ({len(cases)} cases)")


if __name__ == "__main__":
    main()
