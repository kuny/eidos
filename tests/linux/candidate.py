"""M4a provisional single-request codec for fixed models."""
import hashlib
import json
import sys
from jsonschema import Draft202012Validator as Validator
import run as core
from boundary import need

DRAFT="https://json-schema.org/draft/2020-12/schema"
DATA=core.xml.SCHEMA.schema
PATH="binary-tree.als"
OPS=["commands","solve","capabilities","schema"]
TARGETS=["request","response","data"]
STAGES={"INVALID_INPUT":"input","ACCESS_DENIED":"input","STALE_MODEL":"select",
        "COMMAND_NOT_FOUND":"select","ISOLATION_UNAVAILABLE":"isolation",
        "CONTRACT_VIOLATION":"validate","WORKER_FAILED":"solve",
        "TIMEOUT":"solve","OUTPUT_LIMIT":"serialize"}
LIMITS=dict(timeoutMs=10000,maxOutputBytes=4194304)
# No caller-controlled filenames or fault modes.
PROFILES={(PATH,0,64):"run",(PATH,0,2):"limited",(PATH,1,64):"check",
          ("unsat.als",0,1):"unsat"}
CAP=dict(toolVersion="M4a-local",operations=OPS,schemaIds={"data":DATA["$id"],
         "request":"urn:eidos:trial:request","response":"urn:eidos:trial:response"},
         supportedFeatures=["fixed-static","linux-container"],unsupportedFeatures=["external-model","MCP"],
         limits=dict(**LIMITS,maxInputBytes=4096,required=True,timeoutScope="worker",
                     profiles=[dict(path=p,commandIndex=i,maxCases=n) for p,i,n in PROFILES]),
         selection="snapshotId+commandIndex",enumeration="raw",lookahead=False,
         exitCodes={"success":0,"failure":2,"delivery":3})


def const(x):
    return {"const":x}


def obj(**props):
    return dict(type="object",properties=props,required=list(props),additionalProperties=False)


def envelope(op,**fields):
    return obj(apiVersion=const("1"),op=const(op),**fields)


def schema(key,branches):
    return {"$schema":DRAFT,"$id":CAP["schemaIds"][key],"oneOf":branches}


def catalog(path):
    need(path in (PATH,"unsat.als"))
    modes=["run","check"] if path==PATH else ["unsat"]
    raw=core.subject(modes[0])[0]
    digest=hashlib.sha256(raw).hexdigest()
    if path==PATH:
        need(digest=="3816274f3c9956cf5e107f6fbd22021de0e6ac9dba9fdfe5200543809d85db62")
        texts=raw.decode().splitlines()[-2:]
    else:
        texts=[raw.decode()[raw.index(b"run {"):]]
    return dict(snapshotId=digest,commands=[dict(index=i,kind=t.split()[0],text=t)
                                           for i,t in enumerate(texts)])


def audit(q,mode):
    _,index,command=core.subject(mode)
    entry=catalog(q["path"])["commands"][index]
    return dict(snapshotId=q["snapshotId"],index=index,kind=entry["kind"],apiCommand=command,
                sourceText=entry["text"],skolemDepth=1,intBitwidth=4,alloy="6.2.0",
                solver="SAT4J",maxCases=q["maxCases"],**LIMITS)


def problem(code,search="unknown"):
    stage="validate" if code=="TIMEOUT" and search=="unsat" else STAGES[code]
    return dict(code=code,stage=stage,message="Request failed",hint="Check capabilities and request")


def contracts():
    paths={"enum":[PATH,"unsat.als"]}
    request=schema("request",[envelope("capabilities"),envelope("schema",target={"enum":TARGETS}),
        envelope("commands",path=paths),envelope("solve",path=paths,
        snapshotId={"type":"string","pattern":"^[a-f0-9]{64}$","maxLength":64},
        commandIndex={"type":"integer","minimum":0},maxCases={"enum":[1,2,64]},
        timeoutMs=const(10000),maxOutputBytes=const(4194304))])
    branches=[envelope("capabilities",capabilities=const(CAP)),
              envelope("schema",target={"enum":TARGETS},schema={"type":"object"})]
    for path in paths["enum"]:
        branches.append(envelope("commands",**{k:const(v) for k,v in catalog(path).items()}))
    for op in (None,"commands","schema","capabilities"):
        codes=["INVALID_INPUT"]+(["ACCESS_DENIED"] if op=="commands" else [])
        branches.append(envelope(op,error={"enum":[problem(c) for c in codes]}))
    audits=[]
    for (path,i,n),mode in PROFILES.items():
        audits.append(audit(dict(path=path,snapshotId=catalog(path)["snapshotId"],maxCases=n),mode))

    def state(search,completion,error=None,positive=False,selected=True):
        fields=dict(search=const(search),completion=const(completion),
                    caseCount={"type":"integer","minimum":1,"maximum":63} if positive else const(0))
        if error:
            fields["error"]=const(problem(error,search))
        if selected:
            fields["audit"]={"enum":audits}
        if positive or completion=="exhausted":
            fields["data" if completion=="exhausted" else "partialData"]={
                "allOf":[{"$ref":"#/$defs/data"},{"properties":{"cases":
                    {"minItems":1} if positive else {"maxItems":0}}}]}
        branches.append(envelope("solve",**fields))

    for code in ("INVALID_INPUT","ACCESS_DENIED","STALE_MODEL","COMMAND_NOT_FOUND"):
        state("unknown","error",code,selected=False)
    state("unknown","error","ISOLATION_UNAVAILABLE")
    state("unknown","error","WORKER_FAILED")
    state("unsat","exhausted")
    state("sat","exhausted",positive=True)
    state("sat","case_limit",positive=True)
    for search in ("sat","unsat"):
        state(search,"error","CONTRACT_VIOLATION")
    for positive in (False,True):
        state("sat","error","WORKER_FAILED",positive)
        state("sat","output_limit","OUTPUT_LIMIT",positive)
        state("sat","timeout","TIMEOUT",positive)
    for search in ("unknown","unsat"):
        state(search,"timeout","TIMEOUT")
    response=schema("response",branches)
    response["$defs"]={"data":DATA}
    return dict(request=request,response=response,data=DATA)


SCHEMAS=contracts()
REQUEST=Validator(SCHEMAS["request"])
RESPONSE=Validator(SCHEMAS["response"])


def solve_body(result,selected=None):
    doc=result.data or result.partialData
    out=dict(search=result.search,completion=result.completion,caseCount=len(doc["cases"]) if doc else 0)
    if selected:
        out["audit"]=selected
    if result.error:
        out["error"]=problem(result.error,result.search)
    if result.data is not None:
        out["data"]=result.data
    if result.partialData is not None:
        out["partialData"]=result.partialData
    return out


def check(q,r,status):
    RESPONSE.validate(r)
    need(status==(2 if "error" in r else 0))
    op=r["op"]
    need(op==(q.get("op") if q.get("op") in OPS else None))
    if op=="schema" and not status:
        need(r["target"]==q["target"] and r["schema"]==SCHEMAS[q["target"]])
    if op=="commands" and not status:
        need(all(r[k]==v for k,v in catalog(q["path"]).items()))
    if op=="solve" and "audit" in r:
        mode=PROFILES[q["path"],q["commandIndex"],q["maxCases"]]
        need(q["snapshotId"]==catalog(q["path"])["snapshotId"] and r["audit"]==audit(q,mode))
        n=r["caseCount"]
        doc=r.get("data",r.get("partialData",{}))
        need(type(n) is int and n==len(doc.get("cases",[])))
        need(n==q["maxCases"] if r["completion"]=="case_limit" else n<q["maxCases"])
        if r["completion"]=="exhausted":
            need(core.TOTAL.get(mode)==n)
        if r["search"]!="unknown":
            need((r["search"]=="unsat")==(mode=="unsat"))
        if doc:
            need(doc["model"]["command"]==r["audit"]["apiCommand"])
            need(len({core.identity(c) for c in doc["cases"]})==n)
            need([c["id"] for c in doc["cases"]]==[f"case-{i+1:03}" for i in range(n)])


def dispatch(q,image):
    op=q.get("op") if q.get("op") in OPS else None
    base=dict(apiVersion="1",op=op)
    def fail(code):
        body=solve_body(core.Result(error=code)) if op=="solve" else dict(error=problem(code))
        return base|body
    if op in ("commands","solve") and isinstance(q.get("path"),str) and q["path"] not in (PATH,"unsat.als"):
        return fail("ACCESS_DENIED")
    if not REQUEST.is_valid(q):
        return fail("INVALID_INPUT")
    if op=="schema":
        return base|dict(target=q["target"],schema=SCHEMAS[q["target"]])
    if op=="capabilities":
        return base|dict(capabilities=CAP)
    listing=catalog(q["path"])
    if op=="commands":
        return base|listing
    if any(type(q[k]) is not int for k in ("commandIndex","maxCases",*LIMITS)):
        return fail("INVALID_INPUT")
    if q["snapshotId"]!=listing["snapshotId"]:
        return fail("STALE_MODEL")
    if q["commandIndex"]>=len(listing["commands"]):
        return fail("COMMAND_NOT_FOUND")
    mode=PROFILES.get((q["path"],q["commandIndex"],q["maxCases"]))
    if not mode:
        return fail("INVALID_INPUT")
    selected=audit(q,mode)
    try:
        # Prepare Linux only after validating the entire request.
        result,_,_=core.execute(image() if callable(image) else image,mode)
    except Exception:
        result=core.Result()
    return base|solve_body(result,selected)


def serve(image,source,out,err):
    try:
        try:
            raw=source.read(4097)
            need(len(raw)<=4096)
            q=json.loads(raw.decode("utf8"),object_pairs_hook=core.xml.unique,
                         parse_constant=lambda _:need(False))
            need(isinstance(q,dict))
        except Exception:
            q={}
        r=dispatch(q,image)
        status=2 if "error" in r else 0
        check(q,r,status)
        payload=json.dumps(r,allow_nan=False,separators=(",",":")).encode()+b"\n"
        need(len(payload)<=LIMITS["maxOutputBytes"])
        if status:
            err.write(b"Eidos trial failed\n")
            err.flush()
        need(out.write(payload)==len(payload))
        out.flush()
        return status
    except Exception:
        return 3
