"""M3c candidate tests. Only the test suite supplies a qualified image."""
import io
import json
import subprocess as sp
import sys
from unittest.mock import patch
import candidate as c
from boundary import need

def wire(q):
    return json.dumps(q).encode()


def roundtrip(q,image=None,expected=0):
    out,err=io.BytesIO(),io.BytesIO()
    code=c.serve(image,io.BytesIO(wire(q)),out,err)
    need(code==expected and bool(err.getvalue())==(expected==2))
    r=json.loads(out.getvalue())
    c.check(q,r,code)
    return r


def request(op,**kw):
    return dict(apiVersion="1",op=op,**kw)


def reject(q,r,code):
    try:
        c.check(q,r,code)
    except Exception:
        return
    raise AssertionError("invalid response")


def test(image):
    for s in c.SCHEMAS.values():
        c.Validator.check_schema(s)
    for target in c.TARGETS:
        q=request("schema",target=target)
        r=roundtrip(q)
        need(r["schema"]==c.SCHEMAS[target])
        reject(q,r|dict(schema={}),0)
    caps=roundtrip(request("capabilities"))["capabilities"]
    need(caps["operations"]==c.OPS and caps["lookahead"] is False)
    for path in (c.PATH,"unsat.als"):
        listing=roundtrip(request("commands",path=path))
        need(listing["commands"][0]["kind"]=="run")
    q=request("solve",path=c.PATH,snapshotId=c.catalog(c.PATH)["snapshotId"],
              commandIndex=0,maxCases=2,**c.LIMITS)
    for change,code in [
        (dict(path="../private"),"ACCESS_DENIED"),(dict(snapshotId="0"*64),"STALE_MODEL"),
        (dict(commandIndex=3),"COMMAND_NOT_FOUND"),(dict(commandIndex=False),"INVALID_INPUT"),
        (dict(maxCases=0),"INVALID_INPUT"),(dict(timeoutMs=10001),"INVALID_INPUT"),
        (dict(maxOutputBytes=4194305),"INVALID_INPUT"),(dict(commandIndex=1),"INVALID_INPUT"),
        (dict(apiVersion="2"),"INVALID_INPUT"),(dict(extra=1),"INVALID_INPUT")]:
        with patch.object(c.core,"execute") as call:
            need(roundtrip(q|change,image,2)["error"]["code"]==code)
            call.assert_not_called()
    need(roundtrip(q,None,2)["error"]["code"]=="ISOLATION_UNAVAILABLE")
    for raw,expected in [(wire(request("capabilities")),0),(wire(q),2),
                         (b'{"op":"solve","op":"secret"}',2),(b'{}{}',2),
                         (b'\xff',2),(b'x'*4097,2)]:
        p=sp.run([sys.executable,"-B",__file__],input=raw,capture_output=True,timeout=8)
        need(p.returncode==expected and p.stdout.count(b"\n")==1 and
             p.stderr==(b"Eidos trial failed\n" if expected else b""))
        need(b"secret" not in p.stdout)
        c.RESPONSE.validate(json.loads(p.stdout))
    # Real launcher, one missing descriptor at a time. Only literal commands.
    for command in ("exec ./eidos 0<&-", "exec ./eidos 1>&-", "exec ./eidos 2>&-"):
        for payload in (wire(request("capabilities")),b"{",wire(q)):
            proc=sp.run(["/bin/sh","-c",command],input=payload,capture_output=True,timeout=5)
            need(proc.returncode==3 and not proc.stdout and not proc.stderr)
    closed=io.BytesIO()
    closed.close()
    need(c.serve(None,io.BytesIO(wire(q)),closed,io.BytesIO())==3)
    print("PASS AC-10 schema, capabilities, commands, invalid inputs, isolation refusal, delivery",flush=True)
    if image is None:
        return
    for (path,i,n),mode in c.PROFILES.items():
        req=q|dict(path=path,commandIndex=i,maxCases=n,snapshotId=c.catalog(path)["snapshotId"])
        result=roundtrip(req,image)
        need(result["caseCount"]=={"limited":2,"run":15,"check":22,"unsat":0}[mode])
        if mode=="limited":
            replay=json.loads(wire(result))
            cases=replay["partialData"]["cases"]
            cases[1]=dict(cases[0],id=cases[1]["id"])
            reject(req,replay,0)
        reject(req,result,2)
        reject(req,result|dict(caseCount=42),0)
        reject(req,result|dict(partialData=None),0)
        reject(req,result|dict(search="unknown"),0)
        print("PASS AC-10",mode,result["completion"],result["caseCount"],flush=True)
    with patch.object(c.core,"execute",side_effect=RuntimeError("/private/secret")):
        need(roundtrip(q,image,2)["error"]["code"]=="ISOLATION_UNAVAILABLE")
    for result in [c.core.Result("sat","timeout","TIMEOUT"),
                   c.core.Result("sat","output_limit","OUTPUT_LIMIT"),
                   c.core.Result("sat","error","CONTRACT_VIOLATION"),
                   c.core.Result("unknown","error","WORKER_FAILED")]:
        with patch.object(c.core,"execute",return_value=(result,None,None)):
            need(roundtrip(q,image,2)["error"]["code"]==result.error)


if __name__=="__main__":
    # Separate OS descriptors/exit code. This subprocess cannot initiate analysis.
    sys.exit(c.serve(None,sys.stdin.buffer,sys.stdout.buffer,sys.stderr.buffer))
