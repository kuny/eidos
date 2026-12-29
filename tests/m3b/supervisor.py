"""Internal macOS safety gate and bounded supervision of signed test faults only."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import plistlib
import secrets
import select
import subprocess as sp
import sys
import tempfile
import time


@dataclass(frozen=True)
class Result:
    search: str = "unknown"
    completion: str = "error"
    error: str | None = "ISOLATION_UNAVAILABLE"
    partialData: bytes | None = None


def analyze():
    # No macOS process-wide memory enforcement has been qualified.
    # There is deliberately no way to switch this to an unsandboxed launch.
    return Result()


APP = Path("work/m3b/Probe.app")
MODES = frozenset("ok empty hang closed truncated malformed forged duplicate garbage "
                  "crash killed late post oom stderr limit".split())


def verified_probe():
    if sys.platform != "darwin":
        return None
    try:
        app = APP.resolve(strict=True)
        if app != Path.cwd()/APP:
            return None
        def signed(*args):
            return sp.run(["/usr/bin/codesign",*args,app],check=True,env={},timeout=3,
                          stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.DEVNULL).stdout
        signed("--verify","--strict")
        ent = plistlib.loads(signed("-d","--entitlements",":-"))
        if ent == {"com.apple.security.app-sandbox": True}:
            launcher = app/"Contents/Resources/launch"
            binary = app/"Contents/MacOS/Probe"
            if binary.resolve(strict=True) != binary:
                return None
            if launcher.resolve(strict=True) == launcher:
                return launcher
    except (OSError,sp.SubprocessError,ValueError,plistlib.InvalidFileException):
        pass
    return None


def _reference():
    # Read only the locally generated M3a first-counterexample fixture.
    import m2_xml
    from m2_semantics import meaning
    from unittest.mock import patch
    base = Path("target/m3a/first")
    with (base/"partialData.json").open("rb") as source:
        raw = source.read(4096)
    if len(raw) == 4096 or not __debug__:
        raise ValueError("fixture unavailable")
    document = json.loads(raw,object_pairs_hook=m2_xml.unique)
    with patch.object(m2_xml,"OUT",base/"1"):
        m2_xml.compare("Tree-1",document)
    case, = document["cases"]
    meaning("Tree-1",case)
    if case["id"] != "case-001":
        raise ValueError("wrong ordinal")
    return raw


def supervise_fault(mode, budget, seconds):
    """Replay exactly one independently verified test case. No model or command path."""
    exe = verified_probe()
    if (not exe or mode not in MODES or type(budget) is not int or
            type(seconds) not in (int,float) or not (0 < budget <= 8192 and 0 < seconds <= 4)):
        return Result()
    try:
        verified_fixture = _reference()
    except Exception:
        return Result(error="INVALID_FIXTURE")
    frame = secrets.token_hex(16).encode()+b" "+verified_fixture+b"\n"
    if len(frame) > 4095 or frame.count(b"\n") != 1:
        return Result(error="INVALID_FIXTURE")
    try:
        with tempfile.TemporaryDirectory(dir="/private/tmp",prefix="eidos-test-") as tmp:
            deadline = time.monotonic()+seconds
            p = sp.Popen([exe,"fault-"+mode],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,
                         start_new_session=True,close_fds=True,cwd=tmp,env={},bufsize=0)
            try:
                result = _read(p,frame,verified_fixture,budget,deadline)
            finally:
                try:
                    if p.poll() is None:
                        try:
                            p.kill()
                        except ProcessLookupError:
                            pass
                        p.wait(timeout=1)
                finally:
                    p.stdin.close()
                    p.stdout.close()
            return result
    except (OSError,sp.SubprocessError):
        return Result(error="SUPERVISION_FAILED")


def _read(p,frame,fixture,budget,deadline):
    # Only a complete, byte-identical frame on this private channel is evidence.
    verified = False
    final = False
    pending = b""
    spent = 0

    def stop(code, keep=True):
        completion = {"TIMEOUT":"timeout","OUTPUT_LIMIT":"output_limit"}.get(code,"error")
        return Result("sat" if verified else "unknown",completion,code,fixture if keep and verified else None)

    os.set_blocking(p.stdin.fileno(),False)
    os.set_blocking(p.stdout.fileno(),False)
    if p.stdin.write(frame) != len(frame):
        return stop("IPC_FAILED")
    p.stdin.close()
    while True:
        left = deadline-time.monotonic()
        if left <= 0 or not select.select([p.stdout],[],[],left)[0]:
            return stop("TIMEOUT")
        chunk = p.stdout.read(min(4096,budget-spent+1))
        if time.monotonic() >= deadline:
            return stop("TIMEOUT")
        if chunk is None:
            continue
        if not chunk:
            break
        pending += chunk[:budget-spent]
        spent += len(chunk)
        while b"\n" in pending:
            line, pending = pending.split(b"\n",1)
            if not verified and line+b"\n" == frame:
                verified = True
            elif verified and not final and line == b"case_limit":
                final = True
            else:
                return stop("INVALID_RESPONSE",False)
        if spent > budget:
            # Before a verified solution this is an IPC failure, not a
            # serialization limit on known SAT data. Never invent SAT.
            return stop("OUTPUT_LIMIT" if verified else "WORKER_FAILED")
    try:
        rc = p.wait(timeout=max(0,min(.3,deadline-time.monotonic())))
    except sp.TimeoutExpired:
        return stop("TIMEOUT" if time.monotonic() >= deadline else "IPC_CLOSED")
    if time.monotonic() >= deadline:
        return stop("TIMEOUT")
    if pending:
        return stop("TRUNCATED",False)
    if rc < 0:
        return stop("WORKER_SIGNALED")
    if rc == 75:
        return stop("MEMORY_FAILURE")
    if rc != 0:
        return stop("WORKER_FAILED")
    if not final:
        return stop("IPC_CLOSED")
    return Result("sat","case_limit",None,fixture)
