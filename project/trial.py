"""Time-bounded, fixed M2 and M3a checks. No model or sbt task arguments."""
import os
import signal
import subprocess
import sys

if sys.platform != 'darwin' or len(sys.argv) != 1:
    raise SystemExit("fixed macOS tests only")
subprocess.run(["python3","project/check.py"],check=True,timeout=30)
tasks = ["clean","Test/runMain eidos.Smoke","Test/runMain eidos.AdapterTest","Test/runMain eidos.ConversionTest","Test/runMain eidos.EnumerationTest"]
with subprocess.Popen(["project/m2",*tasks], start_new_session=True) as p:
    try:
        rc = p.wait(timeout=180)
        if rc:
            raise SystemExit(rc)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGKILL)
        raise
subprocess.run(["work/m1env/bin/python","tests/m2_xml.py"],check=True,timeout=30)
subprocess.run(["work/m1env/bin/python","tests/m2_semantics.py"],check=True,timeout=30)
subprocess.run(["work/m1env/bin/python","tests/m3a.py"],check=True,timeout=30)
