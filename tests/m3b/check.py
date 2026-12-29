"""Parent-side test: all success evidence comes from the fixed M3a test, never a live solver."""
import json
import os
import shutil
import tempfile
from pathlib import Path
import sys
from unittest.mock import patch
import supervisor as s

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import m2_xml
from m2_semantics import meaning

if not __debug__ or sys.platform != "darwin" or len(sys.argv) != 1:
    raise SystemExit("macOS test only")
with patch.object(s.sp,"Popen",side_effect=AssertionError("unexpected analysis launch")):
    assert s.analyze() == s.Result()
with patch.object(s,"APP",Path("work/m3b/not-present.app")):
    assert s.supervise_fault("ok",1,1) == s.Result()
# Mutate an isolated copy only. The actual launch executable is sealed too.
with tempfile.TemporaryDirectory(dir="work/m3b") as tmp:
    copy = Path(tmp)/"Probe.app"
    shutil.copytree(s.APP,copy)
    with patch.object(s,"APP",copy):
        assert s.verified_probe() is not None
        shutil.copyfile("work/m3b/control",copy/"Contents/Resources/launch")
        assert s.verified_probe() is None
        assert s.supervise_fault("ok",420,1) == s.Result()
print("PASS modified launcher refused")
# The "child" branch has no self-limit. The trusted launcher must impose it.
rc = s.sp.run([s.verified_probe(),"child"],env={},stdin=s.sp.DEVNULL,stdout=s.sp.PIPE,
              stderr=s.sp.DEVNULL,timeout=3,check=True)
assert rc.stdout == b"fork=35\n"
print("PASS pre-exec NPROC / sandbox probe fork refused")
base = Path("target/m3a/first")
data = (base/"partialData.json").read_bytes()
document = json.loads(data,object_pairs_hook=m2_xml.unique)
with patch.object(m2_xml,"OUT",base/"1"):
    m2_xml.compare("Tree-1",document)
case, = document["cases"]
meaning("Tree-1",case)
assert case["id"] == "case-001"
size = len(data)+34+len(b"case_limit\n")
print("reference bytes",len(data),"IPC bytes",size)
os.environ["EIDOS_SECRET"]="secret-placeholder"
# Intentionally inheritable descriptor with no private contents.
with open(os.devnull) as f:
    os.dup2(f.fileno(),42,inheritable=True)
checks = [
    ("ok",size,None,True),("ok",size+1,None,True),
    ("ok",size-1,"OUTPUT_LIMIT",True),("ok",len(data),"WORKER_FAILED",False),
    ("limit",size+1,"OUTPUT_LIMIT",True),
    ("empty",size,"IPC_CLOSED",False),("closed",size,"IPC_CLOSED",False),
    ("hang",size,"TIMEOUT",False),("late",size,"TIMEOUT",True),
    ("killed",size,"WORKER_SIGNALED",True),("post",size,"WORKER_FAILED",True),
    ("crash",size,"WORKER_FAILED",True),("truncated",size,"TRUNCATED",False),
    ("forged",size,"INVALID_RESPONSE",False),("malformed",size,"INVALID_RESPONSE",False),
    ("garbage",8192,"INVALID_RESPONSE",False),("duplicate",8192,"INVALID_RESPONSE",False),
    ("oom",size,"MEMORY_FAILURE",False),("stderr",size,None,True)]
for mode,cap,error,keep in checks:
    workers = []
    launch = s.sp.Popen
    def track(*args,**kwargs):
        proc = launch(*args,**kwargs)
        if "cwd" in kwargs:
            workers.append((proc,Path(kwargs["cwd"])))
        return proc
    with patch.object(s.sp,"Popen",track):
        result = s.supervise_fault(mode,cap,1)
    (worker,tmp), = workers
    assert worker.returncode is not None and not tmp.exists()
    if mode in ("hang","late","closed"):
        assert worker.returncode == -9
    print(mode,cap,result.search,result.completion,result.error,bool(result.partialData))
    assert (result.error,result.partialData) == (error,data if keep else None)
    assert result.search == ("sat" if keep or mode in ("duplicate","garbage") else "unknown")
    assert result.completion == {None:"case_limit","TIMEOUT":"timeout","OUTPUT_LIMIT":"output_limit"}.get(error,"error")
    assert "secret-placeholder" not in repr(result)
os.close(42)
with patch.object(s,"_reference",side_effect=ValueError("secret-placeholder")):
    assert s.supervise_fault("ok",size,1) == s.Result(error="INVALID_FIXTURE")
print("PASS",len(checks),"fault/replay scenarios and isolation refusal")
