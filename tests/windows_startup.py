"""No debug flags, no Python on the target search path. Only inspect our own process tree."""
import ctypes as c
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import psutil

root=Path(__file__).resolve().parents[1]
user=c.windll.user32
user.FindWindowW.restype=c.c_void_p
user.FindWindowW.argtypes=[c.c_wchar_p,c.c_wchar_p]
name='LianChat.Desktop.v1'
if user.FindWindowW(name,None):raise RuntimeError('Close Xindao before testing.')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    dest=Path(tmp)/'临时 目录'
    dest.mkdir()
    exe=dest/'信道.exe'
    shutil.copyfile(root/'windows/bin/信道.exe',exe)
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','WEBVIEW2_','CONDA'))}
    env.update(PATH=os.environ['SystemRoot']+r'\System32',WEBVIEW2_USER_DATA_FOLDER=str(Path(tmp)/'profile'))
    si=subprocess.STARTUPINFO()
    si.dwFlags=subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow=0
    for cycle in range(3):
        started=time.monotonic()
        app=subprocess.Popen([exe],cwd=dest,env=env,startupinfo=si)
        hwnd=None
        try:
            title=c.create_unicode_buffer(100)
            while time.monotonic()-started<12:
                assert app.poll() is None
                hwnd=user.FindWindowW(name,None)
                if hwnd:
                    user.GetWindowTextW(c.c_void_p(hwnd),title,len(title))
                    if title.value=='信道  ·  测试版':break
                time.sleep(.05)
            else:raise TimeoutError('home did not load')
            elapsed=time.monotonic()-started
            time.sleep(1.5)
            parent=psutil.Process(app.pid)
            assert not any('python' in Path(m.path).name.lower() for m in parent.memory_maps())
            group=[parent]+parent.children(recursive=True)
            active=[p for p in group if p.is_running()]
            listeners=[s for p in active for s in (getattr(p,'net_connections',None) or p.connections)(kind='tcp') if s.status=='LISTEN']
            assert not listeners
            print(cycle+1,'time to home navigation',round(elapsed,3),'s','host RSS MiB',
                round(parent.memory_info().rss/1048576,1),'total private commit MiB',
                round(sum(p.memory_info().private for p in active)/1048576,1),'processes',len(active),'listeners',len(listeners))
            def private_mb():
                return round(sum(x.memory_full_info().uss for x in active if x.is_running())/1048576,1)
            before=private_mb()
            user.PostMessageW(c.c_void_p(hwnd),5,1,0)
            time.sleep(2)
            print('Private resident MiB before/after simulated minimize',before,private_mb())
            user.PostMessageW(c.c_void_p(hwnd),5,0,0)
            assert len(list(dest.iterdir()))==1
        finally:
            owner=c.c_ulong()
            if hwnd:
                user.GetWindowThreadProcessId(c.c_void_p(hwnd),c.byref(owner))
                if owner.value==app.pid:user.PostMessageW(c.c_void_p(hwnd),0x10,0,0)
            try:assert app.wait(timeout=6)==0
            except subprocess.TimeoutExpired:app.terminate();app.wait();raise
            time.sleep(.7)
