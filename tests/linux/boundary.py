"""macOS-only fixed trial supervisor. No mounts, caller Docker options or worker paths."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import select
import shutil
import subprocess as sp
import sys
import tempfile
import time
from dataclasses import dataclass

BASE="sha256:9860cf4d9df523bc28d20ac1778710600b23f212bd45a6b0412bfc18609f66ab"
JDK="1d808f4b558e9de63d8ba3ead21ffc8b9de204894eff3c19d52c1480aa17cc58"
JAVA="/opt/jdk-17.0.21.1+2/bin/java"
DOCKER=["/usr/local/bin/docker","--context","desktop-linux"]
ENV={"PATH":"/usr/local/bin:/usr/bin:/bin","HOME":str(Path.home())}
ROOT=Path("work/linux")
_built={}
_qualified=None
PROBES={"manifest","access","memory","cpu","family","size","crash","output"}


class Refused(Exception):
    pass


def need(value):
    if not value:
        raise Refused("isolation check failed")


def docker(*args,timeout=8):
    r=sp.run([*DOCKER,*args],env=ENV,stdout=sp.PIPE,stderr=sp.DEVNULL,
             stdin=sp.DEVNULL,timeout=timeout)
    if r.returncode:
        raise Refused("Docker operation failed: "+args[0])
    return r.stdout.decode().strip()


def inspect(kind,obj):
    item,=json.loads(docker(kind,"inspect",obj))
    return item


def host():
    need(sys.platform=="darwin" and __debug__)
    endpoint=json.loads(docker("context","inspect","desktop-linux"))[0]["Endpoints"]["docker"]["Host"]
    need(endpoint=="unix://"+str(Path.home()/".docker/run/docker.sock"))
    info=json.loads(docker("info","--format","{{json .}}"))
    need(info["OperatingSystem"]=="Docker Desktop" and info["OSType"]=="linux"
         and info["CgroupVersion"]=="2" and info["Architecture"]=="aarch64"
         and info["MemoryLimit"] and info["PidsLimit"] and info["CpuCfsQuota"]
         and any("seccomp" in x for x in info["SecurityOptions"]))
    base=inspect("image","ubuntu:24.04")
    need(base["Id"]==BASE and not base["Config"].get("Volumes"))
    return base


def digest(p):
    with p.open("rb") as src:
        return hashlib.file_digest(src,"sha256").hexdigest()


def add_worker(app):
    # Copy only fresh compiled bytecode and the three pinned runtime jars.
    classes=Path("target/scala-3.3.6/test-classes/eidos")
    (app/"eidos").mkdir()
    for f in sorted(classes.glob("*.class")):
        need(not f.is_symlink() and f.is_file())
        shutil.copyfile(f,app/"eidos"/f.name)
    need((app/"eidos/LinuxWorker.class").is_file())
    pins={"alloy.jar":("work/m2/alloy.jar","6037cbeee0e8423c1c468447ed10f5fcf2f2743a2ffc39cb1c81f2905c0fdb9d")}
    for line in Path("project/maven-lock.tsv").read_text().splitlines():
        sha,rel,_=line.split("\t")
        name=Path(rel).name
        if name in ("scala-library-2.13.16.jar","scala3-library_3-3.3.6.jar"):
            pins[name]=("work/m2/cache/https/repo.maven.apache.org/maven2/"+rel,sha)
    need(len(pins)==3)
    for name,(src,sha) in pins.items():
        shutil.copyfile(src,app/name)
        need(digest(app/name)==sha)
    manifest="".join(digest(f)+"  "+str(f.relative_to(app))+"\n"
                     for f in sorted(app.rglob("*")) if f.is_file())
    need(manifest.encode()==Path("tests/linux/runtime.sha256").read_bytes())
    (ROOT/"worker.sha256").write_text(manifest)
    print("worker manifest",digest(ROOT/"worker.sha256"))


def build_image(worker=False):
    base=host()
    archive=ROOT/"jdk.tar.gz"
    need(digest(archive)==JDK)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        ctx=Path(tmp)
        (ctx/"app").mkdir()
        sp.run(["work/m2/jdk/Contents/Home/bin/javac","-d",ctx/"app","tests/linux/Boundary.java"],
               check=True,timeout=20)
        if worker:
            add_worker(ctx/"app")
        shutil.copyfile(archive,ctx/"jdk.tar.gz")
        need(digest(ctx/"jdk.tar.gz")==JDK)
        (ctx/"Dockerfile").write_text("FROM ubuntu:24.04\nADD jdk.tar.gz /opt/\nCOPY app/ /app/\n")
        image=docker("build","--network=none","--pull=false","--quiet",str(ctx),timeout=180)
        need(re.fullmatch("sha256:[a-f0-9]{64}",image))
        meta=inspect("image",image)
        layers=base["RootFS"]["Layers"]
        need(meta["Id"]==image and meta["RootFS"]["Layers"][:len(layers)]==layers)
        _built[image]=(worker,(ctx/"app/Boundary.class").read_bytes(),
                       Path("tests/linux/runtime.sha256").read_bytes() if worker else None)
        return image


@dataclass(frozen=True)
class Exit:
    reason: str
    status: int
    output: bytes
    elapsed: float
    peak_children: int


def verify(meta,image,name,mem,pids,args):
    h,c=meta["HostConfig"],meta["Config"]
    need(meta["Image"]==image and meta["Name"]=="/"+name and meta["State"]["Status"]=="created")
    need(not h["Privileged"] and h["ReadonlyRootfs"] and not h.get("Binds") and not meta["Mounts"])
    need(not h.get("VolumesFrom") and not h.get("ExtraHosts") and not h.get("PortBindings"))
    need(h["NetworkMode"]=="none" and h["PidMode"] in ("","private") and h["IpcMode"]=="none"
         and h["CgroupnsMode"]=="private" and h["RestartPolicy"]["Name"]=="no")
    need(not h.get("OomKillDisable") and not h.get("AutoRemove"))
    need(not h.get("CapAdd") and h["CapDrop"]==["ALL"] and not h.get("Devices")
         and not h.get("DeviceRequests") and h["SecurityOpt"]==["no-new-privileges"])
    need(h["Memory"]==h["MemorySwap"]==mem*2**20 and h["NanoCpus"]==500000000
         and h["PidsLimit"]==pids and h["LogConfig"]["Type"]=="none")
    need(sorted((u["Name"],u["Soft"],u["Hard"]) for u in h["Ulimits"])==
         [("core",0,0),("nofile",128,128)])
    need(h["Tmpfs"]=={"/tmp":"rw,noexec,nosuid,nodev,size=33554432,mode=1777"})
    need(c["User"]=="65534:65534" and c["WorkingDir"]=="/tmp" and not c.get("Volumes")
         and c["Env"]==["PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"]
         and meta["Path"]=="/usr/bin/timeout" and meta["Args"]==args)


def _trial(image,main,mode,seconds,budget,mem,pids,heap):
    need(re.fullmatch("sha256:[a-f0-9]{64}",image))
    need(image in _built and 0<budget<=4*1024*1024 and 0<seconds<=24)
    if main=="Boundary":
        need(mode in PROBES and (mem,pids,heap)==(96,32,32))
    else:
        need(main=="eidos.LinuxWorker" and image==_qualified and _built[image][0])
        need((mem,pids,heap) in {(384,96,160),(384,96,128),(128,96,64)})
    name="eidos-"+secrets.token_hex(16)
    args=["--kill-after=1","30",JAVA,"-Xlog:all=off","-Xmx"+str(heap)+"m","-XX:MaxDirectMemorySize=192m",
          "-XX:ActiveProcessorCount=1","-XX:+UseSerialGC","-XX:-UsePerfData",
          "-XX:+DisableAttachMechanism","-XX:+ExitOnOutOfMemoryError","-Djava.io.tmpdir=/tmp",
          "-Dorg.slf4j.simpleLogger.defaultLogLevel=warn","-cp","/app:/app/*",main,mode]
    try:
        cid=docker("create","--pull=never","--name",name,"--label","eidos.trial="+name,
            "--network=none","--ipc=none","--cgroupns=private","--read-only",
            "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=33554432,mode=1777",
            "--user=65534:65534","--cap-drop=ALL","--security-opt=no-new-privileges",
            "--memory="+str(mem)+"m","--memory-swap="+str(mem)+"m","--cpus=0.5",
            "--pids-limit="+str(pids),"--ulimit","core=0:0","--ulimit","nofile=128:128",
            "--log-driver=none","--restart=no","--workdir=/tmp",
            "--entrypoint=/usr/bin/timeout",image,*args)
        need(re.fullmatch("[a-f0-9]{64}",cid))
        meta=inspect("container",cid)
        verify(meta,image,name,mem,pids,args)
        need(meta["Id"]==cid and meta["Config"]["Labels"]["eidos.trial"]==name)
        start=time.monotonic()
        deadline=start+seconds
        reason=None
        output=bytearray()
        children=0
        p=sp.Popen([*DOCKER,"start","-a",cid],stdin=sp.DEVNULL,stdout=sp.PIPE,
                   stderr=sp.DEVNULL,env=ENV,bufsize=0)
        try:
            arm=mode.startswith("busy:") or mode.startswith("stall:")
            while True:
                left=deadline-time.monotonic()
                if left<=0 or not select.select([p.stdout],[],[],left)[0]:
                    reason="timeout"
                    break
                chunk=os.read(p.stdout.fileno(),min(16384,budget-len(output)+1))
                if time.monotonic()>=deadline:
                    reason="timeout"
                    break
                if not chunk:
                    break
                if len(output)+len(chunk)>budget:
                    output.extend(chunk[:budget-len(output)])
                    reason="output_limit"
                    break
                output.extend(chunk)
                if arm and output.count(b"\n")>=2:
                    # Test only: force a real deadline during ongoing enumeration.
                    deadline=min(deadline,time.monotonic()+0.05)
                    arm=False
                if mode=="family" and not children and b"pids_denied" in output:
                    children=sum("sleep 15" in line for line in docker("top",cid,timeout=2).splitlines())
            if reason is None:
                try:
                    p.wait(timeout=max(0,deadline-time.monotonic()))
                except sp.TimeoutExpired:
                    reason="timeout"
            if reason:
                p.stdout.close()  # Do not leave attach blocked writing into a full pipe.
                if inspect("container",cid)["State"]["Running"]:
                    try:
                        docker("kill",cid)
                    except Refused:
                        need(not inspect("container",cid)["State"]["Running"])
                try:
                    p.wait(timeout=2)
                except sp.TimeoutExpired:
                    p.kill()
                    p.wait(timeout=2)
            state=inspect("container",cid)["State"]
            need(state["Status"]=="exited" and not state["Running"] and state["Pid"]==0)
            status=state["ExitCode"]
            if state["OOMKilled"]:
                reason="memory"
            elif reason is None:
                reason="failed" if status or p.returncode else "ok"
            return Exit(reason,status,bytes(output),time.monotonic()-start,children)
        finally:
            p.stdout.close()
            if p.poll() is None:
                p.kill()
                p.wait(timeout=2)
    finally:
        # Only the unique labelled trial container, including failed starts.
        owned=docker("ps","-aq","--no-trunc","--filter","label=eidos.trial="+name)
        if owned:
            need(re.fullmatch("[a-f0-9]{64}",owned))
            docker("rm","-fv",owned)
            need(not docker("ps","-aq","--filter","label=eidos.trial="+name))


def qualify(image):
    global _qualified
    _qualified=None
    host()
    worker,code,manifest=_built[image]
    expected=manifest if worker else (hashlib.sha256(code).hexdigest()+"  Boundary.class\n").encode()
    r=_trial(image,"Boundary","manifest",8,65536,96,32,32)
    need(r.reason=="ok" and r.output==expected)
    print("PASS in-image SHA-256",len(expected.splitlines()),"files")
    for mode,budget in [("access",1024),("cpu",1024),("memory",1024),("family",1024),
                        ("output",1024),("size",1023),("size",1024),("size",1025),
                        ("crash",1024),("access",1024)]:
        r=_trial(image,"Boundary",mode,3 if mode=="family" else 8,budget,96,32,32)
        print(mode,budget,r.reason,r.status,len(r.output),round(r.elapsed,3),r.peak_children,flush=True)
        if mode=="access":
            need(r.reason=="ok" and r.output==b"files=denied network=unreachable tmp=private\n")
        elif mode=="memory":
            need(r.reason=="memory" and r.status!=0 and r.output==b"memory=100663296 swap=0\n")
        elif mode=="family":
            need(r.reason=="timeout" and r.status!=0 and r.peak_children>0)
            need(re.fullmatch(rb"pids_denied kids=\d+ pids=\d+\n",r.output))
            print(r.output.decode().strip())
        elif mode=="cpu":
            m=re.fullmatch(rb"quota=50000 100000 throttled=(\d+) usage_us=(\d+)\n",r.output)
            need(r.reason=="ok" and m and int(m[1])>0 and 0<int(m[2])<1100000)
            print(r.output.decode().strip())
        elif mode=="crash":
            need(r.reason=="failed" and r.status==73)
        elif mode=="output" or budget<1024:
            need(r.reason=="output_limit" and len(r.output)==budget)
        else:
            need(r.reason=="ok" and len(r.output)==1024)
    _qualified=image
    print("PASS Linux boundary",image)


if __name__=="__main__":
    need(len(sys.argv)==1)
    qualify(build_image())
