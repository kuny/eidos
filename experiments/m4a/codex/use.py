"""Run from repo root with work/m1env/bin/python experiments/m4a/codex/use.py."""
import json
import subprocess
import time
from jsonschema import Draft202012Validator
from tree import Node, summarize, buggy


def require(ok):
    if not ok:
        raise ValueError("inconclusive response or invalid test input")


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def decode(raw, code, q):
    require(code in (0, 2) and raw.endswith(b"\n"))
    r = json.loads(raw.decode(), object_pairs_hook=unique)
    require(r["op"] == q["op"] and r["apiVersion"] == "1")
    require(("error" in r) == (code == 2))
    if code == 2:
        require("data" not in r)
    elif q["op"] == "solve":
        require(r["completion"] in ("case_limit","exhausted"))
        audit = r["audit"]
        for field, key in (("index","commandIndex"),("snapshotId","snapshotId"),
                           ("maxCases","maxCases"),("timeoutMs","timeoutMs"),
                           ("maxOutputBytes","maxOutputBytes")):
            require(audit[field] == q[key])
        full = r["completion"] == "exhausted"
        require(("data" in r) == full and ("partialData" in r) != full)
        cases = r["data" if full else "partialData"]["cases"]
        require(len(cases) == r["caseCount"] and len({c["id"] for c in cases}) == len(cases))
        require(len(cases) < q["maxCases"] if full else len(cases) == q["maxCases"])
        require(r["search"] == ("sat" if cases else "unsat"))
    return r


def invoke(op, *, expected=0, **args):
    q = dict(apiVersion="1", op=op, **args)
    start = time.monotonic()
    p = subprocess.run(["./eidos"],input=json.dumps(q).encode(),capture_output=True,timeout=300)
    print(op,args.get("target",""),p.returncode,round(time.monotonic()-start,3),"s",flush=True)
    r = decode(p.stdout,p.returncode,q)
    if code := r.get("error"):
        print("error",code["code"],code["stage"],flush=True)
    require(p.returncode == expected)
    for raw, code in ((b"",0),(p.stdout[:len(p.stdout)//2],0),(p.stdout,2-expected),(p.stdout,3)):
        try:
            decode(raw,code,q)
        except ValueError:
            continue
        raise AssertionError("accepted a broken delivery")
    return q,r


def make_test(case,kind):
    require(case["kind"] == {"run":"instance","check":"counterexample"}[kind])
    nodes = {a["id"]:Node(a["id"]) for a in case["atoms"]}
    fields = {r["field"]:r["tuples"] for r in case["relations"]}
    require(set(fields) == {"Node.left","Node.right"})
    roots = set(nodes)
    for field, pairs in fields.items():
        for parent,child in pairs:
            setattr(nodes[parent],field.split(".")[1],nodes[child])
            roots.discard(child)
    root, = roots
    # Independent relational oracle, no traversal or dependence on atom order.
    missing = nodes.keys() - {x for x,_ in fields["Node.left"]}
    if kind == "check":
        require(case["witnesses"])
        for witness in case["witnesses"]:
            require(witness["name"] == "$EveryNodeHasLeft_n")
            name, = witness["atoms"]
            require(name in missing)
    else:
        require("witnesses" not in case)
    return nodes[root],(len(nodes),missing)


def main():
    bootstrap = [invoke("capabilities")]
    schemas = {}
    for target in ("request","response","data"):
        q,r = invoke("schema",target=target)
        require(r["target"] == target)
        bootstrap.append((q,r))
        schemas[target] = Draft202012Validator(r["schema"])
    for q,r in bootstrap:
        schemas["request"].validate(q)
        schemas["response"].validate(r)
    limits = bootstrap[0][1]["capabilities"]["limits"]
    path = "binary-tree.als"
    q,listing = invoke("commands",path=path)
    schemas["response"].validate(listing)
    commands = {cmd["index"]:cmd for cmd in listing["commands"]}
    q,error = invoke("commands",expected=2,path="../binary-tree.als")
    schemas["response"].validate(error)
    require(error["error"]["code"] == "ACCESS_DENIED")
    covered = set()
    for profile in limits["profiles"]:
        if profile["path"] != path:
            continue
        cmd = commands[profile["commandIndex"]]
        args = dict(**profile,snapshotId=listing["snapshotId"],timeoutMs=limits["timeoutMs"],
                    maxOutputBytes=limits["maxOutputBytes"])
        schemas["request"].validate(dict(apiVersion="1",op="solve",**args))
        q,r = invoke("solve",**args)
        schemas["response"].validate(r)
        require(r["audit"]["kind"] == cmd["kind"] and r["audit"]["sourceText"] == cmd["text"])
        if r["completion"] == "case_limit":
            schemas["data"].validate(r["partialData"])
            print("partial only",r["caseCount"],flush=True)
            covered.add("partial")
            continue
        schemas["data"].validate(r["data"])
        tests = [make_test(case,cmd["kind"]) for case in r["data"]["cases"]]
        require(tests)
        for target in (summarize,buggy):
            failures = [(root.name,want[0],got[0]) for root,want in tests
                        if (got:=target(root)) != want]
            print(cmd["kind"],target.__name__,len(tests),"failed",len(failures),failures[:1],flush=True)
            require(bool(failures) == (target is buggy))
        covered.add(cmd["kind"])
    require(covered == {"run","check","partial"})


if __name__ == "__main__":
    main()
