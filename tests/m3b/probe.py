"""Run only the small fixed controls, never an Alloy model."""
from pathlib import Path
import subprocess as sp
import tempfile
import sys
import socket

if sys.platform != 'darwin' or len(sys.argv) != 1:
    raise SystemExit('macOS fixed controls only')
root = Path('work/m3b').resolve(strict=True)
app = root / 'Probe.app'
sp.run(['/usr/bin/codesign','--verify','--strict',app],check=True,timeout=5)
with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp, socket.socket() as listener:
    listener.bind(('127.0.0.1',0))
    listener.listen()
    base = Path(tmp)
    (base/'outside').write_text('test')
    (base/'inner').mkdir()
    (base/'filelink').symlink_to(base/'outside')
    (base/'dirlink').symlink_to(base)
    for name, exe in [('control',root/'control'),('sandbox',app/'Contents/MacOS/Probe')]:
        for mode in ['access','memory','child','capped']:
            r = sp.run([exe,mode],cwd=base,env={'TRIAL_DIR':tmp,'TRIAL_PORT':str(listener.getsockname()[1])},stdin=sp.DEVNULL,stdout=sp.PIPE,
                       stderr=sp.DEVNULL,timeout=8,close_fds=True)
            print(name,mode,r.returncode,r.stdout.decode('ascii').strip())
print('cleanup',not base.exists())
