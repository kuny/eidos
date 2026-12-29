"""Validate the v0.2 schema and fixtures using a real Draft 2020-12 validator."""
import copy
import sys

from test_evidence import FIXTURES, LOOP, NOTE, SCHEMA, read_json


def main():
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        print("INCONCLUSIVE: jsonschema is not installed.", file=sys.stderr)
        print("Install requirements-dev.txt in a virtual environment.", file=sys.stderr)
        return 2

    schema = read_json(SCHEMA)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    positives = [LOOP / "binary-tree-output-v02.json", *sorted(FIXTURES.glob("*.json"))]
    for file in positives:
        validator.validate(read_json(file))
        print(f"PASS schema: {file.name}")

    negatives = [
        (f"historical {p.name}", read_json(p))
        for p in [
            LOOP / "binary-tree-output.json",
            LOOP / "int-output.json",
            LOOP / "binary-tree-output-v02-experimental.json",
            NOTE / "spec/eidos-example-shared-cyclic.json",
            NOTE / "spec/eidos-example-binary-tree.json",
        ]
    ]
    base = read_json(positives[0])
    extra = copy.deepcopy(base)
    extra["completion"] = "exhausted"
    negatives.append(("extra top-level metadata", extra))
    bad = copy.deepcopy(base)
    bad["cases"][0]["kind"] = "unsat"
    negatives.append(("invalid case kind", bad))
    missing = copy.deepcopy(base)
    del missing["cases"][0]["atoms"]
    negatives.append(("missing atoms", missing))
    bad_tuple = copy.deepcopy(base)
    bad_tuple["cases"][0]["relations"][0]["tuples"] = [["Node$0"]]
    negatives.append(("unary field tuple", bad_tuple))

    for label, doc in negatives:
        if validator.is_valid(doc):
            print(f"FAIL expected schema rejection: {label}", file=sys.stderr)
            return 1
        print(f"PASS schema rejection: {label}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
