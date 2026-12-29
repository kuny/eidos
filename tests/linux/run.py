"""macOS parent for the fixed M3b Linux trial, not an external interface."""
import base64
import io
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess as sp
import sys
import tempfile
from dataclasses import dataclass
from unittest.mock import patch

import boundary as b
from boundary import need

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import m2_xml as xml
from m2_semantics import meaning

MAIN="eidos.LinuxWorker"
TREE=(xml.OLD/"binary-tree.als").read_bytes()
ITEMS=(xml.OLD/"int-model.als").read_bytes()
# Fixed model identities, independently selected commands and bounded trial sizes.
MODES={"run":64,"check":64,"limited":2,"reject":4,"afterUnsat":1,"unsat":1,"valid":1,"busy":10000,
       "halt":4,"stall":4,"broken":4,"invalid":4,"oom":4,"over":4,"secret":4}


def regression(image):
    r=b._trial(image,MAIN,"regression",24,4*1024*1024,384,96,160)
    need(r.reason=="ok" and r.output.endswith(b"REGRESSION-END\n"))
    # Fresh local test tree. No worker-supplied paths outside these two directories.
    with tempfile.TemporaryDirectory(dir=b.ROOT) as tmp:
        root=Path(tmp)
        for line in r.output.splitlines():
            if not line.startswith(b"FILE\t"):
                continue
            _,name,encoded=line.split(b"\t")
            need(re.fullmatch(rb"target/(m2cases|m3a)(/[A-Za-z0-9_-]+){1,3}\.(xml|tsv|json|control)",name))
            dest=root/name.decode("ascii")
            dest.parent.mkdir(parents=True,exist_ok=True)
            raw=base64.b64decode(encoded,validate=True)
            need(b"<!" not in raw)
            with dest.open("xb") as f:
                f.write(raw)
        for link in ("spec","eidos_note","tests"):
            (root/link).symlink_to(Path(link).resolve())
        for test in ("m2_xml","m2_semantics","m3a"):
            q=sp.run([sys.executable,"-B",f"tests/{test}.py"],cwd=root,timeout=30,
                     stdout=sp.PIPE,stderr=sp.DEVNULL)
            need(q.returncode==0)
            print(test,"PASS")


@dataclass(frozen=True)
class Result:
    search: str="unknown"
    completion: str="error"
    error: str|None="ISOLATION_UNAVAILABLE"
    data: dict|None=None
    partialData: dict|None=None


def subject(mode):
    if mode=="valid":
        return b"sig A {} assert Id { A = A } check Id for 2",0,"Check Id for 2"
    if mode in {"unsat","afterUnsat"}:
        return b"sig A {} fact { no A } run { some A } for 2",0,"Run run$1 for 2"
    if mode=="busy":
        return ITEMS,0,"Run Show for 3 Item"
    if mode=="check":
        return TREE,1,"Check EveryNodeHasLeft for 3 Node"
    return TREE,0,"Run Show for 3 Node"


def verify_case(mode,digest,index,command,ordinal,xml64,data64):
    raw=base64.b64decode(xml64,validate=True)
    need(len(raw)<32768 and b"<!" not in raw)
    data=json.loads(base64.b64decode(data64,validate=True),object_pairs_hook=xml.unique)
    key="Items-0" if mode=="busy" else f"Tree-{index}"
    # Use only memory for per-solve validation, including during abrupt termination.
    class Evidence:
        def __truediv__(self,name):
            if name==key+".xml":
                return io.BytesIO(raw)
            need(name==key+".tsv")
            return self

        def read_text(self):
            return f"{digest}\t{index}\t{str(index==1).lower()}\t{command}\t1\t4\t-\t\ttrue\t-"

    with patch.object(xml,"OUT",Evidence()):
        xml.compare(key,data)
    case,=data["cases"]
    need(case["id"]=="case-001" and "stats" not in case)
    meaning(key,case)
    case["id"]=f"case-{ordinal:03}"
    return data["model"],case


# Fixed-fixture replay check only. Preserve atom labels, witness and tuple positions.
TOTAL={"run":15,"check":22,"unsat":0,"valid":0}


def identity(case):
    return (tuple(sorted((a["id"],tuple(a["sigs"]),a.get("value")) for a in case["atoms"])),
            tuple(sorted((r["field"],tuple(sorted(map(tuple,r["tuples"])))) for r in case["relations"])),
            tuple(sorted((w["name"],tuple(w["atoms"])) for w in case.get("witnesses",[]))))


def receive(mode,token,r):
    source,index,command=subject(mode)
    digest=hashlib.sha256(source).hexdigest()
    search="unknown"
    end=None
    cases=[]
    seen=set()
    model={"command":command,"intBitwidth":4}
    try:
        # A torn final frame cannot establish a fact. No success without a
        # complete end record AND a normal, independently inspected exit.
        frames=r.output.split(b"\n")
        tail=frames.pop()
        for frame in frames:
            need(end is None and len(frame)<65536)
            fields=frame.decode("ascii").split("\t")
            need(fields[:4]==[token,mode,digest,str(index)])
            op,*args=fields[4:]
            if search=="unknown":
                need(op==("unsat" if mode in {"valid","unsat","afterUnsat"} else "sat"))
                need(args==[base64.b64encode(command.encode()).decode(),"1","4"])
                search=op
            elif op=="discard":
                return Result(search,error="CONTRACT_VIOLATION")
            elif op=="case":
                need(search=="sat" and len(cases)<MODES[mode])
                ordinal,raw,doc=args
                need(ordinal==str(len(cases)+1))
                meta,case=verify_case(mode,digest,index,command,len(cases)+1,raw,doc)
                need(not cases or model==meta)
                model=meta
                key=identity(case)
                need(key not in seen and len(cases)<TOTAL.get(mode,MODES[mode]))
                seen.add(key)
                cases.append(case)
            else:
                need(op=="end" and (search=="unsat" or cases))
                end="case_limit" if len(cases)==MODES[mode] else "exhausted"
                need(args==[search,end,str(len(cases))])
                if end=="exhausted":
                    need(TOTAL.get(mode)==len(cases))
        doc={"format":"testera-output","version":"0.2","model":model,"cases":cases}
        xml.SCHEMA.validate(doc)
        if r.reason=="ok":
            need(r.status==0)
            need(not tail and end is not None)
            if end=="exhausted":
                return Result(search,end,None,data=doc)
            return Result(search,end,None,partialData=doc)
        if r.reason=="timeout":
            completion,error="timeout","TIMEOUT"
        elif r.reason=="output_limit" and search=="sat":
            completion,error="output_limit","OUTPUT_LIMIT"
        else:
            completion="error"
            # Missing trustworthy completion after confirmed UNSAT violates the
            # response contract. Process cause remains available on Exit.
            error="CONTRACT_VIOLATION" if search=="unsat" else "WORKER_FAILED"
        # A lost final acknowledgment cannot commit the Nth case.
        if len(cases)==MODES[mode]:
            cases.pop()
        return Result(search,completion,error,partialData=doc if cases else None)
    except Exception:
        return Result(search,error="CONTRACT_VIOLATION")


def execute(image,mode):
    need(mode in MODES)
    token=secrets.token_hex(16)
    budget=8192 if mode=="over" else 4*1024*1024
    deadline=10
    memory=128 if mode=="oom" else 384
    r=b._trial(image,MAIN,mode+":"+token,deadline,budget,memory,96,64 if mode=="oom" else 160)
    return receive(mode,token,r),token,r


def run(image,mode):
    result,token,r=execute(image,mode)
    n=len((result.data or result.partialData or {"cases":[]})["cases"])
    print(mode,r.reason,r.status,round(r.elapsed,3),len(r.output),result.search,
          result.completion,result.error,n,flush=True)
    need("PRIVATE_DIAGNOSTIC_SENTINEL" not in repr(result))
    if mode in {"run","check"}:
        need(result.search=="sat" and n==TOTAL[mode] and result.data and result.completion=="exhausted")
        need(receive(mode,"wrong",r).error=="CONTRACT_VIOLATION")
        # The final worker record alone does not certify normal completion.
        failed=receive(mode,token,b.Exit("failed",73,r.output,0,0))
        need(not failed.data and failed.partialData and failed.error=="WORKER_FAILED")
        bad=r.output.replace(b"\tcase\t2\t",b"\tcase\t1\t",1)
        need(receive(mode,token,b.Exit("ok",0,bad,0,0)).error=="CONTRACT_VIOLATION")
        lines=r.output.splitlines(keepends=True)
        replay=lines[1].replace(b"\tcase\t1\t",b"\tcase\t2\t",1)
        early=lines[-1].rsplit(b"\t",1)[0]+b"\t2\n"
        for altered in (lines[:2]+[replay]+lines[3:],lines[:3]+[early]):
            rejected=receive(mode,token,b.Exit("ok",0,b"".join(altered),0,0))
            need(rejected.error=="CONTRACT_VIOLATION" and not rejected.data and not rejected.partialData)
    elif mode in {"valid","unsat"}:
        need(result.search=="unsat" and result.completion=="exhausted" and result.data and n==0)
    elif mode=="limited":
        need(n==2 and result.completion=="case_limit" and result.partialData and not result.error)
        lost=receive(mode,token,b.Exit("failed",137,r.output,0,0))
        need(lost.error=="WORKER_FAILED" and not lost.data and len(lost.partialData["cases"])==1)
    elif mode=="afterUnsat":
        need(result.search=="unsat" and result.error=="CONTRACT_VIOLATION" and n==0)
    elif mode in {"broken","invalid","reject"}:
        need(result.error=="CONTRACT_VIOLATION" and n==0)
    else:
        expected={"busy":"TIMEOUT","stall":"TIMEOUT","oom":"WORKER_FAILED","over":"OUTPUT_LIMIT"}
        if mode=="oom":
            need(r.reason=="memory" and r.status==137)
        need(result.error==expected.get(mode,"WORKER_FAILED"))
        need(result.search=="sat" and n>=1 and result.partialData)
    need((result.data is not None)==(result.completion=="exhausted"))


def main():
    need(len(sys.argv)==1)
    os.environ["EIDOS_CANARY"]="PRIVATE_DIAGNOSTIC_SENTINEL"
    image=b.build_image(worker=True)
    try:
        b._trial(image,MAIN,"regression",1,1,384,96,160)
    except b.Refused:
        print("PASS unqualified image refused")
    else:
        raise b.Refused("qualification bypass")
    b.qualify(image)
    # Mutate only the readback in the parent; never start an unsafe container.
    real=b.inspect
    def mismatch(kind,obj):
        meta=real(kind,obj)
        if kind=="container":
            meta["HostConfig"][field]=value
        return meta
    for field,value in (("NetworkMode","bridge"),("Ulimits",[])):
        with patch.object(b,"inspect",mismatch):
            try:
                b._trial(image,MAIN,"regression",1,1,384,96,160)
            except b.Refused:
                print("PASS changed isolation readback refused")
            else:
                raise b.Refused("changed isolation readback accepted")
    import recovery
    recovery.test(image)
    regression(image)
    for mode in MODES:
        run(image,mode)
    print("PASS M3b fixed worker trials")
    import contract_test
    contract_test.test(image)


if __name__=="__main__":
    try:
        main()
    except Exception:
        sys.exit("Trial failed or isolation refused; no fallback")
