"""Fixed, trusted probes only. No model input. Run on macOS."""
import errno, os, resource, signal, socket, subprocess as sp, sys, tempfile, time
from pathlib import Path

assert __debug__ and sys.platform == 'darwin'
if len(sys.argv)>1:
    mode = sys.argv[1]
    if mode == 'cpu':
        resource.setrlimit(resource.RLIMIT_CPU,(1,2))
        while True:
            pass
    if mode == 'memory':
        try:
            resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
            block = bytearray(160<<20)
            print('AS allocation succeeded')
        except (OSError,ValueError,MemoryError) as e:
            print('AS',repr(e))
    if mode == 'family':
        child = sp.Popen(['/bin/sleep','8'])
        print(child.pid,flush=True)
        time.sleep(8)
    if mode == 'io':
        base = Path.cwd()
        print('inside', (base/'in').read_text())
        (base/'created').write_text('ok')
        for f in (base.parent/'outside',base/'..'/'outside',base/'link',base/'alias'/'outside'):
            try:
                f.read_text()
                print('read allowed')
            except OSError as e:
                print('read errno',e.errno)
        try:
            (base.parent/'outside').write_text('fixture')
            print('write allowed')
        except OSError as e:
            print('write errno',e.errno)
        with socket.socket() as c:
            c.settimeout(1)
            print('connect errno',c.connect_ex(('127.0.0.1',int(sys.argv[2]))))
    sys.exit()

cmd = [sys.executable,'-I','-B',str(Path(__file__).resolve())]
for mode in ['cpu','memory']:
    result = sp.run(cmd+[mode],capture_output=True,text=True,timeout=6)
    print(mode,result.returncode,result.stdout.strip(),result.stderr.strip())
p = sp.Popen(cmd+['family'],start_new_session=True,stdout=sp.PIPE,text=True)
try:
    p.wait(timeout=1)
    raise RuntimeError('unexpected early exit')
except sp.TimeoutExpired:
    os.killpg(p.pid,signal.SIGKILL)
    pid = int(p.communicate(timeout=3)[0])
    time.sleep(.2)
    try:
        os.kill(pid,0)
        print('child still visible')
    except ProcessLookupError:
        print('timeout parent',p.returncode,'child gone')

with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp, socket.socket() as server:
    root = Path(tmp)
    inside = root/'inside'
    inside.mkdir()
    (inside/'in').write_text('ok')
    (root/'outside').write_text('fixture')
    (inside/'link').symlink_to(root/'outside')
    (inside/'alias').symlink_to(root)
    server.bind(('127.0.0.1',0))
    server.listen()
    io = cmd+['io',str(server.getsockname()[1])]
    # Measurement only: restrict the fixture, NOT a production allowlist.
    profile = f'''(version 1)(allow default)(deny network*)
      (deny file-read-data (literal "{root}/outside"))
      (deny file-write* (subpath "{root}"))(allow file-write* (subpath "{inside}"))'''
    for label,prefix in [('control',[]),('restricted',['/usr/bin/sandbox-exec','-p',profile]),
                         ('invalid',['/usr/bin/sandbox-exec','-p','(invalid)'])]:
        r = sp.run(prefix+io,cwd=inside,capture_output=True,text=True,timeout=5)
        print(label,r.returncode,r.stdout.strip(),r.stderr.strip()[:100])
        if label == 'invalid':
            assert r.returncode != 0 and not r.stdout
    def launch(executable):
        if not Path(executable).is_file():
            return 'REFUSED'
        raise RuntimeError('no approved production profile')
    print('missing',launch(root/'missing'))
print('temp removed',not root.exists())
