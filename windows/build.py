"""Build x64 with MSVC. Python is only used by the build machine."""
from pathlib import Path
import argparse
import re
from primary import main_origin, verify_server
import ctypes as c
import hashlib
import os
import struct
import shutil
import subprocess
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]
WIN=ROOT/'windows'
OUT=WIN/'out'
parser=argparse.ArgumentParser(description='Build the Windows client. Only a public HTTPS origin may be included.')
source=parser.add_mutually_exclusive_group()
source.add_argument('--main-server',metavar='HTTPS_ORIGIN',help='Embed this public site root for new users')
source.add_argument('--prompt',action='store_true',help='Ask for the public site and verify it before building')
parser.add_argument('--out-dir',type=Path,help='Alternate destination for isolated builds and tests')
options=parser.parse_args()
try:
    if options.prompt:
        primary=main_origin(input('请输入信道主服务器的 HTTPS 根地址（不要输入邀请码或密钥）\n> ').strip())
        verify_server(primary)
    elif options.main_server is not None:
        primary=main_origin(options.main_server)
    else:
        primary=''
except ValueError as error:
    parser.error(str(error))
BIN=options.out_dir.resolve() if options.out_dir else WIN/'bin'/('主站版' if primary else '')
for path in (OUT,BIN):path.mkdir(parents=True,exist_ok=True)
os.chdir(OUT)
VERSION='1.0.4443.33'
SHA='a570cb0767db31c525040c4f889aa32cedbd71ff92d5fc2e0e98b85f9530d44b'
pkg=Path('webview2.nupkg')
if not pkg.exists():
    urllib.request.urlretrieve(f'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/{VERSION}/microsoft.web.webview2.{VERSION}.nupkg',pkg)
if hashlib.sha256(pkg.read_bytes()).hexdigest()!=SHA:raise ValueError('Unexpected WebView2 SDK hash')
with zipfile.ZipFile(pkg) as z:
    for f in ['build/native/include/WebView2.h','build/native/x64/WebView2LoaderStatic.lib','LICENSE.txt','NOTICE.txt']:
        z.extract(f,'.')
web=ROOT/'web'
if hashlib.sha256((web/'vendor/openpgp.min.mjs').read_bytes()).hexdigest()!='5d63085d570ae5daf5541ea1fa862f49b051444f96650a03b640671fea739da7':
    raise ValueError('Unexpected OpenPGP.js hash')
cabinet=c.WinDLL('cabinet.dll',winmode=0x800)
def pack(data,mode):
    handle=c.c_void_p()
    count=c.c_size_t()
    if not cabinet.CreateCompressor(mode,None,c.byref(handle)):raise c.WinError()
    try:
        buf=c.create_string_buffer(len(data)*2+4096)
        if not cabinet.Compress(handle,data,c.c_size_t(len(data)),buf,c.c_size_t(len(buf)),c.byref(count)):
            raise c.WinError()
        return buf.raw[:count.value]
    finally:cabinet.CloseCompressor(handle)

assets={}
for name in ['index.html','style.css','logo.svg','api.mjs','app.mjs','calls.mjs','crypto.mjs','ui.mjs','demo.mjs','vendor/openpgp.min.mjs']:
    assets[name]=(web/name).read_bytes()
for name in ['home.html','home.mjs','home.css','local.mjs','release-version.mjs','release-notice.mjs','release-check.mjs','release-check.html','release.css']:assets[name]=(WIN/name).read_bytes()
version=re.search(rb'VALUE "FileVersion", "([^"]+)"',(WIN/'version.rc').read_bytes()).group(1)
if b"current='v"+version+b"'" not in assets['release-version.mjs'] or version not in assets['home.html']:
    raise ValueError('Windows version mismatch between metadata, about dialog and notification code')
marker=b'<meta name="xindao-primary" content="">'
if assets['home.html'].count(marker)!=1:raise ValueError('Missing primary origin slot')
assets['home.html']=assets['home.html'].replace(marker,marker.replace(b'content=""',b'content="'+primary.encode('ascii')+b'"'))
assets['index.html']=assets['index.html'].replace(b'<head>',b'<head><meta name="lian-windows">').replace(
    b'<link rel="manifest" href="/app.webmanifest">',b'').replace(b'<link rel="apple-touch-icon" href="/icon192.png">',b'')
for page in ('home.html','index.html'):
    assets[page]=assets[page].replace(b'</head>',b'<link rel="stylesheet" href="/release.css"></head>').replace(
        b'</body>',b'<script type="module" src="/release-notice.mjs"></script></body>')
assets['licenses.txt']=b'\n\n'.join(p.read_bytes() for p in [
    ROOT/'LICENSE',ROOT/'docs/THIRD_PARTY.md',web/'vendor/LICENSE',web/'vendor/GPL-3.0',
    Path('LICENSE.txt'),Path('NOTICE.txt')])
types={'html':'text/html; charset=utf-8','mjs':'text/javascript','css':'text/css','svg':'image/svg+xml','txt':'text/plain; charset=utf-8'}
ico=(web/'icon192.png').read_bytes()
Path('icon.ico').write_bytes(struct.pack('<HHHBBBBHHII',0,1,1,192,192,0,0,1,32,len(ico),22)+ico)
rc=['#include <windows.h>','1 ICON "icon.ico"','1 24 "../app.manifest"']
header=['struct Asset { PCWSTR path; PCWSTR mime; unsigned resource,size,algorithm; };','static const Asset assets[]={']
size=0
for index,(name,data) in enumerate(assets.items(),100):
    mode,packed=min(((m,pack(data,m)) for m in (2,4,5)),key=lambda item:len(item[1]))
    Path(f'{index}.bin').write_bytes(packed)
    rc.append(f'{index} RCDATA "{index}.bin"')
    header.append(f'{{L"/{name}",L"{types[name.split(".")[-1]]}",{index},{len(data)},{mode}}},')
    size+=len(packed)
header.append('};')
Path('assets.h').write_text('\n'.join(header)+'\n',encoding='ascii')
Path('assets.rc').write_text('\n'.join(rc)+'\n'+(WIN/'version.rc').read_text(encoding='utf8')+'\n',encoding='utf8')
print('resources:',size,'bytes')
vswhere=Path(os.environ['ProgramFiles(x86)'])/'Microsoft Visual Studio/Installer/vswhere.exe'
vs=subprocess.check_output([vswhere,'-latest','-products','*','-requires','Microsoft.VisualStudio.Component.VC.Tools.x86.x64','-property','installationPath','-utf8']).decode('utf8').strip()
if not vs:raise RuntimeError('Install the Visual Studio C++ desktop workload')
vcvars=Path(vs)/'VC/Auxiliary/Build/vcvars64.bat'
subprocess.run([os.environ['COMSPEC'],'/d','/c',str(WIN/'compile.cmd'),str(vcvars)],check=True)
exe=BIN/'信道.exe'
# A running executable should remain intact if Windows prevents replacement.
staged=exe.with_suffix('.exe.new')
shutil.copyfile('client.exe',staged)
os.replace(staged,exe)
print('Main server:',primary or '(none)')
print(exe,exe.stat().st_size,hashlib.sha256(exe.read_bytes()).hexdigest())
