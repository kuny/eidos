"""A short lived owner of one container and one attach process."""
import multiprocessing as mp
import socket
import subprocess as sp
import re


def remove(b, name, image, cid):
    # Never select by prefix or by a shared project label.
    b.need(re.fullmatch("eidos-[0-9a-f]{32}",name))
    ids=b.docker("ps","-aq","--no-trunc","--filter","label=eidos.trial="+name)
    if not ids:
        b.need(cid is None)
        return
    b.need(re.fullmatch("[0-9a-f]{64}",ids) and cid==ids)
    m=b.inspect("container",ids)
    b.need(m["Id"]==ids and m["Name"]=="/"+name and m["Image"]==image
           and m["Config"]["Labels"]["eidos.trial"]==name)
    b.docker("rm","-fv",ids)
    b.need(not b.docker("ps","-aq","--filter","id="+ids))


def owner(channel,stream,name,image,options,seconds):
    import os
    import boundary as b
    os.setsid()
    cid=attach=None
    try:
        try:
            cid=b.docker("create",*options)
            b.need(re.fullmatch("[a-f0-9]{64}",cid))
            channel.send(cid)
            if not channel.poll(12) or channel.recv()!="start":
                return
            attach=sp.Popen([*b.DOCKER,"start","-a",cid],stdin=sp.DEVNULL,
                            stdout=stream,stderr=sp.DEVNULL,env=b.ENV)
            stream.close()
            channel.send(attach.pid)
            if not channel.poll(seconds+1) or channel.recv()!="status":
                return
            try:
                status=attach.wait(timeout=2)
            except sp.TimeoutExpired:
                attach.kill()
                status=attach.wait(timeout=2)
            channel.send(status)
            if channel.poll(12):
                channel.recv()
        finally:
            stream.close()
            try:
                try:
                    remove(b,name,image,cid)
                except Exception:
                    raise SystemExit(2)
            finally:
                if attach and attach.poll() is None:
                    attach.kill()
                    attach.wait(timeout=2)
    except (EOFError,BrokenPipeError,ConnectionResetError):
        # The caller disappeared. Removal above is still mandatory.
        return
    except Exception:
        raise SystemExit(2)


class Lease:
    def __init__(self,name,image,options,seconds):
        ctx=mp.get_context("spawn")
        self.control,remote=ctx.Pipe()
        self.stdout,writer=socket.socketpair()
        self.process=ctx.Process(target=owner,args=(remote,writer,name,image,options,seconds))
        self.process.start()
        remote.close()
        writer.close()

    def read(self,seconds):
        if not self.control.poll(seconds):
            raise TimeoutError()
        return self.control.recv()

    def start(self):
        self.control.send("start")
        self.pid=self.read(2)

    def status(self):
        self.control.send("status")
        return self.read(5)

    def close(self):
        self.stdout.close()
        self.control.close()
        self.process.join(44)
        if self.process.exitcode!=0:
            raise RuntimeError("cleanup not confirmed")
