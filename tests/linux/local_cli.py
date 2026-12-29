"""M4a local CLI. No user-selected executables, mounts, image or model files."""
import fcntl
import os
from pathlib import Path
import sys


def prepare():
    import boundary
    image=boundary.build_image(worker=True)
    boundary.qualify(image)
    return image


def main():
    # Check before the first dup: it could otherwise take the number of a closed
    # standard descriptor, then be overwritten when we silence probe output.
    for fd,stream in enumerate((sys.stdin,sys.stdout,sys.stderr)):
        if stream is None or stream.fileno()!=fd:
            return 3
        mode=fcntl.fcntl(fd,fcntl.F_GETFL) & os.O_ACCMODE
        if mode==(os.O_WRONLY if fd==0 else os.O_RDONLY):
            return 3
    if len(sys.argv)!=1:
        sys.stderr.write("Expected one JSON request on stdin, no arguments.\n")
        return 3
    # Reserve the original descriptors for one response and a fixed diagnostic.
    # Suppress build/probe logs including output from subprocesses.
    with os.fdopen(os.dup(1),"wb",buffering=0) as out, os.fdopen(os.dup(2),"wb",buffering=0) as err:
        with open(os.devnull,"wb") as sink:
            os.dup2(sink.fileno(),1)
            os.dup2(sink.fileno(),2)
        try:
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            import candidate
            return candidate.serve(prepare,sys.stdin.buffer,out,err)
        except Exception:
            return 3


if __name__=="__main__":
    try:
        status=main()
    except (OSError, ValueError):
        status=3
    sys.exit(status)
