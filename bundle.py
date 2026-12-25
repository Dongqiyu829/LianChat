"""Build a minimal offline Windows archive from an explicit source list."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from hashlib import sha256
import os
import subprocess
import tempfile

base=Path(__file__).resolve().parent
os.chdir(base)
dest=Path('Xindao-0.1.0-beta.2-Windows-Python312.zip')
files=[Path(x) for x in (
    'Start-Demo.cmd','Start-Private.cmd','server.py','requirements.txt','README.md','LICENSE',
    'docs/INTEGRATION.md','docs/WINDOWS.md','docs/SECURITY.md','docs/TESTS.md','docs/THIRD_PARTY.md',
    'web/index.html','web/style.css','web/api.mjs','web/app.mjs','web/ui.mjs','web/calls.mjs',
    'web/crypto.mjs','web/demo.mjs','web/logo.svg','web/icon192.png','web/icon512.png',
    'web/app.webmanifest','web/vendor/GPL-3.0','web/vendor/LICENSE','web/vendor/openpgp.min.mjs',
    '.runtime/waitress-3.0.2.dist-info/LICENSE.txt')]
files.extend(sorted(Path('.runtime/waitress').glob('*.py')))
assert len(files)>35 and all(f.is_file() for f in files)
with ZipFile(dest,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
    for f in files:
        data=f.read_bytes()
        if f.name=='README.md':
            data=data.replace(b'![',b'[').replace(b'](docs/desktop.png)',b'](https://github.com/Dongqiyu829/LianChat/blob/v0.1.0-beta.1/docs/desktop.png)').replace(b'](docs/phone.png)',b'](https://github.com/Dongqiyu829/LianChat/blob/v0.1.0-beta.1/docs/phone.png)')
        if f.suffix=='.cmd':
            data=data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        z.writestr(f.as_posix(),data)
with tempfile.TemporaryDirectory() as temp,ZipFile(dest) as z:
    assert z.testzip() is None
    z.extractall(temp)
    subprocess.run([os.sys.executable,'-S','-c',
        "import sys;sys.path.insert(0,'.runtime');import waitress,server;"
        "assert len(server.STATIC)>10;print('offline import OK')"],cwd=temp,check=True)
print(dest,dest.stat().st_size,sha256(dest.read_bytes()).hexdigest())
