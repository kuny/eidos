"""Fixed Linux M2, M3a and M3b checks. No model or sbt task arguments."""
import os
import signal
import subprocess
import sys

if sys.platform != 'darwin' or len(sys.argv) != 1:
    raise SystemExit("fixed macOS tests only")
subprocess.run(["python3","project/check.py"],check=True,timeout=30)
# Only compilation runs natively. The Linux trial runs all solver tests.
tasks = ["clean","Test/compile"]
with subprocess.Popen(["project/m2",*tasks], start_new_session=True) as p:
    try:
        rc = p.wait(timeout=180)
        if rc:
            raise SystemExit(rc)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGKILL)
        raise
subprocess.run(["work/m1env/bin/python","-u","tests/linux/run.py"],check=True)
