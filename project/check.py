"""Verify M2 trial dependencies in a populated, dedicated work/m2 directory."""
from pathlib import Path
from hashlib import sha256
import subprocess

def digest(path):
    with path.open("rb") as f:
        return sha256(f.read()).hexdigest()

base = Path("work/m2")
for name,want in [
    ("alloy.jar","6037cbeee0e8423c1c468447ed10f5fcf2f2743a2ffc39cb1c81f2905c0fdb9d"),
    ("sbt.jar","e988d533a020e5b60ec22c3b5df4cd3e3df465f4fdc3951c63036e21483978e4"),
    ("jdk.tar.gz","2a88ccb044a8fb00957be93245da6357c11b55717511509d147cbcc5d93b2109")]:
    if digest(base/name) != want:
        raise SystemExit("digest mismatch: "+name)
lock = Path("project/maven-lock.tsv").read_bytes()
if subprocess.check_output(["python3","project/inventory.py"]) != lock:
    raise SystemExit("Maven inventory mismatch")
known = {line.split(b"\t")[0].decode() for line in lock.splitlines()}
if not any((base/"boot").rglob("sbt-1.10.11.jar")):
    raise SystemExit("missing sbt boot")
if any((base/"ivy").rglob("*.jar")):
    raise SystemExit("unexpected ivy jar")
for jar in (base/"boot").rglob("*.jar"):
    if digest(jar) not in known:
        raise SystemExit(f"unknown boot artifact: {jar}")
print("PASS dependency inventory")
