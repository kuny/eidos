"""Independent AC-08 assertions over internal trial evidence. No external model input."""
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

import m2_xml
from m2_semantics import meaning

if not __debug__:
    raise RuntimeError("assertions disabled")

root = Path("target/m3a")


def info(name):
    text = (root/name/"trace.tsv").read_text()
    f, i, limit, search, completion, count, reason, attempts, advances = text.split("\t")
    return f+"-"+i, int(limit), search, completion, int(count), reason, int(attempts), int(advances)


def check_cases(name, key, doc, count):
    m2_xml.SCHEMA.validate(doc)
    assert len(doc["cases"]) == count
    assert len({c["id"] for c in doc["cases"]}) == count
    if not count:
        expected = {"noRun":"Run run$1 for 2","noCheck":"Check Id for 2"}
        assert doc["model"] == {"command":expected[name],"intBitwidth":4}
    for ordinal,c in enumerate(doc["cases"],1):
        # A fresh comparison context prevents cross-case reference resolution.
        with patch.object(m2_xml, "OUT", root/name/str(ordinal)):
            m2_xml.compare(key,dict(doc,cases=[c]))
        meaning(key,c)


def verify(name, expected):
    key,limit,search,completion,n,reason,attempts,calls = info(name)
    assert (search,completion,n,reason,attempts,calls) == expected, name
    assert n == 0 or 0 < n <= limit
    files = list((root/name).glob("*.json"))
    if completion != "exhausted" and n == 0:
        assert files == []
        return None
    file, = files
    assert file.name == ("data.json" if completion == "exhausted" else "partialData.json")
    doc = json.loads(file.read_text(),object_pairs_hook=m2_xml.unique)
    check_cases(name,key,doc,n)
    return doc


def mutations(doc):
    def must_reject(change):
        bad = deepcopy(doc)
        change(bad["cases"])
        m2_xml.SCHEMA.validate(bad)
        try:
            check_cases("counter","Tree-1",bad,len(doc["cases"]))
        except (AssertionError,ValueError):
            return
        raise AssertionError("missed a later-case mutation")

    must_reject(lambda cs: cs[-1].update(id=cs[0]["id"]))
    must_reject(lambda cs: cs[-1].update(kind="instance"))
    must_reject(lambda cs: cs[-1].update(witnesses=[]))
    # A case-local ID can be present elsewhere and still be a dangling reference.
    def remove_ref(cs):
        c = cs[-1]
        ref = c["witnesses"][0]["atoms"][0]
        c["atoms"] = [a for a in c["atoms"] if a["id"] != ref]
        if not any(a["id"] == ref for other in cs[:-1] for a in other["atoms"]):
            # Use an ID from a different case if the last witness ID was unique.
            c["witnesses"][0]["atoms"] = [cs[0]["atoms"][0]["id"]]
            c["atoms"] = []
    must_reject(remove_ref)


def main():
    total = info("tree")[4]
    counter = info("counter")[4]
    assert 1 < total < 64 and 1 < counter < 64
    assert [info(k)[1] for k in ("short","equal","above")] == [total-1,total,total+1]
    cases = {
        "tree":("sat","exhausted",total,"-",total,total),
        "counter":("sat","exhausted",counter,"-",counter,counter),
        "above":("sat","exhausted",total,"-",total,total),
        "noRun":("unsat","exhausted",0,"-",0,0),
        "noCheck":("unsat","exhausted",0,"-",0,0),
        "negative":("unknown","error",0,"InvalidLimit",0,0),
        "zero":("unknown","error",0,"InvalidLimit",0,0),
        "parse":("unknown","error",0,"Initial(Parse)",0,0),
        "firstException":("unknown","error",0,"Solver",0,0),
        "unsupported":("sat","error",0,"Unsupported",1,0),
        "noIncrement":("sat","error",1,"NonIncremental",1,0),
        "nextException":("sat","error",2,"Solver",2,2),
        "extract1":("sat","error",0,"Extraction",1,0),
        "extract3":("sat","error",2,"Extraction",3,2),
        "laterUnsupported":("sat","error",1,"Unsupported",2,1),
        "badReference":("sat","error",0,"ContractViolation",2,1),
        "contractTree":("sat","error",0,"ContractViolation",total,total),
        "contractUnsat":("unsat","error",0,"ContractViolation",0,0),
    }
    for name in ("first","short","equal","integers"):
        n = info(name)[1]
        cases[name] = ("sat","case_limit",n,"-",n,n-1)
    for f in ("Graph","Numbers","WitnessInt","Multi","Nested","Plain","Isolated","Mixed"):
        name = "other"+f
        _,limit,_,_,n,*_ = info(name)
        assert 0 < n <= limit
        cases[name] = (("sat","case_limit",n,"-",n,n-1) if n == limit
                       else ("sat","exhausted",n,"-",n,n))
    assert set(cases) == {d.name for d in root.iterdir()}
    docs = {k:verify(k,expected) for k,expected in cases.items()}
    mutations(docs["counter"])
    print("PASS AC-08",len(cases),"scenarios,",sum(x[2] for x in cases.values()),
          "returned cases checked; 4 mutations rejected")


if __name__ == "__main__":
    main()
