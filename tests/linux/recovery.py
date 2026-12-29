"""Out-of-process ML-05 test. No project-wide cleanup."""
import multiprocessing as mp
import os
import time
from unittest.mock import patch, Mock

import boundary as b
import guardian


def supervise(conn,image,entry):
    # Transfer only the local build inventory for the dedicated Boundary probe.
    b._built[image]=entry
    original=guardian.Lease.start
    def record(lease):
        original(lease)
        conn.send((lease.pid,lease.process.pid))
    verify=b.verify
    def created(meta,*args):
        verify(meta,*args)
        conn.send(meta["Id"])
    with patch.object(guardian.Lease,"start",record),patch.object(b,"verify",created):
        result=b._trial(image,"Boundary","family",8,1024,96,32,32)
        b.need(result.reason=="timeout")


def missing(pid):
    try:
        os.kill(pid,0)
    except ProcessLookupError:
        return True
    return False


def launch(image):
    ctx=mp.get_context("spawn")
    reader,sender=ctx.Pipe(False)
    proc=ctx.Process(target=supervise,args=(sender,image,b._built[image]))
    proc.start()
    sender.close()
    b.need(reader.poll(20))
    cid=reader.recv()
    b.need(reader.poll(5))
    attach,owner=reader.recv()
    reader.close()
    for _ in range(30):
        if b.inspect("container",cid)["State"]["Running"] and "sleep 15" in b.docker("top",cid):
            return proc,cid,attach,owner
        time.sleep(.05)
    raise AssertionError("no live descendants")


def test(image):
    # Simulate an owner that failed its removal check after a normal worker exit.
    lease=Mock()
    lease.process.exitcode=2
    try:
        guardian.Lease.close(lease)
    except RuntimeError:
        lease.process.join.assert_called_once()
    else:
        raise AssertionError("cleanup failure accepted")
    proc,cid,attach,owner=launch(image)
    control,other,_,_=launch(image)
    b.need(cid!=other and not missing(attach))
    start=time.monotonic()
    proc.kill()
    proc.join(2)
    b.need(proc.exitcode==-9)
    while time.monotonic()-start<5:
        if missing(attach) and missing(owner) and not b.docker("ps","-aq","--filter","id="+cid):
            break
        time.sleep(.1)
    else:
        raise AssertionError("residue")
    b.need(b.inspect("container",other)["State"]["Running"])
    print("PASS SIGKILL recovery",round(time.monotonic()-start,3),"s; peer alive",flush=True)
    control.join(25)
    b.need(control.exitcode==0 and not b.docker("ps","-aq","--filter","id="+other))
    # Simulate a foreign ID returned for the label. No removal allowed.
    with patch.object(b,"docker",return_value=other) as docker:
        try:
            guardian.remove(b,"eidos-"+"1"*32,image,cid)
        except b.Refused:
            b.need(docker.call_count==1)
        else:
            raise AssertionError("foreign ID")


if __name__=="__main__":
    test(b.build_image())
