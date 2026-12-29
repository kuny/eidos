"""Time-bounded, fixed M2 checks. No model or sbt task arguments."""
import os
import signal
import subprocess
import sys

if sys.platform != 'darwin' or len(sys.argv) != 1:
    raise SystemExit("fixed macOS tests only")
subprocess.run(["python3","project/check.py"],check=True,timeout=30)
tasks = ["clean","Test/runMain eidos.Smoke","Test/runMain eidos.AdapterTest"]
with subprocess.Popen(["project/m2",*tasks], start_new_session=True) as p:
    try:
        raise SystemExit(p.wait(timeout=180))
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGKILL)
        raise
